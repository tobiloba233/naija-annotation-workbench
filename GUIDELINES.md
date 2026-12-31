# Annotation Guidelines — Naija Multimodal Annotation

Four modalities, one principle: label what is actually there, honestly,
with confidence and notes — the human label is the ground truth the machine
is measured against.

## Text — sentiment

**Task:** label the writer's overall sentiment in short Nigerian Pidgin /
Nigerian English texts. Judge the writer's sentiment toward their subject —
not whether the topic is good or bad in general, and not your own opinion.

## Labels

| Label | Use when | Example |
|---|---|---|
| **positive** | Overall favourable: joy, praise, gratitude, relief, pride | "Light don come! Everybody for compound just shout." |
| **negative** | Overall unfavourable: complaint, anger, pain, frustration, mockery | "NEPA don take light since morning, my freezer don turn to swimming pool." |
| **neutral** | Factual or informational, no clear sentiment | "The meeting go hold for 10am tomorrow." |
| **mixed** | Genuinely both positive and negative elements of similar weight | "Job stress plenty but the pay dey okay." |

## Additional fields

- **Confidence (1–5):** 1 = guessing, 3 = fairly sure, 5 = certain. Be honest;
  low-confidence items are review candidates, not failures.
- **Contains sarcasm:** praise words or polite phrasing used to complain or mock.
- **Code-switching:** Pidgin and English both appear meaningfully in one item.
- **Ambiguous:** two labels remain honestly defensible after re-reading.
- **Notes:** especially valuable when overruling the machine pre-label — say why.

## Edge cases

**Sarcasm.** Praise words used to complain are *negative*. "Wonderful, another
Monday with no light and no water. Living the dream." is a complaint: label
negative, tick sarcasm. Automated systems routinely miss this; catching it is
exactly the value of human annotation.

**Mixed vs dominant.** If one side clearly outweighs the other, label the
dominant sentiment. Reserve *mixed* for near-equal weight, often joined by
"but" or softened by "sha" with no clear winner:
"Market woman cheat me for change, but her pepper fresh sha" → mixed.

**Code-switching.** Judge the whole utterance across both languages:
"Honestly, the way dem dey increase price every week, e don tire me" →
negative + code-switching.

**Humour about hardship.** Jokes like "Rain fall small, everywhere don flood.
Na canoe remain make we buy" carry negative sentiment delivered with humour.
Label the underlying sentiment; note the humour.

**Resilience expressions.** "We dey manage", "we move", "na so e be" signal
acceptance under difficulty — usually neutral or mixed depending on context,
rarely purely positive.

**Ambiguity.** Pick the closer label, set confidence 1–2, tick ambiguous, and
explain in notes. Ambiguous items are findings about the language, not
annotator failure.

## Pidgin expressions glossary

| Expression | Meaning / sentiment cue |
|---|---|
| wahala | trouble, problem — negative |
| e sweet me / sweet die | it delighted me / extremely good — positive |
| correct | proper, excellent — positive |
| e pain me | it hurts/upsets me — negative |
| sha | anyway / though — often softens or balances sentiment |
| no be small / no be here | intensifier ("not a small matter") — amplifies either direction |
| chop life | enjoy life — positive |
| don tire me | has worn me out — negative |
| we move / we dey manage | resilient acceptance — neutral-to-mixed |
| abeg | please / I beg — pleading or dismissive, context decides |
| omo | exclamation of surprise/emotion — direction from context |
| na wa | disbelief/frustration — usually negative |
| one chance | a fraudulent/risky bus (or situation) — negative |
| NEPA | the power utility (now discos); "NEPA don take light" = power cut — negative |
| danfo / keke / okada | bus / tricycle / motorcycle taxi — neutral transport terms |
| mama put | local food vendor — neutral, often affectionate |
| aso ebi | matching outfit for celebrations — neutral topic, sentiment from context |

## Process

1. Read the item **before** looking at the machine pre-label.
2. Form your own judgment using the definitions above.
3. Compare with the pre-label. Agreement is fine; disagreement with a note
   explaining why is gold.
4. Set confidence honestly and flag sarcasm, code-switching, ambiguity.
5. Take breaks. Fatigue quietly destroys label quality — agreement metrics
   will show it.

## Quality measures

- **Human–machine agreement %** and **Cohen's kappa** (dashboard): kappa
  corrects for chance agreement. Guide: <0.2 slight, 0.2–0.4 fair,
  0.4–0.6 moderate, 0.6–0.8 substantial, >0.8 almost perfect.
- **Disagreement queue:** reviewed to find systematic machine failures
  (expected: sarcasm, resilience expressions, humour about hardship).
- **Future:** a second annotator labelling the same items enables
  human–human inter-annotator agreement, the standard quality check.

## Image — scene, caption, objects

**Primary label: scene** — street, market, food, transport, nature, people,
or other. Choose where the image *is*, not just the biggest object: a danfo
parked at a market stall is `transport` if the vehicle dominates, `market`
if the stall and goods dominate; note genuine overlaps in notes and use
confidence honestly.

- **Caption:** one factual sentence describing what is visible. No guessing
  identities, locations, or events beyond the frame.
- **Objects/tags:** comma list of visible things (`bus, street, person`).
  Tag what you can see, not what you infer.
- **Quality:** `poor` if blur, darkness, or cropping hides the subject.
- Seed images are synthetic illustrations: label the depicted scene exactly
  as you would a photograph. Uploaded/AI-generated images follow the same
  rules; note in `notes` if an image looks AI-generated with artefacts.

## Audio — sound, sentiment, emotion, transcript

Listen to the whole clip before labelling.

- **Sound type:** rain, traffic, generator, market, bell, crowd, horn,
  cooking, speech, music, or other. Pick the dominant sound; note layers.
- **Sentiment/mood + emotion:** the feeling expressed or created. A
  generator buzz reads frustrated/negative to most Nigerians; a church bell
  calm/positive; rain on a zinc roof can be peaceful or miserable — judge
  the clip, and use `neutral` when it is genuinely flat.
- **Transcript:** speech only. Write exactly what is said, Pidgin included,
  without correcting grammar. Mark unclear words `[unclear]`. Leave empty
  for ambient/non-speech audio — never invent words.
- **Language:** pidgin, english, mixed (code-switching within the clip), or
  other. Only for speech.
- **Quality:** `poor` if noise, clipping, or low volume hides content.
- Seed audio is synthesised ambient sound (no real voices); speech items
  added via upload/manifest (e.g. TTS) follow the transcript rules above.

## Video — activity, segment, caption, sentiment

Watch the whole clip once before labelling.

- **Activity:** traffic, market, cooking, sport, street-life, or other —
  what is happening, not just what is visible.
- **Segment start/end (seconds):** where that activity happens. Use the
  "Use current time" buttons while paused on the boundary frames. If the
  activity fills the clip, segment is 0 to full duration. If several
  activities occur, label the dominant one and note the others.
- **Caption:** one present-tense sentence on what happens.
- **Sentiment:** overall mood of the clip, judged as in audio.
- **Quality:** `poor` if blur/darkness/shake hides the activity.
- Seed clips are animated illustrations with synthetic ambient audio:
  annotate the depicted activity, not the animation style.

## Quality measures (all modalities)

Agreement % and Cohen's kappa are reported **per modality** on the
dashboard, because primary label sets differ (image = scene; text/audio/
video = sentiment). Never average kappa across modalities into one number
without also reporting the per-modality values.
