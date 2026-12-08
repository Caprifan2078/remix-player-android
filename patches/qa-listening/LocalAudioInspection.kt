package app.remix.player

import android.content.Context
import android.net.Uri
import android.media.MediaExtractor
import android.media.MediaFormat

/** Read-only Android container inspection, deliberately not a codec capability claim. */
internal object LocalAudioInspection {
    fun inspect(context:Context,uri:Uri):AudioSourceCheck.Inspection =
        AudioSourceCheck.inspect({context.contentResolver.openInputStream(uri)},{
            val extractor=MediaExtractor()
            try {
                extractor.setDataSource(context,uri,null)
                (0 until extractor.trackCount).mapNotNull{extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)}
            } finally {runCatching{extractor.release()}}
        })
}
