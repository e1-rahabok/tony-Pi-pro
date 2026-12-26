package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

/** The demo is read through the real client, so a screen that works with E2 works with the demo. */
class DemoE2Test {
    private var now = 1_800_000_000_000L
    private val demo = DemoE2 { now }
    private val client = TonyClient(DemoE2.ROBOT.host, open = demo::open)

    @Test
    fun theDashboardHasSomethingToShow() {
        val s = client.status()
        assertEquals(78, s.battery.percent)
        assertEquals(BatteryLevel.OK, s.battery.toState()!!.level)
        assertNotNull(s.battery.estimates)
        assertTrue(s.dance.list.isNotEmpty())
        assertEquals(4, client.transcript(30).size)
        assertNotNull(client.sharpness())
    }

    @Test
    fun aTypedMessageGetsAnAnswerAfterAMoment() {
        client.ask("Tell me a joke")
        assertEquals("thinking", client.status().state)
        assertEquals("heard", client.transcript().last().kind)
        now += 2500
        assertEquals("speaking", client.status().state)
        assertEquals("said", client.transcript().last().kind)
        now += 5000
        assertEquals("idle", client.status().state)
    }

    @Test
    fun stopEndsADanceAndAnAnswer() {
        assertNull(client.dance("dance1"))
        client.ask("Hello")
        assertEquals("dance1", client.status().dance.now)
        client.stop()
        now += 2500
        assertEquals("", client.status().dance.now)
        assertEquals("heard", client.transcript().last().kind)
        assertNotNull(client.dance("no such dance"))
    }

    @Test
    fun everyChartAndEveryRunHasData() {
        for (range in listOf("session", "24h", "7d", "30d")) {
            for (metric in TonyClient.CHART_METRICS) {
                val s = client.history(metric, range)
                assertTrue(s.points.size >= 3, "$metric $range")
                assertTrue(s.points.zipWithNext().all { (a, b) -> a.t < b.t }, "$metric $range is in time order")
            }
        }
        val runs = client.sessions().sessions
        assertEquals(7, runs.size)
        assertTrue(runs.first().running)
        for (r in runs) assertEquals(r.lines, client.sessionChat(r.id).lines.size)
        assertTrue(client.services().services.isNotEmpty())
        client.clearHistory()
        assertEquals(1, client.sessions().sessions.size)
    }

    @Test
    fun changesAreKeptWhileTheDemoRuns() {
        assertEquals(100, client.batteryCharged().percent)
        assertEquals(100, client.status().battery.percent)
        assertEquals(1, client.history("pct", "session").markers.size)
        assertTrue(client.batteryVolts(11.5).percent!! in 50..70)
        client.mute(true)
        assertTrue(client.status().muted)
        assertEquals(30, client.saveSettings(TonySettingsJson.changes(volume = 30)).volume)
        assertTrue(client.saveSettings(TonySettingsJson.changes(character = "New")).character_changed)
        assertFalse(client.saveSettings(TonySettingsJson.changes(builtInCharacter = true)).character_changed)
        client.wifiAdd("Cafe", "secret", WifiKind.OTHER)
        assertTrue(client.wifi().saved.any { it.name == "Cafe" })
        assertTrue(client.wifiScan().networks.isNotEmpty())
        assertFalse(client.bluetoothPair().ok)
        assertFalse(client.bluetoothForget().saved)
    }

    @Test
    fun aLongDemoIsNotInterruptedByALowBattery() {
        now += 8 * 3600_000L
        assertEquals(BatteryLevel.OK, client.status().battery.toState()!!.level)
    }
}
