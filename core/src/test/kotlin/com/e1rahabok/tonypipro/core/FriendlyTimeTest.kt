package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Test
import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.jupiter.api.Assertions.assertEquals

class FriendlyTimeTest {
    private val sg = ZoneId.of("Asia/Singapore")
    private fun at(day: Int, h: Int, m: Int) = ZonedDateTime.of(2026, 12, day, h, m, 0, 0, sg).toInstant().toEpochMilli()

    @Test fun `clock time uses a twelve hour clock with am and pm`() {
        assertEquals("8:12 am", FriendlyTime.clockTime(at(17, 8, 12), sg))
        assertEquals("10:11 pm", FriendlyTime.clockTime(at(16, 22, 11), sg))
        assertEquals("12:00 pm", FriendlyTime.clockTime(at(17, 12, 0), sg))
        assertEquals("12:05 am", FriendlyTime.clockTime(at(17, 0, 5), sg))
    }

    @Test fun `day and time says today, yesterday, a weekday or the date`() {
        val now = at(17, 8, 30)
        assertEquals("today 8:12 am", FriendlyTime.dayAndTime(at(17, 8, 12), now, sg))
        assertEquals("yesterday 10:11 pm", FriendlyTime.dayAndTime(at(16, 22, 11), now, sg))
        assertEquals("Mon 9:00 am", FriendlyTime.dayAndTime(at(14, 9, 0), now, sg))      // 14 Dec 2026 is a Monday
        assertEquals("1 Dec, 9:00 am", FriendlyTime.dayAndTime(at(1, 9, 0), now, sg))
    }

    @Test fun `yesterday is decided by the calendar day, not by 24 hours`() {
        assertEquals("yesterday 11:50 pm", FriendlyTime.dayAndTime(at(16, 23, 50), at(17, 0, 10), sg))
    }

    @Test fun `durations are short`() {
        assertEquals("under a minute", FriendlyTime.duration(30_000))
        assertEquals("43 min", FriendlyTime.duration(43 * 60_000L))
        assertEquals("1 h", FriendlyTime.duration(60 * 60_000L))
        assertEquals("1 h 5 min", FriendlyTime.duration(65 * 60_000L))
    }

    @Test
    fun aListHasOneHeadingForEachDay() {
        val now = at(17, 9, 0)
        assertEquals("Today", FriendlyTime.dayHeading(at(17, 0, 5), now, sg))
        assertEquals("Yesterday", FriendlyTime.dayHeading(at(16, 23, 59), now, sg))
        assertEquals("Tue 15 Dec", FriendlyTime.dayHeading(at(15, 8, 0), now, sg))
    }
}
