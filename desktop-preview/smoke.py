import json, subprocess, sys, tempfile, urllib.request
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='remix-pc-ci-') as store:
    p=subprocess.Popen([str(Path(sys.argv[1]).resolve()),'--no-launch','--store',store],stdout=subprocess.PIPE,text=True)
    try:
        url=p.stdout.readline().strip()
        assert url.startswith('http://127.0.0.1:') and url.endswith('/')
        with urllib.request.urlopen(url,timeout=10) as r:
            html=r.read().decode('utf-8'); assert r.status==200 and 'Remix' in html
        with urllib.request.urlopen(url+'api/library',timeout=10) as r:
            data=json.load(r); assert r.status==200 and len(data['tracks'])==0
        print('PASS: Windows executable starts, serves UI and empty library over loopback')
    finally:
        p.terminate();p.wait(timeout=10)
