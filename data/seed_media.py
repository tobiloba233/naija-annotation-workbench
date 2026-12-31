"""Seed media items for image / audio / video annotation.

Provenance (honest): all seed media is SYNTHETIC, generated locally by
data/generate_seed_media.py — PIL vector-style scene illustrations,
ffmpeg-synthesised ambient sounds, and short animated clips derived from the
illustrations. No photographs, no recordings of real people, nothing scraped.
They are annotation-practice items; real media can be uploaded in the
workbench or dropped into data/media/ with a manifest.json entry (see
app/db.py), e.g. TTS speech clips or AI-generated images added later.

Prompts deliberately do not reveal the expected label. Filenames are neutral
codes for the same reason. Human labels are never pre-filled.
"""

# (filename, modality, topic, prompt, duration_sec or None)
SEED_MEDIA = [
    # --- Images: scene classification + caption + objects/tags ---
    ("img-01.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-02.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-03.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-04.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-05.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-06.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-07.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-08.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-09.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-10.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-11.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    ("img-12.png", "image", "scene classification", "Classify the scene, write a one-sentence caption, and list the objects you can see.", None),
    # --- Audio: sound classification + sentiment/emotion (+ transcript if speech) ---
    ("aud-01.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    ("aud-02.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    ("aud-03.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    ("aud-04.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    ("aud-05.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 3.0),
    ("aud-06.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    ("aud-07.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 2.0),
    ("aud-08.wav", "audio", "sound classification", "Identify the sound, then label the mood it creates. Transcribe any speech you hear.", 6.0),
    # --- Video: activity recognition + segment + caption + sentiment ---
    ("vid-01.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
    ("vid-02.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
    ("vid-03.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
    ("vid-04.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
    ("vid-05.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
    ("vid-06.mp4", "video", "activity recognition", "Watch the clip: label the activity, mark the segment where it happens, caption it, and label the mood.", 6.0),
]
