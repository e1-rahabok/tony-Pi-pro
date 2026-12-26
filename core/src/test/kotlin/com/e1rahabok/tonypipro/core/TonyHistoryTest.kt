package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL

class TonyHistoryTest {
    private class Fake(url: URL, val reply: String) : HttpURLConnection(url) {
        override fun connect() {}
        override fun disconnect() {}
        override fun usingProxy() = false
        override fun getResponseCode() = 200
        override fun getOutputStream() = ByteArrayOutputStream()
        override fun getInputStream() = ByteArrayInputStream(reply.toByteArray())
    }

    private fun series(vararg v: Pair<Double, Double>) =
        HistorySeries("pct", "session", v.first().first, v.last().first, v.map { HistoryPoint(it.first, it.second) }, emptyList())

    @Test
    fun theTrendIgnoresReadingsBeforeATypedVoltage() {
        // falls 30 % an hour, a typed voltage lifts it from 40 to 80, then it falls 30 % an hour again
        val pts = (0..10).map { it * 600.0 to 70.0 - it * 5.0 } + (11..20).map { it * 600.0 to 80.0 - (it - 11) * 5.0 }
        val s = series(*pts.toTypedArray()).copy(markers = listOf(HistoryMarker(11 * 600.0, "volts", "display 12.1 V")))
        assertTrue(s.slopePerHour()!! > -30.0 + 10)                    // across the jump the line is wrong
        assertEquals(-30.0, s.slopePerHourSinceLastNote()!!, 0.01)     // after it, the real rate
        assertEquals(-30.0, series(*pts.take(11).toTypedArray()).slopePerHourSinceLastNote()!!, 0.01)  // no note: the whole run
    }

    @Test
    fun aChatIsReadAgainOnlyWhenItHasNewLines() {
        assertTrue(SessionInfo(lines = 4).chatCopyIsOld(null))
        assertTrue(SessionInfo(lines = 4).chatCopyIsOld(2))
        assertFalse(SessionInfo(lines = 4).chatCopyIsOld(4))
        assertFalse(SessionInfo(lines = 0).chatCopyIsOld(null))
        assertFalse(SessionInfo(lines = 900).chatCopyIsOld(500))      // E2 sends no more than 500
    }

    @Test
    fun aSeriesIsReadWithItsPointsAndMarkers() {
        val s = TonyHistoryJson.parseSeries(
            """{"metric":"pct","range":"24h","since":100.0,"until":900.0,"points":[[100.5,90.0],[160.5,89.5]],
               "markers":[{"at":120.0,"kind":"volts","text":"display 11.7 V"}],"extra":1}""",
        )
        assertEquals(2, s.points.size)
        assertEquals(89.5, s.last)
        assertEquals("volts", s.markers.single().kind)
        assertEquals("24h", s.range)
    }

    @Test
    fun theExactLowestAndHighestComeFromTheRobotNotFromTheAveragedPoints() {
        val s = TonyHistoryJson.parseSeries("""{"metric":"pct","points":[[1.0,60.0],[2.0,62.0]],"min":20.0,"max":100.0}""")
        assertEquals(20.0, s.lowest); assertEquals(100.0, s.highest)
        val old = TonyHistoryJson.parseSeries("""{"metric":"pct","points":[[1.0,60.0],[2.0,62.0]]}""")      // a robot that sends no min or max
        assertEquals(60.0, old.lowest); assertEquals(62.0, old.highest)
    }

    @Test
    fun aBrokenPointIsSkippedAndAnEmptySeriesIsFine() {
        val s = TonyHistoryJson.parseSeries("""{"metric":"pct","points":[[1.0,2.0],[3.0],["x",5.0]]}""")
        assertEquals(1, s.points.size)
        val empty = TonyHistoryJson.parseSeries("""{"metric":"pct"}""")
        assertTrue(empty.points.isEmpty()); assertNull(empty.last); assertNull(empty.slopePerHour())
    }

    @Test
    fun theSlopeShowsAFallingBatteryInPercentPerHour() {
        // 1 point a minute for an hour, falling 0.5 a minute = 30 % an hour
        val pts = (0..60).map { 1000.0 + it * 60 to 100.0 - it * 0.5 }.toTypedArray()
        assertEquals(-30.0, series(*pts).slopePerHour()!!, 0.01)
    }

    @Test
    fun noSlopeFromTooLittleData() {
        assertNull(series(0.0 to 50.0, 60.0 to 49.0).slopePerHour())                 // only two points
        assertNull(series(0.0 to 50.0, 60.0 to 49.0, 120.0 to 48.0).slopePerHour())  // under 5 minutes
    }

    @Test
    fun theForecastSaysHowLongUntilTheShutdownLine() {
        assertEquals(60, BatteryForecast.minutesTo(20.0, 50.0, -30.0))               // 30 percent to go at 30 an hour
        assertNull(BatteryForecast.minutesTo(20.0, 50.0, -0.2))                      // not clearly falling
        assertNull(BatteryForecast.minutesTo(20.0, 50.0, 5.0))                       // charging
        assertNull(BatteryForecast.minutesTo(20.0, 15.0, -30.0))                     // already below the line
        assertNull(BatteryForecast.minutesTo(20.0, 50.0, null))
    }

