package app.remix.player

/** Stage-specific progress. A completed transfer is not a verified/activated model. */
internal object WorkProgress {
    enum class DownloadStage { CONNECT, TRANSFER, VERIFY, VERIFIED, RETRY }
    private val marker=Regex("(?<![0-9-])([0-9]{1,3})%")
    fun percent(message:String):Int?=marker.findAll(message).lastOrNull()?.groupValues?.get(1)?.toIntOrNull()?.takeIf{it in 0..100}
    private fun mb(bytes:Long):String=java.lang.String.format(java.util.Locale.ROOT,"%.1f",bytes.coerceAtLeast(0)/1_000_000.0)
    private fun clock(ms:Long):String=java.lang.String.format(java.util.Locale.ROOT,"%d:%02d",ms/60000,ms/1000%60)
    fun ratio(done:Long,total:Long):Int?=if(total<=0||done<0)null else (done.coerceAtMost(total).toDouble()/total*100).toInt().coerceIn(0,100)
    fun download(id:String,received:Long,total:Long,stage:DownloadStage):String {
        val amount="${mb(received.coerceIn(0,total.coerceAtLeast(0)))}/${mb(total)} МБ"
        return when(stage){
            DownloadStage.RETRY->"Whisper $id · временный сбой сети · повторное подключение"
            DownloadStage.CONNECT->"Whisper $id · подключение · 0/${mb(total)} МБ"
            DownloadStage.TRANSFER->"Whisper $id · $amount · ${ratio(received,total)?.coerceAtMost(99)?:0}%"
            DownloadStage.VERIFY->"Whisper $id · $amount · проверка SHA-256"
            DownloadStage.VERIFIED->"Whisper $id · $amount · файл проверен"
        }
    }
    fun transcription(id:String,doneMs:Long,totalMs:Long):String {
        val p=ratio(doneMs,totalMs)?:return "Whisper $id · распознавание"
        return "Whisper $id · ${clock(doneMs.coerceAtMost(totalMs))}/${clock(totalMs)} · $p%"
    }
}
