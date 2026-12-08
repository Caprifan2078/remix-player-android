"""Validate the integrated Record Sleeve resources and critical UI bindings."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

root=Path(sys.argv[1])/'app/src/main'
src=root/'java/app/remix/player'
res=root/'res'
ns='{http://schemas.android.com/apk/res/android}'
layouts=sorted((res/'layout').glob('*pulse_widget*.xml'))
assert len(layouts)>=8
for path in layouts:
    tree=ET.parse(path)
    expected=['widget_lyrics','widget_queue','widget_edit']
    parent=[]
    for node in tree.iter():
        children=[child for child in node if child.get(ns+'id','').removeprefix('@+id/') in expected]
        if children:parent.append(children)
    assert len(parent)==1,(path,'missing or split footer')
    children=parent[0]
    assert [c.get(ns+'id').removeprefix('@+id/') for c in children]==expected,path
    assert [c.get(ns+'text') for c in children]==['Текст','Очередь','Эффект'],path
    for c in children:
        assert c.get(ns+'background')=='@drawable/widget_footer_ripple',path
        assert c.get(ns+'layout_weight')=='1',path
        assert c.get(ns+'contentDescription'),path
    ids=[n.get(ns+'id') for n in tree.iter() if n.get(ns+'id')]
    assert len(ids)==len(set(ids)),path
    for name in ('widget_art','widget_play','widget_title','widget_artist','widget_progress'):
        assert '@+id/'+name in ids,(path,name)
    for node in tree.iter():
        for value in node.attrib.values():
            if value.startswith('@drawable/'):
                assert any(res.glob('drawable*/'+value.split('/')[1]+'.*')),(path,value)
palettes=re.findall(r'Palette\("[^"]+","(#[A-F0-9]+)","(#[A-F0-9]+)","(#[A-F0-9]+)",',(src/'WidgetAppearance.kt').read_text())
assert len(palettes)==6
for i,palette in enumerate(palettes):
    p=res/'drawable'/f'widget_art_placeholder_{i}.xml'
    art=ET.parse(p)
    colors={v for el in art.iter() for k,v in el.attrib.items() if k in (ns+'fillColor',ns+'strokeColor')}
    assert set(palette)<=colors,(p,colors)
    assert all(re.fullmatch(r'#[0-9a-fA-F]{6,8}',x) for x in colors),p
assert (res/'drawable/remix_record_sleeve.xml').read_bytes()==(res/'drawable/widget_art_placeholder_0.xml').read_bytes()
assert ET.parse(res/'drawable/widget_footer_ripple.xml').getroot().tag=='ripple'
widget=(src/'PulseWidget.kt').read_text()
for action in ('queue','lyrics','edit'):
    assert f'v.setOnClickPendingIntent(R.id.widget_{action},open("{action}"))' in widget,action
assert 'v.setInt(id,"setBackgroundResource",R.drawable.widget_footer_ripple)' in widget
activity=(src/'MainActivity.kt').read_text()
player=activity.split('    private fun nowPlaying()',1)[1].split('    private fun ',1)[0]
assert 'setImageResource(R.drawable.remix_record_sleeve)' in player
assert 'setImageBitmap(cached)' in player and 'setImageBitmap(bitmap)' in player
assert 'setOnClickListener{run()}' in player and 'isClickable=false;isFocusable=false' in player
search=activity.split('    private fun fragmentSearch(',1)[1].split('    private fun editSavedTranslation(',1)[0]
for text in ('Поиск по словам','Распознать 10 секунд','minimumHeight=dp(52)','minimumHeight=dp(56)','currentSeekTarget()==openedFor','Lrc.parse(rawLyrics(live))','isFocusable=true;setOnClickListener{openSearchPage(hit.url)}'):
    assert text in search,text
assert 'if(currentPhrase()!=null)panel.addView' not in search
print(f'PASS: {len(layouts)} widget layouts, 6 palette vectors, drawable references, playback/search bindings and live-cue safeguards')
