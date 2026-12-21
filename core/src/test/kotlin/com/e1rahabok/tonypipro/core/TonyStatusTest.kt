package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class TonyStatusTest {
    @Test
    fun saysWhetherE2IsTalkingInRealTime() {
        fun text(json: String) = TonyJson.parseStatus(json).talkModeText()
        assertTrue(text("""{"talk_mode":"real time"}""").startsWith("Real time"))
        assertTrue(text("""{"talk_mode":"turn by turn"}""").startsWith("Turn by turn"))
        assertTrue(text("""{"talk_mode":""}""").contains("is real time"))
        assertTrue(text("""{"talk_mode":"","real_time":false}""").startsWith("Real time is not working"))
    }

    @Test
    fun saysWhenE2sVoiceComesBackInThePhonesTimeZone() {
        val g = TonyJson.parseStatus("""{"gemini":{"voice_back_at":1768118400}}""").gemini   // 11 Jan 2026, 08:00 UTC
        assertTrue(g.voiceNotice(java.time.ZoneId.of("Asia/Singapore"))!!.contains("about 4:00 pm"))
        assertNull(TonyJson.parseStatus("""{"gemini":{"voice_back_at":null}}""").gemini.voiceNotice(java.time.ZoneId.of("UTC")))
    }

    private val sample = """
        {"version":"0.1.0","state":"idle","time":"2026-12-16T14:03:10+08:00","uptime_s":4210,"muted":false,"speaking":false,
         "who":"Iwan Rahabok","last_heard":"Tell me about you.","last_said":"I am Tony!","last_wake_s_ago":35,
         "battery":{"volts":12.31,"percent":88,"minutes_left":95,"minutes_measured":true,"charging":false,"level":"ok"},
         "gemini":{"calls":12,"errors":1,"last_error":"HTTP 429 (quota)","last_error_s_ago":90,"quota_blocked":true,"credit_gone":true},
         "camera_ok":true,"faces_ready":true,"photos_signed_in":false,
         "motion":{"last_gesture":"shrug","paused_s":0,"last_error":"","legs_enabled":false,"fidgets":7},
         "health":{"cpu_temp_c":51.6,"wifi_dbm":-39,"load1":0.4},"something_new":1}
    """.trimIndent()

    @Test
    fun parsesTheShutdownReportAndDefaultsToNone() {
        val st = TonyJson.parseStatus("""{"state":"shutting down","shutdown":{"active":true,"steps":[{"t":"2026-12-16T18:40:01+08:00","text":"Shutdown requested"},{"t":"2026-12-16T18:40:04+08:00","text":"Memory and files saved to disk"}]}}""")
        assertTrue(st.shutdown.active)
        assertEquals(listOf("Shutdown requested", "Memory and files saved to disk"), st.shutdown.steps.map { it.text })
        val none = TonyJson.parseStatus("""{"state":"idle"}""")
        assertFalse(none.shutdown.active); assertTrue(none.shutdown.steps.isEmpty())
    }

    @Test
    fun parsesTheFullStatus() {
        val s = TonyJson.parseStatus(sample)
        assertEquals("idle", s.state)
        assertEquals("Iwan Rahabok", s.who)
        assertEquals(88, s.battery.percent)
        assertEquals(95, s.battery.minutesLeft)
        assertTrue(s.battery.minutesMeasured)
        assertEquals(12.31, s.battery.volts!!, 0.001)
        assertTrue(s.gemini.quotaBlocked)
        assertTrue(s.gemini.creditGone)
        assertEquals(90, s.gemini.lastErrorSecondsAgo)
        assertEquals(-39, s.health.wifiDbm)
        assertEquals("shrug", s.motion.lastGesture)
        assertTrue(s.cameraOk)
        assertFalse(s.photosSignedIn)
    }

    @Test
    fun toleratesNullsAndMissingFields() {
        val s = TonyJson.parseStatus("""{"state":"starting","who":null,"last_wake_s_ago":null,"battery":{"volts":null,"percent":null,"level":"unknown"}}""")
        assertEquals("starting", s.state)
        assertNull(s.who)
        assertNull(s.lastWakeSecondsAgo)
        assertNull(s.battery.percent)
        assertEquals(0, s.gemini.calls)
    }

    @Test
    fun parsesTheDances_andAnOlderRobotHasNone() {
        val s = TonyJson.parseStatus("""{"dance":{"now":"wave","list":[{"id":"wave","label":"Wave","seconds":4}]}}""")
        assertEquals("wave", s.dance.now)
        assertEquals(TonyDance("wave", "Wave", 4), s.dance.list.single())
        assertEquals(emptyList<TonyDance>(), TonyJson.parseStatus("{}").dance.list)
    }

    @Test
    fun parsesTheTranscript() {
        val lines = TonyJson.parseTranscript("""[{"at":1797400000.5,"kind":"heard","text":"hello"},{"at":1797400003.1,"kind":"said","text":"Hi!"}]""")
        assertEquals(2, lines.size)
        assertEquals("said", lines[1].kind)
        assertEquals("hello", lines[0].text)
    }

    @Test
    fun tonyBatteryBecomesTheAppsBatteryState() {
        val s = TonyJson.parseStatus(sample).battery.toState()!!
        assertEquals(88, s.percent)
        assertEquals(95, s.minutesLeft)
        assertEquals(BatteryLevel.OK, s.level)
        assertEquals(BatteryLevel.CRITICAL, TonyBattery(percent = 18, level = "stop").toState()!!.level)
        assertNull(TonyBattery().toState())
    }

    @Test
    fun estimatesPerKindOfUseAreKept_andAreMissingFromOlderRobots() {
        val e = TonyBatteryEstimates(asleep = 94, waiting = 67, active = 47, moving = 28)
        assertEquals(28, TonyBattery(percent = 70, level = "ok", estimates = e).toState()!!.estimates!!.moving)
        assertNull(TonyBattery(percent = 70, level = "ok").toState()!!.estimates)
        val parsed = TonyJson.parseStatus("""{"battery":{"percent":70,"level":"ok","estimates":{"asleep":90,"active":45}}}""").battery
        assertEquals(90, parsed.estimates!!.asleep)
        assertNull(parsed.estimates!!.moving)
    }

    @Test
    fun runTimeEstimateIsMarkedAsEstimated() {
        assertEquals(true, TonyBattery(percent = 70, level = "ok", source = "run-time estimate").toState()!!.estimated)
        assertEquals(false, TonyBattery(percent = 70, level = "ok", source = "board").toState()!!.estimated)
        assertEquals(false, TonyBattery(percent = 70, level = "ok").toState()!!.estimated)
    }
}
