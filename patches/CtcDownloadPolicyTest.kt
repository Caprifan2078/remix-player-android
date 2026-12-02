package app.remix.player
import java.net.URI
fun main(){
    val base=URI("https://huggingface.co/org/model/resolve/rev/weights.onnx")
    check(CtcDownloadPolicy.allowed(base))
    check(CtcDownloadPolicy.redirect(base,"https://cas-bridge.xethub.hf.co/object?signature=x").host=="cas-bridge.xethub.hf.co")
    check(CtcDownloadPolicy.redirect(base,"/another/path").host=="huggingface.co")
    for(host in listOf("localhost","127.0.0.1","huggingface.co.evil.example","evil.example","cdn-lfs.hf.co.evil.example"))
        check(!CtcDownloadPolicy.allowed(URI("https://"+host+"/model")))
    for(uri in listOf("http://huggingface.co/x","https://user@huggingface.co/x","https://huggingface.co:444/x","https://huggingface.co/x#fragment","file:///tmp/x"))
        check(!CtcDownloadPolicy.allowed(URI(uri)))
    check(!CtcDownloadPolicy.sizeAllowed(0,-1,100))
    check(CtcDownloadPolicy.sizeAllowed(100,100,100))
    check(CtcDownloadPolicy.sizeAllowed(100,-1,100))
    check(!CtcDownloadPolicy.sizeAllowed(99,100,100))
    check(!CtcDownloadPolicy.sizeAllowed(101,-1,100))
    repeat(2000){i->
        check(!CtcDownloadPolicy.allowed(URI("https://huggingface.co.evil"+i+".example/model")))
        check(!CtcDownloadPolicy.sizeAllowed(101+i.toLong(),-1,100))
    }
    println("PASS: model CDN redirect allowlist, size verification, 4000 hostile URL/size cases")
}
