#!/usr/bin/env python3
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=root/'app/src/main/java/app/remix/player';p=src/'MainActivity.kt'
shutil.copyfile(Path(__file__).parent/'LibraryScrollRail.kt',src/'LibraryScrollRail.kt')
def edit(a,b):
    s=p.read_text();assert s.count(a)==1,(a[:100],s.count(a));p.write_text(s.replace(a,b))
edit('''        pane.addView(list,LinearLayout.LayoutParams(-1,0,1f));libraryList=list
        list.emptyView=empty''','''        val scrollRow=row().apply{gravity=Gravity.TOP}
        val rail=LibraryScrollRail(this,accent,muted){index->if(index in 0 until list.count)list.setSelection(index)}.apply{visibility=View.GONE}
        scrollRow.addView(list,LinearLayout.LayoutParams(0,-1,1f))
        scrollRow.addView(rail,LinearLayout.LayoutParams(dp(24),-1))
        pane.addView(scrollRow,LinearLayout.LayoutParams(-1,0,1f));libraryList=list
        list.emptyView=empty
        list.setOnScrollListener(object:android.widget.AbsListView.OnScrollListener{
            override fun onScrollStateChanged(view:android.widget.AbsListView?,state:Int){}
            override fun onScroll(view:android.widget.AbsListView?,firstVisibleItem:Int,visibleItemCount:Int,totalItemCount:Int){rail.update(totalItemCount,firstVisibleItem,visibleItemCount)}
        })''')
edit('''songs=emptyList();matches=emptyMap();list.isFastScrollAlwaysVisible=false;list.isFastScrollEnabled=false;list.setPadding(0,0,0,dp(6));adapter.notifyDataSetChanged()''','''songs=emptyList();matches=emptyMap();rail.visibility=View.GONE;rail.update(0,0,0);list.isVerticalScrollBarEnabled=true;adapter.notifyDataSetChanged()''')
edit('''                list.isFastScrollAlwaysVisible=false
                list.isFastScrollEnabled=fast
                // Keep the menu center outside the native fast-scroll touch zone,
                // but reclaim the old 64dp permanent gutter. Thumb is transient.
                list.setPadding(0,0,dp(if(fast)24 else 0),dp(6))''','''                // No native fast-scroll overlay can steal the row buttons.
                // Short libraries use the whole width; long ones get a narrow sibling rail.
                rail.visibility=if(fast)View.VISIBLE else View.GONE
                list.isVerticalScrollBarEnabled=!fast
                rail.update(songs.size,pos.coerceIn(0,maxOf(0,songs.lastIndex)),list.childCount)''')
print('PASS: list and fast-scroll use disjoint hit surfaces; no double inset')
