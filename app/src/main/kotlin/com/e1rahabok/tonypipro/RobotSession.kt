package com.e1rahabok.tonypipro

import android.app.Application
import android.content.Context
import android.graphics.BitmapFactory
import android.net.wifi.WifiManager
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.VibratorManager
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import com.e1rahabok.tonypipro.core.AiMode
import com.e1rahabok.tonypipro.core.BatteryLevel
import com.e1rahabok.tonypipro.core.BatteryMonitor
import com.e1rahabok.tonypipro.core.BatteryState
import com.e1rahabok.tonypipro.core.DemoE2
import com.e1rahabok.tonypipro.core.DemoRobotApi
import com.e1rahabok.tonypipro.core.Discovery
import com.e1rahabok.tonypipro.core.JsonRpcClient
import com.e1rahabok.tonypipro.core.MjpegReader
import com.e1rahabok.tonypipro.core.ModeController
import com.e1rahabok.tonypipro.core.ModeState
import com.e1rahabok.tonypipro.core.NoFrameAvailableException
import com.e1rahabok.tonypipro.core.Phase
import com.e1rahabok.tonypipro.core.RobotApi
import com.e1rahabok.tonypipro.core.RobotInfo
import com.e1rahabok.tonypipro.core.RobotIoException
import com.e1rahabok.tonypipro.core.RpcRobotApi
import com.e1rahabok.tonypipro.core.TonyClient
import com.e1rahabok.tonypipro.core.TonyHistoryJson
import com.e1rahabok.tonypipro.core.TonyLine
import com.e1rahabok.tonypipro.core.TonyStatus
import com.e1rahabok.tonypipro.core.toState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

sealed interface Link {
    data class Disconnected(val message: String? = null) : Link
    data class Connecting(val host: String) : Link
    data class Connected(val robot: RobotInfo) : Link
    data class Restarting(val robot: RobotInfo) : Link
    /** [steps] are what the robot itself reported so far. Nothing here claims the robot is off yet. */
    data class ShuttingDown(val robot: RobotInfo, val steps: List<String>) : Link
    /** Reached only after the robot stopped answering for several seconds in a row. */
    data class RobotOff(val robot: RobotInfo, val steps: List<String> = emptyList()) : Link
}

/** SAMPLE is the demo's drawn picture. It is never called live. */
enum class VideoStatus { IDLE, WAITING, LIVE, RETRYING, SAMPLE }

data class LogEntry(val time: String, val text: String)

/** One finished stay connected to E2, kept for the Connect screen: when, for how long, how it ended, battery then. */
data class SessionRecord(val startedAt: Long, val endedAt: Long, val how: String, val batteryPercent: Int?, val batteryEstimated: Boolean)

/**
 * Everything that must outlive the Activity: the connection, the loaded mode, the heartbeat, the
 * video reader and the battery poll. It lives in the Application, so folding, unfolding and
 * rotating the phone never interrupt it.
 */
