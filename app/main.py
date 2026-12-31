"""Naija Multimodal Annotation Workbench — FastAPI backend.

Human-in-the-loop annotation across four modalities — text, image, audio,
video — for Nigerian Pidgin / Nigerian English and Nigerian-context media.
The machine pre-labels each item (Claude API for text, and for images when
a key is configured; otherwise a transparent heuristic demo labeler, always
labelled by source); the human annotator confirms or corrects it with
modality-specific fields. Agreement — including Cohen's kappa per modality
— is the evaluation output.

Run:  uvicorn app.main:app --reload   (from the project root)
"""

from __future__ import annotations

import csv
import io
import json
import re
import uuid
import wave
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import MEDIA_DIR, connect, init_db
from app.prelabel import (
    ACTIVITY_LABELS, EMOTIONS, LABELS, LANGUAGES, MODALITIES, PRIMARY_LABELS,
    SCENE_LABELS, SOUND_TYPES, active_source, heuristic_media_prelabel,
    media_prelabel, prelabel,
)

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="Naija Multimodal Annotation Workbench", version="2.0.0")

# Upload rules: extension -> modality, with per-modality size caps (bytes).
UPLOAD_TYPES = {
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".gif": "image", ".webp": "image",
    ".wav": "audio", ".mp3": "audio", ".m4a": "audio", ".ogg": "audio",
    ".mp4": "video", ".webm": "video", ".mov": "video",
}
UPLOAD_MAX_BYTES = {"image": 10 * 1024**2, "audio": 25 * 1024**2,
                    "video": 50 * 1024**2}

# Modality-specific annotation payload fields and their allowed values
# (None = free text / number, validated by type in _validate_payload).
PAYLOAD_FIELDS = {
    "image": {"caption": None, "tags": None, "quality": ("good", "poor")},
    "audio": {"transcript": None, "language": LANGUAGES, "emotion": EMOTIONS,
              "sound_type": SOUND_TYPES, "quality": ("good", "poor")},
    "video": {"activity": ACTIVITY_LABELS, "caption": None,
              "segment_start": "number", "segment_end": "number",
              "quality": ("good", "poor")},
    "text": {},
}


@app.on_event("startup")
def _startup() -> None:
    init_db()


MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #
class AnnotationIn(BaseModel):
    item_id: int
    label: str
    confidence: int = Field(ge=1, le=5)
    ambiguous: bool = False
    contains_sarcasm: bool = False
    code_switching: bool = False
    notes: str = ""
    payload: dict = {}
    annotator: str = "Ryomen"


class ImportIn(BaseModel):
    csv_text: str


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _item_row(row) -> dict:
    payload = {}
    if row["ann_payload"]:
        try:
            payload = json.loads(row["ann_payload"])
        except json.JSONDecodeError:
            payload = {}
    return {
        "id": row["id"],
        "text": row["text"],
        "topic": row["topic"],
        "source": row["source"],
        "modality": row["modality"],
        "media_path": row["media_path"],
        "media_url": f"/media/{row['media_path']}" if row["media_path"] else None,
        "duration_sec": row["duration_sec"],
        "prelabel": {
            "label": row["pre_label"],
            "confidence": row["pre_confidence"],
            "rationale": row["pre_rationale"],
            "source": row["pre_source"],
        } if row["pre_label"] else None,
        "annotation": {
            "label": row["ann_label"],
            "confidence": row["ann_confidence"],
            "ambiguous": bool(row["ann_ambiguous"]),
            "contains_sarcasm": bool(row["ann_sarcasm"]),
            "code_switching": bool(row["ann_code_switching"]),
            "notes": row["ann_notes"],
            "payload": payload,
            "annotator": row["ann_annotator"],
        } if row["ann_label"] else None,
    }


ITEM_QUERY = """
SELECT i.id, i.text, i.topic, i.source, i.modality, i.media_path, i.duration_sec,
       p.label AS pre_label, p.confidence AS pre_confidence,
       p.rationale AS pre_rationale, p.source AS pre_source,
       a.label AS ann_label, a.confidence AS ann_confidence,
       a.ambiguous AS ann_ambiguous, a.contains_sarcasm AS ann_sarcasm,
       a.code_switching AS ann_code_switching, a.notes AS ann_notes,
       a.payload AS ann_payload, a.annotator AS ann_annotator
FROM items i
LEFT JOIN prelabels p ON p.item_id = i.id
LEFT JOIN annotations a ON a.item_id = i.id
"""


