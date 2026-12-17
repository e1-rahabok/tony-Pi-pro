package com.e1rahabok.tonypipro.core

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

enum class Phase { IDLE, STARTING, RUNNING, STOPPING, LOST, FAILED }

data class ModeState(
    val phase: Phase = Phase.IDLE,
    val mode: AiMode? = null,
    val message: String? = null,
) {
    /** True while the app itself has a mode loaded on the robot, so video may be shown as live. */
    val loaded: Boolean get() = phase == Phase.STARTING || phase == Phase.RUNNING
}

/**
 * Owns the safety behaviour for AI modes:
 * - sends `Heartbeat` every [heartbeatMs] while a mode is loaded;
 * - after [maxMisses] failed heartbeats in a row, reports the connection as lost;
 * - [stop] always tries `StopActionGroup`, `StopFunc` and `UnloadFunc`, each on its own, so one
 *   failure never prevents the others.
 *
 * It remembers the mode itself, because the robot's `GetRunningFunc` is not usable.
 */
class ModeController(
    private val api: RobotApi,
    private val scope: CoroutineScope,
    private val io: CoroutineDispatcher,
    private val heartbeatMs: Long = 2500,
    private val maxMisses: Int = 3,
) {
    private val _state = MutableStateFlow(ModeState())
    val state: StateFlow<ModeState> = _state.asStateFlow()

    private val lock = Mutex()
    private var heartbeatJob: Job? = null

    /** Loads and starts [mode]. Any mode already loaded is stopped first. */
    suspend fun start(mode: AiMode) {
        lock.withLock {
            if (_state.value.loaded) stopLocked("Switching mode")
            _state.value = ModeState(Phase.STARTING, mode)
            try {
                withContext(io) {
                    api.loadFunc(mode.id)
                    api.startFunc()
                }
                _state.value = ModeState(Phase.RUNNING, mode)
                startHeartbeat(mode)
            } catch (e: Exception) {
                cancelHeartbeat()
                // Whatever got loaded must not be left loaded.
                withContext(io) { bestEffortStop() }
                _state.value = ModeState(Phase.FAILED, mode, describe(e))
            }
        }
    }

    /** Stops the robot's action and unloads the mode. Safe to call at any time, any number of times. */
    suspend fun stop(reason: String? = null) {
        lock.withLock { stopLocked(reason) }
    }

    private suspend fun stopLocked(reason: String?) {
        val before = _state.value
        cancelHeartbeat()
        if (before.phase != Phase.LOST) _state.value = ModeState(Phase.STOPPING, before.mode)
        val ok = withContext(io) { bestEffortStop() }
        _state.value = when {
            before.phase == Phase.LOST -> before
            ok -> ModeState(Phase.IDLE, null, reason)
            else -> ModeState(Phase.FAILED, before.mode, "Could not confirm the robot stopped. Check the robot.")
        }
    }

    /** Runs all three stop calls. Returns true when all of them succeeded. */
    private fun bestEffortStop(): Boolean {
        var allOk = true
        for (step in listOf<() -> Unit>(api::stopActionGroup, api::stopFunc, api::unloadFunc)) {
            try {
                step()
            } catch (_: Exception) {
                allOk = false
            }
        }
        return allOk
    }

    private fun startHeartbeat(mode: AiMode) {
        cancelHeartbeat()
        heartbeatJob = scope.launch {
            var misses = 0
            while (isActive) {
                delay(heartbeatMs)
                val ok = try {
                    withContext(io) { api.heartbeat() }
                    true
                } catch (_: Exception) {
                    false
                }
                if (ok) {
                    misses = 0
                } else if (++misses >= maxMisses) {
                    // The robot unloads the mode by itself when heartbeats stop. Try to stop anyway.
                    withContext(io) { bestEffortStop() }
                    _state.value = ModeState(Phase.LOST, mode, "Lost the connection to the robot")
                    return@launch
                }
            }
        }
    }

    private fun cancelHeartbeat() {
        heartbeatJob?.cancel()
        heartbeatJob = null
    }

    /** Clears a LOST or FAILED state once the owner has seen it. */
    fun acknowledge() {
        if (_state.value.phase == Phase.LOST || _state.value.phase == Phase.FAILED) {
            _state.value = ModeState()
        }
    }

    private fun describe(e: Exception): String = when (e) {
        is RobotRefusedException -> "The robot refused: ${e.message}"
        is RobotIoException -> e.message ?: "Cannot reach the robot"
        else -> e.message ?: e.javaClass.simpleName
    }
}
