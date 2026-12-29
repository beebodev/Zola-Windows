package com.beebo.zola.companion

// History keeps a row when the stored number is the same whole number.
// Compare normalised digits only. Ignore only the US country code (last 10 digits of a US
// number). Never match a substring or a partial suffix. A short code is not a full number.

object HistoryMatch {
    fun keep(selector: String, senderRaw: String, participants: List<String>): Boolean {
        if (DigitKey.same(selector, senderRaw)) return true
        return participants.any { DigitKey.same(selector, it) }
    }
}
