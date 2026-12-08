# Playback, fragment search and widget

Base: 0953c6a. Android preview, 2026-12-08.

A selected stereo excerpt used to average its two channels. Opposite-polarity samples on a 440 Hz, 16 kHz fixture cancelled to zero before the recognizer. The bounded decoder now uses the existing adaptive stereo fold-down. Local regression checks covered correlated, one-sided and opposite-polarity stereo, mono, surround, split buffers, short input and the duration cap. The opposite-polarity output matched all 16,000 input samples. This test measures signal preservation, not recognition accuracy on singing.

Direct copy replaces inactive DSP and unity pitch conversion during export. A 4-second stereo PCM fixture gave byte-identical output on the baseline and this change for original, tempo only, pitch only, speed and pitch together, and reverb with changed tempo. Original matched the input PCM. The existing transition, advisor, and level tests passed.

The lyrics search can reuse the currently displayed cue without loading a model. Clip transcription verifies the playing media ID and reuses the established language hints. The expanded widget offers a track-bound lyrics shortcut. UI instrumentation covers widget inflation and the fragment input dialog; screenshot names are fragment-search and widget-studio. Initial local verification comprised generated sources, resource XML and JVM tests. Full Android results belong to the commit's Actions run.

Version comparison follow-up (base 2e2b180): on the old activity callback, changing tracks while the comparison dialog was open and then choosing a row started the old group's remix. The click now verifies playback identity, generation and group before switching. Local replay of the generated binding passes nine scenarios. Run with `python3 patches/qa-listening/test-version-dialog.py source/RemixPlayer_v0.66` after generating the Android sources, with kotlinc on PATH. This follow-up has no APK or Android audio-output measurement yet.
