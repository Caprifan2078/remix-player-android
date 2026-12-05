#!/usr/bin/env python3
"""Exercise the actual ADB audit with deterministic delayed/invalid hierarchy fixtures."""
import json,os,pathlib,subprocess,sys,tempfile,unittest,xml.etree.ElementTree as ET

SCRIPT=pathlib.Path(__file__).with_name('check-transport-ui.py').resolve()
PKG='app.remix.player'
def hierarchy(labels,package=PKG):
    root=ET.Element('hierarchy')
    for i,(label,width) in enumerate(labels):
        ET.SubElement(root,'node',{'package':package,'text':label,'content-desc':'','clickable':'true','bounds':f'[0,{i*50}][{width},{i*50+48}]'})
    return ET.tostring(root,encoding='unicode')
LIBRARY=hierarchy([(x,48) for x in ('Меню навигации','Импорт','Фильтры и инструменты','Фильтр избранного')])
DRAWER=hierarchy([('Настройки и память',200),('Закрыть меню',48)])
DIALOG='<hierarchy><node package="android" resource-id="android:id/alertTitle" text="REМIX is not responding"/></hierarchy>'

FAKE=r'''import json,pathlib,sys
p=pathlib.Path.cwd();a=sys.argv[1:];trace=p/'trace.jsonl'
previous=[json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
with trace.open('a') as f:f.write(json.dumps(a)+'\n')
if a[:3]==['shell','wm','density']:print('Physical density: 160')
elif a[:3]==['shell','input','tap']:pass
elif a[:3]==['shell','rm','-f']:(p/'remote.xml').unlink(missing_ok=True)
elif a[:3]==['shell','uiautomator','dump']:
    i=sum(x[:3]==a[:3] for x in previous)
    fixtures=json.loads((p/'fixtures.json').read_text());raw=fixtures[min(i,len(fixtures)-1)]
    if raw=='ERROR':print('ERROR: could not get idle state.')
    else:
        (p/'remote.xml').write_text(raw);print('UI hierarchy dumped to: /sdcard/remix-drawer-accessibility.xml')
elif a[:2]==['exec-out','cat']:sys.stdout.write((p/'remote.xml').read_text())
elif a[:2]==['exec-out','screencap']:sys.stdout.buffer.write(b'\x89PNG\r\n\x1a\n')
else:sys.exit(99)
'''

class DrawerAudit(unittest.TestCase):
    def run_case(self,fixtures,success,expected_dumps):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);(root/'bin').mkdir()
            adb=root/'bin/adb';adb.write_text('#!'+sys.executable+'\n'+FAKE);adb.chmod(0o755)
            (root/'relaunch.xml').write_text(LIBRARY)
            (root/'fixtures.json').write_text(json.dumps(fixtures));(root/'remote.xml').write_text(DRAWER)
            env=dict(os.environ,PATH=str(root/'bin')+os.pathsep+os.environ['PATH'])
            p=subprocess.run([sys.executable,str(SCRIPT),str(root/'relaunch.xml')],cwd=root,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,0 if success else 1,p.stdout+p.stderr)
            trace=[json.loads(line) for line in (root/'trace.jsonl').read_text().splitlines()]
            self.assertEqual(sum(a[:3]==['shell','input','tap'] for a in trace),2 if success else 1)
            self.assertEqual(sum(a[:3]==['shell','uiautomator','dump'] for a in trace),expected_dumps)
            self.assertEqual(sum(a[:3]==['shell','rm','-f'] for a in trace),expected_dumps)
            self.assertEqual(sum(a[:2]==['exec-out','cat'] for a in trace),sum(x!='ERROR' for x in fixtures[:expected_dumps]) if len(fixtures)>=expected_dumps else expected_dumps)
            self.assertTrue((root/'drawer-accessibility.png').is_file())
    def test_delayed_drawer(self):self.run_case([LIBRARY,DRAWER],True,2)
    def test_normal(self):self.run_case([DRAWER],True,1)
    def test_failed_dump_never_uses_old_file(self):self.run_case(['ERROR',DRAWER],True,2)
    def test_invalid_xml(self):self.run_case(['<broken',DRAWER],True,2)
    def test_missing_settings(self):self.run_case([hierarchy([('Закрыть меню',48)])],False,1)
    def test_duplicate_settings(self):self.run_case([hierarchy([('Настройки и память',200),('Настройки и память',200),('Закрыть меню',48)])],False,1)
    def test_small_target(self):self.run_case([hierarchy([('Настройки и память',40),('Закрыть меню',48)])],False,1)
    def test_system_dialog(self):self.run_case([DIALOG,DRAWER],False,1)
    def test_broken_menu_tap(self):self.run_case([LIBRARY]*4,False,4)

if __name__=='__main__':unittest.main()
