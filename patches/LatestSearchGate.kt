package app.remix.player

/** Main-thread ownership of asynchronous search results. The owner is the index
 * snapshot, not mutable text or a view that can be detached and recreated. */
internal class LatestSearchGate {
    class Ticket internal constructor(val owner:Any,val query:String)
    private var active:Ticket?=null
    fun begin(owner:Any,query:String)=Ticket(owner,query).also{active=it}
    fun invalidate(){active=null}
    fun finish(ticket:Ticket):Boolean {
        if(active!==ticket)return false
        active=null
        return true
    }
}
