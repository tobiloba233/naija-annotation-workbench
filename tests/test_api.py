"""API smoke tests. Run: .venv/bin/python tests/test_api.py
(or pytest tests/ -q if pytest is installed).

Uses a throwaway database via WORKBENCH_DB so real annotations are untouched.
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ["WORKBENCH_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, cohens_kappa  # noqa: E402


def test_kappa():
    assert cohens_kappa([]) is None
    assert cohens_kappa([("positive", "positive")] * 4) == 1.0
    pairs = [("positive", "positive"), ("negative", "positive"),
             ("negative", "negative"), ("positive", "negative")]
    assert cohens_kappa(pairs) == 0.0


def test_flow():
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok" and health["items"] >= 150
        assert health["annotated"] == 0
        assert health["prelabel_source"] in ("heuristic", "claude")

        nxt = client.get("/api/next").json()
        item = nxt["item"]
        assert item and item["prelabel"]["label"] in (
            "positive", "negative", "neutral", "mixed")
        assert item["prelabel"]["rationale"]

        bad = client.post("/api/annotate", json={
            "item_id": item["id"], "label": "angry", "confidence": 3})
        assert bad.status_code == 400

        ok = client.post("/api/annotate", json={
            "item_id": item["id"], "label": "negative", "confidence": 5,
            "contains_sarcasm": True, "notes": "test"})
        assert ok.status_code == 200

        stats = client.get("/api/stats").json()
        assert stats["annotated"] == 1
        assert stats["agreement_pct"] is not None
        assert stats["flagged"]["contains_sarcasm"] == 1

        jsonl = client.get("/api/export.jsonl").text.strip()
        assert '"label": "negative"' in jsonl
        assert "machine_prelabel_source" in jsonl
        assert client.get("/api/export.csv").status_code == 200

        imp = client.post("/api/import", json={
            "csv_text": "text,topic\n\"Light don come, everybody happy\",power\n"})
        assert imp.json()["added"] == 1

        assert client.get("/").status_code == 200




def test_multimodal():
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["modalities"]["text"] >= 150
        assert health["modalities"]["image"] == 12
        assert health["modalities"]["audio"] == 8
        assert health["modalities"]["video"] == 6

        # Per-modality queue + media serving
        for modality in ("image", "audio", "video"):
            item = client.get(f"/api/next?modality={modality}").json()["item"]
            assert item["modality"] == modality and item["media_url"]
            assert client.get(item["media_url"]).status_code == 200
        assert client.get("/api/next?modality=bogus").status_code == 400

        # Image: scene label + payload; wrong label set rejected
        img = client.get("/api/next?modality=image").json()["item"]
        bad = client.post("/api/annotate", json={
            "item_id": img["id"], "label": "positive", "confidence": 4})
        assert bad.status_code == 400
        ok = client.post("/api/annotate", json={
            "item_id": img["id"], "label": "transport", "confidence": 5,
            "payload": {"caption": "A yellow bus on a street.",
                        "tags": "bus, street", "quality": "good",
                        "ignored_field": "dropped"}})
        assert ok.status_code == 200

        # Audio: sentiment + sound/emotion/language/transcript payload
        aud = client.get("/api/next?modality=audio").json()["item"]
        ok = client.post("/api/annotate", json={
            "item_id": aud["id"], "label": "negative", "confidence": 4,
            "payload": {"sound_type": "generator", "emotion": "frustrated",
                        "language": "pidgin", "transcript": "",
                        "quality": "good"}})
        assert ok.status_code == 200
        bad = client.post("/api/annotate", json={
            "item_id": aud["id"], "label": "negative", "confidence": 4,
            "payload": {"emotion": "furious"}})
        assert bad.status_code == 400

        # Video: activity + segment validation
        vid = client.get("/api/next?modality=video").json()["item"]
        bad = client.post("/api/annotate", json={
            "item_id": vid["id"], "label": "neutral", "confidence": 3,
            "payload": {"activity": "traffic", "segment_start": 5,
                        "segment_end": 2}})
        assert bad.status_code == 400
        ok = client.post("/api/annotate", json={
            "item_id": vid["id"], "label": "neutral", "confidence": 4,
            "payload": {"activity": "traffic", "segment_start": 0,
                        "segment_end": 6, "caption": "Traffic scene.",
                        "quality": "good"}})
        assert ok.status_code == 200

        # Stats broken down by modality
        stats = client.get("/api/stats").json()
        for modality in ("image", "audio", "video"):
            assert stats["by_modality"][modality]["annotated"] == 1
            assert stats["by_modality"][modality]["agreement_pct"] is not None

        # Exports carry modality + flattened payload fields
        import json as _json
        rows = [_json.loads(line) for line in
                client.get("/api/export.jsonl").text.strip().splitlines()]
        by_mod = {r["modality"]: r for r in rows}
        assert by_mod["image"]["caption"] == "A yellow bus on a street."
        assert by_mod["image"]["media_path"].endswith(".png")
        assert by_mod["audio"]["sound_type"] == "generator"
        assert by_mod["video"]["activity"] == "traffic"
        assert by_mod["video"]["segment_end"] == 6
        csv_text = client.get("/api/export.csv").text
        assert "modality" in csv_text.splitlines()[0]
        assert "sound_type" in csv_text.splitlines()[0]


def test_upload():
    with TestClient(app) as client:
        # Unsupported type and empty body rejected
        assert client.post("/api/upload?filename=notes.txt",
                           content=b"hello").status_code == 400
        assert client.post("/api/upload?filename=pic.png",
                           content=b"").status_code == 400
        # Valid image upload joins the queue with heuristic pre-label
        png = (Path(__file__).resolve().parent.parent
               / "data" / "media" / "img-01.png").read_bytes()
        res = client.post("/api/upload?filename=danfo-bus.png", content=png)
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["modality"] == "image"
        assert data["prelabel"]["label"] == "transport"  # filename heuristic
        assert data["prelabel"]["source"] == "heuristic"
        assert client.get(data["media_url"]).status_code == 200
        # Oversize rejected (image cap 10 MB)
        big = client.post("/api/upload?filename=big.png",
                          content=b"\x89PNG" + b"0" * (10 * 1024**2))
        assert big.status_code == 413


if __name__ == "__main__":
    test_kappa()
    test_flow()
    test_multimodal()
    test_upload()
    print("All tests passed.")
