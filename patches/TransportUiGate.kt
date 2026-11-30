package app.remix.player

/** Main-thread owner. Stable playback frames need no icon-state allocations. */
internal class TransportUiGate {
    private var initialized=false
    private var playing=false
    private var shuffle=false
    private var repeat=0
    private var background=0
    private var accent=0
    private var muted=0
    fun reset(){initialized=false}
    fun changed(playing:Boolean,shuffle:Boolean,repeat:Int,background:Int,accent:Int,muted:Int):Boolean{
        if(initialized&&this.playing==playing&&this.shuffle==shuffle&&this.repeat==repeat&&this.background==background&&this.accent==accent&&this.muted==muted)return false
        initialized=true
        this.playing=playing;this.shuffle=shuffle;this.repeat=repeat
        this.background=background;this.accent=accent;this.muted=muted
        return true
    }
}