def cohens_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa between human (first) and machine (second) labels."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(1 for h, m in pairs if h == m) / n
    human_counts = Counter(h for h, _ in pairs)
    machine_counts = Counter(m for _, m in pairs)
    universe = set(human_counts) | set(machine_counts)
    expected = sum(
        (human_counts.get(label, 0) / n) * (machine_counts.get(label, 0) / n)
        for label in universe
    )
    if expected == 1:
        return 1.0
    return round((observed - expected) / (1 - expected), 3)


def _validate_payload(modality: str, payload: dict, duration_sec) -> dict:
    """Keep only known fields for the modality; validate enum/number values."""
    allowed = PAYLOAD_FIELDS.get(modality, {})
    clean: dict = {}
    for key, rule in allowed.items():
        if key not in payload or payload[key] in (None, ""):
            continue
        value = payload[key]
        if rule == "number":
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise HTTPException(400, f"{key} must be a number of seconds")
            if value < 0 or (duration_sec and value > duration_sec + 0.5):
                raise HTTPException(
                    400, f"{key} must be between 0 and the clip duration")
            clean[key] = round(value, 2)
        elif rule is None:  # free text
            clean[key] = str(value).strip()[:2000]
        else:  # enum
            if value not in rule:
                raise HTTPException(400, f"{key} must be one of {list(rule)}")
            clean[key] = value
    if ("segment_start" in clean and "segment_end" in clean
            and clean["segment_end"] < clean["segment_start"]):
        raise HTTPException(400, "segment_end must be >= segment_start")
    return clean


def _modality_filter(modality: str) -> tuple[str, tuple]:
    if modality == "all":
        return "", ()
    if modality not in MODALITIES:
        raise HTTPException(400, f"modality must be all or one of {list(MODALITIES)}")
    return " AND i.modality = ?", (modality,)


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
@app.get("/api/health")
def health() -> dict:
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        done = conn.execute("SELECT COUNT(*) FROM annotations").fetchone()[0]
        by_modality = {r["modality"]: r["n"] for r in conn.execute(
            "SELECT modality, COUNT(*) AS n FROM items GROUP BY modality")}
    return {"status": "ok", "items": total, "annotated": done,
            "modalities": by_modality, "prelabel_source": active_source()}


@app.get("/api/items")
def list_items(status: str = "all", modality: str = "all", limit: int = 500) -> dict:
    """List items; status = all|pending|annotated|disagreements."""
    query = ITEM_QUERY + " WHERE 1=1"
    params: list = []
    if status == "pending":
        query += " AND a.item_id IS NULL"
    elif status == "annotated":
        query += " AND a.item_id IS NOT NULL"
    elif status == "disagreements":
        query += " AND a.item_id IS NOT NULL AND a.label != p.label"
    elif status != "all":
        raise HTTPException(400, "status must be all, pending, annotated or disagreements")
    clause, extra = _modality_filter(modality)
    query += clause + " ORDER BY i.id LIMIT ?"
    params.extend(extra)
    params.append(limit)
    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return {"items": [_item_row(r) for r in rows]}


@app.get("/api/next")
def next_item(modality: str = "all") -> dict:
    """Next unannotated item (optionally within one modality), or null."""
    clause, extra = _modality_filter(modality)
    with connect() as conn:
        row = conn.execute(
            ITEM_QUERY + " WHERE a.item_id IS NULL" + clause
            + " ORDER BY i.id LIMIT 1", extra,
        ).fetchone()
        counts = {r["modality"]: (r["total"], r["done"]) for r in conn.execute(
            """SELECT i.modality, COUNT(*) AS total,
                      SUM(CASE WHEN a.item_id IS NOT NULL THEN 1 ELSE 0 END) AS done
               FROM items i LEFT JOIN annotations a ON a.item_id = i.id
               GROUP BY i.modality""")}
    total = sum(v[0] for v in counts.values())
    done = sum(v[1] for v in counts.values())
    return {
        "item": _item_row(row) if row else None,
        "progress": {"annotated": done, "total": total},
        "progress_by_modality": {
            m: {"annotated": counts.get(m, (0, 0))[1],
                "total": counts.get(m, (0, 0))[0]} for m in MODALITIES
        },
    }


