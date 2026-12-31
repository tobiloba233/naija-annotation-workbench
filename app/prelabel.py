"""AI pre-labelling for the annotation workbench.

Two pre-labelers, always labelled honestly by source:

* ``claude``    — used only when ``ANTHROPIC_API_KEY`` is set in the
  environment. Calls the Anthropic Messages API with httpx. No key is ever
  stored in code or in the database.
* ``heuristic`` — a transparent keyword/lexicon demo pre-labeler tuned for
  Nigerian Pidgin sentiment expressions. It exists so the workbench runs
  with zero keys and zero cost, and so the human annotator always has a
  machine label to agree or disagree with. It is deliberately simple: its
  mistakes (especially on sarcasm) are part of what the agreement metrics
  are there to expose.
"""

from __future__ import annotations

import json
import os
import re

import httpx

LABELS = ("positive", "negative", "neutral", "mixed")

# Pidgin / Nigerian English sentiment lexicon. Weights are rough intensities.
POSITIVE = {
    "sweet": 2, "correct": 2, "sharp": 1, "enjoy": 2, "happy": 2, "love": 2,
    "thank god": 2, "grateful": 2, "better": 1, "fine": 1, "good": 1,
    "nice": 1, "win": 2, "chop life": 2, "proud": 2, "legend": 2,
    "miracle": 1, "steady": 1, "stable": 1, "clean": 1, "fresh": 1,
    "worth": 1, "improve": 1, "progress": 1, "relief": 2, "blessing": 2,
    "success": 2, "pass": 1, "promotion": 2, "celebrate": 2, "rest": 1,
    "peaceful": 1, "easy": 1, "smooth": 1, "top notch": 2, "beast": 1,
    "gold": 1, "save life": 1, "therapy": 1, "complete": 1, "bounce back": 1,
    "try for this one": 2, "no get rival": 2, "did it": 2, "loading": 1,
    "commend": 2, "giving everything": 2, "choke": 1, "sabi": 1,
}

NEGATIVE = {
    "wahala": 2, "suffer": 2, "suffering": 2, "vex": 2, "bad": 1,
    "useless": 2, "tire": 1, "pain": 2, "spoil": 2, "fail": 2, "lose": 1,
    "stress": 1, "no light": 2, "robbery": 2, "thief": 2, "cheat": 2,
    "waste": 2, "crash": 2, "scam": 2, "queue": 1, "flood": 1, "heat": 1,
    "cost": 1, "increase": 1, "hard": 1, "weak": 1, "noise": 1,
    "disgrace": 2, "nonsense": 2, "rob us": 2, "mid": 1, "zero": 1,
    "avoid": 1, "quarrel": 2, "crack": 1, "humble": 1, "debit": 1,
    "slow": 1, "terrible": 2, "nothing": 1, "never again": 2, "wound": 1,
    "scatter": 1, "drag": 1, "clone": 1, "fear": 1, "malaria": 1,
    "choke me": 2, "no get joy": 2, "no get conscience": 2, "daylight stealing": 2,
    "one chance": 2, "sauna": 1, "swimming pool": 1, "cabbage and hope": 2,
}

# Phrases that often signal sarcasm when paired with a complaint.
SARCASM_MARKERS = (
    "wonderful", "great,", "just perfect", "very considerate",
    "impressive technology", "living the dream", "too generous",
    "excellence indeed", "timing perfect", "nature too love me",
    "thank you nepa",
)


def _score(text: str, lexicon: dict) -> tuple[int, list[str]]:
    lowered = text.lower()
    hits, total = [], 0
    for phrase, weight in lexicon.items():
        if re.search(r"\b" + re.escape(phrase) + r"\b", lowered):
            hits.append(phrase)
            total += weight
    return total, hits


