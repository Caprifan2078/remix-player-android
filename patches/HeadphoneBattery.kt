package app.remix.player

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.*
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import java.util.UUID

/** On-demand standard BLE Battery Service. No scanning, pairing, hidden API or polling.
 * A measurement is named and expires; it is not assumed to be the active audio route. */
@SuppressLint("MissingPermission")
internal object HeadphoneBattery {
    private val service=UUID.fromString("0000180f-0000-1000-8000-00805f9b34fb")
    private val level=UUID.fromString("00002a19-0000-1000-8000-00805f9b34fb")
    private val presentation=UUID.fromString("00002904-0000-1000-8000-00805f9b34fb")
    private val main=Handler(Looper.getMainLooper())
    private var connection:BluetoothGatt?=null
    private var readingAddress:String?=null
    private var timeout:Runnable?=null
    private var expiry:Runnable?=null
    private var generation=0L
    private data class Reading(val deviceAddress:String,val name:String,val parts:BatteryComponents.Reading,val expires:Long)
    private var reading:Reading?=null
    fun percent(value:ByteArray):Int?=value.singleOrNull()?.let{it.toInt() and 255}?.takeIf{it in 0..100}
    fun components():BatteryComponents.Reading=reading?.takeIf{SystemClock.elapsedRealtime()<it.expires}?.parts?:BatteryComponents.Reading()
    fun label():String=reading?.takeIf{SystemClock.elapsedRealtime()<it.expires}?.let{it.name+" · "+it.parts.compact()+" (замер)"}?:""
    fun percentLabel():String=components().compact()
    fun permitted(context:Context)=Build.VERSION.SDK_INT<31||context.checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)==PackageManager.PERMISSION_GRANTED
    private fun routes(context:Context)=runCatching{
        context.getSystemService(AudioManager::class.java)?.getDevices(AudioManager.GET_DEVICES_OUTPUTS).orEmpty().filter{
            it.type==AudioDeviceInfo.TYPE_BLUETOOTH_A2DP||(Build.VERSION.SDK_INT>=28&&it.type==AudioDeviceInfo.TYPE_HEARING_AID)||(Build.VERSION.SDK_INT>=31&&it.type==AudioDeviceInfo.TYPE_BLE_HEADSET)
        }
    }.getOrDefault(emptyList())
    private var routeSignature:String?=null
    /** Poll only in foreground. Forget an old reading and cancel its GATT
     * request when outputs change or permission disappears. */
    fun refreshRoute(context:Context):Boolean{
        val permitted=permitted(context)
        val signature=routes(context).map{it.type.toString()+":"+it.id+":"+it.productName}.sorted().joinToString("|")
        val key=permitted.toString()+":"+signature
        if(routeSignature==key)return false
        routeSignature=key
        cancelRead()
        expiry?.let{main.removeCallbacks(it)};expiry=null
        reading=null
        PulseWidget.refresh(context.applicationContext)
        return true
    }
    fun hasBluetoothOutput(context:Context)=routes(context).isNotEmpty()
    /** Only choose a uniquely matched available Bluetooth audio route.
     * Multiple candidates remain user-selectable; never display another device's charge. */
    fun activeDevice(context:Context):BluetoothDevice?{
        if(!permitted(context))return null
        val available=routes(context)
        return runCatching{devices(context).filter{d->available.any{r->
            (Build.VERSION.SDK_INT>=28&&r.address.isNotBlank()&&r.address.equals(d.address,true))||
                (d.name?.isNotBlank()==true&&r.productName.toString()==d.name)
        }}.singleOrNull()}.getOrNull()
    }
    fun devices(context:Context):List<BluetoothDevice>{
        if(!permitted(context))return emptyList()
        return runCatching{
            val adapter=context.getSystemService(BluetoothManager::class.java)?.adapter?:return@runCatching emptyList()
            val routes=context.getSystemService(AudioManager::class.java)?.getDevices(AudioManager.GET_DEVICES_OUTPUTS).orEmpty().filter{
                it.type==AudioDeviceInfo.TYPE_BLUETOOTH_A2DP||(Build.VERSION.SDK_INT>=28&&it.type==AudioDeviceInfo.TYPE_HEARING_AID)||(Build.VERSION.SDK_INT>=31&&it.type==AudioDeviceInfo.TYPE_BLE_HEADSET)
            }
            adapter.bondedDevices.filter{d->
                d.type!=BluetoothDevice.DEVICE_TYPE_CLASSIC&&(d.bluetoothClass?.majorDeviceClass==BluetoothClass.Device.Major.AUDIO_VIDEO||
                    routes.any{r->(Build.VERSION.SDK_INT>=28&&r.address.equals(d.address,true))||(d.name?.isNotBlank()==true&&r.productName.toString()==d.name)})
            }.sortedBy{it.name.orEmpty()}.take(20)
        }.getOrDefault(emptyList())
    }
    fun name(device:BluetoothDevice)=runCatching{device.name.orEmpty().take(40).ifBlank{"Bluetooth-устройство"}}.getOrDefault("Bluetooth-устройство")
    fun cancelRead(){
        generation++
        timeout?.let{main.removeCallbacks(it)};timeout=null
        val old=connection;connection=null;readingAddress=null
        old?.let{runCatching{it.disconnect()};runCatching{it.close()}}
    }
    fun read(context:Context,device:BluetoothDevice,done:(String)->Unit){
        val app=context.applicationContext
        if(!permitted(app)||device !in devices(app)){done("Устройство недоступно");return}
        val address=device.address
        if(connection!=null&&readingAddress==address){done("Заряд уже обновляется");return}
        cancelRead()
        val cached=reading
        if(!BatteryComponents.retain(cached?.deviceAddress,cached?.expires?:0L,address,SystemClock.elapsedRealtime())){
            expiry?.let{main.removeCallbacks(it)};expiry=null;reading=null;PulseWidget.refresh(app)
        }
        readingAddress=address
        val token=generation
        val name=name(device)
        fun finish(result:BatteryComponents.Reading?){
            if(token!=generation)return
            cancelRead()
            if(result!=null&&result.known()){
                expiry?.let{main.removeCallbacks(it)}
                reading=Reading(address,name,result,SystemClock.elapsedRealtime()+120000L)
                val expire=Runnable{reading=null;expiry=null;PulseWidget.refresh(app)}
                expiry=expire;main.postDelayed(expire,120000)
            }
            PulseWidget.refresh(app)
            done(if(result!=null&&result.known())"$name · "+result.compact() else "Наушники не предоставили заряд через стандартный BLE-сервис")
        }
        fun active(g:BluetoothGatt,action:()->Unit){main.post{if(token==generation&&connection===g)runCatching{action()}.onFailure{finish(null)}}}
        val pending=java.util.ArrayDeque<BluetoothGattCharacteristic>()
        val samples=ArrayList<BatteryComponents.Sample>()
        var current:BluetoothGattCharacteristic?=null
        var description:Int?=null
        var awaitingDescriptor=false
        fun next(g:BluetoothGatt){
            current=pending.pollFirst();description=null;awaitingDescriptor=false
            val c=current
            if(c==null){finish(BatteryComponents.combine(samples));return}
            val descriptor=c.getDescriptor(presentation)
            if(descriptor!=null){
                awaitingDescriptor=true
                if(g.readDescriptor(descriptor))return
                awaitingDescriptor=false
            }
            if(!g.readCharacteristic(c)){samples.add(BatteryComponents.Sample(description,null));next(g)}
        }
        fun descriptorRead(g:BluetoothGatt,d:BluetoothGattDescriptor,value:ByteArray,status:Int)=active(g){
            val c=current
            if(c==null||!awaitingDescriptor||d.uuid!=presentation||d.characteristic!==c)return@active
            awaitingDescriptor=false
            description=if(status==BluetoothGatt.GATT_SUCCESS)BatteryComponents.description(value)else null
            if(!g.readCharacteristic(c)){samples.add(BatteryComponents.Sample(description,null));next(g)}
        }
        fun characteristicRead(g:BluetoothGatt,c:BluetoothGattCharacteristic,value:ByteArray,status:Int)=active(g){
            if(current!==c||awaitingDescriptor)return@active
            samples.add(BatteryComponents.Sample(description,if(status==BluetoothGatt.GATT_SUCCESS)percent(value)else null))
            next(g)
        }
        val callback=object:BluetoothGattCallback(){
            override fun onConnectionStateChange(gatt:BluetoothGatt,status:Int,newState:Int)=active(gatt){
                if(status!=BluetoothGatt.GATT_SUCCESS||newState==BluetoothProfile.STATE_DISCONNECTED)finish(BatteryComponents.combine(samples))
                else if(newState==BluetoothProfile.STATE_CONNECTED&&!gatt.discoverServices())finish(null)
            }
            override fun onServicesDiscovered(gatt:BluetoothGatt,status:Int)=active(gatt){
                if(status!=BluetoothGatt.GATT_SUCCESS){finish(null);return@active}
                val chars=gatt.services.filter{it.uuid==service}.flatMap{it.characteristics}
                    .filter{it.uuid==level&&it.properties and BluetoothGattCharacteristic.PROPERTY_READ!=0}
                if(chars.isEmpty()||chars.size>8){finish(null);return@active}
                pending.addAll(chars);next(gatt)
            }
            override fun onDescriptorRead(gatt:BluetoothGatt,descriptor:BluetoothGattDescriptor,status:Int,value:ByteArray){
                descriptorRead(gatt,descriptor,value.copyOf(),status)
            }
            @Suppress("DEPRECATION")
            override fun onDescriptorRead(gatt:BluetoothGatt,descriptor:BluetoothGattDescriptor,status:Int){
                if(Build.VERSION.SDK_INT>=33)return
                descriptorRead(gatt,descriptor,descriptor.value?.copyOf()?:byteArrayOf(),status)
            }
            override fun onCharacteristicRead(gatt:BluetoothGatt,characteristic:BluetoothGattCharacteristic,value:ByteArray,status:Int){
                characteristicRead(gatt,characteristic,value.copyOf(),status)
            }
            @Suppress("DEPRECATION")
            override fun onCharacteristicRead(gatt:BluetoothGatt,characteristic:BluetoothGattCharacteristic,status:Int){
                if(Build.VERSION.SDK_INT>=33)return
                characteristicRead(gatt,characteristic,characteristic.value?.copyOf()?:byteArrayOf(),status)
            }
        }
        try{
            connection=device.connectGatt(app,false,callback,BluetoothDevice.TRANSPORT_LE)
            if(connection==null){finish(null);return}
            val task=Runnable{finish(BatteryComponents.combine(samples))};timeout=task;main.postDelayed(task,18000)
        }catch(e:Exception){finish(null)}
    }
}
