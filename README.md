# Naija Multimodal Annotation Workbench

A human-in-the-loop **multimodal** annotation tool — **text, image, audio
and video** — for Nigerian Pidgin / Nigerian English and Nigerian-context
media, built by **Sadiku Oluwatobiloba** as a portfolio project
demonstrating AI data annotation (ATII scope: text, image, audio,
multimodal), AI response evaluation, and AI integration.

Global sentiment models are trained mostly on standard English and routinely
misread Nigerian expression — sarcasm like *"Wonderful, another Monday with no
light"*, Pidgin intensifiers like *"e sweet me die"*, and code-switched posts
that move between Pidgin and English mid-sentence. This workbench exists to
measure that gap and to produce the human-labelled data needed to close it.

## How it works

1. **Machine pre-labels** each item — via the **Claude API** for text (and
   **Claude vision** for images) when `ANTHROPIC_API_KEY` is configured,
   otherwise via a transparent **heuristic demo labeler** (a Pidgin sentiment
   lexicon for text; filename-keyword/placeholder guesses for media, stated
   as such). Audio/video have no model path and are never faked. The source
   is always shown; nothing is passed off as AI that isn't.
2. **A human annotator** confirms or corrects the label with
   modality-specific fields, following written
   [annotation guidelines](GUIDELINES.md):
   - **Text** (157 items): sentiment + sarcasm/code-switching/ambiguity flags
   - **Image** (12 seed): scene label, caption, objects/tags, quality
   - **Audio** (8 seed): sound type, sentiment, emotion, language,
     transcript (speech only), quality
   - **Video** (6 seed): activity, segment start/end, caption, sentiment
3. **Evaluation is built in**: the dashboard reports human–machine agreement
   percentage and **Cohen's kappa per modality**, label distribution, and a
   disagreement queue — the rows where the machine failed are the most
   valuable output.
4. **Export** produces JSONL/CSV with modality, human label, flattened
   modality fields, machine pre-label + source, flags, notes, and an
   agree/disagree marker — ready for fine-tuning or evaluation benchmarks.
5. **Bring your own media**: upload image/audio/video in the Data tab, or
   drop files into `data/media/` with a `manifest.json` (picked up
   idempotently on startup — e.g. TTS speech clips, AI-generated images).

The seed set contains **183 items**: 157 authored text items across
transport, power (NEPA), food, football, school, work, money, tech, health,
weather, family, and entertainment, plus **26 synthetic media items** (12
generated scene illustrations, 8 synthesised ambient sounds, 6 animated
clips) created locally with PIL + ffmpeg for annotation practice — honestly
documented as synthetic, never passed off as real photos/recordings. See
[DATASHEET.md](DATASHEET.md) for provenance and limitations. Human labels are
intentionally not pre-filled: producing them is the annotation work itself.

## Screenshots

<!-- TODO: add screenshots of the Annotate and Dashboard views after first annotation session -->

## Architecture

```
annotation-workbench/
├── app/
│   ├── main.py        FastAPI app: API endpoints + serves frontend/media
│   ├── db.py          SQLite schema/migrations, idempotent seeding
│   └── prelabel.py    Claude (text+vision) + heuristic demo labelers
├── data/
│   ├── seed_items.py        157 authored text seed items
│   ├── seed_media.py        26 synthetic media seed items
│   ├── generate_seed_media.py  PIL/ffmpeg seed media generator
│   └── media/               seed + uploaded media (manifest.json pickup)
├── static/
│   └── index.html     Single-page frontend (no build step)
├── tests/
│   └── test_api.py    API smoke tests
├── GUIDELINES.md      Annotation guidelines + Pidgin glossary
├── DATASHEET.md       Dataset datasheet
├── requirements.txt
└── render.yaml        Render deployment config
```

**Stack:** Python · FastAPI · SQLite · vanilla HTML/CSS/JS · optional
Anthropic Claude API. No build step, no database server, runs anywhere.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 — the database seeds itself on first run.

### Optional: Claude pre-labelling

Without a key, pre-labels come from the heuristic demo labeler (labelled as
such in the UI and exports). To use Claude instead:

```bash
export ANTHROPIC_API_KEY=sk-ant-...        # never commit this
export ANTHROPIC_MODEL=claude-sonnet-4-5   # optional override
uvicorn app.main:app --reload
```

Then `POST /api/prelabel/{item_id}` regenerates an item's pre-label with
Claude (text, and images via Claude vision). Audio/video pre-labels stay
heuristic — the Claude API does not accept audio/video input, and the
rationale says so. Comparing heuristic vs Claude vs human agreement, per
modality, is itself a neat evaluation experiment.

Regenerating seed media (needs Pillow + ffmpeg):
`python3 data/generate_seed_media.py` — idempotent, skips existing files.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Status, counts per modality, active pre-label source |
| `GET /api/next?modality=all\|text\|image\|audio\|video` | Next unannotated item + progress |
| `GET /api/items?status=...&modality=...` | Item lists |
| `POST /api/annotate` | Save a human annotation (+ modality payload) |
| `DELETE /api/annotate/{id}` | Remove an annotation |
| `GET /api/stats` | Progress, agreement %, kappa overall + per modality |
| `POST /api/prelabel/{id}` | Regenerate a pre-label |
| `POST /api/import` | Import text items from CSV (`text[,topic]`) |
| `POST /api/upload?filename=clip.mp4` | Upload media (raw body; type/size validated) |
| `GET /media/<path>` | Serve media files |
| `GET /api/export.jsonl` / `GET /api/export.csv` | Export annotated dataset |

## Tests

```bash
.venv/bin/python -m pytest tests/ -q   # or: .venv/bin/python tests/test_api.py
```

## Roadmap

- Complete the first full annotation pass and publish agreement results
- Second annotator + inter-annotator agreement (human vs human kappa)
- Expand the dataset with consented, real-world Nigerian text
- Baseline model fine-tuned/evaluated on the exported data
- Real consented media (speech, photos, clips) alongside synthetic seeds
- Speech transcription evaluation once TTS/real speech items are added

## Author

Sadiku Oluwatobiloba — entry-level AI developer (Python, AI data annotation &
evaluation), Lagos, Nigeria. Portfolio: https://tobiloba233.github.io/portfolio/
