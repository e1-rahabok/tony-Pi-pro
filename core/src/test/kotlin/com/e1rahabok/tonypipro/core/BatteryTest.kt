package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class BatteryTest {
    @Test
    fun curvePoints() {
        assertEquals(100, BatteryCurve.percent(12.6))
        assertEquals(100, BatteryCurve.percent(13.0))
        assertEquals(75, BatteryCurve.percent(12.0))
        assertEquals(25, BatteryCurve.percent(11.1))
        assertEquals(0, BatteryCurve.percent(10.0))
        assertEquals(0, BatteryCurve.percent(9.0))
        assertEquals(57.5, BatteryCurve.percent(11.7).toDouble(), 1.0) // halfway between 40 and 75
    }

    @Test
    fun medianIgnoresOneDip() {
        val m = BatteryMonitor()
        listOf(11.9, 11.9, 11.9, 11.9).forEach { m.add(it) }
        val s = m.add(10.0) // a servo-load dip
        assertEquals(11.9, s.volts, 1e-9)
        assertEquals(BatteryLevel.OK, s.level)
    }

    @Test
    fun lowThenClearsOnlyWithHysteresis() {
        val m = BatteryMonitor(window = 1)
        assertEquals(BatteryLevel.OK, m.add(11.5).level)
        assertEquals(BatteryLevel.LOW, m.add(11.05).level)
        assertEquals(BatteryLevel.LOW, m.add(11.2).level)  // above 11.1 but inside the 0.15 V band
        assertEquals(BatteryLevel.OK, m.add(11.26).level)
    }

    @Test
    fun criticalStepsDownThroughLow() {
        val m = BatteryMonitor(window = 1)
        assertEquals(BatteryLevel.CRITICAL, m.add(10.6).level)
        assertEquals(BatteryLevel.CRITICAL, m.add(10.8).level)
        assertEquals(BatteryLevel.LOW, m.add(10.9).level)
        assertEquals(BatteryLevel.OK, m.add(11.3).level)
    }

    @Test
    fun minutesLeftUsesTheGuessThenTheMeasuredDrop() {
        val guess = BatteryMonitor().add(12.0, 0)               // 75 %: (75-20) at 80 points per 120 min
        assertEquals(82, guess.minutesLeft)
        assertFalse(guess.minutesMeasured)
        val m = BatteryMonitor(window = 1)
        var state = m.add(12.0, 0)
        for (k in 1..10) state = m.add(12.0 - 0.02 * k, k * 60_000L)   // drops about 1.2 points a minute
        assertTrue(state.minutesMeasured)
        assertTrue(state.minutesLeft!! in 25..45)
    }

    @Test
    fun risingVoltageMeansCharging() {
        val m = BatteryMonitor(window = 1)
        var state = m.add(11.5, 0)
        for (k in 1..10) state = m.add(11.5 + 0.05 * k, k * 60_000L)
        assertTrue(state.charging)
        assertNull(state.minutesLeft)
    }

    @Test
    fun atTheShutdownLineNothingIsLeft() {
        assertEquals(0, BatteryMonitor().add(10.9, 0).minutesLeft)
    }
}
