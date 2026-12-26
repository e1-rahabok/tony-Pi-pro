package com.e1rahabok.tonypipro.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.math.max
import kotlin.math.min

/** One reading: [t] is seconds since 1970, [v] the value. */
data class HistoryPoint(val t: Double, val v: Double)

/** A note on a chart: a display voltage someone typed, a charge, a Wi-Fi failure, a get-up. */
@Serializable
data class HistoryMarker(val at: Double = 0.0, val kind: String = "", val text: String = "")

/** A chart's data from `GET /history`. Gaps (nothing recorded) are left as gaps. */
data class HistorySeries(
    val metric: String,
    val range: String,
    val since: Double,
    val until: Double,
    val points: List<HistoryPoint>,
    val markers: List<HistoryMarker>,
    /** The exact lowest and highest reading in the range, from the robot. The points are averages, so they can hide a short dip. */
    val minValue: Double? = null,
    val maxValue: Double? = null,
) {
    val last: Double? get() = points.lastOrNull()?.v
    val lowest: Double? get() = minValue ?: points.minOfOrNull { it.v }
    val highest: Double? get() = maxValue ?: points.maxOfOrNull { it.v }
    val average: Double? get() = if (points.isEmpty()) null else points.sumOf { it.v } / points.size

    /**
     * Change per hour, from a straight line fitted through the points. Null when there are fewer than 3 points or less than
     * 5 minutes of data, because a line through almost nothing says nothing.
     */
    fun slopePerHour(): Double? = slope(points)

    /**
     * The same, but only from the readings after the last typed voltage or charge. Such a note moves the estimate in one step, and a
     * line fitted across that step would say the battery is rising.
     */
    fun slopePerHourSinceLastNote(kinds: Set<String> = setOf("volts", "charged")): Double? {
        val lastNote = markers.filter { it.kind in kinds }.maxOfOrNull { it.at } ?: return slopePerHour()
        return slope(points.filter { it.t >= lastNote })
    }

    private fun slope(points: List<HistoryPoint>): Double? {
        if (points.size < 3) return null
        val spanSeconds = points.last().t - points.first().t
        if (spanSeconds < 300) return null
        val t0 = points.first().t
        val xs = points.map { (it.t - t0) / 3600.0 }
        val mx = xs.average()
        val my = points.map { it.v }.average()
        var num = 0.0
        var den = 0.0
        for (i in points.indices) { num += (xs[i] - mx) * (points[i].v - my); den += (xs[i] - mx) * (xs[i] - mx) }
        return if (den == 0.0) null else num / den
    }
}

/** Looks ahead on the battery chart: how long until the estimate reaches a level, if it keeps falling at the same rate. */
object BatteryForecast {
    /** Minutes until [level] percent, or null when the battery is not falling clearly (at least 1 percent an hour) or is already there. */
    fun minutesTo(level: Double, now: Double, slopePerHour: Double?): Int? {
        if (slopePerHour == null || slopePerHour > -1.0 || now <= level) return null
        return ((now - level) / -slopePerHour * 60.0).toInt()
    }
}

/** One run of E2: from switch-on (or a restart of E2) to its end. */
@Serializable
data class SessionInfo(
    val id: Int = 0,
    val start: Double = 0.0,
    val end: Double? = null,
    val running: Boolean = false,
    @SerialName("duration_s") val durationSeconds: Long = 0,
    @SerialName("start_pct") val startPercent: Double? = null,
    @SerialName("end_pct") val endPercent: Double? = null,
    val reason: String = "",
    val lines: Int = 0,
    @SerialName("gemini_calls") val geminiCalls: Int = 0,
    @SerialName("gemini_errors") val geminiErrors: Int = 0,
    @SerialName("temp_max") val tempMax: Double? = null,
) {
    /** True when the run ended without a clean stop (power cut or crash). */
    val endedBadly: Boolean get() = reason.startsWith("no clean stop")

    /** True when a saved copy of this run's chat with [savedLines] lines (null for no copy) is missing something. E2 sends at most [CHAT_LIMIT] lines. */
    fun chatCopyIsOld(savedLines: Int?): Boolean = lines > 0 && savedLines != minOf(lines, CHAT_LIMIT)

    /** How the run ended, in one or two words for a table. */
    val endedShort: String get() = when {
        running -> "Running"
        endedBadly -> "Power cut?"
        reason.startsWith("low battery") -> "Low battery"
        reason == "clean shutdown" -> "Shut down"
        reason.startsWith("E2 stopped") -> "Stopped"
        else -> reason
    }

    companion object {
        const val CHAT_LIMIT = 500
    }
}

@Serializable
data class SessionsReply(
    val sessions: List<SessionInfo> = emptyList(),
    @SerialName("db_bytes") val dbBytes: Long = 0,
    @SerialName("detail_days") val detailDays: Int = 30,
    @SerialName("chat_days") val chatDays: Int = 90,
)

