package app.remix.player

import java.io.IOException

fun main(){
    fun result(s:String)=ExtraLyrics.lookup("T.A.T.U.","Nas ne dogonyat"){s}
    val u=ExtraLyrics.url("A / Б","C + D").toString()
    check(u=="https://api.lyrics.ovh/v1/A%20%2F%20%D0%91/C%20%2B%20D"){u}
    check(result("{\"lyrics\":\"hello world\"}")=="hello world")
    check(result("{\"lyrics\":\"   \"}")==null)
    check(result("{\"lyrics\":\"[00:01.20]words\"}")==null)
    check(result("{\"lyrics\":\"Words [00:01]lyrics\"}")==null)
    check(result("{\"lyrics\":null}")==null)
    check(ExtraLyrics.lookup("A","B"){null}==null)
    val calls=mutableListOf<String>()
    val forms=listOf("Tatu" to "Nas ne dogonyat","Тату" to "Нас не догонят","ignored" to "third")
    check(ExtraLyrics.lookupFirst(forms){url->calls.add(url.toString());if(calls.size==1)null else "{\"lyrics\":\"alternate\"}"}=="alternate")
    check(calls.size==2&&calls[1].contains("%D0%9D"))
    calls.clear();check(ExtraLyrics.lookupFirst(forms){url->calls.add(url.toString());"{\"lyrics\":\"first\"}"}=="first");check(calls.size==1)
    calls.clear();check(ExtraLyrics.lookupFirst(forms){url->calls.add(url.toString());null}==null);check(calls.size==2)

    try{result("x".repeat(262145));error("large response accepted")}catch(_:IOException){}
    try{ExtraLyrics.lookup("","Title"){error("must not call transport")};error("empty artist")}catch(_:IllegalArgumentException){}
    Thread.currentThread().interrupt()
    try{ExtraLyrics.lookup("A","B"){error("cancelled request started")};error("cancel missing")}catch(_:InterruptedException){}finally{Thread.interrupted()}
    println("PASS: alternate source path encoding, review payload bounds, failures and cancellation")
}
