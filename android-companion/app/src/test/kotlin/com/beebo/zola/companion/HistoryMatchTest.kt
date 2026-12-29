package com.beebo.zola.companion

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class HistoryMatchTest {
    private val selector = "+15551234567"
    private val formats = listOf(
        "+15551234567",
        "15551234567",
        "5551234567",
        "+1 555-123-4567",
        "(555) 123-4567",
        "555-123-4567",
        "+1 (555) 123-4567",
    )

    @Test
    fun directAndGroupRowsMatchWhateverTheNumberFormat() {
        for (stored in formats) {
            assertTrue(stored, HistoryMatch.keep(selector, stored, listOf(stored)))
            assertTrue(
                stored,
                HistoryMatch.keep(selector, "+15550000000", listOf("+15550000000", stored, "+15550000001")),
            )
        }
        assertFalse(HistoryMatch.keep(selector, "+15550000000", listOf("+15550000000")))
    }
}
