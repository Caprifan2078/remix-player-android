package app.remix.player
fun main(){
    val reserve=32L*1024*1024
    repeat(1000){i->val size=574041195L+i;check(!MediaFeedbackPolicy.canStage(size,size+reserve));check(MediaFeedbackPolicy.canStage(size,size+reserve+1));check(!MediaFeedbackPolicy.canStage(size,0))}
    check(!MediaFeedbackPolicy.canStage(Long.MAX_VALUE,Long.MAX_VALUE));check(!MediaFeedbackPolicy.canStage(-1,Long.MAX_VALUE))
    check(MediaFeedbackPolicy.languageCode("und")==null);check(MediaFeedbackPolicy.languageCode("zh-Latn")=="zh");check(MediaFeedbackPolicy.languageCode("RU")=="ru");check(MediaFeedbackPolicy.languageCode("???")==null)
    check(MediaFeedbackPolicy.languageSample(listOf("", "123"))=="");check(MediaFeedbackPolicy.languageSample(listOf(" hello ","hello"))=="hello")
    val lines=(1..100).map{"line $it "+"a".repeat(330)+"\uD83D\uDE00"}
    val sample=MediaFeedbackPolicy.languageSample(lines);check(sample.length<=4091);check(sample.startsWith("line 1 "));check(sample.contains("line 100 "));check(sample.lines().all{!it.last().isHighSurrogate()})
    val bytes=byteArrayOf(1,2,3);check(MediaFeedbackPolicy.artworkHash(bytes)=="039058c6f2c0cb492c533b0a4d14ef77cc0f78abccced5287d84a1a2011cfb81");check(MediaFeedbackPolicy.artworkHash(bytes)==MediaFeedbackPolicy.artworkHash(bytes.copyOf()));check(MediaFeedbackPolicy.artworkHash(bytes)!=MediaFeedbackPolicy.artworkHash(byteArrayOf(1,2,4)))
    println("PASS 3000 disk boundary checks, language normalization/sample, exact artwork identity")
}
