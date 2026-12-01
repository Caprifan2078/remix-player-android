package app.remix.player
fun main(){
    fun s(b:Double,p:Double?,h:Double?,c:Double?)=RadioSimilarity.score(b,.7,p,.6,h,.5,c)
    check(s(.2,.7,.6,.5)<s(.2,.1,.05,1.9))
    check(s(.2,.7,.6,.5)<s(.2,null,null,null))
    check(s(.1,.7,.6,.5)<s(.5,.7,.6,.5))
    check(s(.2,null,null,null)==s(.2,Double.NaN,Double.POSITIVE_INFINITY,-1.0))
    val r=kotlin.random.Random(42)
    repeat(10000){val b=r.nextDouble();val a=List(3){r.nextDouble()};val z=List(3){r.nextDouble()};val x=RadioSimilarity.score(b,a[0],z[0],a[1],z[1],a[2],z[2]);val y=RadioSimilarity.score(b,z[0],a[0],z[1],a[1],z[2],a[2]);check(x in 0.0..1.0&&x==y)}
    val seed=SmartMix.Entry("seed",120.0,"C major",.2,.7,.6,.5)
    val near=seed.copy(id="near")
    val far=seed.copy(id="far",pulse=.1,brightness=.05,contrast=1.9)
    check(SmartMix.arrange(listOf(seed,far,near),"seed",true).map{it.id}==listOf("seed","near","far"))
    // Compare the optimized path to the exact previous stable selection algorithm.
    fun metric(a:SmartMix.Entry,b:SmartMix.Entry)=RadioSimilarity.score(SmartMix.distance(a,b),a.pulse,b.pulse,a.brightness,b.brightness,a.contrast,b.contrast)
    fun legacy(rows:List<SmartMix.Entry>,id:String):List<SmartMix.Entry>{
        val first=rows.firstOrNull{it.id==id&&SmartMix.measured(it)}?:return emptyList()
        val rest=rows.filter{it.id!=id&&SmartMix.measured(it)}.toMutableList()
        val out=mutableListOf(first)
        while(rest.isNotEmpty())out.add(rest.removeAt(rest.indices.minByOrNull{metric(first,rest[it])}!!))
        return out
    }
    val rng=kotlin.random.Random(56)
    for(n in listOf(20,200)){
        val rows=listOf(seed)+List(n-1){seed.copy(id="$it",bpm=50+rng.nextDouble()*170,pulse=rng.nextDouble())}
        val expected=legacy(rows,"seed")
        var count=0
        val ranked=SmartMix.rankedRadio(rows.drop(1)){count++;metric(seed,it)}
        check(count==n-1){"Repeated similarity evaluations: $count"}
        check(listOf(seed)+ranked==expected)
        check(SmartMix.arrange(rows,"seed",true)==expected)
        println("PASS: radio $n tracks, $count score evaluations")
    }
    repeat(1000){
        val rows=(listOf(seed)+List(19){i->when(i%5){
            0->seed.copy(id="$i")
            1->SmartMix.Entry("$i",Double.NaN,"bad",null)
            else->seed.copy(id="$i",bpm=50+rng.nextDouble()*170,key=listOf("C major","A minor",null,"F♯ minor")[rng.nextInt(4)],rms=rng.nextDouble(),pulse=rng.nextDouble(),brightness=if(i%2==0)null else rng.nextDouble(),contrast=rng.nextDouble()*2)
        }}).shuffled(rng)
        check(SmartMix.arrange(rows,"seed",true)==legacy(rows,"seed"))
    }
    check(SmartMix.rankedRadio(emptyList()){error("No score for empty list")}.isEmpty())
    check(SmartMix.rankedRadio(listOf(seed)){error("No score needed for singleton")}==listOf(seed))
    check(SmartMix.arrange(listOf(seed),"seed",true)==listOf(seed))
    check(SmartMix.arrange(listOf(seed),"unknown",true).isEmpty())
    println("PASS: 1000 randomized radio lists, stable ties, same results and bounded evaluation count")
    check(RadioSimilarity.score(Double.NaN,.5,.5,.5,.5,.5,.5).isFinite())
    val quiet=SmartMix.Entry("quiet",84.0,"C major",.2,.20,.30,.60)
    val energetic=SmartMix.Entry("energetic",169.0,"C major",.2,.85,.70,1.30)
    val unknown=SmartMix.Entry("unknown",null,null,null)
    check(MoodRadio.arrange(listOf(energetic,unknown,quiet),MoodRadio.Mode.RELAX).first()==quiet)
    check(MoodRadio.arrange(listOf(quiet,unknown,energetic),MoodRadio.Mode.ENERGY).first()==energetic)
    check(MoodRadio.score(unknown,MoodRadio.Mode.FOCUS)==null)
    repeat(2000){
        val entries=List(20){i->SmartMix.Entry("$i",50+rng.nextDouble()*170,null,null,rng.nextDouble(),rng.nextDouble(),rng.nextDouble()*2)}
        for(mode in MoodRadio.Mode.values()){
            val sorted=MoodRadio.arrange(entries,mode)
            check(sorted.size==entries.size&&sorted.toSet()==entries.toSet())
            check(sorted.zipWithNext().all{(a,b)->MoodRadio.score(a,mode)!!<=MoodRadio.score(b,mode)!!})
            check(sorted==MoodRadio.arrange(entries,mode))
        }
    }
    println("PASS: 8000 local scene rankings, deterministic order and unknown feature rejection")
    println("PASS: 10000 symmetric bounded radio scores, acoustic ranking and missing features")
}
