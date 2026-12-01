package app.remix.player
fun main(){
    check(MusicPortal.year("2006")=="2006")
    check(MusicPortal.year("2022-01-03")=="2022")
    check(MusicPortal.year("20261")=="")
    check(MusicPortal.version("Paparazzi (demo)","")=="Демоверсия")
    check(MusicPortal.version("Paparazzi (2022 live)","")=="Концертная запись")
    check(MusicPortal.version("Paparazzi","")=="Версия не указана")
    check(MusicPortal.version("Paparazzi","club mix 2008")=="club mix 2008")
    check(MusicPortal.detail("Песня (remix)","","2022-07-12")=="2022 · Ремикс")
    val sources=MusicPortal.sources("Песня & remix","Артист","live","2022")
    check(sources.size==5)
    check(sources.all{java.net.URI(it.url).scheme=="https"})
    check(sources.take(3).all{java.net.URLDecoder.decode(it.url,"UTF-8").contains("Артист Песня & remix live 2022")})
    check(MusicPortal.sources("","","","").all{it.url.startsWith("https://")})
    println("PASS: honest edition/year labels, UTF-8 portal queries and official HTTPS destinations")
}
