# Independent audio handoff and subtitles follow-up

Baseline: a90a06c49e7dffc4d0686a4daf11c3419ce3c04c, PR175, generated Android source artifact 16134078451. SHA256: 08a16624dff379dafe371a99268ae159710eb52323733908c32cb3f43a59df1c.

Reproductions and fixes:
- Current cue insertion was hidden before first lyric and read a stale snapshot. Resolve cue at click time and check playback target epoch. 11 extracted actual callback scenarios passed on JVM with simulated view/player boundary.
- Automatic transition sampled tick time before handoff; one millisecond clock advance yielded negative elapsed and premature second decoder release. Sample after handoff.
- Finishing aligned blend consumed audible intro ownership and sought again at 60ms residual drift; clear ownership before successful release.
- At a late aligned handoff near 1800ms, the deadline interrupted an already started 80ms blend, triggered a second seek (observed [(1,4750),(1,6610)]) and buffering. Only permit an already started aligned blend to finish while both decoders are playing and preview remains ready/error-free. Do not extend timeout on lost alignment or readiness. Local actual generated LiveOverlap/guard with simulated Media3, clock and Android boundaries: 528 ordinary combinations, 392 near deadline, 24040 guard combinations, 4 late failure paths plus original fallback/explicit seek checks passed.
- Bilingual SRT deduplicated individual lines, losing repeated translations/originals and allowing imported blank lines to create false cue boundaries. Keep ordered bilingual pairs and replace unsafe control characters in translation; legacy monolingual export remains exact. Baseline 5/9 groups pass, after 9/9. 2500 randomized documents, 19910 cues, 37180 original/translation rows; 2500 byte-exact monolingual comparisons. FFmpeg sample roundtrip matched text and times.

All four patch scripts applied again to clean PR175 generated artifact; final generated blob hashes: LiveOverlap 785341e00bc7efcf75f8bcc58931adc82434b822, HandoffGuard 63ccb23c9fefda3f024b732597014c6634439f64, MainActivity de555d01af1740290f954bcbe86f21e1b7d7aabd, SubtitleExport 0e3d6ca3656ed3d36a721de25d76ca19fa06dd54. The full targeted run succeeded. Uploaded patch and test blob hashes verified against local executed files.

Run after generating sources: bash patches/qa-listening/run-followup.sh source/RemixPlayer_v0.66. No physical device or real acoustic-output capture, no final APK verification for this commit. PR175 full CI still running at creation; do not cancel or duplicate expensive tests. New candidate is isolated from Astra's working branch.