@app.post("/api/annotate")
def annotate(payload: AnnotationIn) -> dict:
    with connect() as conn:
        item = conn.execute(
            "SELECT modality, duration_sec FROM items WHERE id = ?",
            (payload.item_id,)).fetchone()
        if not item:
            raise HTTPException(404, "item not found")
        modality = item["modality"]
        allowed = PRIMARY_LABELS[modality]
        if payload.label not in allowed:
            raise HTTPException(
                400, f"label for {modality} items must be one of {list(allowed)}")
        clean_payload = _validate_payload(modality, payload.payload or {},
                                          item["duration_sec"])
        conn.execute(
            """INSERT INTO annotations
               (item_id, label, confidence, ambiguous, contains_sarcasm,
                code_switching, notes, payload, annotator)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(item_id) DO UPDATE SET
                 label=excluded.label, confidence=excluded.confidence,
                 ambiguous=excluded.ambiguous,
                 contains_sarcasm=excluded.contains_sarcasm,
                 code_switching=excluded.code_switching,
                 notes=excluded.notes, payload=excluded.payload,
                 annotator=excluded.annotator,
                 updated_at=datetime('now')""",
            (payload.item_id, payload.label, payload.confidence,
             int(payload.ambiguous), int(payload.contains_sarcasm),
             int(payload.code_switching), payload.notes.strip(),
             json.dumps(clean_payload, ensure_ascii=False),
             payload.annotator.strip() or "Ryomen"),
        )
    return {"ok": True, "item_id": payload.item_id, "modality": modality}


@app.delete("/api/annotate/{item_id}")
def delete_annotation(item_id: int) -> dict:
    with connect() as conn:
        conn.execute("DELETE FROM annotations WHERE item_id = ?", (item_id,))
    return {"ok": True}


