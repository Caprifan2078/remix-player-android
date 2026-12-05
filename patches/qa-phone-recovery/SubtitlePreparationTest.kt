package app.remix.player
fun main(){
    val mib=1024L*1024L; val models=WhisperModelSpec.models;val turbo=models.single{it.id=="large-v3-turbo-q5_0"};val tiny=models.single{it.id=="tiny"}
    val before=SubtitlePreparation.describe(turbo,1473*mib,11112*mib,false,136560*mib)
    val after=SubtitlePreparation.describe(turbo,6144*mib,11112*mib,false,136560*mib)
    check("1473 из 11112" in before&&"мало свободной ОЗУ" in before&&"Установленная модель готова" !in before)
    check("6144 из 11112" in after&&"Установленная модель готова" in after)
    check("Установленная модель готова" !in SubtitlePreparation.describe(turbo,6144*mib,11112*mib,true,136560*mib))
    check("нет подходящей модели" in SubtitlePreparation.describe(null,6144*mib,11112*mib,false,0))
    check("черновое" in SubtitlePreparation.describe(tiny,1473*mib,11112*mib,false,136560*mib))
    check("Подходит" in SubtitlePreparation.describe(null,6144*mib,11112*mib,false,136560*mib))
    var count=0
    for(active in listOf(null)+models)for(ram in listOf(0L,512,1473,1536,2560,3072,4096,6144,11112))for(low in listOf(false,true))for(disk in listOf(0L,200,600,2048,136560)){
        val choice=SubtitleModelPolicy.choose(active,ram*mib,low,disk*mib)
        val s=SubtitlePreparation.describe(active,ram*mib,11112*mib,low,disk*mib)
        check(("Установленная модель готова" in s)==choice.useInstalled)
        check(("Подходит" in s)==(choice.replacement!=null))
        check("$ram из 11112" in s&&"На диске: $disk" in s)
        check("Без вашего действия ИИ не запустится" in s); count++
    }
    println("PASS: $count fresh memory/storage snapshots; 1473→6144 MiB, lowMemory, low disk, installed/draft and replacement")
}
