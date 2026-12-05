package app.remix.player
fun main(){
    rankingEquivalence()
    fun e(id:String,title:String="Paparazzi",date:String="",version:String="",ms:Long=210000,source:String="MB",isrc:Set<String> = emptySet(),dl:Boolean=false)=DiscoveryRank.Entry(source,id,title,"Lady Gaga",ms,date,version,isrcs=isrc,downloadable=dl)
    val original=e("original",date="2008-08-19")
    val demo=e("demo","Paparazzi (demo)",date="2006",ms=209000)
    val newer=e("newer","Paparazzi (live)",date="2022-07-12",ms=180000)
    val a=e("apple",date="2008-08-19",source="Apple")
    val unrelated=DiscoveryRank.Entry("Audius","fake","Paparazzi","Other",210000,downloadable=true)
    val rows=listOf(unrelated,original,demo,newer,a)
    check(DiscoveryRank.rank("Lady Gaga Paparazzi demo 2006",rows).first()==demo)
    check(DiscoveryRank.rank("Paparazzi Lady Gaga live 2022",rows).first()==newer)
    check(DiscoveryRank.rank("Paparazzi Lady Gaga",rows).first()==original)
    check(DiscoveryRank.rank("Paparazzi",rows).size==5)
    check(DiscoveryRank.rank("Paparazzi",rows+demo).size==5)
    check(DiscoveryRank.evidence(original,a)==DiscoveryRank.Evidence.SIMILAR_METADATA)
    check(DiscoveryRank.evidence(demo,a)==DiscoveryRank.Evidence.NONE)
    check(DiscoveryRank.evidence(original,unrelated)==DiscoveryRank.Evidence.NONE)
    check(DiscoveryRank.evidence(original,a.copy(date="2022"))==DiscoveryRank.Evidence.NONE)
    check(DiscoveryRank.evidence(original,a.copy(ms=0))==DiscoveryRank.Evidence.NONE)
    check(DiscoveryRank.evidence(original.copy(isrcs=setOf("X")),a.copy(isrcs=setOf("X")))==DiscoveryRank.Evidence.SHARED_ISRC)
    check(DiscoveryRank.evidence(original.copy(isrcs=setOf("X")),a.copy(isrcs=setOf("Y")))==DiscoveryRank.Evidence.NONE)
    val ru=DiscoveryRank.Entry("MB","r","Адская колыбельная","Пошлая Молли")
    check(DiscoveryRank.rank("пошлая молли адская колыбельная",rows+ru).first()==ru)
    repeat(1000){n->
        val r=rows.shuffled(kotlin.random.Random(n))
        check(DiscoveryRank.rank("Lady Gaga Paparazzi demo 2006",r).first()==demo)
        check(DiscoveryRank.rank("Lady Gaga Paparazzi 2022 live",r).first()==newer)
        check(DiscoveryRank.rank("Paparazzi",r).count{it.downloadable}==1)
    }
    println("PASS: versions, years, identity, cross-source metadata vs ISRC, separate download rights, Cyrillic and 1000 shuffled results")
}

private fun rankingEquivalence(){
    val rng=kotlin.random.Random(141)
    val words=listOf("Paparazzi","Live","2006","Песня","Ёлка","ремикс","Kino","Ｃｌｕｂ","Á","artist","BPM","nightcore","2022","...","","demo","radio","音楽")
    fun phrase()=List(rng.nextInt(0,6)){words.random(rng)}.joinToString(" ")
    repeat(2000){
        val q=phrase()
        val rows=List(rng.nextInt(0,80)){i->DiscoveryRank.Entry(if(i%2==0)"MB" else "Apple","${i%17}",phrase(),phrase(),date=phrase(),edition=phrase(),album=phrase())}
        val expected=rows.distinctBy{it.source to it.id}.sortedByDescending{DiscoveryRank.score(q,it)}
        check(DiscoveryRank.rank(q,rows)==expected)
    }
    try{
        Thread.currentThread().interrupt()
        check(runCatching{DiscoveryRank.rank("song",emptyList())}.exceptionOrNull() is InterruptedException)
    }finally{Thread.interrupted()}
    println("PASS: 2000 ranking/score consistency cases, stable deduplication and cancellation")
}
