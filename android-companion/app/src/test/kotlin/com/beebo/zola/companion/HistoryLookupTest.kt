package com.beebo.zola.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HistoryLookupTest {
    private val contact = "+15551234567"
    private val self = "+15550000000"
    private val group = listOf(contact, self, "+15550000001", "+15550000002")

    @Test
    fun directTwoParticipantMmsNewerThanGroupRowsIsReturned() {
        val store = TableStore()
        repeat(200) { index ->
            store.addMms(
                id = 1_000L + index,
                dateMs = 1_000_000L + index,
                threadId = "61",
                participants = group,
            )
        }
        store.addMms(
            id = 50L,
            dateMs = 9_000_000L,
            threadId = "8",
            participants = listOf(contact, self),
        )
        val rows = HistoryLookup.history(store, contact, 200)
        assertTrue(rows.any { it.kind == "mms" && it.providerId == 50L })
        assertEquals(50L, rows.first().providerId)
        assertEquals(2, rows.first().participants.distinct().size)
        assertTrue(store.calls.none { it.selection.isEmpty() })
        assertTrue(store.calls.filter { it.table == "mms" }.all { it.sort.contains("date DESC") && it.limit in 1..200 })
        assertTrue(store.calls.none { it.table == "mms" && it.selection.startsWith("_id IN") })
    }

    @Test
    fun newerDirectMmsIsReturnedWhenGroupRowsAreOlder() {
        val store = TableStore()
        repeat(20) { index ->
            store.addMms(
                id = 100L + index,
                dateMs = 1_000L + index,
                threadId = "61",
                participants = group,
            )
        }
        store.addMms(
            id = 500L,
            dateMs = 9_000L,
            threadId = "8",
            participants = listOf(contact, self),
        )
        val rows = HistoryLookup.history(store, contact, 50)
        assertEquals(500L, rows.first().providerId)
        assertEquals(2, rows.first().participants.distinct().size)
    }

    @Test
    fun historyStaysFastWithNinetyTwoThousandMatchingMmsRows() {
        val store = TableStore()
        repeat(92_000) { index ->
            store.addMms(
                id = 1L + index,
                dateMs = 1_000L + index,
                threadId = "8",
                participants = listOf(contact, self),
            )
        }
        store.addMms(
            id = 200_000L,
            dateMs = 9_000_000L,
            threadId = "8",
            participants = listOf(contact, self),
        )
        val started = System.nanoTime()
        val rows = HistoryLookup.history(store, contact, 200)
        val elapsedMs = (System.nanoTime() - started) / 1_000_000
        assertEquals(200, rows.size)
        assertEquals(200_000L, rows.first().providerId)
        assertTrue(store.rowsRead <= 200)
        assertTrue(store.calls.filter { it.table == "mms" }.all { it.limit == 200 && it.selection.startsWith("thread_id IN") })
        assertTrue("lookup took ${elapsedMs}ms", elapsedMs < 2_000)
    }

    @Test
    fun groupThreadWithSingleGroupRecipientIdIsFoundFromARecentSend() {
        val store = TableStore()
        store.addMms(
            id = 1752L,
            dateMs = 9_000_000L,
            threadId = "1752",
            participants = group,
            listedRecipient = false,
            sender = contact,
        )
        val threads = store.threads(listOf(contact, "15551234567", "5551234567"), 200)
        val rows = HistoryLookup.history(store, contact, 50)
        assertTrue(threads.contains("1752"))
        assertTrue(rows.any { it.kind == "mms" && it.providerId == 1752L && it.threadId == "1752" })
        assertEquals(4, rows.first { it.providerId == 1752L }.participants.distinct().size)
    }
}

internal class TableStore : HistoryStore {
    data class Mms(
        val id: Long,
        val dateMs: Long,
        val threadId: String,
        val participants: List<String>,
        val listedRecipient: Boolean = true,
        val sender: String = participants.first(),
    )

    data class Call(
        val table: String,
        val selection: String,
        val sort: String,
        val limit: Int,
    )

    val calls = mutableListOf<Call>()
    var rowsRead = 0
    private val mmsRows = mutableListOf<Mms>()
    private val smsRows = mutableListOf<TextRecord>()

    fun addMms(
        id: Long,
        dateMs: Long,
        threadId: String,
        participants: List<String>,
        listedRecipient: Boolean = true,
        sender: String = participants.first(),
    ) {
        mmsRows.add(Mms(id, dateMs, threadId, participants, listedRecipient, sender))
    }

    override fun sms(selection: String, args: List<String>, sort: String, limit: Int): List<TextRecord> {
        require(selection.isNotEmpty()) { "sms query needs a selection" }
        require(limit > 0) { "sms query needs a limit" }
        calls.add(Call("sms", selection, sort, limit))
        val found = smsRows.filter { row ->
            row.threadId == args.firstOrNull() || row.senderRaw in args
        }.sortedByDescending { it.dateMs }.take(limit)
        rowsRead += found.size
        return found
    }

    override fun mms(selection: String, args: List<String>, sort: String, limit: Int): List<TextRecord> {
        require(selection.isNotEmpty()) { "mms query needs a selection" }
        require(limit > 0) { "mms query needs a limit" }
        require(sort.contains("date DESC")) { "mms query needs date DESC" }
        calls.add(Call("mms", selection, sort, limit))
        val found = mmsRows.filter { row -> matchesMms(row, selection, args) }
            .sortedByDescending { it.dateMs }
            .take(limit)
        rowsRead += found.size
        return found.map { it.toRecord() }
    }

    override fun threads(variants: List<String>, limit: Int): List<String> {
        require(limit > 0) { "thread query needs a limit" }
        calls.add(Call("threads", "recipient", "date DESC", limit))
        val listed = mmsRows.filter { row -> row.listedRecipient && row.participants.any { it in variants } }
            .map { it.threadId }
        val sent = mmsRows.filter { row -> row.sender in variants }
            .sortedByDescending { it.dateMs }
            .take(500)
            .map { it.threadId }
        return (sent + listed).distinct().take(limit)
    }

    private fun matchesMms(row: Mms, selection: String, args: List<String>): Boolean {
        if (selection.startsWith("_id IN")) return row.id.toString() in args
        if (selection.startsWith("thread_id IN")) return row.threadId in args
        if (selection.startsWith("thread_id=?")) return row.threadId == args.firstOrNull()
        return false
    }

    private fun Mms.toRecord() = TextRecord(
        kind = "mms",
        providerId = id,
        dateMs = dateMs,
        dateSentMs = dateMs,
        senderRaw = sender,
        body = "",
        direction = "in",
        threadId = threadId,
        participants = participants,
        creator = "com.google.android.apps.messaging",
        sendable = true,
        present = true,
        containsOtp = false,
        contentTypes = listOf("text/plain"),
        attachmentCount = 0,
        attachmentKind = null,
        partsMissing = false,
    )
}
