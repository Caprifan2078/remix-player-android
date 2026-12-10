from pathlib import Path
import subprocess, sys, tempfile
src=(Path(sys.argv[1])/'app/src/main/java/app/remix/player/MainActivity.kt').read_text()
header='for((i,t) in snapshots.withIndex().drop(rows.size))'
assert src.count(header)==1
network_line='val completed=if(report.rows.lastOrNull()?.status==LibraryLyricsPlan.Status.NETWORK)report.rows.dropLast(1) else report.rows'
assert src.count(network_line)==1
code='''
object LibraryLyricsPlan { enum class Status { OK, NETWORK }; data class Result(val status:Status) }
data class Report(val rows:List<LibraryLyricsPlan.Result>)
fun main(){
    val report=Report(listOf(LibraryLyricsPlan.Result(LibraryLyricsPlan.Status.OK),LibraryLyricsPlan.Result(LibraryLyricsPlan.Status.NETWORK)))
    NETWORK_CHECK
    check(completed.size==1 && completed[0].status==LibraryLyricsPlan.Status.OK)
    val snapshots=(0 until 351).toList()
    val requests=IntArray(351)
    fun scan(completed:List<Int>,stopBefore:Int):List<Int>{
        val rows=ArrayList(completed)
        HEADER {
            check(i==t)
            if(i==stopBefore) break
            requests[t]++
            rows.add(t)
        }
        return rows
    }
    var rows=scan(emptyList(),0);check(rows.isEmpty())
    rows=scan(rows,125);check(rows.size==125)
    rows=scan(rows,125);check(rows.size==125)
    rows=scan(rows,350);check(rows.size==350)
    rows=scan(rows,-1);check(rows==snapshots)
    check(requests.all{it==1})
    println("PASS: resumed 351 tracks without repeating completed work")
}
'''.replace('HEADER',header).replace('NETWORK_CHECK',network_line)
with tempfile.TemporaryDirectory() as d:
 f=Path(d)/'Resume.kt'; f.write_text(code)
 jar=str(Path(d)/'resume.jar')
 subprocess.run(['kotlinc',str(f),'-include-runtime','-d',jar],check=True)
 subprocess.run(['java','-jar',jar],check=True)
