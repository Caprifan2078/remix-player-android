package app.remix.player

/** Bluetooth SIG presentation-format descriptions; main is a case only when both sides
 * are present (the documented accessory convention), not when it is a single battery. */
internal object BatteryComponents {
    const val LEFT=0x010d
    const val RIGHT=0x010e
    const val MAIN=0x0106
    data class Sample(val description:Int?,val percent:Int?)
    data class Reading(val single:Int?=null,val left:Int?=null,val right:Int?=null,val case:Int?=null,val split:Boolean=false){
        fun compact():String=if(split)"Л "+format(left)+" · П "+format(right)+" · К "+format(case) else format(single)
        /** Keep equal L/R levels visibly distinct, use a second line only for a known case. */
        fun chipText():String=if(split)"Л "+format(left)+" · П "+format(right)+(if(case!=null)"\nК "+format(case)else "")else format(single)
        fun spoken():String{
            fun value(p:Int?)=p?.takeIf{it in 0..100}?.let{"$it%"}?:"нет данных"
            return if(split)"Левый: "+value(left)+"; правый: "+value(right)+"; кейс: "+value(case) else "Заряд: "+value(single)
        }
        fun known()=listOf(single,left,right,case).any{it!=null}
    }
    // A cached measurement belongs only to its own device and expires normally.
    fun retain(measuredDevice:String?,expires:Long,requestedDevice:String,now:Long)=measuredDevice!=null&&measuredDevice==requestedDevice&&now<expires
    fun format(p:Int?)=p?.takeIf{it in 0..100}?.let{"$it%"}?:"—%"
    fun description(bytes:ByteArray):Int?{
        // Battery Level is uint8 with exponent zero, percentage unit (0x27ad),
        // and Bluetooth SIG namespace. Unrecognized headers cannot identify sides.
        if(bytes.size!=7||bytes[0].toInt()!=4||bytes[1].toInt()!=0||
            (bytes[2].toInt() and 255)!=0xad||bytes[3].toInt()!=0x27||bytes[4].toInt()!=1)return null
        return (bytes[5].toInt() and 255) or ((bytes[6].toInt() and 255) shl 8)
    }
    fun combine(samples:List<Sample>):Reading{
        val safe=samples.map{it.copy(percent=it.percent?.takeIf{p->p in 0..100})}
        fun unique(id:Int)=safe.filter{it.description==id}.mapNotNull{it.percent}.distinct().singleOrNull()
        val hasLeft=safe.any{it.description==LEFT}
        val hasRight=safe.any{it.description==RIGHT}
        if(hasLeft||hasRight)return Reading(left=unique(LEFT),right=unique(RIGHT),case=if(hasLeft&&hasRight)unique(MAIN)else null,split=true)
        return Reading(single=safe.singleOrNull()?.percent)
    }
}
