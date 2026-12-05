package app.remix.player
fun main(){
    val q="Артист Песня & remix live 2022"
    val sources=MusicPortal.sources("Песня & remix","Артист","live","2022")
    check(sources.size==9&&sources.map{it.name}.distinct().size==9)
    check(sources.all{java.net.URI(it.url).scheme=="https"})
    check(sources.filter{it.name in setOf("Bandcamp","SoundCloud","Beatport","Free Music Archive","ccMixter")}.all{java.net.URLDecoder.decode(it.url,"UTF-8").contains(q)})
    val allowed=setOf("bandcamp.com","soundcloud.com","www.beatport.com","www.jamendo.com","audius.co","freemusicarchive.org","dig.ccmixter.org","www.newgrounds.com","musopen.org")
    for(title in listOf("","a&b?#x","Русский ремикс","x".repeat(400),"https://example.invalid/path")){
        check(MusicPortal.sources(title,"","").all{java.net.URI(it.url).host in allowed&&java.net.URI(it.url).fragment==null})
    }
    println("PASS: nine official destinations, UTF-8 queries and URL injection guards")
}
