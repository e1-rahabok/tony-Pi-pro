package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL

class TonyWifiTest {
    private class Fake(url: URL, val reply: String) : HttpURLConnection(url) {
        val sent = ByteArrayOutputStream()
        override fun connect() {}
        override fun disconnect() {}
        override fun usingProxy() = false
        override fun getResponseCode() = 200
        override fun getOutputStream() = sent
        override fun getInputStream() = ByteArrayInputStream(reply.toByteArray())
    }

    private fun client(reply: String, seen: MutableList<Fake>) =
        TonyClient("robot.test", open = { Fake(it, reply).also(seen::add) })

    @Test
    fun parsesFullInfo() {
        val i = TonyWifiJson.parseInfo(
            """{"connected":true,"ssid":"HomeNet","signal":72,"ip":"192.168.1.20","mode":"client",
            "hotspot":{"active":false,"ssid":"E2-4F3A","password":"abcd1234ef"},
            "saved":[{"name":"HomeNet","active":true},{"name":"Phone hotspot","active":false}],"extra":1}""",
        )
        assertTrue(i.connected); assertEquals("HomeNet", i.ssid); assertEquals(72, i.signal); assertEquals("client", i.mode)
        assertEquals("E2-4F3A", i.hotspot.ssid); assertEquals(2, i.saved.size); assertTrue(i.saved[0].active)
        assertFalse(i.hotspot.toString().contains("abcd1234ef"))
    }

    @Test
    fun parsesTheFiveStepsAndTheKindOfEachNetwork() {
        val i = TonyWifiJson.parseInfo(
            """{"connected":true,"ssid":"HomeNet","mode":"client",
            "saved":[{"name":"HomeNet","active":true,"kind":"home"},{"name":"Phone","kind":"phone"},{"name":"Cafe"}],
            "link":{"failed":"address_given","summary":"Last step that worked: Joined. Failed: Address given.","mode":"client",
            "steps":[{"key":"seen","label":"Seen","ok":true,"checked":true,"text":"in the list"},
                     {"key":"joined","label":"Joined","ok":true,"checked":true,"text":"Joined HomeNet."},
                     {"key":"address_given","label":"Address given","ok":false,"checked":true,"text":"no IPv4"},
                     {"key":"gateway_reached","label":"Gateway reached","ok":false,"checked":false,"text":"Not checked yet."},
                     {"key":"internet_reached","label":"Internet reached","ok":false,"checked":false,"text":"Not checked yet."}]}}""",
        )
        assertEquals(5, i.link.steps.size); assertEquals("address_given", i.link.failed)
        assertTrue(i.link.steps[1].ok); assertFalse(i.link.steps[2].ok); assertFalse(i.link.steps[3].checked)
        assertEquals(WifiKind.HOME, i.saved[0].kindOf); assertEquals(WifiKind.PHONE, i.saved[1].kindOf)
        assertEquals(WifiKind.OTHER, i.saved[2].kindOf)   // an older robot sends no kind
    }

    @Test
    fun oldRobotsWithoutStepsStillParse() {
        val i = TonyWifiJson.parseInfo("""{"connected":true,"ssid":"X","mode":"client"}""")
        assertTrue(i.link.steps.isEmpty()); assertEquals("", i.link.failed)
    }

    @Test
    fun kindsCycleHomePhoneOther() {
        assertEquals(WifiKind.PHONE, WifiKind.HOME.next()); assertEquals(WifiKind.OTHER, WifiKind.PHONE.next()); assertEquals(WifiKind.HOME, WifiKind.OTHER.next())
        assertEquals(WifiKind.OTHER, WifiKind.from("nonsense"))
    }

    @Test
    fun addAndKindSendTheKind() {
        val seen = mutableListOf<Fake>()
        client("""{"ok":true}""", seen).wifiAdd("Hotel", "pass12345", WifiKind.PHONE)
        assertTrue(seen[0].sent.toString().contains(""""kind":"phone""""))
        client("""{"ok":true}""", seen).wifiKind("Hotel", WifiKind.HOME)
        assertTrue(seen[1].sent.toString().contains(""""kind":"home"""")); assertFalse(seen[1].sent.toString().contains("password"))
    }

    @Test
    fun parsesMinimalInfo() {
        val i = TonyWifiJson.parseInfo("""{"signal":null}""")
        assertFalse(i.connected); assertNull(i.signal); assertEquals("none", i.mode); assertTrue(i.saved.isEmpty()); assertEquals("", i.ip)
    }

    @Test
    fun parsesScanAndErrorReply() {
        val s = TonyWifiJson.parseScan("""{"networks":[{"ssid":"Cafe","signal":55,"secured":true,"saved":false,"active":false}]}""")
        assertEquals("Cafe", s.networks.single().ssid); assertEquals(55, s.networks.single().signal)
        val r = TonyWifiJson.parseReply("""{"ok":false,"error":"Cannot forget the active network"}""")
        assertFalse(r.ok); assertEquals("Cannot forget the active network", r.error)
        assertTrue(TonyWifiJson.parseReply("""{"ok":true,"started":true}""").started)
    }

    @Test
    fun addSendsTheRightBodyToTheRightPath() {
        val seen = mutableListOf<Fake>()
        val reply = client("""{"ok":true}""", seen).wifiAdd("Cafe \"1\"", "pa\\ss")
        assertTrue(reply.ok)
        val c = seen.single()
        assertEquals("/wifi/add", c.url.path); assertEquals("POST", c.requestMethod); assertEquals(9040, c.url.port)
        assertEquals("""{"ssid":"Cafe \"1\"","password":"pa\\ss","kind":"other"}""", c.sent.toString())
    }

    @Test
    fun scanUsesALongReadTimeoutAndUseSendsOnlyTheName() {
        val seen = mutableListOf<Fake>()
        client("""{"networks":[]}""", seen).wifiScan()
        assertEquals(TonyClient.SCAN_TIMEOUT_MS, seen.single().readTimeout)
        seen.clear()
        client("""{"ok":true,"started":true}""", seen).wifiUse("HomeNet")
        assertEquals("""{"ssid":"HomeNet"}""", seen.single().sent.toString())
        assertEquals("/wifi/use", seen.single().url.path)
    }
}
