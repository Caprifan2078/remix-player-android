package app.remix.player

/** Main-thread handoff from passive catalogue lookup to an explicit subtitle request. */
internal class SubtitleRequestGate {
    data class Key(val uri:String,val revision:Any?,val duration:Long)
    class Ticket internal constructor(val key:Key)
    private var active:Ticket?=null
    private var requested=false
    fun begin(key:Key):Ticket {
        check(active==null)
        requested=false
        return Ticket(key).also{active=it}
    }
    fun canRequest(key:Key)=active?.key==key&&!requested
    fun isRequested(key:Key)=active?.key==key&&requested
    fun request(key:Key):Boolean {
        if(!canRequest(key))return false
        requested=true
        return true
    }
    fun finish(ticket:Ticket):Boolean {
        if(active!==ticket)return false
        val wasRequested=requested
        active=null;requested=false
        return wasRequested
    }
}
