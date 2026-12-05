package app.remix.player

fun main(){
    val models=WhisperModelSpec.models
    val medium=models.single{it.id=="medium-q5_0"}
    val turbo=models.single{it.id=="large-v3-turbo-q5_0"}
    check(medium in WhisperModelSpec.musicOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE)){"Medium is excluded from explicit Turbo comparison"}
    val mib=1024L*1024L
    val order=listOf("large-v3-turbo-q5_0","medium-q5_0","large-v3-q5_0","small","small-q5_1")
    var count=0
    for(current in models){
        val rams=(listOf(0L,Long.MAX_VALUE)+models.flatMap{listOf(it.minFreeRam-1,it.minFreeRam,it.minFreeRam+1)}).distinct()
        val disks=(listOf(0L,Long.MAX_VALUE)+models.flatMap{listOf(it.size+32*mib-1,it.size+32*mib,it.size+32*mib+1)}).distinct()
        for(ram in rams)for(disk in disks)for(low in listOf(false,true)){
            val expected=order.map{key->models.single{it.id==key}}.filter{!low&&it.id!=current.id&&ram>=it.minFreeRam&&disk>it.size+32*mib}
            val actual=WhisperModelSpec.musicOptions(current,ram,low,disk)
            check(actual==expected){"${current.id}: RAM=$ram disk=$disk low=$low $actual != $expected"}
            check(actual.none{it.weakRussian||it.id==current.id})
            count++
        }
    }
    val unknown=turbo.copy(id="unknown")
    check(WhisperModelSpec.musicOptions(unknown,Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())
    // Existing automatic recommendation policy must not change.
    check(WhisperModelSpec.recommendRussian(Long.MAX_VALUE,false,Long.MAX_VALUE,null)==turbo)
    check(WhisperModelSpec.qualityOptions(turbo,Long.MAX_VALUE,false,Long.MAX_VALUE).isEmpty())
    println("PASS: $count explicit-comparison resource boundaries; temporary model candidates include smaller eligible alternatives")
}
