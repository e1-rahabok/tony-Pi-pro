package com.e1rahabok.tonypipro.core

import java.time.Instant
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import java.time.format.DateTimeFormatter
import java.util.Locale

/** Short, human wording for times and durations on the Connect screen ("8:12 am", "yesterday 10:11 pm", "43 min"). */
object FriendlyTime {
    private val clock = DateTimeFormatter.ofPattern("h:mm", Locale.ENGLISH)
    private val weekday = DateTimeFormatter.ofPattern("EEE", Locale.ENGLISH)
    private val dayMonth = DateTimeFormatter.ofPattern("d MMM", Locale.ENGLISH)

    /** "8:12 am", "10:11 pm", "12:00 pm". */
    fun clockTime(ms: Long, zone: ZoneId = ZoneId.systemDefault()): String {
        val t = Instant.ofEpochMilli(ms).atZone(zone)
        return clock.format(t) + if (t.hour < 12) " am" else " pm"
    }

    /** "today 8:12 am", "yesterday 10:11 pm", "Mon 8:12 am" within the last week, otherwise "15 Dec, 8:12 am". */
    fun dayAndTime(ms: Long, now: Long = System.currentTimeMillis(), zone: ZoneId = ZoneId.systemDefault()): String {
        val t = Instant.ofEpochMilli(ms).atZone(zone)
        val n = Instant.ofEpochMilli(now).atZone(zone)
        val days = ChronoUnit.DAYS.between(t.toLocalDate(), n.toLocalDate())
        val time = clockTime(ms, zone)
        return when {
            days <= 0L -> "today $time"
            days == 1L -> "yesterday $time"
            days in 2L..6L -> "${weekday.format(t)} $time"
            else -> "${dayMonth.format(t)}, $time"
        }
    }

    /** The heading of one day in a list: "Today", "Yesterday", otherwise "Wed 16 Dec". */
    fun dayHeading(ms: Long, now: Long = System.currentTimeMillis(), zone: ZoneId = ZoneId.systemDefault()): String {
        val t = Instant.ofEpochMilli(ms).atZone(zone)
        val days = ChronoUnit.DAYS.between(t.toLocalDate(), Instant.ofEpochMilli(now).atZone(zone).toLocalDate())
        return when {
            days <= 0L -> "Today"
            days == 1L -> "Yesterday"
            else -> "${weekday.format(t)} ${dayMonth.format(t)}"
        }
    }

    /** "15 Dec": for the time axis of a chart that covers days. */
    fun dayMonth(ms: Long, zone: ZoneId = ZoneId.systemDefault()): String = dayMonth.format(Instant.ofEpochMilli(ms).atZone(zone))

    /** "under a minute", "43 min", "1 h", "1 h 5 min". */
    fun duration(ms: Long): String {
        if (ms < 60_000) return "under a minute"
        val minutes = ms / 60_000
        if (minutes < 60) return "$minutes min"
        val h = minutes / 60
        val m = minutes % 60
        return if (m == 0L) "$h h" else "$h h $m min"
    }
}
