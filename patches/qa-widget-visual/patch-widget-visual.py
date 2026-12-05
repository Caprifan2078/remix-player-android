#!/usr/bin/env python3
"""Polish actual captured widget layouts without changing their actions or format policy."""
from pathlib import Path
import sys, xml.etree.ElementTree as ET
root=Path(sys.argv[1]); src=root/'app/src/main/java/app/remix/player'; res=root/'app/src/main/res'
A='http://schemas.android.com/apk/res/android'; ET.register_namespace('android',A)
def key(n):return '{'+A+'}'+n
def find(e,n):return next(x for x in e.iter() if x.get(key('id'),'').endswith('/'+n))
def setv(e,**attrs):
    for k,v in attrs.items():e.set(key(k),str(v))
def edit(p,a,b):
    s=p.read_text();assert s.count(a)==1,(p,a[:120],s.count(a));p.write_text(s.replace(a,b))
# At 180dp the old 120dp transport row and 16dp padding left only 44dp for metadata.
for name in ('pulse_widget.xml','preview_pulse_widget_mini.xml'):
    p=res/'layout'/name; tree=ET.parse(p); layout=tree.getroot()
    setv(layout,paddingStart='6dp',paddingEnd='6dp')
    setv(find(layout,'widget_title'),singleLine='false',maxLines='2',textSize='13sp',textStyle='normal',ellipsize='end')
    for n in ('widget_prev','widget_next'):
        setv(find(layout,n),layout_width='28dp',padding='5dp')
    ET.indent(layout,space='  ');tree.write(p,encoding='utf-8',xml_declaration=True)
# Expanded play becomes a circular primary action instead of a variable-width pill.
for p in (res/'layout').glob('*pulse_widget*.xml'):
    if p.name in ('pulse_widget.xml','preview_pulse_widget_mini.xml'):continue
    tree=ET.parse(p);layout=tree.getroot();play=find(layout,'widget_play')
    # Launcher preview and actual layout may differ in transport height.
    height=play.get(key('layout_height'))
    if height in ('36dp','40dp','44dp','48dp'):
        setv(play,layout_width=height,layout_weight='0')
    ET.indent(layout,space='  ');tree.write(p,encoding='utf-8',xml_declaration=True)
# Theme the empty-art glyph; actual album bitmaps are unchanged.
accents=('D0BDFF','F1F1F3','87D8FF','A1EAC7','FFD29A','FFB9D2')
for i,color in enumerate(accents):
    (res/'drawable'/f'widget_art_placeholder_{i}.xml').write_text(f'''<vector xmlns:android="{A}" android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48"><group android:scaleX="1.15" android:scaleY="1.15" android:translateX="10.2" android:translateY="10.2"><path android:fillColor="#00000000" android:strokeColor="#FF{color}" android:strokeWidth="1.5" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="M9,17 V6 L20,4 V15 M9,17 C9,21 3,22 3,18 C3,15 7,14 9,16 M20,15 C20,19 14,20 14,16 C14,13 18,12 20,14"/></group></vector>''')
p=src/'PulseWidget.kt'
edit(p,'if(art!=null)v.setImageViewBitmap(R.id.widget_art,art)else v.setImageViewResource(R.id.widget_art,R.drawable.remix_artwork)','''v.setInt(R.id.widget_art,"setBackgroundResource",chips[config.palette])
            if(art!=null)v.setImageViewBitmap(R.id.widget_art,art)else v.setImageViewResource(R.id.widget_art,intArrayOf(R.drawable.widget_art_placeholder_0,R.drawable.widget_art_placeholder_1,R.drawable.widget_art_placeholder_2,R.drawable.widget_art_placeholder_3,R.drawable.widget_art_placeholder_4,R.drawable.widget_art_placeholder_5)[config.palette])''')
print('PASS: wider two-line compact title, circular play and theme-consistent artwork placeholder')
