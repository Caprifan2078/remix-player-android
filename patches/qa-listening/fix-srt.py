"""Preserve the order of bilingual SRT pairs and prevent embedded separators."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);export=root/'app/src/main/java/app/remix/player/SubtitleExport.kt'
(root/'tests/OriginalSubtitleExport.kt').write_text(export.read_text().replace('object SubtitleExport','object OriginalSubtitleExport',1))
def edit(path,old,new):
    s=path.read_text();assert s.count(old)==1,(path.name,old[:90],s.count(old));path.write_text(s.replace(old,new))

# Independent QA: preserve original/translation pairs and safe SRT cue boundaries.
edit(export,'    fun srt(raw:String,translation:List<String>?=null):String{','    // Imported translations can contain newlines and control characters. Keep\n    // each translation inside its existing cue rather than creating SRT separators.\n    private val unsafeSubtitleCharacters=Regex("[\\\\p{Cc}\\\\u2028\\\\u2029]+")\n    private fun singleSubtitleLine(value:String):String = value\n        .replace(unsafeSubtitleCharacters," ").trim()\n    fun srt(raw:String,translation:List<String>?=null):String{')
edit(export,'            val text=parsed.flatMapIndexed{index,line->\n                val original=line.text.trim()\n                val translated=translation?.get(items[index].index)?.trim().orEmpty()\n                if(original.isBlank())emptyList() else listOf(original,translated).filter{it.isNotBlank()}\n            }.distinct().joinToString("\\n")\n','            // Deduplicate only the legacy monolingual output. A translation is\n            // paired with its original, even when either appears elsewhere at this time.\n            val text=if(translation==null)parsed.map{it.text.trim()}.filter{it.isNotBlank()}.distinct().joinToString("\\n")\n            else parsed.flatMapIndexed{index,line->\n                val original=line.text.trim()\n                val translated=singleSubtitleLine(translation[items[index].index])\n                if(original.isBlank())emptyList() else listOf(original,translated).filter{it.isNotBlank()}\n            }.joinToString("\\n")\n')
