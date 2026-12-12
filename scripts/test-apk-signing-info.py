#!/usr/bin/env python3
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('signing',Path(__file__).with_name('write-apk-signing-info.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
a='a'*64;b='b'*64
assert a in m.signing_info('Signer #1 certificate SHA-256 digest: '+a+'\n')
for text in ['', 'Signer #1 certificate SHA-256 digest: x', 'Signer #1 certificate SHA-256 digest: '+a+'\nSigner #2 certificate SHA-256 digest: '+b]:
    try:m.signing_info(text)
    except ValueError:continue
    raise AssertionError('unusable signer report accepted')
print('PASS: signer info validates one fingerprint and rejects missing, malformed and multiple signers')