@Serializable
data class ChatReply(val session: Int = 0, val lines: List<TonyLine> = emptyList())

/** One service on the robot, from `systemctl`. [sinceSeconds] is how long it has been active. */
@Serializable
data class ServiceInfo(
    val name: String = "",
    val unit: String = "",
    /** "e2" (our program and the factory software), "network" or "sound". Older robots send none, and every service then counts as "e2". */
    val group: String = "e2",
    val state: String = "unknown",
    val detail: String = "",
    val enabled: String = "",
    @SerialName("since_s") val sinceSeconds: Long? = null,
    val restarts: Int = 0,
) {
    val active: Boolean get() = state == "active"
}

@Serializable
data class SystemInfo(
    @SerialName("cpu_pct") val cpuPercent: Double? = null,
    @SerialName("mem_pct") val memPercent: Double? = null,
    @SerialName("mem_total_mb") val memTotalMb: Int? = null,
    @SerialName("disk_free_mb") val diskFreeMb: Long? = null,
    @SerialName("disk_total_mb") val diskTotalMb: Long? = null,
    val load1: Double? = null,
    @SerialName("uptime_s") val uptimeSeconds: Long? = null,
    val cpus: Int? = null,
)

@Serializable
data class HistoryFile(val on: Boolean = true, @SerialName("db_bytes") val dbBytes: Long = 0)

@Serializable
data class ServicesReply(
    val services: List<ServiceInfo> = emptyList(),
    /** Other services that are running and that we do not list by name. */
    val others: List<String> = emptyList(),
    val system: SystemInfo = SystemInfo(),
    val history: HistoryFile = HistoryFile(),
)

object TonyHistoryJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }

    fun parseSeries(text: String): HistorySeries {
        val o: JsonObject = json.parseToJsonElement(text).jsonObject
        val points = (o["points"] as? JsonArray).orEmpty().mapNotNull { p ->
            val a = p.jsonArray
            val t = a.getOrNull(0)?.jsonPrimitive?.doubleOrNull
            val v = a.getOrNull(1)?.jsonPrimitive?.doubleOrNull
            if (t == null || v == null) null else HistoryPoint(t, v)
        }
        val markers = (o["markers"] as? JsonArray).orEmpty().map { json.decodeFromJsonElement(HistoryMarker.serializer(), it) }
        return HistorySeries(
            metric = o["metric"]?.jsonPrimitive?.content.orEmpty(),
            range = o["range"]?.jsonPrimitive?.content.orEmpty(),
            since = o["since"]?.jsonPrimitive?.doubleOrNull ?: 0.0,
            until = o["until"]?.jsonPrimitive?.doubleOrNull ?: 0.0,
            points = points,
            markers = markers,
            minValue = o["min"]?.jsonPrimitive?.doubleOrNull,
            maxValue = o["max"]?.jsonPrimitive?.doubleOrNull,
        )
    }

    fun parseSessions(text: String): SessionsReply = json.decodeFromString(SessionsReply.serializer(), text)
    fun parseChat(text: String): ChatReply = json.decodeFromString(ChatReply.serializer(), text)
    fun parseServices(text: String): ServicesReply = json.decodeFromString(ServicesReply.serializer(), text)
}

/** Axis maths for the charts, kept here so it can be tested. */
object ChartMath {
    /** A low and high for the vertical axis that covers [lo]..[hi] plus every value in [include] (guide lines), with a little room. */
    fun bounds(lo: Double, hi: Double, include: List<Double> = emptyList()): Pair<Double, Double> {
        var a = min(lo, include.minOrNull() ?: lo)
        var b = max(hi, include.maxOrNull() ?: hi)
        if (b - a < 1e-9) { a -= 1.0; b += 1.0 }
        val pad = (b - a) * 0.08
        return (a - pad) to (b + pad)
    }

    /** Splits a line into runs wherever two readings are further apart than [gapSeconds], so a switched-off robot shows as a gap. */
    fun runs(points: List<HistoryPoint>, gapSeconds: Double): List<List<HistoryPoint>> {
        if (points.isEmpty()) return emptyList()
        val out = mutableListOf(mutableListOf(points.first()))
        for (i in 1 until points.size) {
            if (points[i].t - points[i - 1].t > gapSeconds) out += mutableListOf(points[i]) else out.last() += points[i]
        }
        return out
    }

    /** How far apart readings must be before the line breaks: 3 times the usual spacing, and never less than 3 minutes. */
    fun gapSeconds(points: List<HistoryPoint>): Double {
        if (points.size < 3) return Double.MAX_VALUE
        val d = points.zipWithNext { a, b -> b.t - a.t }.sorted()
        return max(180.0, d[d.size / 2] * 3.0)
    }

    /** The index of the point nearest to time [t], or null when there are none. */
    fun nearest(points: List<HistoryPoint>, t: Double): Int? =
        points.indices.minByOrNull { kotlin.math.abs(points[it].t - t) }
}
