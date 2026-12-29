package com.beebo.zola.companion

// History lookup for one selector. Queries use a selection, date DESC, and a limit.

interface HistoryStore {
    fun sms(selection: String, args: List<String>, sort: String, limit: Int): List<TextRecord>
    fun mms(selection: String, args: List<String>, sort: String, limit: Int): List<TextRecord>
    fun threads(variants: List<String>, limit: Int): List<String>
}

object HistoryLookup {
    fun history(store: HistoryStore, selector: String, limit: Int): List<TextRecord> {
        val variants = AddressNeedles.of(selector)
        val sms = if (variants.isEmpty()) {
            emptyList()
        } else {
            store.sms(
                "thread_id=? OR address IN (${variants.joinToString(",") { "?" }})",
                listOf(selector) + variants,
                "date DESC",
                limit,
            )
        }
        val threads = linkedSetOf<String>()
        if (selector.isNotEmpty() && selector.all { it.isDigit() }) threads.add(selector)
        threads.addAll(store.threads(variants, 200))
        sms.map { it.threadId }.filter { it.isNotEmpty() }.forEach { threads.add(it) }
        val mms = if (threads.isEmpty()) {
            emptyList()
        } else {
            val ids = threads.take(200)
            store.mms(
                "thread_id IN (${ids.joinToString(",") { "?" }})",
                ids,
                "date DESC",
                limit,
            )
        }
        return (sms + mms).sortedByDescending { it.dateMs }.take(limit)
    }
}