@app.get("/api/stats")
def stats() -> dict:
    with connect() as conn:
        rows = conn.execute(
            """SELECT i.modality, a.label AS human, p.label AS machine,
                      a.confidence, a.ambiguous, a.contains_sarcasm,
                      a.code_switching
               FROM annotations a
               JOIN items i ON i.id = a.item_id
               JOIN prelabels p ON p.item_id = a.item_id"""
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        modality_totals = {r["modality"]: r["n"] for r in conn.execute(
            "SELECT modality, COUNT(*) AS n FROM items GROUP BY modality")}
        topics = conn.execute(
            "SELECT topic, COUNT(*) AS n FROM items GROUP BY topic ORDER BY n DESC"
        ).fetchall()
        pre_sources = conn.execute(
            "SELECT source, COUNT(*) AS n FROM prelabels GROUP BY source"
        ).fetchall()
    pairs = [(r["human"], r["machine"]) for r in rows]
    agree = sum(1 for h, m in pairs if h == m)
    by_modality = {}
    for modality in MODALITIES:
        m_pairs = [(r["human"], r["machine"]) for r in rows
                   if r["modality"] == modality]
        m_agree = sum(1 for h, m in m_pairs if h == m)
        by_modality[modality] = {
            "total": modality_totals.get(modality, 0),
            "annotated": len(m_pairs),
            "agreement_pct": (round(100 * m_agree / len(m_pairs), 1)
                              if m_pairs else None),
            "cohens_kappa": cohens_kappa(m_pairs),
            "disagreements": len(m_pairs) - m_agree,
            "human_label_distribution": dict(Counter(h for h, _ in m_pairs)),
        }
    return {
        "total_items": total,
        "annotated": len(rows),
        "remaining": total - len(rows),
        "progress_pct": round(100 * len(rows) / total, 1) if total else 0,
        "human_label_distribution": dict(Counter(h for h, _ in pairs)),
        "machine_label_distribution": dict(Counter(m for _, m in pairs)),
        "agreement_pct": round(100 * agree / len(pairs), 1) if pairs else None,
        "cohens_kappa": cohens_kappa(pairs),
        "disagreements": len(pairs) - agree,
        "avg_human_confidence": (round(sum(r["confidence"] for r in rows)
                                       / len(rows), 2) if rows else None),
        "flagged": {
            "ambiguous": sum(r["ambiguous"] for r in rows),
            "contains_sarcasm": sum(r["contains_sarcasm"] for r in rows),
            "code_switching": sum(r["code_switching"] for r in rows),
        },
        "by_modality": by_modality,
        "topics": {r["topic"]: r["n"] for r in topics},
        "prelabel_sources": {r["source"]: r["n"] for r in pre_sources},
        "active_prelabel_source": active_source(),
    }


@app.post("/api/prelabel/{item_id}")
def reprelabel(item_id: int) -> dict:
    """Regenerate one item's pre-label.

    Text: Claude if key set, else heuristic. Image: Claude vision if key
    set, else filename heuristic. Audio/video: heuristic placeholder (no
    model path — stated in the rationale, never faked).
    """
    with connect() as conn:
        row = conn.execute(
            "SELECT text, topic, modality, media_path FROM items WHERE id = ?",
            (item_id,)).fetchone()
        if not row:
            raise HTTPException(404, "item not found")
        try:
            if row["modality"] == "text":
                pre = prelabel(row["text"])
            elif row["modality"] == "image":
                path = MEDIA_DIR / (row["media_path"] or "")
                mime = {".png": "image/png", ".jpg": "image/jpeg",
                        ".jpeg": "image/jpeg", ".gif": "image/gif",
                        ".webp": "image/webp"}.get(path.suffix.lower(), "image/png")
                pre = media_prelabel(
                    "image", path.name, row["topic"],
                    image_bytes=path.read_bytes() if path.exists() else None,
                    media_type=mime)
            else:
                pre = heuristic_media_prelabel(
                    row["modality"], row["media_path"] or "", row["topic"])
        except Exception as exc:  # API/network failure: surface, don't fake it
            raise HTTPException(502, f"pre-label failed: {exc}") from exc
        conn.execute(
            """INSERT INTO prelabels (item_id, label, confidence, rationale, source)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(item_id) DO UPDATE SET label=excluded.label,
                 confidence=excluded.confidence, rationale=excluded.rationale,
                 source=excluded.source, created_at=datetime('now')""",
            (item_id, pre["label"], pre["confidence"], pre["rationale"], pre["source"]),
        )
    return {"ok": True, "prelabel": pre}


@app.post("/api/import")
def import_csv(payload: ImportIn) -> dict:
    """Import new text items from CSV text with header: text[,topic]."""
    reader = csv.DictReader(io.StringIO(payload.csv_text))
    if not reader.fieldnames or "text" not in [f.strip() for f in reader.fieldnames]:
        raise HTTPException(400, "CSV must have a 'text' column (optional: 'topic')")
    added = 0
    with connect() as conn:
        for row in reader:
            text = (row.get("text") or "").strip()
            if not text:
                continue
            topic = (row.get("topic") or "imported").strip() or "imported"
            cur = conn.execute(
                "INSERT INTO items (text, topic, source, modality)"
                " VALUES (?, ?, 'imported', 'text')",
                (text, topic),
            )
            pre = prelabel(text)
            conn.execute(
                "INSERT INTO prelabels (item_id, label, confidence, rationale, source)"
                " VALUES (?, ?, ?, ?, ?)",
                (cur.lastrowid, pre["label"], pre["confidence"],
                 pre["rationale"], pre["source"]),
            )
            added += 1
    return {"ok": True, "added": added}


@app.post("/api/upload")
async def upload_media(request: Request, filename: str, topic: str = "") -> dict:
    """Upload one media file as the raw request body.

    POST /api/upload?filename=clip.mp4&topic=street  (body = file bytes)
    Raw-body upload avoids a multipart dependency; the frontend sends
    file.arrayBuffer(). Type is validated by extension, size by modality cap.
    """
    suffix = Path(filename).suffix.lower()
    modality = UPLOAD_TYPES.get(suffix)
    if not modality:
        raise HTTPException(
            400, f"unsupported file type '{suffix}'; allowed: "
                 f"{', '.join(sorted(UPLOAD_TYPES))}")
    body = await request.body()
    if not body:
        raise HTTPException(400, "empty upload body")
    cap = UPLOAD_MAX_BYTES[modality]
    if len(body) > cap:
        raise HTTPException(
            413, f"{modality} uploads are capped at {cap // 1024**2} MB")
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(filename).stem).strip("-") or "upload"
    stored_name = f"uploads/{safe_stem}-{uuid.uuid4().hex[:8]}{suffix}"
    stored_path = MEDIA_DIR / stored_name
    stored_path.parent.mkdir(parents=True, exist_ok=True)
    stored_path.write_bytes(body)

    duration = None
    if suffix == ".wav":
        try:
            with wave.open(str(stored_path)) as wav:
                duration = round(wav.getnframes() / wav.getframerate(), 2)
        except (wave.Error, EOFError, ZeroDivisionError):
            duration = None
    prompts = {
        "image": "Classify the scene, write a one-sentence caption, and list the objects you can see.",
        "audio": "Identify the sound, then label the mood it creates. Transcribe any speech you hear.",
        "video": "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.",
    }
    topic = topic.strip() or f"{modality} upload"
    pre = heuristic_media_prelabel(modality, filename, topic)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO items (text, topic, source, modality, media_path, duration_sec)"
            " VALUES (?, ?, 'uploaded', ?, ?, ?)",
            (prompts[modality], topic, modality, stored_name, duration),
        )
        item_id = cur.lastrowid
        conn.execute(
            "INSERT INTO prelabels (item_id, label, confidence, rationale, source)"
            " VALUES (?, ?, ?, ?, ?)",
            (item_id, pre["label"], pre["confidence"], pre["rationale"], pre["source"]),
        )
    return {"ok": True, "item_id": item_id, "modality": modality,
            "media_path": stored_name, "media_url": f"/media/{stored_name}",
            "duration_sec": duration, "prelabel": pre}


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #
EXPORT_FIELDS = [
    "id", "modality", "text", "topic", "media_path", "duration_sec",
    "label", "confidence", "ambiguous", "contains_sarcasm", "code_switching",
    # modality-specific payload, flattened
    "caption", "tags", "transcript", "language", "emotion", "sound_type",
    "activity", "segment_start", "segment_end", "quality",
    "notes", "annotator",
    "machine_prelabel", "machine_prelabel_source", "human_machine_agree",
]


