package com.e1rahabok.tonypipro.core

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class FakeApi : RobotApi {
    val calls = mutableListOf<String>()
    var failAll = false
    var failOn = mutableSetOf<String>()

    private fun rec(name: String) {
        calls += name
        if (failAll || name in failOn) throw RobotIoException("down")
    }

    override fun echo(text: String): Boolean = true.also { rec("echo") }
    override fun loadFunc(id: Int) = rec("load$id")
    override fun startFunc() = rec("start")
    override fun stopFunc() = rec("stopFunc")
    override fun unloadFunc() = rec("unload")
    override fun heartbeat() = rec("heartbeat")
    override fun stopActionGroup() = rec("stopAction")
    override fun getBatteryVolts(): Double? = null
    override fun shutdown() = rec("shutdown")
    override fun reboot() = rec("reboot")
}

@OptIn(ExperimentalCoroutinesApi::class)
class ModeControllerTest {
    private fun TestScope.controller(api: FakeApi) =
        ModeController(api, this, StandardTestDispatcher(testScheduler), heartbeatMs = 2500, maxMisses = 3)

    @Test
    fun startLoadsStartsAndHeartbeats() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.CHAT)
        assertEquals(Phase.RUNNING, c.state.value.phase)
        assertEquals(listOf("load13", "start"), api.calls)
        advanceTimeBy(5100); runCurrent()
        assertEquals(2, api.calls.count { it == "heartbeat" })
        c.stop(); runCurrent()
    }

    @Test
    fun stopRunsAllThreeStepsEvenIfOneFails() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.ACTION)
        api.calls.clear()
        api.failOn += "stopFunc"
        c.stop()
        assertEquals(listOf("stopAction", "stopFunc", "unload"), api.calls)
        assertEquals(Phase.FAILED, c.state.value.phase)
        // No more heartbeats after stop.
        api.calls.clear()
        advanceTimeBy(10_000); runCurrent()
        assertTrue(api.calls.isEmpty())
    }

    @Test
    fun cleanStopReturnsToIdle() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.CHAT)
        c.stop("Phone locked")
        assertEquals(Phase.IDLE, c.state.value.phase)
        assertFalse(c.state.value.loaded)
    }

    @Test
    fun threeMissedHeartbeatsReportLost() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.SCENE)
        api.failAll = true
        advanceTimeBy(2500 * 3 + 100); runCurrent()
        assertEquals(Phase.LOST, c.state.value.phase)
        // A final best-effort stop was attempted.
        assertTrue(api.calls.contains("unload"))
        c.acknowledge()
        assertEquals(Phase.IDLE, c.state.value.phase)
    }

    @Test
    fun oneMissedHeartbeatIsForgiven() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.CHAT)
        api.failOn += "heartbeat"
        advanceTimeBy(2600); runCurrent()
        api.failOn.clear()
        advanceTimeBy(10_000); runCurrent()
        assertEquals(Phase.RUNNING, c.state.value.phase)
        c.stop(); runCurrent()
    }

    @Test
    fun failedStartCleansUp() = runTest {
        val api = FakeApi()
        api.failOn += "start"
        val c = controller(api)
        c.start(AiMode.CHAT)
        assertEquals(Phase.FAILED, c.state.value.phase)
        assertTrue(api.calls.containsAll(listOf("stopAction", "stopFunc", "unload")))
    }

    @Test
    fun switchingModeStopsTheOldOneFirst() = runTest {
        val api = FakeApi()
        val c = controller(api)
        c.start(AiMode.CHAT)
        api.calls.clear()
        c.start(AiMode.SCENE)
        assertEquals(listOf("stopAction", "stopFunc", "unload", "load17", "start"), api.calls)
        c.stop(); runCurrent()
    }
}
