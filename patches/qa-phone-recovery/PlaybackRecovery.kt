package app.remix.player

import androidx.media3.common.Player
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi

/** Explicit navigation can leave a failed decoder in STATE_IDLE. Prepare only
 * after selecting a valid queue entry, without silently starting paused music. */
@UnstableApi
internal object PlaybackRecovery {
    fun select(player:Player,index:Int,autoplay:Boolean=false):Boolean {
        if(index !in 0 until player.mediaItemCount)return false
        val idle=player.playbackState==Player.STATE_IDLE
        player.seekToDefaultPosition(index)
        if(idle)player.prepare()
        if(autoplay)player.play()
        return true
    }
    fun adjacent(player:Player,forward:Boolean,mediaItemOnly:Boolean=false):Boolean {
        if(player.mediaItemCount==0)return false
        if(mediaItemOnly||player.playbackState==Player.STATE_IDLE){
            val index=if(forward)player.nextMediaItemIndex else player.previousMediaItemIndex
            if(index==player.currentMediaItemIndex)return false
            return select(player,index)
        }
        if(forward)player.seekToNext()else player.seekToPrevious()
        return true
    }
    /** The UI and the transport must agree even after an error or end of queue. */
    fun showsPause(player:Player):Boolean = player.mediaItemCount>0&&player.playWhenReady&&player.playbackState!=Player.STATE_ENDED&&player.playerError==null
    fun toggle(player:Player){
        if(player.mediaItemCount==0)return
        if(showsPause(player))player.pause()
        else{
            if(player.playbackState==Player.STATE_ENDED)player.seekTo(0)
            if(player.playbackState==Player.STATE_IDLE)player.prepare()
            player.play()
        }
    }
    /** Replace the active version with the play intent suspended until its mapped seek. */
    fun replaceVersion(player:Player,index:Int,item:MediaItem,target:Long):Boolean {
        if(index !in 0 until player.mediaItemCount||player.currentMediaItemIndex!=index)return false
        val playing=player.playWhenReady
        if(playing)player.pause()
        player.replaceMediaItem(index,item)
        player.seekTo(index,target.coerceAtLeast(0))
        player.prepare()
        if(playing)player.play()
        return true
    }
    fun errorText(code:Int):String=when(code){
        3001,3002->"Не удалось прочитать аудиофайл"
        3003,3004->"Формат файла не поддерживается"
        2005->"Аудиофайл не найден"
        2006->"Нет доступа к аудиофайлу"
        2001->"Нет соединения с источником аудио"
        2002->"Источник аудио не ответил вовремя"
        2007->"Незащищённое HTTP-соединение запрещено"
        2008->"Позиция чтения вне файла"
        2000,2003,2004->"Не удалось открыть аудиофайл"
        4001,4002,4003,4004,4005,4006->"Не удалось декодировать звук"
        else->"Не удалось воспроизвести песню"
    }
}
