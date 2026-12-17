package com.e1rahabok.tonypipro.core

enum class BatteryLevel { OK, LOW, CRITICAL }

/** One smoothed battery reading. */
data class BatteryState(
    val volts: Double,
    val percent: Int,
    val level: BatteryLevel,
    /** Minutes until the 20 % line (where Tony shuts the robot down cleanly), or null when charging. */
    val minutesLeft: Int? = null,
    /** True when [minutesLeft] comes from the measured drop, false when it is the rough starting guess. */
    val minutesMeasured: Boolean = false,
    val charging: Boolean = false,
    /** True when the percent is Tony's run-time estimate (the board's number is not trusted), shown with a "~". */
    val estimated: Boolean = false,
    /** True when the owner has confirmed a charge since the last flat or unclean end. */
    val confirmed: Boolean = true,
    /** Minutes run since the last charge, when Tony reports it. */
    val runMinutes: Int? = null,
    /** True when the last run ended flat or unknown and nobody has confirmed a charge. */
    val needsCheck: Boolean = false,
    /** Minutes to the 20 % line for each kind of use, when E2 reports it. */
    val estimates: TonyBatteryEstimates? = null,
)

/** The voltage-to-percent curve for the 11.1 V, 2000 mAh pack. Resting voltage, straight lines between points. */
object BatteryCurve {
    private val points = listOf(
        10.0 to 0.0,
        10.4 to 5.0,
        10.8 to 12.0,
        11.1 to 25.0,
        11.4 to 40.0,
        12.0 to 75.0,
        12.6 to 100.0,
    )

    const val LOW_VOLTS = 11.1
    const val CRITICAL_VOLTS = 10.7
    const val HYSTERESIS_VOLTS = 0.15

    const val SHUTDOWN_PERCENT = 20.0
    /** Minutes for a full pack to run down to the shutdown line, used until there is a measured drop. */
    const val NOMINAL_MINUTES = 120.0
    const val RATE_WINDOW_MINUTES = 20.0
    const val RATE_MIN_MINUTES = 6.0
    const val RATE_MIN_DROP = 1.5

    fun percent(volts: Double): Int = Math.round(percentExact(volts)).toInt()

    fun percentExact(volts: Double): Double {
        if (volts <= points.first().first) return 0.0
        if (volts >= points.last().first) return 100.0
        for (i in 1 until points.size) {
            val (v1, p1) = points[i]
            if (volts <= v1) {
                val (v0, p0) = points[i - 1]
                return p0 + (p1 - p0) * (volts - v0) / (v1 - v0)
            }
        }
        return 100.0
    }
}

/**
 * Smooths readings (median of the last [window]) and decides the warning level.
 * A warning is raised as soon as the smoothed voltage reaches its threshold, and cleared only
 * once the voltage is [BatteryCurve.HYSTERESIS_VOLTS] above it, so it does not flicker.
 */
class BatteryMonitor(private val window: Int = 5) {
    private val recent = ArrayDeque<Double>()
    private val samples = ArrayDeque<Pair<Long, Double>>() // (millis, percent)
    private var level = BatteryLevel.OK

    fun add(volts: Double, nowMillis: Long = System.currentTimeMillis()): BatteryState {
        recent.addLast(volts)
        while (recent.size > window) recent.removeFirst()
        val sorted = recent.sorted()
        val median = if (sorted.size % 2 == 1) {
            sorted[sorted.size / 2]
        } else {
            (sorted[sorted.size / 2 - 1] + sorted[sorted.size / 2]) / 2
        }
        level = nextLevel(level, median)
        val exact = BatteryCurve.percentExact(median)
        if (samples.isEmpty() || nowMillis - samples.last().first >= 20_000) samples.addLast(nowMillis to exact)
        val keepFrom = nowMillis - (BatteryCurve.RATE_WINDOW_MINUTES * 60_000).toLong()
        while (samples.isNotEmpty() && samples.first().first < keepFrom) samples.removeFirst()
        val left = minutesLeft(exact)
        return BatteryState(median, Math.round(exact).toInt(), level, left.minutes, left.measured, left.charging)
    }

    private data class Left(val minutes: Int?, val measured: Boolean, val charging: Boolean)

    private fun minutesLeft(percent: Double): Left {
        val usable = percent - BatteryCurve.SHUTDOWN_PERCENT
        if (usable <= 0) return Left(0, false, false)
        var rate: Double? = null // percentage points per minute, positive while draining
        if (samples.size >= 2) {
            val (t0, p0) = samples.first()
            val (t1, p1) = samples.last()
            val minutes = (t1 - t0) / 60_000.0
            if (minutes >= BatteryCurve.RATE_MIN_MINUTES) {
                val drop = p0 - p1
                if (drop <= -BatteryCurve.RATE_MIN_DROP) return Left(null, false, true)
                if (drop >= BatteryCurve.RATE_MIN_DROP) rate = drop / minutes
            }
        }
        val measured = rate != null
        val r = rate ?: ((100.0 - BatteryCurve.SHUTDOWN_PERCENT) / BatteryCurve.NOMINAL_MINUTES)
        return Left((usable / maxOf(r, 0.02)).toInt(), measured, false)
    }

    fun reset() {
        recent.clear()
        samples.clear()
        level = BatteryLevel.OK
    }

    private fun nextLevel(current: BatteryLevel, v: Double): BatteryLevel {
        val h = BatteryCurve.HYSTERESIS_VOLTS
        return when (current) {
            BatteryLevel.OK -> when {
                v <= BatteryCurve.CRITICAL_VOLTS -> BatteryLevel.CRITICAL
                v <= BatteryCurve.LOW_VOLTS -> BatteryLevel.LOW
                else -> BatteryLevel.OK
            }
            BatteryLevel.LOW -> when {
                v <= BatteryCurve.CRITICAL_VOLTS -> BatteryLevel.CRITICAL
                v >= BatteryCurve.LOW_VOLTS + h -> BatteryLevel.OK
                else -> BatteryLevel.LOW
            }
            BatteryLevel.CRITICAL -> when {
                v >= BatteryCurve.LOW_VOLTS + h -> BatteryLevel.OK
                v >= BatteryCurve.CRITICAL_VOLTS + h -> BatteryLevel.LOW
                else -> BatteryLevel.CRITICAL
            }
        }
    }
}
