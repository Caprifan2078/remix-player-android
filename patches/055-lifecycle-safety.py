#!/usr/bin/env python3
"""Keep picker results across rotation: save backingSource, retain subtitle text in a ViewModel."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player'
def edit(path,a,b):
    s=path.read_text();assert s.count(a)==1,(path.name,a[:120],s.count(a));path.write_text(s.replace(a,b))
p=src/'MainActivity.kt'
# 1. Restore the pending backing-track id after rotation/recreation.
edit(p,'state?.let{saved->exportSource=saved.getString("exportSource");',
       'state?.let{saved->backingSource=saved.getString("backingSource");exportSource=saved.getString("exportSource");')
# 2. Save it for the system picker callback.
edit(p,'override fun onSaveInstanceState(outState:Bundle){super.onSaveInstanceState(outState);outState.putString("exportSource",exportSource);',
       'override fun onSaveInstanceState(outState:Bundle){super.onSaveInstanceState(outState);outState.putString("backingSource",backingSource);outState.putString("exportSource",exportSource);')
# 3. Explain expired selections instead of silently dropping the result.
edit(p,'''    private val backingPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
        val id=backingSource;backingSource=null
        if(uri!=null&&!stemBusy)libraryIndex.get(id)?.let{backingDialog(it,uri)}
    }''','''    private val backingPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
        val id=backingSource;backingSource=null
        if(uri==null)return@registerForActivityResult
        val source=id?.let{libraryIndex.get(it)}
        when{
            source==null->toast("Песня недоступна. Выберите её заново")
            stemBusy->toast("Дождитесь обработки и выберите минус снова")
            else->backingDialog(source,uri)
        }
    }''')
# 4. Keep the prepared subtitle text in a ViewModel so rotation does not lose it, and
#    refuse explicitly after process death instead of writing an empty file.
edit(p,'''    private var subtitleSnapshot:String?=null
    private val subtitlePicker=registerForActivityResult(ActivityResultContracts.CreateDocument("text/plain")){dest->val text=subtitleSnapshot;subtitleSnapshot=null;if(dest!=null&&rejectLibraryExportTarget(dest))return@registerForActivityResult;if(dest!=null&&text!=null&&!stemBusy)stemWork("Экспорт текста…",{try{contentResolver.openOutputStream(dest,"w")?.use{it.write(text.toByteArray(Charsets.UTF_8))}?:error("Файл недоступен")}catch(e:Throwable){Unit;throw e}}){toast("Текст сохранён")}}''','''    class PendingSubtitleExportVm : androidx.lifecycle.ViewModel() {
        var text:String?=null
    }
    private val exportVm by lazy {
        androidx.lifecycle.ViewModelProvider(this).get(PendingSubtitleExportVm::class.java)
    }
    private var subtitleSnapshot:String?
        get()=exportVm.text
        set(value){exportVm.text=value}
    private val subtitlePicker=registerForActivityResult(ActivityResultContracts.CreateDocument("text/plain")){dest->
        val text=subtitleSnapshot
        subtitleSnapshot=null
        if(dest==null||rejectLibraryExportTarget(dest))return@registerForActivityResult
        if(text==null||stemBusy){
            toast("Файл не записан. Повторите экспорт текста")
            return@registerForActivityResult
        }
        stemWork("Экспорт текста…",{
            val stream=contentResolver.openOutputStream(dest,"w")?:error("Файл недоступен")
            stream.use{it.write(text.toByteArray(Charsets.UTF_8))}
        }){toast("Текст сохранён")}
    }''')
