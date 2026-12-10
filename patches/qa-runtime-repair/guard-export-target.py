from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
src = root / 'app/src/main/java/app/remix/player'
path = src / 'MainActivity.kt'
text = path.read_text()

def replace(old, new):
    global text
    assert text.count(old) == 1, (old[:100], text.count(old))
    text = text.replace(old, new)

replace('    private var exportSource:String?=null', '''    private fun rejectLibraryExportTarget(dest:Uri):Boolean {
        if(!ExportTargetGuard.isLibraryTrack(dest.toString(),tracks.map{it.uri}))return false
        toast("Нельзя перезаписать файл из библиотеки. Выберите другое имя или папку.")
        return true
    }
    private var exportSource:String?=null''')
replace('if(dest==null||source==null)return;if(stemBusy)',
        'if(dest==null||source==null)return;if(rejectLibraryExportTarget(dest))return;if(stemBusy)')
replace('        val request=taggedMp3Request;taggedMp3Request=null\n',
        '        val request=taggedMp3Request;taggedMp3Request=null\n        if(dest!=null&&rejectLibraryExportTarget(dest))return@registerForActivityResult\n')
replace('val text=subtitleSnapshot;subtitleSnapshot=null;if(dest!=null&&text!=null&&!stemBusy)',
        'val text=subtitleSnapshot;subtitleSnapshot=null;if(dest!=null&&rejectLibraryExportTarget(dest))return@registerForActivityResult;if(dest!=null&&text!=null&&!stemBusy)')
replace('        val bundle=stemZipSource;stemZipSource=null\n',
        '        val bundle=stemZipSource;stemZipSource=null\n        if(dest!=null&&rejectLibraryExportTarget(dest))return@registerForActivityResult\n')
replace('    private val backupPicker=registerForActivityResult(ActivityResultContracts.CreateDocument("application/zip")){dest->\n',
        '    private val backupPicker=registerForActivityResult(ActivityResultContracts.CreateDocument("application/zip")){dest->\n        if(dest!=null&&rejectLibraryExportTarget(dest))return@registerForActivityResult\n')
path.write_text(text)
shutil.copyfile(Path(__file__).with_name('ExportTargetGuard.kt'), src / 'ExportTargetGuard.kt')
print('PASS: reject exact library-track destinations in all export pickers')
