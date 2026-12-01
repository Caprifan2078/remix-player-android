#!/usr/bin/env python3
import sys,re,xml.etree.ElementTree as ET,subprocess

tree=ET.parse(sys.argv[1])
density=subprocess.check_output(['adb','shell','wm','density'],text=True)
dpi=int(re.findall(r'(?:Physical|Override) density:\s*(\d+)',density)[-1])

def app_nodes(root):
    if isinstance(root,(bytes,str)):root=ET.fromstring(root)
    return [n for n in root.iter('node') if n.get('package')=='app.remix.player' and n.get('clickable')=='true']

def require_target(nodes,desc):
    matching=[n for n in nodes if n.get('content-desc')==desc or n.get('text')==desc]
    if len(matching)!=1:raise SystemExit(f'FAIL accessibility: {desc}: missing/duplicate')
    b=list(map(int,re.findall(r'-?\d+',matching[0].get('bounds',''))))
    if len(b)!=4 or min(b[2]-b[0],b[3]-b[1])*160/dpi<47.9:
        raise SystemExit(f'FAIL accessibility: {desc}: target below 48dp')
    return matching[0]

nodes=app_nodes(tree.getroot())
# QA51 deliberately consolidated Settings into the navigation drawer. The
# startup header therefore exposes the menu, not a duplicate Settings icon.
for desc in ("Меню навигации","Импорт","Фильтры и инструменты","Фильтр избранного"):
    require_target(nodes,desc)
if any(n.get("text") in {"⇄","|◀","▶|","↻"} for n in nodes):
    raise SystemExit("FAIL accessibility: empty library has full transport")

menu=require_target(nodes,"Меню навигации")
b=list(map(int,re.findall(r'-?\d+',menu.get("bounds",""))))
subprocess.check_call(["adb","shell","input","tap",str((b[0]+b[2])//2),str((b[1]+b[3])//2)])
subprocess.check_call(["adb","shell","uiautomator","dump","/sdcard/remix-drawer-accessibility.xml"],stdout=subprocess.DEVNULL)
raw=subprocess.check_output(["adb","exec-out","cat","/sdcard/remix-drawer-accessibility.xml"])
drawer=app_nodes(raw)
require_target(drawer,"Настройки и память")
close=require_target(drawer,"Закрыть меню")
b=list(map(int,re.findall(r'-?\d+',close.get("bounds",""))))
subprocess.check_call(["adb","shell","input","tap",str((b[0]+b[2])//2),str((b[1]+b[3])//2)])
print("PASS: 4 accessible startup controls; drawer Settings entry and close action >=48dp; empty transport absent")
