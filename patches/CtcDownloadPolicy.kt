package app.remix.player

import java.net.URI
import java.util.Locale

/** Model CDN redirects are explicit, bounded and never accept credentials. */
internal object CtcDownloadPolicy {
    private val hosts=setOf("huggingface.co","cdn-lfs.huggingface.co","cdn-lfs.hf.co","cdn-lfs-us-1.hf.co",
        "cas-bridge.xethub.hf.co","us.aws.cdn.hf.co","us.gcp.cdn.hf.co","cdn-lfs-eu-1.hf.co",
        "transfer.xethub.hf.co","transfer.xethub-eu.hf.co")
    fun allowed(uri:URI):Boolean=uri.scheme=="https"&&uri.host?.lowercase(Locale.ROOT) in hosts&&
        uri.userInfo==null&&uri.fragment==null&&uri.port in listOf(-1,443)
    fun redirect(from:URI,location:String):URI=from.resolve(location).also{require(allowed(it)){"Недопустимый адрес модели"}}
    fun sizeAllowed(count:Long,expected:Long,cap:Long):Boolean=count in 1..cap&&(expected<0||expected==count)
}
