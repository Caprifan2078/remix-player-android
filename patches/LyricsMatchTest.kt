package app.remix.player
fun main(){
    val mixedArtist=LyricsMatch.alternateProviderQuery(LyricsMatch.Query("All About Us","Тату"))!!
    check(mixedArtist.title=="All About Us" && mixedArtist.artist=="t.A.T.u."){mixedArtist}
    val mixedTitle=LyricsMatch.alternateProviderQuery(LyricsMatch.Query("Нас не догонят","t.A.T.u."))!!
    check(mixedTitle.title=="nas ne dogonyat" && mixedTitle.artist=="t.A.T.u."){mixedTitle}
    val bothLatin=LyricsMatch.alternateProviderQuery(LyricsMatch.Query("Nas ne dogonyat","Tatu"))!!
    check(bothLatin.title=="нас не догонят" && bothLatin.artist=="Тату"){bothLatin}
    for(dash in listOf("-","–","—")){
        val strict=LyricsMatch.query("Тату"+dash+"Нас не догонят","Тату")
        check(strict.title=="Тату"+dash+"Нас не догонят")
        check(LyricsMatch.discoveryQuery(strict)==LyricsMatch.Query("Нас не догонят","Тату"))
        check(LyricsMatch.choose(strict,200,listOf(LyricsMatch.Candidate("Нас не догонят","Тату",200,true)))==null)
        check(LyricsMatch.query("Тату"+dash,"Тату").title==("Тату"+dash).trim(' ','-','_'))
        check(LyricsMatch.query("Тату"+dash+"Нас не догонят","").artist.isBlank())
    }
    check(LyricsMatch.query("Metallica-One","Metallica Tribute").title=="Metallica-One")
    videoRegression147()
    artistAliasIndexRegression()
    bilingualOriginalDiscovery()
    fun r(title:String,artist:String,sec:Long=200,synced:Boolean=true)=LyricsMatch.Candidate(title,artist,sec,synced)
    val q=LyricsMatch.query("t.A.T.u. - Нас не догонят [muzfone.com].mp3","Неизвестный исполнитель")
    check(q.title=="Нас не догонят"&&q.artist=="t.A.T.u."){q}
    check(LyricsMatch.query("-- Song_www_lightaudio_ru.mp3","Unknown artist").title=="Song")
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u."),r("Нас не догонят","Другой артист")))==0)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят (remix)","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",220)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",200,false)))==null)
    val unknown=LyricsMatch.Query("Нас не догонят","")
    check(LyricsMatch.choose(unknown,200,listOf(r("Нас не догонят","t.A.T.u."),r("Нас не догонят","Другой артист")))==null)
    check(LyricsMatch.choose(unknown,null,listOf(r("Нас не догонят","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","t.A.T.u.",199),r("Нас не догонят","t.A.T.u.",201)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату")))==0){"Russian artist alias not found"}
    check(LyricsMatch.choose(LyricsMatch.Query("Nas ne dogonyat","Tatu"),200,listOf(r("Нас не догонят","Тату")))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Нас не догонят","Тату"),200,listOf(r("Nas ne dogonyat","t.A.T.u.")))==0)
    check(LyricsMatch.choose(q,200,listOf(r("Not Gonna Get Us","t.A.T.u.")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят (remix)","Тату")))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",220)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",200,false)))==null)
    check(LyricsMatch.choose(q,200,listOf(r("Нас не догонят","Тату",199),r("Нас не догонят","t.A.T.u.",201)))==null)
    check(LyricsMatch.choose(LyricsMatch.Query("Нас не догонят",""),200,listOf(r("Nas ne dogonyat","Tatu")))==null)
    check(LyricsMatch.choose(q,null,listOf(r("Nas ne dogonyat","Тату")))==null)
    check(LyricsMatch.choose(LyricsMatch.Query("Bohemian Rhapsody","Queen"),355,listOf(r("Bohemian Rhapsody","Queen",355)))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Кукушка","Кино"),200,listOf(r("Kukushka","Kino")))==0)
    check(LyricsMatch.choose(LyricsMatch.Query("Кукушка","Кино"),200,listOf(r("Kukushka","Другой")))==null)
    check(LyricsMatch.variants(q).any{it.title=="nas ne dogonyat"})
    check(LyricsMatch.variants(LyricsMatch.Query("Nas ne dogonyat","Tatu")).any{it.title=="нас не догонят"&&it.artist=="Тату"})
    check(LyricsMatch.variants(q).size<=4)
    fun decoded(paths:List<String>)=paths.map{java.net.URLDecoder.decode(it,"UTF-8")}
    val mistyped=LyricsMatch.Query("yfc yt ljujyzn","Тату")
    val manual=decoded(LyricsMatch.discoveryPaths(mistyped,true))
    check(manual.any{it.contains("track_name=нас не догонят")&&it.contains("artist_name=Тату")}){manual}
    check(decoded(LyricsMatch.discoveryPaths(mistyped)).none{it.contains("нас не догонят")})
    check(LyricsMatch.choose(mistyped,200,listOf(r("Нас не догонят","Тату")))==null)
    val remix=LyricsMatch.Query("Песня (remix)","Автор")
    for(qry in listOf(mistyped,remix,q,LyricsMatch.Query("yfc yt ljujyzn",""))){
        for(mode in listOf(false,true)){
            val paths=LyricsMatch.discoveryPaths(qry,mode)
            check(paths.size<=6&&paths.size==paths.distinct().size)
            check(paths.first().startsWith("search?track_name="))
        }
    }
    val remixPaths=decoded(LyricsMatch.discoveryPaths(remix,true))
    check(remixPaths.contains("search?q=Автор Песня (remix)")&&remixPaths.contains("search?q=Автор Песня"))
    println("PASS: manual keyboard-layout discovery, bounded queries, original/remix fallback and strict automatic identity")
    fun timing(seconds:Long,ms:Long,synced:Boolean=true,known:Double?=null)=LyricsMatch.timingAdvice(seconds,ms,synced,known)
    check(timing(200,200000).kind==LyricsMatch.TimingKind.SAME_LENGTH)
    check(timing(200,199200).kind==LyricsMatch.TimingKind.SAME_LENGTH)
    val slightlyFast=timing(200,197000)
    check(slightlyFast.kind==LyricsMatch.TimingKind.POSSIBLE_SPEED&&slightlyFast.ratio!!>1.0)
    val slightlySlow=timing(200,203000)
    check(slightlySlow.kind==LyricsMatch.TimingKind.POSSIBLE_SPEED&&slightlySlow.ratio!!<1.0)
    val knownFast=timing(200,160000,known=1.25)
    check(knownFast.kind==LyricsMatch.TimingKind.KNOWN_SPEED&&knownFast.ratio==1.25)
    check(timing(200,160000,known=1.5).kind==LyricsMatch.TimingKind.POSSIBLE_SPEED)
    check(timing(200,160000,known=Double.NaN).kind==LyricsMatch.TimingKind.POSSIBLE_SPEED)
    check(timing(200,0).kind==LyricsMatch.TimingKind.UNKNOWN)
    check(timing(200,20000).kind==LyricsMatch.TimingKind.UNKNOWN)
    check(timing(200,200000,false).kind==LyricsMatch.TimingKind.PLAIN)
    val ranked=listOf(r("Нас не догонят","Другой артист",200),r("Нас не догонят","Тату",200,false),r("Nas ne dogonyat","Tatu",210),r("Нас не догонят","Тату",200),r("Нас не догонят","Тату",250))
    check(LyricsMatch.manualOrder(q,200000,null,ranked)==listOf(3,2,4,1,0))
    check(LyricsMatch.manualOrder(q,160000,1.25,ranked).first()==3)
    check(LyricsMatch.manualOrder(q,200000,null,emptyList()).isEmpty())
    check(LyricsMatch.choose(q,197,listOf(r("Нас не догонят","Тату",200)))==0) // Existing strict auto policy unchanged.
    check(LyricsMatch.choose(q,196,listOf(r("Нас не догонят","Тату",200)))==null)
    println("PASS: manual lyric ranking, slight speed changes, known ratio, invalid duration and unchanged strict auto matching")
    val demo=LyricsMatch.Query("Paparazzi","Lady Gaga")
    check(!LyricsMatch.manualStop(demo,210,listOf(r("Paparazzi","Lady Gaga",185))))
    check(!LyricsMatch.manualStop(demo,null,listOf(r("Paparazzi","Lady Gaga",210))))
    check(!LyricsMatch.manualStop(demo,210,listOf(r("Paparazzi","Lady Gaga",210,false))))
    check(!LyricsMatch.manualStop(demo,210,listOf(r("Paparazzi","Lady Gaga",209),r("Paparazzi","Lady Gaga",211))))
    check(LyricsMatch.manualStop(demo,210,listOf(r("Paparazzi","Lady Gaga",185),r("Paparazzi","Lady Gaga",210))))
    check(!LyricsMatch.manualStop(demo.copy(artist=""),210,listOf(r("Paparazzi","Lady Gaga",210))))
    println("PASS: manual search does not terminate on a wrong-duration, plain, anonymous or ambiguous match")
    val named=LyricsMatch.query("Пошлая Молли - Нон стоп(K3MP3R remix)","Неизвестный исполнитель")
    check(named.artist=="Пошлая Молли"&&named.title=="Нон стоп(K3MP3R remix)")
    check(LyricsMatch.originalQuery(named).title=="Нон стоп")
    check(LyricsMatch.query("Пошлая Молли - Нон стоп(K3MP3R remix)","Пошлая Молли")==named)
    check(LyricsMatch.originalQuery(LyricsMatch.Query("Song (Part II)","Artist")).title=="Song (Part II)")
    val namedPaths=decoded(LyricsMatch.discoveryPaths(named,true))
    check(namedPaths.any{it=="search?track_name=Нон стоп&artist_name=Пошлая Молли"})
    val versions=listOf(r("Нон стоп","Пошлая Молли",167),r("Нон стоп (K3MP3R remix)","Пошлая Молли",167),r("Нон стоп (K3MP3R remix)","Другой артист",167),r("Нон стоп (K3MP3R remix)","Пошлая Молли",213))
    check(LyricsMatch.manualOrder(named,167000,null,versions).first()==1)
    check(LyricsMatch.choose(named,167,versions)==1)
    check(LyricsMatch.choose(named,167,listOf(versions.first()))==null)
    check(LyricsMatch.choose(named,167,listOf(versions.last()))==null)
    check(LyricsMatch.originalTextCandidate(named,versions)==0)
    check(LyricsMatch.originalTextCandidate(named,listOf(versions[1],versions[2]))==null)
    check(LyricsMatch.originalTextCandidate(named,listOf(versions[0],versions[0].copy(seconds=190)))==null)
    val duplicate=listOf(versions[0],versions[0].copy(seconds=190))
    val reference="Мы снова вместе слышим музыку"
    check(LyricsMatch.referenceLanguage(listOf(reference))=="ru")
    check(LyricsMatch.referenceLanguage(listOf("We hear music tonight"))=="auto")
    check(LyricsMatch.referenceLanguage(listOf("Я люблю музыку", "We hear music tonight"))=="auto")
    check(LyricsMatch.referenceLanguage(listOf("Да"))=="auto")
    check(LyricsMatch.referenceLanguage(listOf("1234 !!!"))=="auto")
    check(LyricsMatch.consensusReference(named,duplicate,listOf(reference,"МЫ СНОВА, вместе слышим музыку!"))==reference)
    check(LyricsMatch.consensusReference(named,duplicate,listOf(reference,"Мы снова вместе слышим тишину"))==null)
    check(LyricsMatch.consensusReference(named,duplicate,listOf(reference,null))==null)
    check(LyricsMatch.consensusReference(named.copy(artist=""),duplicate,listOf(reference,reference))==null)
    check(LyricsMatch.consensusReference(named,listOf(versions[1],versions[2]),listOf(reference,reference))==null)
    check(LyricsMatch.consensusReference(named,listOf(versions[0]),listOf("один два"))==null)
    repeat(2000){n->
        val releases=listOf(versions[0].copy(seconds=100L+n),versions[0].copy(seconds=200L+n))
        check(LyricsMatch.consensusReference(named,releases,listOf(reference,reference))==reference)
        check(LyricsMatch.consensusReference(named,releases,listOf(reference,reference+" другое"))==null)
    }
    check(LyricsMatch.originalTextCandidate(named.copy(artist=""),versions)==null)
    check(LyricsMatch.originalTextCandidate(named,listOf(r("Нон стоп","Другой артист",167)))==null)
    println("PASS: actual reported K3MP3R remix filename, exact 167s preference and original fallback")
    val glued=LyricsMatch.query("01tatu_not_gonna_get_us_(muzebra.net)","Unknown artist")
    check(glued==LyricsMatch.Query("not gonna get us","t.A.T.u.")){glued}
    check(LyricsMatch.choose(glued,210,listOf(r("Not Gonna Get Us","Tatu",210)))==0)
    val cover=LyricsMatch.query("【m19】 Switch ft. IA - Miss Wanna-Die 【rus】","Неизвестный исполнитель")
    check(cover.title=="Miss Wanna-Die 【rus】")
    check(LyricsMatch.discoveryQuery(cover)==LyricsMatch.Query("Miss Wanna-Die","Switch ft. IA"))
    check(decoded(LyricsMatch.discoveryPaths(cover,true)).any{it=="search?track_name=Miss Wanna-Die"})
    check(LyricsMatch.choose(cover,209,listOf(r("Miss Wanna-Die","Switch ft. IA",209)))==null)
    val artistNames=listOf("badCurt","Bad Curt","BAD-CURT","Бэд Кёрт","Кино","Kino","Виктор Цой","Viktor Tsoy","Queen","Queens","Неизвестный исполнитель")
    val grouped=LyricsMatch.artistPlaylistLabels(artistNames)
    check(LyricsMatch.artistPlaylistKey("badCurt")==LyricsMatch.artistPlaylistKey("Bad Curt"))
    check(LyricsMatch.artistPlaylistKey("Бэд Кёрт")==LyricsMatch.artistPlaylistKey("Bad Curt"))
    check(LyricsMatch.artistPlaylistKey("Кино")==LyricsMatch.artistPlaylistKey("Kino"))
    check(LyricsMatch.artistPlaylistKey("Виктор Цой")==LyricsMatch.artistPlaylistKey("Viktor Tsoy"))
    check(LyricsMatch.artistPlaylistKey("Queen")!=LyricsMatch.artistPlaylistKey("Queens"))
    check(LyricsMatch.artistPlaylistKey("Mika")!=LyricsMatch.artistPlaylistKey("Myka"))
    check(LyricsMatch.artistPlaylistKey("Khan")!=LyricsMatch.artistPlaylistKey("Han"))
    val beforeLabel=LyricsMatch.artistPlaylistLabels(listOf("badCurt")).getValue("badcurt")
    val afterLabel=LyricsMatch.artistPlaylistLabels(listOf("badCurt","Bad Curt","Bad Curt")).getValue("badcurt")
    check(beforeLabel!=afterLabel)
    check(LyricsMatch.artistPlaylistKey(beforeLabel)==LyricsMatch.artistPlaylistKey(afterLabel))
    check(LyricsMatch.artistPlaylistKey("Неизвестный исполнитель").isBlank())
    check(grouped.getValue("badcurt")=="Bad Curt")
    check(grouped==LyricsMatch.artistPlaylistLabels(artistNames.reversed()))
    println("PASS: stable artist playlists, actual badCurt/Bad Curt spelling, transliteration, no prefix merge")
    check(LyricsMatch.query("QA UI synthetic","QA").title=="QA UI synthetic")
    check(LyricsMatch.query("Queen of Hearts","Queen").title=="Queen of Hearts")
    check(LyricsMatch.query("Artist_Song.mp3","Artist").title=="Song")
    repeat(300){n->
        val title=String.format(java.util.Locale.ROOT,"QA Continuous %03d",n)
        check(LyricsMatch.query(title,"QA").title==title)
    }
    val hard=LyricsMatch.query("Две_тысячи_ярдов_Верните_в_моду_любовь_Hardstyle_remix_Sped_up","Неизвестный исполнитель")
    check(hard.artist.equals("Две тысячи ярдов",true))
    check(LyricsMatch.originalQuery(hard).title.equals("Верните в моду любовь",true))
    check(decoded(LyricsMatch.discoveryPaths(hard,true)).any{it.contains("track_name=Верните в моду любовь&artist_name=Две тысячи ярдов")})
    check(LyricsMatch.choose(hard,99,listOf(r("Верните в моду любовь","Две тысячи ярдов",99)))==null)
    repeat(1000){n->
        val name=if(n%2==0)"ДВЕ_ТЫСЯЧИ_ЯРДОВ_Верните_в_моду_любовь_Hardstyle_remix_Sped_up" else "две_тысячи_ярдов_Верните_в_моду_любовь_Hardstyle_remix_Sped_up"
        val q=LyricsMatch.query(name,"Неизвестный исполнитель")
        check(q.artist.equals("Две тысячи ярдов",true))
        check(LyricsMatch.originalQuery(q).title=="Верните в моду любовь")
    }
    check(LyricsMatch.query("ПОШЛАЯ_МОЛЛИ_Песня","Unknown artist").artist.equals("Пошлая Молли",true))
    println("PASS: actual QA99 video filename, stacked remix tags and strict recording identity")
    println("PASS: exact Samsung screenshot filenames and safe cover discovery")
    val strict=LyricsMatch.Query("Song","Artist")
    check(!LyricsMatch.manualStop(strict,180,listOf(r("Song","Artist",177))))
    check(!LyricsMatch.manualStop(strict,180,listOf(r("Song","Artist",182))))
    check(LyricsMatch.manualStop(strict,180,listOf(r("Song","Artist",181))))
    check(LyricsMatch.manualStop(strict,180,listOf(r("Song","Artist",177),r("Song","Artist",180))))
    println("PASS: filenames, bilingual aliases, transliteration, alternate search and safe recording matching")
}

private fun bilingualOriginalDiscovery(){
    fun decoded(q:LyricsMatch.Query,manual:Boolean=false)=LyricsMatch.discoveryPaths(q,manual).map{java.net.URLDecoder.decode(it,"UTF-8")}
    val cases=listOf(
        LyricsMatch.Query("Кукушка (remix)","Кино") to "search?track_name=kukushka&artist_name=kino",
        LyricsMatch.Query("Нон стоп(K3MP3R remix)","Пошлая Молли") to "search?track_name=non stop&artist_name=poshlaya molli",
        LyricsMatch.Query("Нас не догонят (sped up)","Тату") to "search?track_name=nas ne dogonyat&artist_name=t.A.T.u.",
        LyricsMatch.Query("Kukushka (remix)","Kino") to "search?track_name=кукушка&artist_name=кино"
    )
    for((q,wanted) in cases){
        val p=decoded(q)
        check(p.any{it.equals(wanted,true)}){"Missing bilingual original: $wanted; actual=$p"}
        check(p.first().startsWith("search?track_name="))
        check(p.size<=6&&p.size==p.distinct().size)
    }
    val tags=listOf(" (remix)"," (sped up)"," - nightcore"," Hardstyle remix Sped up")
    repeat(2000){n->
        val q=LyricsMatch.Query("Кукушка $n"+tags[n%tags.size],"Кино")
        val p=decoded(q)
        check(p.size<=6&&p.size==p.distinct().size)
        check(p.any{it=="search?track_name=kukushka $n&artist_name=kino"}){p}
    }
    println("PASS: bilingual original discovery for RU/EN remixes; 2000 bounded plans")
}

private fun artistAliasIndexRegression(){
    fun old(names:List<String>):Map<String,String> =
        names.filter{LyricsMatch.artistPlaylistKey(it).isNotBlank()}.groupBy(LyricsMatch::artistPlaylistKey).mapValues{(_,aliases)->
            aliases.groupingBy{it.trim()}.eachCount().entries.sortedWith(
                compareByDescending<Map.Entry<String,Int>>{it.value}
                    .thenByDescending{it.key.contains(' ')}
                    .thenByDescending{it.key.firstOrNull()?.isUpperCase()==true}
                    .thenBy{it.key.lowercase(java.util.Locale.ROOT)}.thenBy{it.key}
            ).first().key
        }
    val rng=kotlin.random.Random(138)
    val names=listOf("Bad Curt","badCurt","Бэд Кёрт","BAD-CURT","Кино","Kino","Виктор Цой","Viktor Tsoy","Queen","Queens","Mika","Myka","Тату","Tatu","t.A.T.u.","  Queen  ","Unknown Artist","Без исполнителя","","音楽","Straße","İstanbul","A B","AB","a b","A-B")
    repeat(2000){i->
        val sample=List(rng.nextInt(0,200)){if(i%3==0)names.random(rng)+" "+rng.nextInt(8) else names.random(rng)}
        val expected=old(sample)
        check(expected.entries.toList()==LyricsMatch.artistPlaylistLabels(sample).entries.toList())
        check(expected==LyricsMatch.artistPlaylistLabels(sample.reversed()))
    }
    val big=List(60000){names[it%names.size]}
    check(old(big)==LyricsMatch.artistPlaylistLabels(big))
    try{Thread.currentThread().interrupt();check(runCatching{LyricsMatch.artistPlaylistLabels(big)}.exceptionOrNull() is InterruptedException)}finally{Thread.interrupted()}
    println("PASS: 2000 alias maps and stable ordering, 60000 repeated artists, cancellation")
}

private fun videoRegression147(){
    val cases=mapOf("Часики (hardstyle)" to "Часики", "вверх-вниз [speed up-nightcore]" to "вверх-вниз", "Прощание Speed up 256 kbps" to "Прощание", "Glaza Official Video 256 kbps" to "Glaza", "Песня (remix) hardstyle" to "Песня", "Song (Part II)" to "Song (Part II)", "Hardstyle" to "Hardstyle", "505 (sped up)" to "505", "Я свободен [YaaTolyaa Remix]" to "Я свободен", "Song Nightcore (hardstyle)" to "Song", "Song (phonk)" to "Song", "Song (speed up)" to "Song", "Non Stop (Remix)" to "Non Stop")
    for((title,expected) in cases)check(LyricsMatch.originalQuery(LyricsMatch.Query(title,"Artist")).title==expected)
    repeat(2000){i->for((title,expected) in cases.filterKeys{it!="Hardstyle"}){
        check(LyricsMatch.originalQuery(LyricsMatch.Query("$i $title","Artist")).title=="$i $expected")
    }}
    val q=LyricsMatch.Query("Я свободен [YaaTolyaa Remix]","Кипелов")
    val original=LyricsMatch.Candidate("Я свободен","Кипелов",429,true)
    check(LyricsMatch.choose(q,142,listOf(original))==null)
    check(LyricsMatch.timingAdvice(429,142000,true,null).kind==LyricsMatch.TimingKind.UNKNOWN)
    check(LyricsMatch.choose(LyricsMatch.Query("505 (sped up)","Arctic Monkeys"),216,listOf(LyricsMatch.Candidate("505","Arctic Monkeys",216,true)))==null)
    println("PASS: reported filename variants, 24000 suffix regressions, no automatic original timing on remixes")
}
