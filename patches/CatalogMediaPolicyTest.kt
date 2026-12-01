package app.remix.player
fun main(){
    check(CatalogMediaPolicy.audiusStream("abc123",true)=="https://api.audius.co/v1/tracks/abc123/stream")
    check(CatalogMediaPolicy.audiusStream("abc123",false)==null)
    check(CatalogMediaPolicy.audiusStream("../abc",true)==null)
    val jam="https://prod-1.storage.jamendo.com/download/track/1/mp32/"
    check(CatalogMediaPolicy.jamendo(jam)==jam)
    check(CatalogMediaPolicy.redirect("Jamendo",jam,"/next")=="https://prod-1.storage.jamendo.com/next")
    check(CatalogMediaPolicy.redirect("Jamendo",jam,"https://prod-2.storage.jamendo.com/file")== "https://prod-2.storage.jamendo.com/file")
    for(raw in listOf("http://jamendo.com/audio","https://jamendo.com.evil.example/audio","https://evil.example/jamendo.com","https://jamendo.com@evil.example/audio","https://jamendo.com:8080/a","https://jamendo.com/a#x","https://127.0.0.1/a","file:///tmp/x"))check(CatalogMediaPolicy.jamendo(raw)==null){raw}
    check(CatalogMediaPolicy.redirect("Audius","https://api.audius.co/v1/tracks/X/download","https://content.audius.co/track.mp3")!=null)
    check(CatalogMediaPolicy.redirect("Audius","https://api.audius.co/v1/tracks/X/download","https://evil.example/a")==null)
    check(CatalogMediaPolicy.redirect("direct",jam,"/next")==null)
    println("PASS: explicit stream rights, HTTPS-only provider redirects, host and credential rejection")
}
