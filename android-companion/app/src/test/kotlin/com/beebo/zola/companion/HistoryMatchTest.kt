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

    @Test
    fun wholeNumbersMatchAfterDroppingOnlyTheCountryCode() {
        // Rule: compare normalised whole numbers. Digits only. Ignore only the US country code
        // (last 10 digits of a US number). Never a substring or a partial suffix.
        val forms = listOf("+1 (555) 010-1091", "5550101091", "15550101091")
        for (left in forms) {
            for (right in forms) {
                assertTrue("$left ~ $right", HistoryMatch.keep(left, right, listOf(right)))
                assertTrue("$left ~ $right", DigitKey.same(left, right))
            }
        }
        assertFalse(DigitKey.same("5550101091", "5550101092"))
        assertFalse(DigitKey.same("5550101091", "5559991091"))
        assertFalse(HistoryMatch.keep("5550101091", "5559991091", listOf("5559991091")))
        assertFalse(DigitKey.same("5550101091", "1091"))
        assertFalse(DigitKey.same("5550101091", "0101091"))
        assertFalse(DigitKey.same("5550101091", "32665"))
        assertFalse(HistoryMatch.keep("5550101091", "32665", listOf("32665")))
        assertFalse(HistoryMatch.keep("32665", "5550101091", listOf("5550101091")))
    }
}
