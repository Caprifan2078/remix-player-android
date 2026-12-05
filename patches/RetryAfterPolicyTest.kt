package app.remix.player

fun main(){
    val now=1700000000000L
    fun delay(raw:String?,attempt:Int=0)=ModelTransferRetry.delay(ModelTransferRetry.HttpFailure(429,raw),attempt,now)
    check(delay(null)==2000L)
    check(delay("0")==2000L)
    check(delay("1",1)==5000L)
    check(delay("7")==7000L)
    check(delay("30")==30000L)
    check(delay("31")==null)
    check(delay("9999999999999999999999")==null)
    check(delay("-1")==null)
    check(delay("invalid")==null)
    val date=java.time.format.DateTimeFormatter.RFC_1123_DATE_TIME.format(java.time.Instant.ofEpochMilli(now+9000).atZone(java.time.ZoneOffset.UTC))
    check(delay(date)==9000L)
    val pauses=mutableListOf<Long>();var calls=0
    check(ModelTransferRetry.run(pause={pauses.add(it)}){if(++calls==1)throw ModelTransferRetry.HttpFailure(503,"9");"ok"}=="ok")
    check(pauses==listOf(9000L)&&calls==2)
    calls=0
    try{ModelTransferRetry.run(pause={error("must not sleep")}){calls++;throw ModelTransferRetry.HttpFailure(429,"120")};error("expected failure")}catch(e:ModelTransferRetry.HttpFailure){check(e.code==429)}
    check(calls==1)
    calls=0
    try{ModelTransferRetry.run(pause={error("must not sleep")}){calls++;throw ModelTransferRetry.HttpFailure(403,"1")};error("expected failure")}catch(e:ModelTransferRetry.HttpFailure){check(e.code==403)}
    check(calls==1)
    println("PASS Retry-After policy: delta, date, limits, real retry and terminal errors")
}
