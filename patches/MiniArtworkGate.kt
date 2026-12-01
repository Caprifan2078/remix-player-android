package app.remix.player

/** Main-thread owner. At most one artwork decode is outstanding; only current artwork may be displayed. */
internal class MiniArtworkGate {
    var key:String?=null; private set
    var resolved=false; private set
    private var active:String?=null
    fun select(next:String?):Boolean {
        if(key==next)return false
        key=next;resolved=false;return true
    }
    fun resolve(id:String):Boolean {
        if(key!=id)return false
        resolved=true;return true
    }
    fun start(id:String):Boolean {
        if(key!=id||resolved||active!=null)return false
        active=id;return true
    }
    fun finish(id:String):Boolean {
        if(active!=id)return false
        active=null;return true
    }
}
