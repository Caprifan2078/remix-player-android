package app.remix.player

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.*

internal object WidgetAppearanceStore {
    private fun prefs(c:Context)=c.getSharedPreferences("widget_appearance_v1",Context.MODE_PRIVATE)
    fun read(c:Context,id:Int):WidgetAppearance.Config{
        val p=prefs(c);return WidgetAppearance.parse(p.getInt("$id.palette",0),p.getString("$id.format",null),p.getBoolean("$id.art",true),p.getBoolean("$id.battery",true))
    }
    fun write(c:Context,id:Int,value:WidgetAppearance.Config):Boolean=prefs(c).edit()
        .putInt("$id.palette",value.palette).putString("$id.format",value.format.name)
        .putBoolean("$id.art",value.artwork).putBoolean("$id.battery",value.battery).commit()
    fun remove(c:Context,id:Int){prefs(c).edit().remove("$id.palette").remove("$id.format").remove("$id.art").remove("$id.battery").apply()}
}

/** Each installed widget can be styled independently, with a non-interactive preview. */
class WidgetStyleActivity:Activity(){
    private var widgetId=AppWidgetManager.INVALID_APPWIDGET_ID
    private var value=WidgetAppearance.Config()
    private lateinit var preview:FrameLayout
    private var previewSize=180 to 64
    private lateinit var paletteRow:LinearLayout
    private lateinit var formatRow:LinearLayout
    private lateinit var applyButton:Button
    private fun dp(v:Int)=(v*resources.displayMetrics.density+.5f).toInt()
    private fun shape(color:Int,r:Int=16,stroke:Int?=null)=GradientDrawable().apply{setColor(color);cornerRadius=dp(r).toFloat();if(stroke!=null)setStroke(dp(1),stroke)}
    private fun text(s:String,size:Float,bold:Boolean=false)=TextView(this).apply{text=s;textSize=size;setTextColor(0xfff7f3ff.toInt());if(bold)setTypeface(null,Typeface.BOLD)}
    private fun button(s:String,onClick:()->Unit)=Button(this).apply{
        text=s;setAllCaps(false);minHeight=dp(48);minimumHeight=dp(48);setTextColor(0xfff7f3ff.toInt());background=shape(0xff292434.toInt(),14);setOnClickListener{onClick()}
    }
    private fun owns(id:Int):Boolean{
        val provider=AppWidgetManager.getInstance(this).getAppWidgetInfo(id)?.provider?:return false
        return provider.packageName==packageName&&provider.className in listOf(PulseWidget::class.java.name,PulseMiniWidget::class.java.name,PulseSpeedWidget::class.java.name)
    }
    override fun onCreate(savedInstanceState:Bundle?){
        super.onCreate(savedInstanceState);setResult(RESULT_CANCELED)
        widgetId=intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,AppWidgetManager.INVALID_APPWIDGET_ID)
        if(!owns(widgetId)){finish();return}
        val manager=AppWidgetManager.getInstance(this)
        val info=manager.getAppWidgetInfo(widgetId)
        val options=manager.getAppWidgetOptions(widgetId)
        val density=resources.displayMetrics.density
        val width=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH).takeIf{it>0}
            ?:((info?.minWidth?:dp(180))/density).toInt()
        val height=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT).takeIf{it>0}
            ?:((info?.minHeight?:dp(64))/density).toInt()
        val provider=info?.provider?.className
        previewSize=WidgetPolicy.previewSize(width,height,provider==PulseMiniWidget::class.java.name,provider==PulseSpeedWidget::class.java.name)
        value=WidgetAppearanceStore.read(this,widgetId)
        if(savedInstanceState!=null)value=WidgetAppearance.parse(savedInstanceState.getInt("palette",value.palette),savedInstanceState.getString("format"),savedInstanceState.getBoolean("art",value.artwork),savedInstanceState.getBoolean("battery",value.battery))
        window.statusBarColor=0xff121019.toInt();window.navigationBarColor=0xff121019.toInt()
        val body=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding(dp(20),dp(20),dp(20),dp(24));setBackgroundColor(0xff121019.toInt())}
        body.addView(text("Стиль виджета",26f,true))
        body.addView(text("Настройки выбранного виджета. Пример для текущего формата размера.",13f).apply{setPadding(0,dp(8),0,dp(16));setTextColor(0xffc4bdd3.toInt())})
        preview=FrameLayout(this);body.addView(preview,LinearLayout.LayoutParams(-1,dp(previewSize.second)).apply{bottomMargin=dp(16)})
        body.addView(text("Палитра",18f,true))
        paletteRow=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL}
        body.addView(paletteRow)
        body.addView(text("Формат",18f,true).apply{setPadding(0,dp(16),0,dp(8))})
        formatRow=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL}
        body.addView(formatRow)
        body.addView(Switch(this).apply{text="Показывать обложку";setTextColor(Color.WHITE);isChecked=value.artwork;setOnCheckedChangeListener{_,checked->value=value.copy(artwork=checked);render()}})
        body.addView(Switch(this).apply{text="Показывать заряд наушников";setTextColor(Color.WHITE);isChecked=value.battery;setOnCheckedChangeListener{_,checked->value=value.copy(battery=checked);render()}})
        applyButton=button("Применить стиль"){
            if(!owns(widgetId)||!WidgetAppearanceStore.write(this,widgetId,value)){Toast.makeText(this,"Не удалось сохранить",Toast.LENGTH_SHORT).show();return@button}
            PulseWidget.refreshAppearance(this,widgetId)
            setResult(RESULT_OK,Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,widgetId));finish()
        }
        body.addView(applyButton,LinearLayout.LayoutParams(-1,dp(52)).apply{topMargin=dp(18)})
        body.addView(button("Отмена"){finish()})
        setContentView(ScrollView(this).apply{addView(body);setBackgroundColor(0xff121019.toInt());isFillViewport=true})
        render()
    }
    private fun addChoice(parent:LinearLayout,index:Int,chip:Button){
        val row=if(index%2==0){
            LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL;parent.addView(this,LinearLayout.LayoutParams(-1,-2))}
        }else parent.getChildAt(parent.childCount-1) as LinearLayout
        row.addView(chip,LinearLayout.LayoutParams(0,dp(48),1f).apply{marginStart=dp(3);marginEnd=dp(3);bottomMargin=dp(6)})
        chip.maxLines=1
        chip.textSize=13f
        chip.setPadding(dp(6),0,dp(6),0)
    }
    private fun render(){
        val colors=WidgetAppearance.palettes[value.palette]
        val accent=Color.parseColor(colors.accent)
        preview.removeAllViews()
        val item=PulseWidget.previewAppearance(this,value,previewSize.first,previewSize.second).apply(this,preview)
        fun noActions(v:View){v.isClickable=false;v.isLongClickable=false;v.isFocusable=false;if(v is android.view.ViewGroup)for(i in 0 until v.childCount)noActions(v.getChildAt(i))}
        noActions(item);preview.addView(item,FrameLayout.LayoutParams(dp(previewSize.first),-1,Gravity.CENTER))
        paletteRow.removeAllViews()
        for((i,p) in WidgetAppearance.palettes.withIndex()){
            val chip=button((if(i==value.palette)"✓  " else "")+p.name){value=value.copy(palette=i);render()}
            chip.setTextColor(Color.parseColor(p.accent));chip.background=shape(Color.parseColor(p.base),14,if(i==value.palette)Color.parseColor(p.accent)else Color.parseColor(p.edge))
            addChoice(paletteRow,i,chip)
        }
        formatRow.removeAllViews()
        for((i,f) in WidgetAppearance.Format.values().withIndex()){
            val chip=button((if(f==value.format)"✓  " else "")+f.label){value=value.copy(format=f);render()}
            if(f==value.format){chip.setTextColor(accent);chip.background=shape(Color.parseColor(colors.edge),14,accent)}
            addChoice(formatRow,i,chip)
        }
        applyButton.background=shape(accent,14);applyButton.setTextColor(Color.parseColor(colors.base))
    }
    override fun onSaveInstanceState(outState:Bundle){
        outState.putInt("palette",value.palette);outState.putString("format",value.format.name);outState.putBoolean("art",value.artwork);outState.putBoolean("battery",value.battery);super.onSaveInstanceState(outState)
    }
}
