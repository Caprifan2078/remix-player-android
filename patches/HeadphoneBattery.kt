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
    private val main=Handler(Looper.getMainLooper())
    private var connection:BluetoothGatt?=null
    private var timeout:Runnable?=null
    private var expiry:Runnable?=null
    private var generation=0L
    private data class Reading(val name:String,val percent:Int,val expires:Long)
    private var reading:Reading?=null
    fun percent(value:ByteArray):Int?=value.singleOrNull()?.let{it.toInt() and 255}?.takeIf{it in 0..100}
    fun label():String=reading?.takeIf{SystemClock.elapsedRealtime()<it.expires}?.let{it.name+" · "+it.percent+"% (замер)"}?:""
    fun percentLabel():String=reading?.takeIf{SystemClock.elapsedRealtime()<it.expires}?.let{it.percent.toString()+"%"}?:"—%"
    fun permitted(context:Context)=Build.VERSION.SDK_INT<31||context.checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)==PackageManager.PERMISSION_GRANTED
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
        val old=connection;connection=null
        old?.let{runCatching{it.disconnect()};runCatching{it.close()}}
    }
    fun read(context:Context,device:BluetoothDevice,done:(String)->Unit){
        cancelRead()
        val app=context.applicationContext
        if(!permitted(app)||device !in devices(app)){done("Устройство недоступно");return}
        expiry?.let{main.removeCallbacks(it)};expiry=null;reading=null;PulseWidget.refresh(app)
        val token=generation
        val name=name(device)
        fun finish(result:Int?){
            if(token!=generation)return
            cancelRead()
            if(result!=null){
                reading=Reading(name,result,SystemClock.elapsedRealtime()+120000L)
                val expire=Runnable{reading=null;expiry=null;PulseWidget.refresh(app)}
                expiry=expire;main.postDelayed(expire,120000)
            }
            PulseWidget.refresh(app)
            done(if(result!=null)"$name · $result%" else "Наушники не предоставили заряд через стандартный BLE-сервис")
        }
        fun active(g:BluetoothGatt,action:()->Unit){main.post{if(token==generation&&connection===g)runCatching{action()}.onFailure{finish(null)}}}
        val callback=object:BluetoothGattCallback(){
            override fun onConnectionStateChange(gatt:BluetoothGatt,status:Int,newState:Int)=active(gatt){
                if(status!=BluetoothGatt.GATT_SUCCESS||newState==BluetoothProfile.STATE_DISCONNECTED)finish(null)
                else if(newState==BluetoothProfile.STATE_CONNECTED&&!gatt.discoverServices())finish(null)
            }
            override fun onServicesDiscovered(gatt:BluetoothGatt,status:Int)=active(gatt){
                val c=if(status==BluetoothGatt.GATT_SUCCESS)gatt.getService(service)?.getCharacteristic(level)else null
                if(c==null||c.properties and BluetoothGattCharacteristic.PROPERTY_READ==0||!gatt.readCharacteristic(c))finish(null)
            }
            override fun onCharacteristicRead(gatt:BluetoothGatt,characteristic:BluetoothGattCharacteristic,value:ByteArray,status:Int){
                val result=if(status==BluetoothGatt.GATT_SUCCESS&&characteristic.uuid==level)percent(value)else null
                active(gatt){finish(result)}
            }
            @Suppress("DEPRECATION")
            override fun onCharacteristicRead(gatt:BluetoothGatt,characteristic:BluetoothGattCharacteristic,status:Int){
                if(Build.VERSION.SDK_INT>=33)return
                val result=if(status==BluetoothGatt.GATT_SUCCESS&&characteristic.uuid==level)percent(characteristic.value?:byteArrayOf())else null
                active(gatt){finish(result)}
            }
        }
        try{
            connection=device.connectGatt(app,false,callback,BluetoothDevice.TRANSPORT_LE)
            if(connection==null){finish(null);return}
            val task=Runnable{finish(null)};timeout=task;main.postDelayed(task,10000)
        }catch(e:Exception){finish(null)}
    }
}
