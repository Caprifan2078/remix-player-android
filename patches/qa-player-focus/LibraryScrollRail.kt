package app.remix.player

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.view.MotionEvent
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import kotlin.math.roundToInt

/** Separate hit surface: fast-scroll never intercepts the adjacent song menu. */
internal class LibraryScrollRail(context:Context,private val tint:Int,private val muted:Int,private val jump:(Int)->Unit):View(context){
    private val paint=Paint(Paint.ANTI_ALIAS_FLAG)
    private val density=resources.displayMetrics.density
    private var total=0;private var first=0;private var visible=0;private var target=-1;private var touching=false
    init{contentDescription="Быстрая прокрутка песен";isFocusable=true;isClickable=true;importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_YES}
    fun update(count:Int,position:Int,shown:Int){
        val n=count.coerceAtLeast(0);val f=position.coerceIn(0,maxOf(0,n-1));val v=shown.coerceIn(0,n)
        if(total==n&&first==f&&visible==v)return
        total=n;first=f;visible=v;invalidate()
    }
    private fun go(position:Int){if(total<=0)return;val i=position.coerceIn(0,total-1);if(i!=target){target=i;jump(i)}}
    override fun onDraw(canvas:Canvas){
        super.onDraw(canvas);if(total<2||height<=0)return
        val margin=minOf(12*density,height*.2f);val top=margin;val bottom=height-margin
        val x=width*.65f;paint.color=muted;paint.alpha=55;paint.strokeWidth=2*density;paint.strokeCap=Paint.Cap.ROUND
        canvas.drawLine(x,top,x,bottom,paint)
        val span=(bottom-top).coerceAtLeast(0f);val thumb=minOf(span,maxOf(28*density,span*visible.coerceAtLeast(1)/total))
        val maxFirst=maxOf(1,total-visible);val fraction=(first.toFloat()/maxFirst).coerceIn(0f,1f)
        val y=top+(span-thumb)*fraction;paint.color=tint;paint.alpha=if(touching)255 else 140;paint.strokeWidth=4*density
        canvas.drawLine(x,y,x,y+thumb,paint)
    }
    override fun onTouchEvent(event:MotionEvent):Boolean{
        if(total<2)return false
        when(event.actionMasked){
            MotionEvent.ACTION_DOWN->{touching=true;target=-1;parent.requestDisallowInterceptTouchEvent(true)}
            MotionEvent.ACTION_MOVE->if(!touching)return false
            MotionEvent.ACTION_UP,MotionEvent.ACTION_CANCEL->{
                if(event.actionMasked==MotionEvent.ACTION_UP&&touching){go(position(event.y));performClick()}
                touching=false;target=-1;parent.requestDisallowInterceptTouchEvent(false);invalidate();return true
            }
            else->return true
        }
        go(position(event.y));invalidate();return true
    }
    private fun position(y:Float):Int{val margin=minOf(12*density,height*.2f);return ((y-margin)/(height-2*margin).coerceAtLeast(1f)).coerceIn(0f,1f).times(maxOf(0,total-1)).roundToInt()}
    override fun performClick():Boolean{super.performClick();return true}
    override fun onInitializeAccessibilityNodeInfo(info:AccessibilityNodeInfo){
        super.onInitializeAccessibilityNodeInfo(info);info.className="android.widget.SeekBar";info.isScrollable=total>1
        info.rangeInfo=AccessibilityNodeInfo.RangeInfo.obtain(AccessibilityNodeInfo.RangeInfo.RANGE_TYPE_INT,0f,maxOf(0,total-1).toFloat(),first.toFloat())
        if(first>0)info.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD)
        if(first<total-1)info.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD)
        if(total>1)info.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SET_PROGRESS)
    }
    override fun performAccessibilityAction(action:Int,args:android.os.Bundle?):Boolean{
        if(total>1){
            val next=when(action){
                AccessibilityNodeInfo.ACTION_SCROLL_FORWARD->first+maxOf(1,visible)
                AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD->first-maxOf(1,visible)
                AccessibilityNodeInfo.AccessibilityAction.ACTION_SET_PROGRESS.id->args?.getFloat(AccessibilityNodeInfo.ACTION_ARGUMENT_PROGRESS_VALUE)?.takeIf{it.isFinite()}?.roundToInt()
                else->null
            }
            if(next!=null){target=-1;go(next);target=-1;return true}
        }
        return super.performAccessibilityAction(action,args)
    }
}
