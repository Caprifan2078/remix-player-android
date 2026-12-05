package app.remix.player

fun main(){
    var cases=0
    val cache=BookmarkQueueWindow()
    for(size in listOf(1,2,75,299,300,301,351,600,1000,10000)){
        val ids=List(size){"id$it"}
        for(i in ids.indices){
            val window=cache.capture(ids,size,i){ids[it]}!!
            check(window.ids.size==minOf(size,QueueSnapshot.LIMIT))
            check(window.ids[window.index]==ids[i]);check(window.ids.distinct().size==window.ids.size)
            if(size<=QueueSnapshot.LIMIT)check(window.ids==ids&&window.index==i)
            val restored=QueueSnapshot.restore(QueueSnapshot.Saved(window.ids,window.index,12345,60000,true,2)){it}!!
            check(restored.items[restored.index]==ids[i]&&restored.position==12345L&&restored.shuffle&&restored.repeat==2)
            cases++
        }
    }
    val owner=Any();var reads=0
    repeat(10000){i->val window=cache.capture(owner,300,i%300){reads++;"id$it"}!!;check(window.index==i%300)}
    check(reads==300){"Unchanged queue was repeatedly read: $reads"}
    val next=Any();val edited=cache.capture(next,300,100){reads++;"new$it"}!!
    check(edited.ids[100]=="new100"&&reads==600)
    cache.clear();check(cache.capture(next,300,100){reads++;"new$it"}!!.index==100&&reads==900)
    check(cache.capture(next,0,0){error("empty read")}==null)
    check(cache.capture(next,300,300){error("invalid read")}==null)
    println("PASS: $cases active track restore cases; 10000 checkpoints, 300 initial reads, 0 repeated reads; edit/clear/invalid")
}
