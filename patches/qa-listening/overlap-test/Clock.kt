package android.os
object SystemClock { var now=10000L;var step=0L;fun elapsedRealtime():Long=now.also{now+=step} }