def heuristic_prelabel(text: str) -> dict:
    """Return a demo pre-label from the lexicon, with a readable rationale."""
    pos, pos_hits = _score(text, POSITIVE)
    neg, neg_hits = _score(text, NEGATIVE)
    sarcasm_hint = any(m in text.lower() for m in SARCASM_MARKERS)

    if pos == 0 and neg == 0:
        label, confidence = "neutral", 0.55
        rationale = "No sentiment expressions matched the lexicon; reads as factual/neutral."
    elif pos > 0 and neg > 0 and abs(pos - neg) <= 1:
        label, confidence = "mixed", 0.6
        rationale = (
            f"Both positive ({', '.join(pos_hits)}) and negative "
            f"({', '.join(neg_hits)}) expressions present with similar strength."
        )
    elif pos > neg:
        label = "positive"
        confidence = min(0.55 + 0.1 * (pos - neg), 0.92)
        rationale = f"Positive expressions matched: {', '.join(pos_hits)}."
        if neg_hits:
            rationale += f" Weaker negative signals also present: {', '.join(neg_hits)}."
    else:
        label = "negative"
        confidence = min(0.55 + 0.1 * (neg - pos), 0.92)
        rationale = f"Negative expressions matched: {', '.join(neg_hits)}."
        if pos_hits:
            rationale += f" Weaker positive signals also present: {', '.join(pos_hits)}."

    if sarcasm_hint:
        rationale += " Possible sarcasm marker detected — human review especially important."
        confidence = max(confidence - 0.2, 0.35)

    return {
        "label": label,
        "confidence": round(confidence, 2),
        "rationale": rationale,
        "source": "heuristic",
    }


CLAUDE_PROMPT = """You are pre-labelling short Nigerian Pidgin / Nigerian English texts for a human sentiment annotator.

Labels: positive, negative, neutral, mixed.
- positive: overall favourable sentiment
- negative: overall unfavourable sentiment
- neutral: factual, no clear sentiment
- mixed: genuinely both positive and negative elements of similar weight

Watch for sarcasm (praise words used to complain), code-switching between Pidgin and English, and Pidgin expressions whose sentiment differs from literal English.

Reply with ONLY a JSON object: {{"label": "...", "confidence": 0.0-1.0, "rationale": "one sentence"}}

Text: {text}"""


def claude_prelabel(text: str) -> dict:
    """Pre-label via the Claude API. Requires ANTHROPIC_API_KEY in the env."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    response = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": model,
            "max_tokens": 200,
            "messages": [{"role": "user", "content": CLAUDE_PROMPT.format(text=text)}],
        },
        timeout=30,
    )
    response.raise_for_status()
    raw = response.json()["content"][0]["text"].strip()
    parsed = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    label = parsed["label"] if parsed.get("label") in LABELS else "neutral"
    return {
        "label": label,
        "confidence": float(parsed.get("confidence", 0.7)),
        "rationale": str(parsed.get("rationale", ""))[:500],
        "source": "claude",
    }


def prelabel(text: str) -> dict:
    """Claude if a key is configured, otherwise the heuristic demo labeler."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return claude_prelabel(text)
    return heuristic_prelabel(text)


def active_source() -> str:
    return "claude" if os.environ.get("ANTHROPIC_API_KEY") else "heuristic"


# --------------------------------------------------------------------------- #
# Multimodal pre-labelling (image / audio / video)
#
# Honesty rules, same as text: a pre-label is only ever sourced "claude" when
# a real Claude API call produced it. Image pre-labelling via Claude vision
# is implemented and used only when ANTHROPIC_API_KEY is set. Audio/video
# have no model path here (Claude API does not accept audio/video input), so
# they always use the transparent heuristic below. The heuristic has no
# senses: it only reads filename/topic keywords, and says so in its
# rationale. Seed media filenames are neutral codes, so seed pre-labels are
# deliberately weak guesses ("other"/"neutral", low confidence) — the human
# annotator is the only real labeller, which is the point of the exercise.
# --------------------------------------------------------------------------- #

