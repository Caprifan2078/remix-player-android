package app.remix.player
internal object HandoffGuard {
    enum class Action { WAIT, BLEND, RESYNC, CUT, CUT_FORWARD }
    fun decide(primary:Long,preview:Long,elapsed:Long,primaryPlaying:Boolean,previewPlaying:Boolean,resynced:Boolean):Action {
        if(primary<0||preview<0||elapsed<0)return Action.CUT
        val behind=preview>primary&&preview-primary>150
        val aligned=if(preview>=primary)preview-primary<=150 else primary-preview<=150
        // A ready but stopped preview cannot carry the handoff while the primary is muted.
        if(elapsed>=1800 || (primaryPlaying && !previewPlaying))return if(behind)Action.CUT_FORWARD else Action.CUT
        if(!primaryPlaying||!previewPlaying)return Action.WAIT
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
    /** Non-consuming correction during a handoff. Decoder position alone is
     * not evidence of audible playback: buffering, seeks and mute can advance it.
     * Retain ownership until completion or explicit invalidation. */
    fun forwardTarget(outgoing:String,incoming:String,current:Long,decoder:Long):Long?{
        if(from!=outgoing||to!=incoming||current<0||decoder<0)return null
        val target=minOf(position,decoder)
        return target.takeIf{it>current&&it-current>40}
    }
    fun take(outgoing:String,incoming:String,current:Long):Long?{
        val target=forwardTarget(outgoing,incoming,current,Long.MAX_VALUE)
        clear()
        return target
    }
}
