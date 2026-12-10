package org.json
// Small test double: Android provides the production JSON parser.
class JSONObject(private val body:String) {
    init { require(body.startsWith("{")&&body.endsWith("}")) }
    fun isNull(key:String)=!body.contains("\"$key\":\"")
    fun optString(key:String,fallback:String):String {
        val prefix="\"$key\":\"";val start=body.indexOf(prefix)
        if(start<0)return fallback
        val from=start+prefix.length;val end=body.indexOf('"',from)
        return if(end<0)fallback else body.substring(from,end)
    }
}