def _export_rows() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            ITEM_QUERY + " WHERE a.item_id IS NOT NULL ORDER BY i.id"
        ).fetchall()
    out = []
    for r in rows:
        item = _item_row(r)
        ann, pre = item["annotation"], item["prelabel"]
        row = {
            "id": item["id"], "modality": item["modality"],
            "text": item["text"], "topic": item["topic"],
            "media_path": item["media_path"],
            "duration_sec": item["duration_sec"],
            "label": ann["label"], "confidence": ann["confidence"],
            "ambiguous": ann["ambiguous"],
            "contains_sarcasm": ann["contains_sarcasm"],
            "code_switching": ann["code_switching"],
            "notes": ann["notes"], "annotator": ann["annotator"],
            "machine_prelabel": pre["label"] if pre else None,
            "machine_prelabel_source": pre["source"] if pre else None,
            "human_machine_agree": bool(pre and pre["label"] == ann["label"]),
        }
        for field in ("caption", "tags", "transcript", "language", "emotion",
                      "sound_type", "activity", "segment_start",
                      "segment_end", "quality"):
            row[field] = ann["payload"].get(field)
        out.append({field: row.get(field) for field in EXPORT_FIELDS})
    return out


@app.get("/api/export.jsonl")
def export_jsonl() -> PlainTextResponse:
    lines = [json.dumps(r, ensure_ascii=False) for r in _export_rows()]
    return PlainTextResponse(
        "\n".join(lines) + ("\n" if lines else ""),
        media_type="application/x-ndjson",
        headers={"Content-Disposition":
                 "attachment; filename=naija-multimodal-annotations.jsonl"},
    )


@app.get("/api/export.csv")
def export_csv() -> PlainTextResponse:
    rows = _export_rows()
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return PlainTextResponse(
        buffer.getvalue(), media_type="text/csv",
        headers={"Content-Disposition":
                 "attachment; filename=naija-multimodal-annotations.csv"},
    )


# --------------------------------------------------------------------------- #
# Frontend
# --------------------------------------------------------------------------- #
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")
