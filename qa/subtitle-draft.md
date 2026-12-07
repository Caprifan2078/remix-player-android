# Subtitle draft review

Base and last verified ARM64 APK source: `e905af20f96a7efb8ea263fd1b2653fe5caccda6`.

The foreground Whisper review shows every recognized line and holds edits in memory until Save. Cancel abandons the current review. A single word substitution can retain measured word times. Changes that cannot be mapped keep the measured line start. Restoring the original text restores the original markers.

Local checks passed on 2026-12-08: generated the Android source using the checkout workflow, ran `patches/run-lyrics-overlap.sh` (including draft editing, the 11th row, invalid input, exact marker restoration and SRT), and compiled the new dialog in isolation against Android classes.

Pending for this branch: APK packaging and an Android UI run covering row selection, keyboard, Cancel, and persistence after Save.
