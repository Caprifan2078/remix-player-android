package app.remix.player
import kotlin.random.Random
fun main(){
    val r=Random(1742)
    data class Run(val result:List<String>?,val failure:String?,val requests:List<String>,val progress:List<Int>)
    repeat(2000){i->
        val lines=List(r.nextInt(1,30)){j->when(r.nextInt(5)){0->"";1->"  ";else->"$i/$j "+"слово ".repeat(r.nextInt(1,95)).trim()}}
        fun run(old:Boolean):Run{
            val requests=mutableListOf<String>();val progress=mutableListOf<Int>()
            val request:(String)->String={s->requests.add(s);when(i%4){0->s;1->if(s.contains('\n'))"combined" else s.uppercase();2->s.replace("\n","\r\n");else->if(s.contains('\n'))"" else " "}}
            val result=runCatching{if(old)OriginalContextualLyricLines.translate(lines,request){progress.add(it)}else ContextualLyricLines.translate(lines,request){progress.add(it)}}
            return Run(result.getOrNull(),result.exceptionOrNull()?.javaClass?.name,requests,progress)
        }
        check(run(true)==run(false)){"normal-line behavior changed at case $i"}
    }
    val huge="🎵".repeat(250000);var n=0
    val result=ContextualLyricLines.translate(listOf(huge),{s->check(s.length<=600);n++;s})
    check(result.single()==huge)
    println("PASS 2000 exact baseline comparisons; 500000 UTF-16 units in $n bounded requests")
}
