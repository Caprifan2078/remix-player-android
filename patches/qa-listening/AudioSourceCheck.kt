package app.remix.player

import java.io.FileNotFoundException
import java.io.InputStream
import java.io.IOException

/** A bounded read probe, not a decoder test. Never changes the source file. */
internal object AudioSourceCheck {
    enum class Access(val message:String){
        READY("Файл читается"), EMPTY("Файл пуст"), DENIED("Нет доступа к файлу"),
        UNAVAILABLE("Не удалось открыть источник"), IO_ERROR("Ошибка чтения файла"),
        GRANT_FAILED("Не удалось сохранить разрешение на чтение")
    }
    private fun cancelled(){if(Thread.currentThread().isInterrupted)throw InterruptedException()}
    fun access(open:()->InputStream?):Access {
        cancelled()
        val result=try{open()?.use{if(it.read()<0)Access.EMPTY else Access.READY}?:Access.UNAVAILABLE}
        catch(e:InterruptedException){throw e}
        catch(e:SecurityException){Access.DENIED}
        catch(e:FileNotFoundException){Access.UNAVAILABLE}
        catch(e:IOException){Access.IO_ERROR}
        catch(e:Exception){Access.UNAVAILABLE}
        cancelled();return result
    }
    fun prepare(open:()->InputStream?, persist:()->Unit):Access {
        val access=access(open)
        if(access!=Access.READY)return access
        return try{persist();cancelled();Access.READY}
        catch(e:InterruptedException){throw e}
        catch(e:Exception){cancelled();Access.GRANT_FAILED}
    }
    data class Inspection(val access:Access,val audioMime:String?=null,val inspected:Boolean=false){
        fun message():String=when{
            access!=Access.READY->access.message
            !inspected->"Файл читается, но контейнер не удалось разобрать"
            audioMime==null->"В контейнере не найдена аудиодорожка"
            else->"Аудиодорожка: $audioMime. Контейнер читается; декодирование не проверено."
        }
    }
    fun inspect(open:()->InputStream?,formats:()->List<String>):Inspection {
        val access=access(open)
        if(access!=Access.READY)return Inspection(access)
        val result=try{Inspection(access,formats().firstOrNull{it.startsWith("audio/")},true)}
        catch(e:InterruptedException){throw e}
        catch(e:SecurityException){Inspection(Access.DENIED)}
        catch(e:FileNotFoundException){Inspection(Access.UNAVAILABLE)}
        catch(e:Exception){Inspection(access)}
        cancelled();return result
    }
}