    @Test
    fun runsAreServicesAndSessionsAndTheirWordsAreKept() {
        val s = TonyHistoryJson.parseSessions(
            """{"sessions":[{"id":5,"start":1.0,"end":null,"running":true,"duration_s":120,"start_pct":80.0,"end_pct":57.0,"reason":"running now","lines":4},
               {"id":4,"start":1.0,"end":9.0,"running":false,"duration_s":60,"reason":"no clean stop (power cut or crash)"}],"db_bytes":4096}""",
        )
        assertTrue(s.sessions[0].running); assertFalse(s.sessions[0].endedBadly); assertTrue(s.sessions[1].endedBadly)
        assertEquals("Running", s.sessions[0].endedShort); assertEquals("Power cut?", s.sessions[1].endedShort)
        assertEquals("Shut down", SessionInfo(reason = "clean shutdown").endedShort)
        assertEquals("Low battery", SessionInfo(reason = "low battery, clean shutdown").endedShort)
        assertEquals("Stopped", SessionInfo(reason = "E2 stopped (service stop or restart)").endedShort)
        assertEquals(4096, s.dbBytes); assertEquals(90, s.chatDays)                // a missing field gets its default
        val v = TonyHistoryJson.parseServices(
            """{"services":[{"name":"tonypi","state":"active","since_s":120,"restarts":1,"enabled":"enabled"},{"name":"wifi","state":"inactive","since_s":null},{"name":"ssh","group":"network","state":"active"}],
               "others":["cups","ModemManager"],"system":{"cpu_pct":14.2,"mem_pct":42.0},"history":{"on":true,"db_bytes":10}}""",
        )
        assertTrue(v.services[0].active); assertFalse(v.services[1].active); assertNull(v.services[1].sinceSeconds)
        assertEquals("e2", v.services[0].group); assertEquals("network", v.services[2].group)   // older robots send no group
        assertEquals(listOf("cups", "ModemManager"), v.others)
        assertEquals(14.2, v.system.cpuPercent); assertNull(v.system.diskFreeMb)
        val c = TonyHistoryJson.parseChat("""{"session":3,"lines":[{"at":5.0,"kind":"heard","text":"hi"}]}""")
        assertEquals("hi", c.lines.single().text)
    }

    @Test
    fun aGapInTheReadingsBreaksTheLine() {
        val pts = listOf(0.0, 60.0, 120.0, 180.0, 5000.0, 5060.0, 5120.0).map { HistoryPoint(it, 1.0) }
        val runs = ChartMath.runs(pts, ChartMath.gapSeconds(pts))
        assertEquals(listOf(4, 3), runs.map { it.size })                          // the robot was off between 180 s and 5000 s
        assertEquals(1, ChartMath.runs(pts.take(3), ChartMath.gapSeconds(pts.take(3))).size)
        assertTrue(ChartMath.runs(emptyList(), 60.0).isEmpty())
    }

    @Test
    fun theAxisCoversTheDataAndTheGuideLines() {
        val (lo, hi) = ChartMath.bounds(52.0, 60.0, include = listOf(70.0, 80.0))
        assertTrue(lo < 52.0 && hi > 80.0)
        val (a, b) = ChartMath.bounds(5.0, 5.0)                                    // a flat line still gets a height
        assertTrue(b - a > 1.0)
    }

    @Test
    fun theNearestPointIsFoundForATouch() {
        val pts = listOf(HistoryPoint(10.0, 1.0), HistoryPoint(20.0, 2.0), HistoryPoint(40.0, 3.0))
        assertEquals(2, ChartMath.nearest(pts, 38.0)); assertEquals(0, ChartMath.nearest(pts, -5.0)); assertNull(ChartMath.nearest(emptyList(), 1.0))
    }

    @Test
    fun theClientAsksForTheRightPathsAndParsesTheAnswers() {
        val seen = mutableListOf<URL>()
        fun client(reply: String) = TonyClient("robot.test", open = { seen += it; Fake(it, reply) })
        val s = client("""{"metric":"temp_c","points":[[1.0,50.0]]}""").history("temp_c", "7d", 60)
        assertEquals("/history?metric=temp_c&range=7d&points=60", seen.last().file); assertEquals(50.0, s.last)
        client("""{"sessions":[]}""").sessions(10); assertEquals("/sessions?n=10", seen.last().file)
        client("""{"session":3,"lines":[]}""").sessionChat(3); assertEquals("/sessions/3/chat", seen.last().file)
        assertNotNull(client("""{"services":[]}""").services()); assertEquals("/services", seen.last().file)
        client("{}").clearHistory(); assertEquals("/history/clear", seen.last().file)
    }
}
