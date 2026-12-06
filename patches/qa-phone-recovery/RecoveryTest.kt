package app.remix.player

import androidx.media3.common.Player
import androidx.media3.common.MediaItem

private class Fake(override val mediaItemCount:Int,override var currentMediaItemIndex:Int,override var playbackState:Int,override var playWhenReady:Boolean,override var playerError:Any?):Player {
    override val nextMediaItemIndex get()=(currentMediaItemIndex+1).takeIf{it<mediaItemCount}?:-1
    override val previousMediaItemIndex get()=(currentMediaItemIndex-1).takeIf{it>=0}?:-1
    val calls=mutableListOf<String>()
    override fun seekToDefaultPosition(index:Int){check(index in 0 until mediaItemCount);calls.add("select:$index");currentMediaItemIndex=index}
    override fun seekToNext(){calls.add("next");if(nextMediaItemIndex>=0)currentMediaItemIndex=nextMediaItemIndex}
    override fun seekToPrevious(){calls.add("previous");if(previousMediaItemIndex>=0)currentMediaItemIndex=previousMediaItemIndex}
    override fun prepare(){calls.add("prepare");playerError=null;playbackState=Player.STATE_READY}
    override fun play(){calls.add("play");playWhenReady=true}
    override fun pause(){calls.add("pause");playWhenReady=false}
    override fun seekTo(position:Long){calls.add("seek:$position")}
    override fun replaceMediaItem(index:Int,item:MediaItem){check(!playWhenReady);calls.add("replace:$index")}
    override fun seekTo(index:Int,position:Long){check(!playWhenReady);calls.add("seek:$index:$position")}
}
fun main(){
    var labelCases=0
    for(n in listOf(0,1,2,300))for(state in 1..4)for(playing in listOf(false,true))for(error in listOf(null,Any())){
        val p=Fake(n,if(n>0)0 else -1,state,playing,error)
        val showsPause=PlaybackRecovery.showsPause(p)
        val expected=n>0&&playing&&state!=Player.STATE_ENDED&&error==null
        check(showsPause==expected)
        PlaybackRecovery.toggle(p)
        check(showsPause==p.calls.contains("pause"))
        if(n==0)check(p.calls.isEmpty())else if(!showsPause)check(p.calls.last()=="play")
        labelCases++
    }
    println("PASS: $labelCases play/pause label and action states")
    val first=Fake(3,0,Player.STATE_IDLE,true,Any())
    PlaybackRecovery.adjacent(first,true)
    check(first.calls==listOf("select:1","prepare")&&first.playbackState==Player.STATE_READY&&first.playWhenReady){"Failed decoder not recovered: ${first.calls}"}
    var count=0
    for(n in 1..20)for(i in 0 until n)for(state in 1..4)for(playing in listOf(false,true))for(next in listOf(false,true))for(exact in listOf(false,true)){
        val p=Fake(n,i,state,playing,if(state==Player.STATE_IDLE)Any()else null)
        val j=if(next)i+1 else i-1
        val valid=j in 0 until n
        val result=PlaybackRecovery.adjacent(p,next,exact)
        val expected=if(exact||state==Player.STATE_IDLE){if(valid)listOf("select:$j")+(if(state==Player.STATE_IDLE)listOf("prepare")else emptyList())else emptyList()}else listOf(if(next)"next" else "previous")
        check(p.calls==expected);check(p.playWhenReady==playing);check(result==(if(exact||state==Player.STATE_IDLE)valid else true));count++
    }
    val empty=Fake(0,-1,Player.STATE_IDLE,false,null)
    check(!PlaybackRecovery.adjacent(empty,true));check(!PlaybackRecovery.select(empty,0,true));PlaybackRecovery.toggle(empty);check(empty.calls.isEmpty())
    val direct=Fake(4,1,Player.STATE_IDLE,false,Any());check(PlaybackRecovery.select(direct,3,true));check(direct.calls==listOf("select:3","prepare","play"));check(direct.playWhenReady)
    val failed=Fake(2,0,Player.STATE_IDLE,true,Any());PlaybackRecovery.toggle(failed);check(failed.calls==listOf("prepare","play"))
    val ended=Fake(2,1,Player.STATE_ENDED,true,null);PlaybackRecovery.toggle(ended);check(ended.calls==listOf("seek:0","play"))
    val active=Fake(2,0,Player.STATE_READY,true,null);PlaybackRecovery.toggle(active);check(active.calls==listOf("pause"))
    check(PlaybackRecovery.errorText(3001)=="Не удалось прочитать аудиофайл");check(PlaybackRecovery.errorText(3003)=="Формат файла не поддерживается")
    val errors=mapOf(2005 to "Аудиофайл не найден",2006 to "Нет доступа к аудиофайлу",2001 to "Нет соединения с источником аудио",2002 to "Источник аудио не ответил вовремя",2007 to "Незащищённое HTTP-соединение запрещено",2008 to "Позиция чтения вне файла",3001 to "Не удалось прочитать аудиофайл",3003 to "Формат файла не поддерживается",4003 to "Не удалось декодировать звук",-999 to "Не удалось воспроизвести песню")
    for((code,expected) in errors)check(PlaybackRecovery.errorText(code)==expected){"Incorrect playback diagnosis: $code"}
    var versions=0
    for(n in 0..10)for(i in -1..n)for(j in -1..n)for(playing in listOf(false,true))for(target in listOf(-1L,0L,1200L,100000L,Long.MAX_VALUE)){
        val p=Fake(n,i,Player.STATE_READY,playing,null)
        val valid=j in 0 until n&&i==j
        check(PlaybackRecovery.replaceVersion(p,j,MediaItem("b"),target)==valid)
        check(p.playWhenReady==playing)
        val expected=if(valid)(if(playing)listOf("pause")else emptyList())+listOf("replace:$j","seek:$j:${target.coerceAtLeast(0)}","prepare")+(if(playing)listOf("play")else emptyList())else emptyList()
        check(p.calls==expected);versions++
    }
    println("PASS: $versions version replacement states")
    println("PASS: $count navigation states; no autoplay of paused queue, no retries at invalid boundary, explicit play and error retry")
}
