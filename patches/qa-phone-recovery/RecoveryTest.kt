package app.remix.player

import androidx.media3.common.Player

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
}
fun main(){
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
    println("PASS: $count navigation states; no autoplay of paused queue, no retries at invalid boundary, explicit play and error retry")
}
