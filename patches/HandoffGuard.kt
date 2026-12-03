package app.remix.player
internal object HandoffGuard {
    enum class Action { WAIT, BLEND, RESYNC, CUT, CUT_FORWARD }
    fun decide(primary:Long,preview:Long,elapsed:Long,ready:Boolean,resynced:Boolean):Action {
        if(primary<0||preview<0||elapsed<0)return Action.CUT
        val behind=preview>primary&&preview-primary>150
        val aligned=if(preview>=primary)preview-primary<=150 else primary-preview<=150
        if(elapsed>=1800)return if(behind)Action.CUT_FORWARD else Action.CUT
        if(!ready)return Action.WAIT
        if(aligned)return Action.BLEND
        if(behind&&elapsed>=350&&!resynced)return Action.RESYNC
        return Action.WAIT
    }
}

/** Position of an already audible intro, bound to the exact outgoing/incoming pair.
 * Never extrapolate time; never reuse it after an explicit seek or queue change. */
internal class HeardIntro {
    private var from=""
    private var to=""
    private var position=0L
    fun clear(){from="";to="";position=0}
    fun note(outgoing:String,incoming:String,ms:Long,gain:Float,playing:Boolean){
        if(outgoing.isBlank()||incoming.isBlank()||outgoing==incoming){clear();return}
        if(from!=outgoing||to!=incoming){from=outgoing;to=incoming;position=0}
        if(!playing||!gain.isFinite()||gain<=.05f||ms<=0)return
        position=maxOf(position,ms)
    }
    fun take(outgoing:String,incoming:String,current:Long):Long?{
        val target=position.takeIf{from==outgoing&&to==incoming&&current>=0&&it>current&&it-current>40}
        clear()
        return target
    }
}
