from pathlib import Path
import sys

path = Path(sys.argv[1]) / 'app/src/main/java/app/remix/player/MainActivity.kt'
source = path.read_text()
delete = 'runCatching{contentResolver.delete(dest,null,null)}'
# SAF CreateDocument can return an existing document; its ownership is unknown.
assert source.count(delete) == 7, source.count(delete)
path.write_text(source.replace(delete, 'Unit'))
print('PASS: export failure does not delete a user-selected document')
