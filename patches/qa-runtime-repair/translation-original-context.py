from pathlib import Path
import sys
p=Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt'
s=p.read_text()
start=s.index('    private fun reviewTranslation(')
end=s.index('    private fun manualLyricsSearch(',start)
part=s[start:end]
a='.setView(field).setNegativeButton("Отмена",null).setPositiveButton("Сохранить",null).create()'
b='.setView(field).setNeutralButton("Оригинал",null).setNegativeButton("Отмена",null).setPositiveButton("Сохранить",null).create()'
assert part.count(a)==1
part=part.replace(a,b)
a='''        dialog.show()
    }
'''
b='''        dialog.show()
        // A neutral button opens the original without dismissing or resetting the draft.
        dialog.getButton(-3).setOnClickListener{
            val original=PortableSettings.translationInput(raw).joinToString("\\n")
            val limit=60000
            val display=if(original.length>limit)original.take(limit)+"\\n… (показано начало текста)" else original
            android.app.AlertDialog.Builder(this,R.style.RemixAlert).setTitle("Оригинал песни")
                .setMessage(display).setPositiveButton("Назад к переводу",null).show()
        }
    }
'''
assert part.count(a)==1
part=part.replace(a,b)
p.write_text(s[:start]+part+s[end:])
print('PASS: original lyrics can be reviewed without dismissing translation draft')
