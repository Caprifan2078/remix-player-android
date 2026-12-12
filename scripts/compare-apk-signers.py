#!/usr/bin/env python3
"""Compare v1 APK signing certificates; this is not signature verification."""
import argparse
import hashlib
import subprocess
import sys
import zipfile


def signer(path):
    with zipfile.ZipFile(path) as apk:
        names=[n for n in apk.namelist() if n.upper().startswith('META-INF/') and n.upper().endswith(('.RSA','.DSA','.EC')) and '/' not in n[len('META-INF/'):]]
        if len(names)!=1:
            raise ValueError('expected exactly one v1 signer; use apksigner for this APK')
        info=apk.getinfo(names[0])
        if info.file_size>1_000_000:
            raise ValueError("signer block is too large")
        signature=apk.read(info)
    certs=subprocess.run(['openssl','pkcs7','-inform','DER','-print_certs'],input=signature,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
    if certs.count(b'-----BEGIN CERTIFICATE-----')!=1:
        raise ValueError('certificate chain or multiple certificates: use apksigner')
    cert=subprocess.run(['openssl','x509','-outform','DER'],input=certs,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
    return hashlib.sha256(cert).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('installed_apk');parser.add_argument('new_apk')
    args=parser.parse_args()
    try:
        old,new=signer(args.installed_apk),signer(args.new_apk)
    except (OSError,ValueError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        print(f'Cannot compare: {e}',file=sys.stderr);return 2
    print(f'Installed certificate SHA-256: {old}\nNew certificate SHA-256:       {new}')
    if old!=new:
        print('DIFFERENT: Android normally rejects an update. Preserve app data; do not uninstall without a verified backup.')
        return 1
    print('MATCH: certificates match; package name, version and APK signature must still be verified separately.')
    return 0

if __name__=='__main__':
    sys.exit(main())