class RobotSession(private val app: Application) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val io = Dispatchers.IO
    private val network = NetworkBinder(app)
    private val prefs = app.getSharedPreferences("robot", Context.MODE_PRIVATE)
    private val vibrator = app.getSystemService(VibratorManager::class.java).defaultVibrator
    private val clock = SimpleDateFormat("HH:mm:ss", Locale.US)
    private val historyCache = HistoryCache(java.io.File(app.filesDir, "history_cache"))

    private val _link = MutableStateFlow<Link>(Link.Disconnected())
    val link: StateFlow<Link> = _link.asStateFlow()

    private val _found = MutableStateFlow<List<RobotInfo>>(emptyList())
    val found: StateFlow<List<RobotInfo>> = _found.asStateFlow()

    private val _scanning = MutableStateFlow(false)
    val scanning: StateFlow<Boolean> = _scanning.asStateFlow()

    private val _modeState = MutableStateFlow(ModeState())
    val modeState: StateFlow<ModeState> = _modeState.asStateFlow()

    private val _frame = MutableStateFlow<ImageBitmap?>(null)
    val frame: StateFlow<ImageBitmap?> = _frame.asStateFlow()

    private val _videoStatus = MutableStateFlow(VideoStatus.IDLE)
    val videoStatus: StateFlow<VideoStatus> = _videoStatus.asStateFlow()

    private val _battery = MutableStateFlow<BatteryState?>(null)
    val battery: StateFlow<BatteryState?> = _battery.asStateFlow()

    /** False when the robot has no `GetBattery` method yet (the robot-side work is pending). */
    private val _batteryAvailable = MutableStateFlow(true)
    val batteryAvailable: StateFlow<Boolean> = _batteryAvailable.asStateFlow()

    /** Tony's own status feed (port 9040). Null while Tony is not running on the robot. */
    private val _tony = MutableStateFlow<TonyStatus?>(null)
    val tony: StateFlow<TonyStatus?> = _tony.asStateFlow()
    private var lastTonyBattery: BatteryState? = null    // kept for the session record: E2 stops answering as he shuts down

    private val _tonyLines = MutableStateFlow<List<TonyLine>>(emptyList())
    val tonyLines: StateFlow<List<TonyLine>> = _tonyLines.asStateFlow()

    private val _log = MutableStateFlow<List<LogEntry>>(emptyList())
    val log: StateFlow<List<LogEntry>> = _log.asStateFlow()

    private val _lastSession = MutableStateFlow(loadLastSession())
    val lastSession: StateFlow<SessionRecord?> = _lastSession.asStateFlow()

    /** The last time E2 answered (a scan found it, a connection worked, or a session ended), in epoch milliseconds. */
    private val _lastSeen = MutableStateFlow(prefs.getLong("last_seen", 0L).takeIf { it > 0 })
    val lastSeen: StateFlow<Long?> = _lastSeen.asStateFlow()

    private var sessionStart: Long? = null

    private val _localNetworkGranted = MutableStateFlow(true)
    val localNetworkGranted: StateFlow<Boolean> = _localNetworkGranted.asStateFlow()

    private var api: RobotApi? = null
    private var modes: ModeController? = null
    private var connectionJobs = mutableListOf<Job>()
    private var videoJob: Job? = null
    private var videoIsTony = false
    private var currentRobot: RobotInfo? = null
    private val batteryMonitor = BatteryMonitor()

    /** The pretend E2 while the demo runs, else null. While it is set, no command and no request leaves the phone. */
    private var demoE2: DemoE2? = null
    private val _demo = MutableStateFlow(false)
    val demo: StateFlow<Boolean> = _demo.asStateFlow()
    private val demoPicture by lazy { drawDemoPicture().asImageBitmap() }

    val lastRobot: RobotInfo?
        get() = prefs.getString("last_host", null)?.let {
            RobotInfo(it, prefs.getString("last_name", null), prefs.getString("last_serial", null))
        }

    private fun loadLastSession(): SessionRecord? {
        val start = prefs.getLong("sess_start", 0L)
        val end = prefs.getLong("sess_end", 0L)
        if (start <= 0 || end <= 0) return null
        return SessionRecord(start, end, prefs.getString("sess_how", "") ?: "", prefs.getInt("sess_batt", -1).takeIf { it >= 0 }, prefs.getBoolean("sess_batt_est", false))
    }

    private fun markSeen() {
        val now = System.currentTimeMillis()
        _lastSeen.value = now
        prefs.edit().putLong("last_seen", now).apply()
    }

    /** Close the current stay, saving when it began, how long it lasted, how it ended and the battery then. */
    private fun endSession(how: String) {
        val start = sessionStart ?: return
        sessionStart = null
        val b = lastTonyBattery ?: _battery.value
        val record = SessionRecord(start, System.currentTimeMillis(), how, b?.percent, b?.estimated == true)
        prefs.edit()
            .putLong("sess_start", record.startedAt).putLong("sess_end", record.endedAt).putString("sess_how", how)
            .putInt("sess_batt", record.batteryPercent ?: -1).putBoolean("sess_batt_est", record.batteryEstimated)
            .putLong("last_seen", record.endedAt)
            .apply()
        _lastSession.value = record
        _lastSeen.value = record.endedAt
    }

    fun setLocalNetworkGranted(granted: Boolean) {
        _localNetworkGranted.value = granted
    }

    fun log(text: String) {
        _log.update { (listOf(LogEntry(clock.format(Date()), text)) + it).take(200) }
    }

    // ---- Finding and connecting ----

    fun scan() {
        if (_scanning.value) return
        _scanning.value = true
        scope.launch {
            val lock = app.getSystemService(WifiManager::class.java).createMulticastLock("tonypi-discovery")
            try {
                lock.setReferenceCounted(false)
                lock.acquire()
                // The first pass broadcasts. It can miss: right after launch the Wi-Fi details may not be known yet, and
                // Wi-Fi power saving or a phone hotspot can drop a broadcast. The second pass also sends a direct message to
                // every address of the subnet, which gets through where a broadcast does not.
                val result = withContext(io) {
                    var found = Discovery.scan(network.broadcastTargets(), timeoutMs = 1500, configure = network::bind)
                    if (found.isEmpty()) found = Discovery.scan(network.broadcastTargets() + network.sweepTargets(), timeoutMs = 2500, configure = network::bind)
                    found
                }
                if (result.map { it.host } != _found.value.map { it.host }) {
                    log(if (result.isEmpty()) "Search: E2 not found" else "Search: found ${result.joinToString { it.host }}")
                }
                _found.value = result
                if (result.isNotEmpty()) markSeen()
            } catch (e: Exception) {
                log("Search failed: ${e.message}")
            } finally {
                if (lock.isHeld) lock.release()
                _scanning.value = false
            }
        }
    }

    fun connect(target: RobotInfo) {
        if (_link.value is Link.Connecting) return
        scope.launch {
            _link.value = Link.Connecting(target.host)
            val candidate = RpcRobotApi(JsonRpcClient(target.host, open = network::open))
            val ok = try {
                withContext(io) { candidate.echo("ping") }
            } catch (e: RobotIoException) {
                log("Connect to ${target.host} failed: ${e.message}")
                _link.value = Link.Disconnected("Can't reach the robot at ${target.host}. Is it switched on, and is this phone on the same Wi-Fi?")
                return@launch
            }
            if (!ok) {
                _link.value = Link.Disconnected("The robot at ${target.host} did not answer correctly.")
                return@launch
            }
            prefs.edit()
                .putString("last_host", target.host)
                .putString("last_name", target.name)
                .putString("last_serial", target.serial)
                .apply()
            markSeen()
            attach(target, candidate)
        }
    }

    /** Shows the app with made-up data and no robot. Nothing about it is saved: not the address, the last session or the history. */
    fun startDemo() {
        val l = _link.value
        if (l !is Link.Disconnected && l !is Link.RobotOff) return
        attach(DemoE2.ROBOT, DemoRobotApi(), DemoE2())
    }

    private fun attach(robot: RobotInfo, newApi: RobotApi, demoRobot: DemoE2? = null) {
        detach()
        demoE2 = demoRobot
        _demo.value = demoRobot != null
        currentRobot = robot
        api = newApi
        batteryMonitor.reset()
        _battery.value = null
        _batteryAvailable.value = true
        val controller = ModeController(newApi, scope, io)
        modes = controller
        connectionJobs += scope.launch { controller.state.collect { onModeState(it) } }
        connectionJobs += scope.launch { linkLoop(newApi) }
        connectionJobs += scope.launch { batteryLoop(newApi, controller) }
        connectionJobs += scope.launch { tonyLoop(robot.host) }
        sessionStart = if (demoRobot == null) System.currentTimeMillis() else null      // no session record for a demo
        lastTonyBattery = null
        _link.value = Link.Connected(robot)
        log(if (demoRobot == null) "Control open to ${robot.name ?: robot.host} (${robot.host})" else "Demo started. No robot is used.")
    }

    private fun detach() {
        connectionJobs.forEach { it.cancel() }
        connectionJobs.clear()
        demoE2 = null
        _demo.value = false
        stopVideo()
        _tony.value = null
        _tonyLines.value = emptyList()
        modes = null
        api = null
        _modeState.value = ModeState()
    }

    fun disconnect() {
        scope.launch {
            modes?.stop("Disconnected")
            endSession("You disconnected")
            val wasDemo = demoE2 != null
            detach()
            _link.value = Link.Disconnected()
            log(if (wasDemo) "Demo ended" else "Disconnected")
        }
    }

    /** While connected with no mode running, check the link every few seconds. */
    private suspend fun linkLoop(a: RobotApi) {
        var misses = 0
        while (scope.isActive) {
            delay(4000)
            val ok = try {
                withContext(io) { a.echo("ping") }
            } catch (_: Exception) {
                false
            }
            if (ok) misses = 0 else if (++misses >= 3) {
                handleLost("Lost the connection to the robot")
                return
            }
        }
    }

    private fun handleLost(message: String) {
        if (_link.value !is Link.Connected) return
        vibrate(longArrayOf(0, 400, 150, 400, 150, 400))
        log(message)
        endSession("Connection lost")
        detach()
        _link.value = Link.Disconnected(message)
    }

    // ---- Modes ----

    fun startMode(mode: AiMode) {
        val controller = modes ?: return
        if (_tony.value != null) {
            log("E2 is running and uses the camera and microphone. Stop E2 first to use ${mode.title}.")
            return
        }
        scope.launch {
            log("Starting ${mode.title}")
            controller.start(mode)
        }
    }

    /** The Stop button. Always available. Stops any action and unloads the mode. */
    fun stopAll(reason: String = "Stopped") {
        val controller = modes ?: return
        if (_tony.value != null) tonyCall("Stop") { it.stop() }
        scope.launch {
            controller.stop(reason)
            log(reason)
        }
    }

    /** The phone was locked or the app left every screen. Stops only when a mode is loaded. */
    fun onHidden(why: String) {
        val controller = modes ?: return
        if (controller.state.value.loaded) {
            scope.launch {
                controller.stop(why)
                log("$why: mode stopped")
            }
        }
    }

    private fun onModeState(s: ModeState) {
        _modeState.value = s
        when (s.phase) {
            Phase.RUNNING -> {
                log("${s.mode?.title} is running")
                if (videoIsTony) stopVideo()
                startVideo()
            }
            Phase.STARTING -> {}
            Phase.LOST -> {
                stopVideo()
                modes?.acknowledge()
                handleLost("Lost the connection while ${s.mode?.title} was running")
            }
            Phase.FAILED -> {
                stopVideo()
                log(s.message ?: "Something went wrong")
            }
            Phase.IDLE, Phase.STOPPING -> stopVideo()
        }
    }

    // ---- Video: live only while the app itself has a mode loaded ----

    private fun startVideo(port: Int = MjpegReader.DEFAULT_PORT, path: String = "/?action=stream", tony: Boolean = false) {
        val host = currentRobot?.host ?: return
        if (demoE2 != null) return
        if (videoJob?.isActive == true) return
        videoIsTony = tony
        _videoStatus.value = VideoStatus.WAITING
        videoJob = scope.launch(io) {
            while (isActive) {
                try {
                    MjpegReader.readFrames(host, port = port, path = path, open = network::open, shouldContinue = { isActive }) { bytes ->
                        val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size) ?: return@readFrames
                        _frame.value = bmp.asImageBitmap()
                        _videoStatus.value = VideoStatus.LIVE
                    }
                    _videoStatus.value = VideoStatus.RETRYING
                } catch (_: NoFrameAvailableException) {
                    _videoStatus.value = VideoStatus.WAITING
                } catch (_: RobotIoException) {
                    _videoStatus.value = VideoStatus.RETRYING
                }
                delay(1000)
            }
        }
    }

    private fun stopVideo() {
        videoJob?.cancel()
        videoJob = null
        videoIsTony = false
        val sample = demoE2 != null
        _frame.value = if (sample) demoPicture else null
        _videoStatus.value = if (sample) VideoStatus.SAMPLE else VideoStatus.IDLE
    }

    // ---- Tony: the robot's own service. The app only watches it and sends Stop, Mute and typed text. ----

    /** The client for E2, or for the pretend one while the demo runs. */
    private fun tonyClient(host: String): TonyClient {
        val pretend = demoE2 ?: return TonyClient(host, open = network::open)
        return TonyClient(host, open = pretend::open)
    }

    private suspend fun tonyLoop(host: String) {
        val client = tonyClient(host)
        val real = demoE2 == null
        var misses = 0
        var nextPrefetch = 0L
        var nextRuns = 0L
        while (scope.isActive) {
            try {
                // Both calls at once: they used to run one after the other, adding a round trip to every refresh.
                val (status, lines) = coroutineScope {
                    val st = async(io) { client.status() }
                    val tr = async(io) { runCatching { client.transcript(30) }.getOrDefault(_tonyLines.value) }
                    st.await() to tr.await()
                }
                misses = 0
                if (_tony.value == null) log("E2 is running on the robot")
                _tony.value = status
                status.battery.toState()?.let { lastTonyBattery = it }
                _tonyLines.value = lines
                val now = System.currentTimeMillis()
                if (real && now >= nextRuns) {
                    // The run list and the chats every minute, so a short visit is kept too. The charts are many requests: every 10 minutes.
                    nextRuns = now + 60_000L
                    val charts = now >= nextPrefetch
                    if (charts) nextPrefetch = now + 10 * 60_000L
                    scope.launch(io) { prefetchHistory(client, charts) }
                }
                if (real && !_modeState.value.loaded && videoJob?.isActive != true) startVideo(TonyClient.DEFAULT_PORT, TonyClient.VIDEO_PATH, tony = true)
            } catch (_: Exception) {
                if (++misses >= 3 && _tony.value != null) {
                    _tony.value = null
                    _tonyLines.value = emptyList()
                    log("E2 is not answering")
                    if (videoIsTony) stopVideo()
                }
            }
            // Quicker while a conversation is going on, so "heard" and the reply show up soon after they happen.
            delay(if (_tony.value?.state in setOf("listening", "thinking", "speaking", "waking")) 700L else 1500L)
        }
    }

    private fun tonyCall(what: String, block: (TonyClient) -> Unit) {
        val client = tonyClient(currentRobot?.host ?: return)
        scope.launch {
            try {
                withContext(io) { block(client) }
            } catch (e: Exception) {
                log("$what failed: ${e.message}")
            }
        }
    }

    /** A Wi-Fi call that returns its answer (the Wi-Fi screen needs it). Runs off the main thread. Throws if the robot cannot be reached. */
    suspend fun <T> tonyWifi(block: (TonyClient) -> T): T {
        val client = tonyClient(currentRobot?.host ?: throw java.io.IOException("No robot"))
        return withContext(io) { block(client) }
    }

    /** An answer, and when it is only a saved copy ([savedAt], in milliseconds) because E2 did not answer. */
    data class Loaded<T>(val value: T, val savedAt: Long? = null)

    /** Reads history from E2 and keeps the text as a saved copy. If E2 does not answer, returns the saved copy. Throws when there is neither. */
    suspend fun <T> tonyRead(path: String, parse: (String) -> T, cacheOnly: Boolean = false): Loaded<T> {
        if (demoE2 != null) return Loaded(parse(tonyWifi { it.getRaw(path) }))      // made-up data never mixes with the saved copies
        val host = if (cacheOnly) null else currentRobot?.host
        if (host != null) {
            try {
                val client = tonyClient(host)
                val text = withContext(io) { client.getRaw(path) }
                val value = parse(text)
                historyCache.put(path, text)
                return Loaded(value)
            } catch (e: Exception) {
                // fall through to the saved copy
            }
        }
        val saved = historyCache.get(path) ?: throw java.io.IOException("E2 did not answer and there is no saved copy")
        return Loaded(parse(saved.first), saved.second)
    }

    /** A change on the robot that needs no answer, run off the main thread (for example Clear history). Throws if E2 cannot be reached. */
    suspend fun tonyChange(block: (TonyClient) -> Unit) = tonyWifi(block)

    /** Not in the demo: its Delete button must not remove the real copies. */
    fun clearHistoryCopies() { if (demoE2 == null) historyCache.clear() }

    /** When the run list was last saved (milliseconds), so the Connect screen can offer it while E2 is not connected. Null when nothing is saved. */
    fun historySavedAt(): Long? = historyCache.savedAt(TonyClient.sessionsPath(30))

    /**
     * While connected, keeps a saved copy of the run list, every chat in it and (with [charts]) every chart and the services.
     * This is why the history can be read when E2 is off, for example to see how the battery fell before it went flat.
     * A chat is read again only when it has new lines.
     */
    private fun prefetchHistory(client: TonyClient, charts: Boolean) {
        fun keep(path: String) {
            try { historyCache.put(path, client.getRaw(path)) } catch (e: Exception) { /* try again next time */ }
        }
        keep(TonyClient.sessionsPath(30))
        val runs = historyCache.get(TonyClient.sessionsPath(30))?.let { runCatching { TonyHistoryJson.parseSessions(it.first) }.getOrNull() }
        for (run in runs?.sessions.orEmpty()) {
            val path = TonyClient.chatPath(run.id)
            val saved = historyCache.get(path)?.let { runCatching { TonyHistoryJson.parseChat(it.first).lines.size }.getOrNull() }
            if (run.chatCopyIsOld(saved)) keep(path)
        }
        if (!charts) return
        keep(TonyClient.SERVICES_PATH)
        for (range in listOf("session", "24h", "7d", "30d")) for (metric in TonyClient.CHART_METRICS) keep(TonyClient.historyPath(metric, range))
    }

    fun tonyWake() = tonyCall("Wake") { it.wake() }

    fun tonyGetUp() = tonyCall("Get up") { it.getUp() }

    /** Null when the dance started, otherwise why it did not, in words to show. */
    suspend fun tonyDance(id: String): String? = try {
        tonyWifi { it.dance(id) }
    } catch (e: Exception) {
        "Dance failed: ${e.message}"
    }

    fun tonyMute(on: Boolean) = tonyCall(if (on) "Mute" else "Unmute") { it.mute(on) }

    /** A typed message. It runs on the robot exactly like something you said. */
    fun tonyAsk(text: String) {
        val t = text.trim()
        if (t.isEmpty()) return
        tonyCall("Message") { it.ask(t) }
    }

    // ---- Battery ----

    /**
     * The robot's `GetBattery` number does not follow the pack (it read about 38300 = "12.6 V" while the robot's own display
     * showed 10.4 V and the pack was nearly flat). So the app does not show a percentage from it. While E2 runs, the percentage
     * is E2's own run-time estimate (see docs/issues.md, B1, and docs/design.md, Battery).
     */
    private val trustBoardBattery = false

    private suspend fun batteryLoop(a: RobotApi, controller: ModeController) {
        if (!trustBoardBattery) {
            _batteryAvailable.value = false
            return
        }
        var last = BatteryLevel.OK
        while (scope.isActive) {
            try {
                val volts = withContext(io) { a.getBatteryVolts() }
                if (volts == null) {
                    _batteryAvailable.value = false
                } else {
                    _batteryAvailable.value = true
                    val s = batteryMonitor.add(volts)
                    _battery.value = s
                    if (s.level != last) {
                        if (s.level > last) onBatteryWorse(s, controller)
                        last = s.level
                    }
                }
            } catch (_: Exception) {
                // The link loop reports a lost connection. A failed battery read is not an error.
            }
            delay(10_000)
        }
    }

    private fun onBatteryWorse(s: BatteryState, controller: ModeController) {
        val critical = s.level == BatteryLevel.CRITICAL
        log(if (critical) "Battery critical: ${s.percent}%" else "Battery low: ${s.percent}%")
        vibrate(longArrayOf(0, 300, 100, 300))
        if (critical && controller.state.value.loaded) {
            scope.launch {
                controller.stop("Battery critical")
                log("Battery critical: mode stopped")
            }
        }
    }

    // ---- Power ----

    /**
     * Shutdown is not "send the command and assume". E2 reports each step it really finished (motion stopped, goodbye,
     * files saved, power-off command sent); the app shows them as they arrive, and only says the robot is off after it
     * has stopped answering for several seconds in a row. If it is still answering after 2.5 minutes, that is reported.
     * A robot without E2 sends no progress, so there only the silence at the end is checked.
     */
    fun shutdown() {
        if (demoE2 != null) return endDemo("The demo ended. With a real E2, this would shut him down.")
        val a = api ?: return
        val robot = currentRobot ?: return
        val viaTony = _tony.value != null
        scope.launch {
            modes?.stop("Shutting down")
            try {
                withContext(io) { if (viaTony) TonyClient(robot.host, open = network::open).shutdown() else a.shutdown() }
            } catch (e: Exception) {
                log("Shutdown failed: ${e.message}")
                return@launch
            }
            endSession("Shut down from the app")
            detach()
            val first = if (viaTony) "Shutdown requested. Waiting for the robot's progress report" else "Shutdown command sent. This robot reports no progress, so only its silence at the end is checked"
            _link.value = Link.ShuttingDown(robot, listOf(first))
            log(first)
            watchShutdown(robot, viaTony, first)
        }
    }

    private fun endDemo(message: String) {
        detach()
        _link.value = Link.Disconnected(message)
        log("Demo ended")
    }

    private suspend fun watchShutdown(robot: RobotInfo, viaTony: Boolean, first: String) {
        val tonyProbe = TonyClient(robot.host, open = network::open)
        val rpcProbe = RpcRobotApi(JsonRpcClient(robot.host, connectTimeoutMs = 1500, readTimeoutMs = 1500, open = network::open))
        val deadline = System.currentTimeMillis() + 150_000
        var steps = listOf(first)
        var silentSince: Long? = null
        while (System.currentTimeMillis() < deadline) {
            val status = if (viaTony) withContext(io) { runCatching { tonyProbe.status() }.getOrNull() } else null
            if (status != null && status.shutdown.steps.isNotEmpty()) {
                val updated = status.shutdown.steps.map { it.text }       // the robot's own list replaces the app's first line
                if (updated != steps) {
                    updated.drop(if (steps.size == 1 && steps[0] == first) 0 else steps.size).forEach { log(it) }
                    steps = updated
                    _link.value = Link.ShuttingDown(robot, steps)
                }
            }
            val answering = status != null || withContext(io) { runCatching { rpcProbe.echo("ping") }.getOrDefault(false) }
            val now = System.currentTimeMillis()
            if (answering) {
                silentSince = null
            } else {
                if (silentSince == null) silentSince = now
                if (now - silentSince >= 8_000) {
                    val sentPowerOff = !viaTony || steps.any { it.startsWith("Sending the power-off") }
                    if (sentPowerOff) {
                        log("The robot has stopped answering. Wait until its lights go out before switching the power off.")
                        _link.value = Link.RobotOff(robot, steps)
                    } else {
                        _link.value = Link.Disconnected("The robot stopped answering before it reported the power-off step. It may have lost Wi-Fi instead of shutting down. Check its lights before touching the power switch.")
                    }
                    return
                }
            }
            delay(1000)
        }
        _link.value = Link.Disconnected("The robot was still answering 2.5 minutes after the shutdown request, so it did not shut down. Try again, or check the robot.")
    }

    fun reboot() {
        if (demoE2 != null) return endDemo("The demo ended. With a real E2, this would restart him.")
        val a = api ?: return
        val robot = currentRobot ?: return
        scope.launch {
            modes?.stop("Restarting")
            try {
                withContext(io) { a.reboot() }
            } catch (e: Exception) {
                log("Restart failed: ${e.message}")
                return@launch
            }
            endSession("Restarted from the app")
            detach()
            _link.value = Link.Restarting(robot)
            log("Robot is restarting")
            waitForRobot(robot)
        }
    }

    /** After a restart the robot may take a minute, and its address may change. */
    private suspend fun waitForRobot(robot: RobotInfo) {
        val deadline = System.currentTimeMillis() + 3 * 60_000
        delay(15_000)
        while (System.currentTimeMillis() < deadline && _link.value is Link.Restarting) {
            val probe = RpcRobotApi(JsonRpcClient(robot.host, connectTimeoutMs = 1500, readTimeoutMs = 2000, open = network::open))
            val back = try {
                withContext(io) { probe.echo("ping") }
            } catch (_: Exception) {
                false
            }
            if (back) {
                connect(robot)
                return
            }
            val sameSerial = withContext(io) {
                runCatching { Discovery.scan(network.broadcastTargets(), timeoutMs = 1500, configure = network::bind) }
                    .getOrDefault(emptyList())
            }.firstOrNull { robot.serial != null && it.serial == robot.serial }
            if (sameSerial != null) {
                connect(sameSerial)
                return
            }
            delay(4000)
        }
        if (_link.value is Link.Restarting) _link.value = Link.Disconnected("The robot did not come back after restarting.")
    }

    private fun vibrate(pattern: LongArray) {
        // Alarm usage: a lost robot or a flat battery is a safety alert, so it must not be dropped
        // by the phone's touch-feedback vibration setting.
        vibrator.vibrate(
            VibrationEffect.createWaveform(pattern, -1),
            VibrationAttributes.createForUsage(VibrationAttributes.USAGE_ALARM),
        )
    }
}
