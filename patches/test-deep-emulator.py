#!/usr/bin/env python3
"""Run actual smoke orchestration with deterministic ADB and stage fixtures."""
import os, pathlib, shutil, subprocess, tempfile, unittest

SCRIPT = pathlib.Path(__file__).with_name('deep-emulator.sh').resolve()

class SmokeOrchestration(unittest.TestCase):
    def run_case(self, mode):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for d in ('patches', 'app/tests', 'bin', 'smoke-output'):
                (root / d).mkdir(parents=True, exist_ok=True)
            def write(path, content):
                p = root / path; p.write_text(content); p.chmod(0o755)
            shutil.copyfile(SCRIPT, root / 'patches/deep-emulator.sh')
            shutil.copyfile(SCRIPT.with_name('emulator-health.sh'), root / 'patches/emulator-health.sh')
            write('patches/startup-smoke.sh', '''#!/bin/bash
printf 'startup\\n' >> trace
printf 'first' > smoke-output/ui.xml
if [ "$MODE" = missing ]; then exit 0; fi
printf 'fresh' > smoke-output/relaunch.xml
if [ "$MODE" = startup_fail ]; then exit 1; fi
''')
            write('app/tests/android-playback.sh', '''#!/bin/bash
printf 'instrumentation\\n' >> trace
if [ "$MODE" = instrumentation_fail ]; then exit 1; fi
''')
            write('bin/python3', r'''#!/bin/bash
case "$1" in
  patches/startup-ui.py) echo redundant-launch >> trace; exit 137;;
  patches/check-transport-ui.py)
    echo accessibility >> trace
    [ "$2" = smoke-output/relaunch.xml ] && [ "$(cat "$2")" = fresh ] && [ "$MODE" != audit_fail ];;
  patches/ui-navigation-smoke.py|patches/check-test-identities.py) echo "${1#patches/}" >> trace;;
  -c) IFS= read -r -N 8 signature < "$3"; [ "$signature" = $'\211PNG\r\n\032\n' ];;
  *) exit 99;;
esac
''')
            write('bin/adb', r"""#!/bin/bash
case "$*" in
  'shell pidof system_server')
    if [[ "$MODE" = restart && -f trace ]]; then echo 456; else echo 123; fi;;
  'shell for key '*|'shell am force-stop app.remix.player') exit 0;;
  'logcat -d -b crash') echo 'system crash evidence';;
  'exec-out run-as app.remix.player cat '*) printf '\211PNG\r\n\032\n';;
  *) exit 99;;
esac
""")
            env = dict(os.environ, MODE=mode, PATH=str(root/'bin')+os.pathsep+os.environ['PATH'])
            p = subprocess.run(['bash','patches/deep-emulator.sh','app','app.apk','test.apk'], cwd=root, env=env, capture_output=True, text=True, timeout=30)
            self.assertTrue((root/'trace').is_file(), p.stdout+p.stderr)
            trace=(root/'trace').read_text().splitlines()
            if mode == 'restart':
                self.assertEqual(p.returncode, 1, p.stdout+p.stderr)
                self.assertIn('startup', trace)
                self.assertNotIn('instrumentation', trace)
                self.assertIn('system_server changed', p.stderr)
                evidence = root / 'smoke-output/system-crash-after-startup.txt'
                self.assertIn('system crash evidence', evidence.read_text())
                return
            self.assertNotIn('redundant-launch', trace, p.stdout+p.stderr)
            self.assertIn('instrumentation', trace)
            self.assertIn('check-test-identities.py', trace)
            self.assertEqual('accessibility' in trace, mode not in ('startup_fail','missing'))
            self.assertEqual(p.returncode, 0 if mode=='ok' else 1, p.stdout+p.stderr)
    def test_system_restart_stops_instrumentation(self): self.run_case('restart')
    def test_normal(self): self.run_case('ok')
    def test_missing_relaunch_fails(self): self.run_case('missing')
    def test_startup_failure_fails_even_with_snapshot(self): self.run_case('startup_fail')
    def test_accessibility_failure_fails(self): self.run_case('audit_fail')
    def test_instrumentation_failure_fails(self): self.run_case('instrumentation_fail')

if __name__ == '__main__': unittest.main()
