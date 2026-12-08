# Targeted Astra handoff: subtitle draft and stale comparison

Base: b77115971afb04d9bfef6ba1bbd721cdc64748bd (parent 2e2b180d8de4e20c4eb6a9c2b224dc5be9a3c100, PR174).

Before: the generated save handler returned Unit and the framework automatically dismissed the dialog even if persistence returned false. Local regression failed with `failed commit dismissed edited draft`. After: save returns Boolean, rolls back the live lyrics on false/Exception, retains existing stale-revision protections, and dismisses only on true; button becomes Retry otherwise. Tested actual generated production callback, SubtitleDraft and lyric modules with simulated dialog and storage. 10/10 cases passed. The existing b771159 comparison callback passed 9/9 playback-identity scenarios after applying its exact edits to generated PR174 sources.

Run `python3 patches/qa-listening/test-draft-save.py source/RemixPlayer_v0.66` and `python3 patches/qa-listening/test-version-dialog.py source/RemixPlayer_v0.66` after source generation. Tests require kotlinc/java. No Android emulator, real storage-failure injection, or new APK verification in this cycle. Do not treat this branch as a release. No CI triggered; isolated branch for accumulated changes.
