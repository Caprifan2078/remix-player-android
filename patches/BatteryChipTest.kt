package app.remix.player
fun main(){
    for(left in 0..100)for(right in 0..100){
        val r=BatteryComponents.Reading(left=left,right=right,split=true)
        check(r.chipText()=="Л $left% · П $right%")
        check(r.spoken().contains("Левый: $left%; правый: $right%; кейс: нет данных"))
    }
    val both=BatteryComponents.Reading(left=93,right=93,case=44,split=true)
    check(both.chipText()=="Л 93% · П 93%\nК 44%")
    check(BatteryComponents.Reading(left=null,right=93,split=true).chipText()=="Л —% · П 93%")
    check(BatteryComponents.Reading(single=93).chipText()=="93%")
    check(BatteryComponents.Reading().spoken()=="Заряд: нет данных")
    println("PASS: 10201 L/R combinations, equal readings, known case, missing side and single battery")
}
