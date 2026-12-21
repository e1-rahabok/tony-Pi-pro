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

class TonyBatteryApiTest {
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
    fun statusWithNewBatteryFields() {
        val s = TonyJson.parseStatus(
            """{"battery":{"percent":45,"level":"ok","source":"run-time estimate","confirmed":true,"run_minutes":33,"needs_check":false}}""",
        )
        assertTrue(s.battery.confirmed); assertEquals(33, s.battery.runMinutes); assertFalse(s.battery.needsCheck)
        val state = s.battery.toState()!!
        assertTrue(state.confirmed); assertEquals(33, state.runMinutes); assertFalse(state.needsCheck)
    }

    @Test
    fun statusWithoutNewBatteryFieldsUsesDefaults() {
        val s = TonyJson.parseStatus("""{"battery":{"percent":45,"level":"ok"}}""")
        assertFalse(s.battery.confirmed); assertNull(s.battery.runMinutes); assertFalse(s.battery.needsCheck)
    }

    @Test
    fun needsCheckIsCarriedToTheState() {
        val state = TonyBattery(percent = 50, needsCheck = true).toState()!!
        assertTrue(state.needsCheck); assertFalse(state.confirmed)
    }

    @Test
    fun voltsPostsToTheRightPath() {
        val seen = mutableListOf<Fake>()
        val r = client("""{"ok":true,"percent":45}""", seen).batteryVolts(11.5)
        assertTrue(r.ok); assertEquals(45, r.percent)
        val c = seen.single()
        assertEquals("/battery/volts", c.url.path); assertEquals("POST", c.requestMethod); assertEquals(9040, c.url.port)
        assertEquals("""{"volts":11.5}""", c.sent.toString())
    }

    @Test
    fun voltsErrorTextIsKept() {
        val r = client("""{"ok":false,"error":"Voltage must be 9.0 to 12.7"}""", mutableListOf()).batteryVolts(5.0)
        assertFalse(r.ok); assertEquals("Voltage must be 9.0 to 12.7", r.error)
    }

    @Test
    fun chargedPostsToTheRightPath() {
        val seen = mutableListOf<Fake>()
        val r = client("""{"ok":true,"percent":100}""", seen).batteryCharged()
        assertTrue(r.ok); assertEquals(100, r.percent)
        val c = seen.single()
        assertEquals("/battery/charged", c.url.path); assertEquals("POST", c.requestMethod)
        assertEquals("{}", c.sent.toString())
    }

    @Test
    fun sharpnessIsReadAndNullWithoutAPicture() {
        val seen = mutableListOf<Fake>()
        assertEquals(212.5, client("""{"sharpness":212.5}""", seen).sharpness())
        assertNull(client("""{"sharpness":null}""", seen).sharpness())
        assertTrue(seen[0].url.path == "/sharpness")
    }
}
