package app.remix.player
import kotlin.random.Random
fun main(){
    fun fixture(seq:List<Int>,v:Int=12)=Array(seq.size){i->FloatArray(v){j->if(j==seq[i])9f else -9f}}
    val r=CtcAcousticAlignment.align(fixture(listOf(0,1,1,0,1,4,2,2,4,3,0)),listOf(intArrayOf(1,1),intArrayOf(2),intArrayOf(3)))!!
    check(r.words.map{it.start}==listOf(1,6,9)&&r.words.first().end==5)
    check(CtcAcousticAlignment.propose(fixture(listOf(0,1,4,2,4,3,0)),listOf(intArrayOf(1),intArrayOf(2),intArrayOf(3)))!=null)
    check(CtcAcousticAlignment.propose(fixture(listOf(0,1,4,2,4,3,0)),listOf(intArrayOf(3),intArrayOf(2),intArrayOf(1)))==null)
    check(CtcAcousticAlignment.align(fixture(listOf(1,1)),listOf(intArrayOf(1,1)))==null)
    check(CtcAcousticAlignment.align(arrayOf(floatArrayOf(Float.NaN,0f)),listOf(intArrayOf(1)))==null)
    val rng=Random(117)
    repeat(2000){
        val words=List(rng.nextInt(3,25)){IntArray(rng.nextInt(1,6)){rng.nextInt(5,12)}}
        val frames=mutableListOf(0);val starts=mutableListOf<Int>()
        for((i,w) in words.withIndex()){
            if(i>0)frames.add(4)
            for((j,k) in w.withIndex()){
                repeat(rng.nextInt(1,4)){frames.add(0)}
                if(j==0)starts.add(frames.size)
                repeat(rng.nextInt(1,5)){frames.add(k)}
            }
        }
        frames.add(0)
        val got=CtcAcousticAlignment.align(fixture(frames),words)?:error("Missing path")
        check(got.words.map{it.start}==starts&&got.support>.99)
    }
    println("PASS: 2000 CTC acoustic paths, repeated tokens, rejection of wrong reference, invalid inputs")
}
