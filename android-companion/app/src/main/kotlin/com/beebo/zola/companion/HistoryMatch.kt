package com.beebo.zola.companion

// History keeps a row when the stored number is the same digits, whatever the punctuation.

object HistoryMatch {
    fun keep(selector: String, senderRaw: String, participants: List<String>): Boolean {
        if (DigitKey.same(selector, senderRaw)) return true
        return participants.any { DigitKey.same(selector, it) }
    }
}
