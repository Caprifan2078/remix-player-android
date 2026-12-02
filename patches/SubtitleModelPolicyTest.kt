package app.remix.player

fun main(){
    val m=WhisperModelSpec.models;val mib=1024L*1024L
    val tiny=m.first{it.id=="tiny"};val turbo=m.first{it.id=="large-v3-turbo-q5_0"}
    check(SubtitleModelPolicy.choose(tiny,4096*mib,false,2_000*mib)==SubtitleModelPolicy.Choice(false,turbo,true))
    check(SubtitleModelPolicy.choose(tiny,600*mib,false,0)==SubtitleModelPolicy.Choice(false,null,true))
    check(SubtitleModelPolicy.choose(turbo,4096*mib,false,0)==SubtitleModelPolicy.Choice(true,null,false))
    check(SubtitleModelPolicy.choose(turbo,1000*mib,false,2_000*mib)==SubtitleModelPolicy.Choice(false,null,false))
    check(SubtitleModelPolicy.choose(null,4096*mib,false,2_000*mib).replacement==turbo)
    var count=0
    for(active in listOf(null)+m)for(ram in listOf(0L,511L,512L,767L,768L,1535L,1536L,2559L,2560L,3071L,3072L,4096L,8192L))for(low in listOf(false,true))for(disk in listOf(0L,32L,100L,250L,500L,575L,600L,1024L,2048L)){
        val choice=SubtitleModelPolicy.choose(active,ram*mib,low,disk*mib)
        val ready=active!=null&&WhisperModelSpec.fit(active,ram*mib,low,disk*mib,active.id)==WhisperModelSpec.Fit.READY
        check(choice.useInstalled==(ready&&active?.weakRussian==false))
        check(choice.allowDraft==(ready&&active?.weakRussian==true))
        if(choice.useInstalled)check(choice.replacement==null)
        choice.replacement?.let{check(!it.weakRussian&&WhisperModelSpec.fit(it,ram*mib,low,disk*mib,active?.id)==WhisperModelSpec.Fit.READY)}
        if(low)check(choice==SubtitleModelPolicy.Choice(false,null,false))
        count++
    }
    println("PASS: $count model/RAM/storage combinations; weak installed model is never silently used; no download if strong model fits")
}
