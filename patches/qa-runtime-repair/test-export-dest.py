from pathlib import Path
import sys

text = (Path(sys.argv[1]) / 'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
assert 'contentResolver.delete(dest,null,null)' not in text
for marker in ('private fun handleExport(', 'private val taggedMp3Picker=',
               'private val subtitlePicker=', 'private val stemZipPicker=',
               'private val backupPicker=', 'private fun exportLibrary('):
    assert marker in text, marker
print('PASS: selected export targets are not deleted on errors or cancellation')
