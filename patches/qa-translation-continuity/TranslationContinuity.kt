package app.remix.player

/** Use the same effective lyrics for restore and playback. Carry a translation only
 * if the source rows are exactly identical in the same order. */
internal object TranslationContinuity {
    fun restoreRaw(uri:String,group:String,ratio:Double?,own:String,original:String):String =
        LyricVersionCache().resolve(uri,group,ratio,own,original).raw
    fun canCarry(before:String,after:String,rows:List<String>,destinationExists:Boolean=false):Boolean =
        !destinationExists && before!=after && PortableSettings.validateTranslation(before,rows) &&
        PortableSettings.validateTranslation(after,rows) &&
        PortableSettings.translationInput(before)==PortableSettings.translationInput(after)
}
