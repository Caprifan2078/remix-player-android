package app.remix.player

/** Resource preflight for an explicit automatic subtitle request. A weak Russian
 * model is never silently selected for multilingual singing. */
internal object SubtitleModelPolicy {
    data class Choice(val useInstalled:Boolean,val replacement:WhisperModelSpec.Model?,val allowDraft:Boolean)
    fun choose(active:WhisperModelSpec.Model?,ram:Long,lowMemory:Boolean,disk:Long):Choice {
        val current=active?.takeIf{it in WhisperModelSpec.models}
        val ready=current!=null&&WhisperModelSpec.fit(current,ram,lowMemory,disk,current.id)==WhisperModelSpec.Fit.READY
        if(ready&&current?.weakRussian==false)return Choice(true,null,false)
        val better=WhisperModelSpec.recommendRussian(ram,lowMemory,disk,current?.id)
        return Choice(false,better,ready&&current?.weakRussian==true)
    }
}