MODALITIES = ("text", "image", "audio", "video")
SCENE_LABELS = ("street", "market", "food", "transport", "nature", "people", "other")
ACTIVITY_LABELS = ("traffic", "market", "cooking", "sport", "street-life", "other")
EMOTIONS = ("happy", "frustrated", "neutral", "excited", "sad")
LANGUAGES = ("pidgin", "english", "mixed", "other")
SOUND_TYPES = ("rain", "traffic", "generator", "market", "bell", "crowd",
               "horn", "cooking", "speech", "music", "other")

# Primary label set per modality (what agreement/kappa is computed on).
PRIMARY_LABELS = {
    "text": LABELS,        # sentiment
    "image": SCENE_LABELS,  # scene
    "audio": LABELS,       # sentiment/mood
    "video": LABELS,       # sentiment/mood (activity is a payload field)
}

_SCENE_KEYWORDS = {
    "transport": ("danfo", "bus", "keke", "okada", "traffic", "car", "bridge", "brt"),
    "market": ("market", "stall", "shop", "trader", "goods"),
    "food": ("jollof", "food", "pot", "cooking", "kitchen", "suya", "rice"),
    "nature": ("beach", "rain", "farm", "tree", "river", "weather"),
    "street": ("street", "road", "junction", "compound"),
    "people": ("portrait", "person", "hair", "face", "people"),
}
_ACTIVITY_KEYWORDS = {
    "traffic": ("danfo", "bus", "traffic", "keke", "okada", "road"),
    "market": ("market", "stall", "selling", "trader"),
    "cooking": ("jollof", "cooking", "pot", "kitchen", "frying"),
    "sport": ("football", "match", "goal", "sport", "stadium"),
    "street-life": ("street", "compound", "rain", "generator", "nepa"),
}


def heuristic_media_prelabel(modality: str, filename: str = "", topic: str = "") -> dict:
    """Keyword-only demo pre-label for media. No vision/audio model involved."""
    haystack = f"{filename} {topic}".lower()
    if modality == "image":
        for label, words in _SCENE_KEYWORDS.items():
            hits = [w for w in words if w in haystack]
            if hits:
                return {"label": label, "confidence": 0.45, "source": "heuristic",
                        "rationale": f"Filename/topic keyword guess ({', '.join(hits)}); "
                                     "no vision model was used — human label is authoritative."}
        return {"label": "other", "confidence": 0.3, "source": "heuristic",
                "rationale": "No vision model configured and filename gives no scene "
                             "keywords; placeholder guess — human label is authoritative."}
    if modality in ("audio", "video"):
        return {"label": "neutral", "confidence": 0.3, "source": "heuristic",
                "rationale": f"No {modality} model configured; placeholder neutral guess — "
                             "human label is authoritative."}
    raise ValueError(f"unknown modality: {modality}")


def claude_image_prelabel(image_bytes: bytes, media_type: str) -> dict:
    """Scene pre-label via Claude vision. Requires ANTHROPIC_API_KEY."""
    import base64

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    response = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": api_key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={
            "model": model, "max_tokens": 200,
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": media_type,
                    "data": base64.b64encode(image_bytes).decode()}},
                {"type": "text", "text":
                    "Classify this image's scene for a human annotator. "
                    f"Labels: {', '.join(SCENE_LABELS)}. Reply with ONLY a JSON object: "
                    '{"label": "...", "confidence": 0.0-1.0, "rationale": "one sentence"}'},
            ]}],
        },
        timeout=60,
    )
    response.raise_for_status()
    raw = response.json()["content"][0]["text"].strip()
    parsed = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    label = parsed["label"] if parsed.get("label") in SCENE_LABELS else "other"
    return {"label": label, "confidence": float(parsed.get("confidence", 0.7)),
            "rationale": str(parsed.get("rationale", ""))[:500], "source": "claude"}


def media_prelabel(modality: str, filename: str = "", topic: str = "",
                   image_bytes: bytes | None = None,
                   media_type: str = "image/png") -> dict:
    """Claude vision for images when a key is set; heuristic otherwise."""
    if modality == "image" and image_bytes and os.environ.get("ANTHROPIC_API_KEY"):
        return claude_image_prelabel(image_bytes, media_type)
    return heuristic_media_prelabel(modality, filename, topic)
