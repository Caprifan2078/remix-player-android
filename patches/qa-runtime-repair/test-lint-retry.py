from pathlib import Path
import os
import subprocess
import tempfile

script=Path(__file__).with_name('run-lint-with-retry.sh').resolve()
generic=script.with_name('run-gradle-with-retry.sh')
with tempfile.TemporaryDirectory() as td:
    tmp=Path(td); fake=tmp/'gradle'; counter=tmp/'count'
    fake.write_text('''#!/bin/sh
n=0; test ! -f "$COUNT" || n=$(cat "$COUNT")
n=$((n+1)); echo "$n" > "$COUNT"
case "$MODE" in
retry) if [ "$n" -lt 3 ]; then echo 'Received status code 429 from server'; exit 1; fi;;
always) echo 'Received status code 429 from server'; exit 1;;
lint) echo 'Lint found errors'; exit 42;;
esac
exit 0
''')
    fake.chmod(0o755)
    for mode,status,attempts in [('retry',0,3),('always',1,3),('lint',42,1)]:
        counter.unlink(missing_ok=True)
        env=os.environ.copy();env.update(PATH=str(tmp)+os.pathsep+env['PATH'],COUNT=str(counter),MODE=mode,REMIX_LINT_RETRY_DELAY='0')
        result=subprocess.run(['bash',str(script)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        assert result.returncode==status,(mode,result.returncode,result.stdout)
        assert int(counter.read_text())==attempts,(mode,counter.read_text())
    for mode,status,attempts in [('retry',0,3),('always',1,3),('lint',42,1)]:
        counter.unlink(missing_ok=True)
        env=os.environ.copy();env.update(PATH=str(tmp)+os.pathsep+env['PATH'],COUNT=str(counter),MODE=mode,REMIX_LINT_RETRY_DELAY='0')
        result=subprocess.run(['bash',str(generic),':app:assembleDebug'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        assert result.returncode==status,(mode,result.returncode,result.stdout)
        assert int(counter.read_text())==attempts,(mode,counter.read_text())
    assert subprocess.run(['bash',str(generic),':app:someOtherTask'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==2
print('PASS: HTTP 429 retries bounded for lint and APK; real failures fail immediately')
