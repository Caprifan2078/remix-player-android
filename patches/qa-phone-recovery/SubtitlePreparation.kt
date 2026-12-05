package app.remix.player

/** User-facing snapshot. The execution path must still recheck actual resources. */
internal object SubtitlePreparation {
    private const val MIB=1024L*1024L
    fun describe(active:WhisperModelSpec.Model?,available:Long,total:Long,low:Boolean,disk:Long):String {
        val choice=SubtitleModelPolicy.choose(active,available,low,disk)
        val current=active?.takeIf{it in WhisperModelSpec.models}
        val min=WhisperModelSpec.models.filterNot{it.weakRussian}.minOf{it.minFreeRam}
        val state=when {
            choice.useInstalled->"Установленная модель готова."
            choice.replacement!=null->"Подходит ${choice.replacement.title}. Нужно свободной ОЗУ около ${choice.replacement.minFreeRam/MIB} МиБ."
            low||available<min->"Сейчас мало свободной ОЗУ. Для модели, прошедшей базовый тест русской речи, нужно от ${min/MIB} МиБ. Освободите память и вернитесь сюда."
            else->"Сейчас нет подходящей модели для этих ресурсов. Проверьте свободное место и память."
        }
        return "Свободно ОЗУ: ${available.coerceAtLeast(0)/MIB} из ${total.coerceAtLeast(0)/MIB} МиБ.\nНа диске: ${disk.coerceAtLeast(0)/MIB} МиБ.\n$state"+
            (if(current?.weakRussian==true)"\n${current.id} — только черновое распознавание русского." else "")+
            "\nПри возвращении в приложение цифры обновятся. Для нового выбора нажмите «Проверить ресурсы и продолжить». Без вашего действия ИИ не запустится."
    }
}
