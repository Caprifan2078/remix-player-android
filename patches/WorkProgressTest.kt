package app.remix.player
fun main(){
    val stage=WorkProgress.DownloadStage.TRANSFER
    check(WorkProgress.percent(WorkProgress.download("tiny",500000,1000000,stage))==50)
    check(WorkProgress.download("tiny",500000,1000000,stage).contains("0.5/1.0"))
    check(WorkProgress.percent(WorkProgress.download("tiny",1000000,1000000,stage))==99)
    check(WorkProgress.percent(WorkProgress.download("tiny",1000000,1000000,WorkProgress.DownloadStage.VERIFY))==null)
    check(WorkProgress.percent(WorkProgress.download("tiny",0,1000000,WorkProgress.DownloadStage.CONNECT))==null)
    for(stage in listOf(WorkProgress.DownloadStage.RETRY,WorkProgress.DownloadStage.CONNECT)){
        val message=WorkProgress.download("tiny",500000,1000000,stage)
        check(message.contains("0.5/1.0")&&WorkProgress.percent(message)==null)
    }
    check(WorkProgress.percent(WorkProgress.transcription("base",25000,180000))==13)
    check(WorkProgress.transcription("base",25000,180000).contains("0:25/3:00"))
    check(WorkProgress.percent(WorkProgress.transcription("base",180001,180000))==100)
    check(WorkProgress.percent("invalid 1234%")==null&&WorkProgress.percent("-1%")==null&&WorkProgress.percent("101%")==null)
    repeat(100_000){i->val total=1L+i*100000L;val done=total/2;val p=WorkProgress.ratio(done,total)!!;check(p in 0..50);check(WorkProgress.ratio(total,total)==100)}
    println("PASS: stage-aware transfer/inference status, actual duration, 100000 progress ratios")
}
