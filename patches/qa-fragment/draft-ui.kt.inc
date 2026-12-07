    private fun reviewSubtitleDraft(t: Track, revision: Any?, before: String, raw: String) {
        val draft = runCatching { SubtitleDraft(raw) }.getOrElse {
            toast("Не удалось открыть строки черновика")
            return
        }
        val rows = Array(draft.size) { i -> SubtitleCore.stamp(draft.start(i)) + "   " + draft.text(i) }
        val builder = android.app.AlertDialog.Builder(this, R.style.RemixAlert)
        val adapter = android.widget.ArrayAdapter(builder.context, android.R.layout.simple_list_item_1, rows)
        val dialog = builder
            .setTitle("Черновик субтитров · нажмите строку")
            .setAdapter(adapter, null)
            .setPositiveButton("Сохранить субтитры") { _, _ -> saveLyricTiming(t, revision, before, draft.lrc()) }
            .setNegativeButton("Отмена", null)
            .create()
        dialog.show()
        val list = dialog.listView
        list.setOnItemClickListener { _, _, i, _ ->
            val field = EditText(this).apply {
                setSingleLine()
                setText(draft.text(i))
                setSelection(length())
            }
            val editor = android.app.AlertDialog.Builder(this, R.style.RemixAlert)
                .setTitle("Исправить строку · " + SubtitleCore.stamp(draft.start(i)))
                .setMessage("Начало строки сохранится. Если пословные метки не удастся сохранить, подсветка будет построчной.")
                .setView(field)
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Применить", null)
                .create()
            editor.setOnShowListener {
                editor.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                    try {
                        draft.update(i, field.text.toString())
                        rows[i] = SubtitleCore.stamp(draft.start(i)) + "   " + draft.text(i)
                        adapter.notifyDataSetChanged()
                        editor.dismiss()
                    } catch (error: IllegalArgumentException) {
                        field.error = error.message
                    }
                }
            }
            editor.show()
        }
    }
