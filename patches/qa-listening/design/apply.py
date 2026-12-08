from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

root = Path(sys.argv[1]) / 'app/src/main'
src = root/'java/app/remix/player'
draw = root/'res/drawable'
activity = src/'MainActivity.kt'
def change(path, old, new):
    text = path.read_text()
    assert text.count(old)==1, (path, old[:75])
    path.write_text(text.replace(old,new))

# Use the existing widget colour definitions for picker previews and generated covers.
template = Path(__file__).with_name('sleeve.xml').read_text()
palettes = re.findall(r'Palette\("[^"]+","(#[A-F0-9]+)","(#[A-F0-9]+)","(#[A-F0-9]+)",', (src/'WidgetAppearance.kt').read_text())
assert len(palettes)==6
for index,(base,edge,accent) in enumerate(palettes):
    art = template.replace('BASE',base).replace('EDGE',edge).replace('ACCENT',accent)
    (draw/f'widget_art_placeholder_{index}.xml').write_text(art)
    if index==0:
        (draw/'remix_record_sleeve.xml').write_text(art)
(draw/'widget_footer_ripple.xml').write_text('''<ripple xmlns:android="http://schemas.android.com/apk/res/android" android:color="#33FFFFFF">
    <item android:id="@android:id/mask"><shape><solid android:color="#FFFFFFFF"/><corners android:radius="10dp"/></shape></item>
</ripple>
''')
change(src/'PulseWidget.kt','''v.setTextColor(id,textColor)
                v.setInt(id,"setBackgroundResource",chips[config.palette])
            }
            v.setImageViewResource(R.id.widget_play''','''v.setTextColor(id,textColor)
                v.setInt(id,"setBackgroundResource",R.drawable.widget_footer_ripple)
            }
            v.setImageViewResource(R.id.widget_play''')
for path in (root/'res/layout').glob('*pulse_widget*.xml'):
    original=path.read_text()
    rows=[]
    for line in original.splitlines(keepends=True):
        if any(f'@+id/widget_{name}"' in line for name in ('edit','queue','lyrics')):
            line=line.replace('@drawable/pulse_widget_chip','@drawable/widget_footer_ripple')
        if '@+id/widget_art"' in line and '@drawable/remix_artwork' in line:
            line=line.replace('@drawable/remix_artwork','@drawable/widget_art_placeholder_0')
        rows.append(line)
    path.write_text(''.join(rows))
    ET.parse(path)

change(activity,'contentDescription="Обложка композиции";scaleType=ImageView.ScaleType.CENTER_INSIDE;setImageResource(R.drawable.remix_artwork)',
       'contentDescription="Обложка композиции";scaleType=ImageView.ScaleType.CENTER_CROP;setImageResource(R.drawable.remix_record_sleeve)')
change(activity,'label(t.title,23,Color.WHITE,true).apply{maxLines=2','label(t.title,25,Color.WHITE,true).apply{letterSpacing=-0.018f;maxLines=2')
change(activity,'''            val cell=column().apply{gravity=Gravity.CENTER_HORIZONTAL}
            cell.addView(iconButton(res,description,run))''','''            val cell=column().apply{
                gravity=Gravity.CENTER_HORIZONTAL
                contentDescription=description
                isFocusable=true
                setOnClickListener{run()}
                val ripple=android.util.TypedValue()
                if(theme.resolveAttribute(android.R.attr.selectableItemBackground,ripple,true))setBackgroundResource(ripple.resourceId)
            }
            cell.addView(iconButton(res,description,run).apply{
                setOnClickListener(null);isClickable=false;isFocusable=false
                importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO
            })''')
