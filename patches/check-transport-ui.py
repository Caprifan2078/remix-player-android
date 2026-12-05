#!/usr/bin/env python3
"""Audit actual interactive targets; wait for fresh drawer XML, never reuse stale files."""
import pathlib,re,subprocess,sys,time,xml.etree.ElementTree as ET

PKG='app.remix.player'
REMOTE='/sdcard/remix-drawer-accessibility.xml'
SETTINGS='Настройки и память'
CLOSE='Закрыть меню'

def adb(*args):
    return subprocess.check_output(['adb',*args],stderr=subprocess.STDOUT,timeout=25)

def app_nodes(root):
    return [n for n in root.iter('node') if n.get('package')==PKG and n.get('clickable')=='true']

def matches(nodes,desc):
    return [n for n in nodes if n.get('content-desc')==desc or n.get('text')==desc]

def bounds(node):
    return list(map(int,re.findall(r'-?\d+',node.get('bounds',''))))

def require_target(nodes,desc,dpi):
    matching=matches(nodes,desc)
    if len(matching)!=1:raise SystemExit(f'FAIL accessibility: {desc}: missing/duplicate')
    b=bounds(matching[0])
    if len(b)!=4 or min(b[2]-b[0],b[3]-b[1])*160/dpi<47.9:
        raise SystemExit(f'FAIL accessibility: {desc}: target below 48dp')
    return matching[0]

def tap(node):
    x,y,X,Y=bounds(node)
    adb('shell','input','tap',str((x+X)//2),str((y+Y)//2))

def capture_drawer(out,attempts=4):
    # Exactly one menu tap precedes this wait. A broken tap remains a test failure.
    for i in range(1,attempts+1):
        try:
            adb('shell','rm','-f',REMOTE)
            reply=adb('shell','uiautomator','dump',REMOTE)
            if b'ERROR' in reply or b'dumped to' not in reply:raise RuntimeError('No fresh hierarchy')
            raw=adb('exec-out','cat',REMOTE)
            (out/f'drawer-attempt-{i}.xml').write_bytes(raw)
            root=ET.fromstring(raw)
        except (subprocess.SubprocessError,RuntimeError,ET.ParseError) as e:
            print(f'Drawer capture {i}: {e}',flush=True)
        else:
            if any(n.get('package')=='android' and n.get('resource-id')=='android:id/alertTitle' for n in root.iter('node')):
                raise SystemExit('FAIL accessibility: unexpected system dialog')
            nodes=app_nodes(root)
            # Once drawer controls appear, assert both exactly; never retry away a real defect.
            if matches(nodes,CLOSE) or matches(nodes,SETTINGS):return nodes
            print(f'Drawer capture {i}: drawer not visible yet',flush=True)
        if i<attempts:time.sleep(.5)
    raise SystemExit('FAIL accessibility: drawer did not open after one tap')

def audit(path):
    out=pathlib.Path(path).parent
    nodes=app_nodes(ET.parse(path).getroot())
    density=adb('shell','wm','density').decode()
    dpi=int(re.findall(r'(?:Physical|Override) density:\s*(\d+)',density)[-1])
    for desc in ('Меню навигации','Импорт','Фильтры и инструменты','Фильтр избранного'):
        require_target(nodes,desc,dpi)
    if any(n.get('text') in {'⇄','|◀','▶|','↻'} for n in nodes):
        raise SystemExit('FAIL accessibility: empty library has full transport')
    tap(require_target(nodes,'Меню навигации',dpi))
    try:
        drawer=capture_drawer(out)
        require_target(drawer,SETTINGS,dpi)
        close=require_target(drawer,CLOSE,dpi)
    finally:
        # Preserve evidence before closing the drawer, including failure states.
        try:
            png=adb('exec-out','screencap','-p')
            if png.startswith(b'\x89PNG\r\n\x1a\n'):(out/'drawer-accessibility.png').write_bytes(png)
        except subprocess.SubprocessError as e:print(f'Drawer screenshot unavailable: {e}',flush=True)
    tap(close)
    print('PASS: 4 accessible startup controls; drawer Settings entry and close action >=48dp; empty transport absent')

if __name__=='__main__':audit(sys.argv[1])
