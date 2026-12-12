#!/usr/bin/env python3
"""Record public signer fingerprints from an already verified apksigner report."""
import re
import sys
from pathlib import Path

PATTERN = re.compile(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$', re.MULTILINE)

def signing_info(report):
    fingerprints = PATTERN.findall(report)
    if len(fingerprints) != 1:
        raise ValueError('Expected exactly one verified APK signing certificate')
    return ('APK signing certificate SHA-256: ' + fingerprints[0].lower() + '\n'
            'WARNING: CI debug keys may change between builds. Compare the certificate of the installed app before updating.\n'
            'Do not uninstall an existing app without a verified backup: app data may be lost.\n')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: write-apk-signing-info.py APKSIGNER_REPORT OUTPUT')
    Path(sys.argv[2]).write_text(signing_info(Path(sys.argv[1]).read_text()), encoding='utf-8')
