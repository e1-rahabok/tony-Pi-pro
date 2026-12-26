package com.e1rahabok.tonypipro.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.e1rahabok.tonypipro.RobotSession
import com.e1rahabok.tonypipro.RobotSession.Loaded
import com.e1rahabok.tonypipro.core.BatteryForecast
import com.e1rahabok.tonypipro.core.FriendlyTime
import com.e1rahabok.tonypipro.core.HistorySeries
import com.e1rahabok.tonypipro.core.ServiceInfo
import com.e1rahabok.tonypipro.core.ServicesReply
import com.e1rahabok.tonypipro.core.SessionInfo
import com.e1rahabok.tonypipro.core.SessionsReply
import com.e1rahabok.tonypipro.core.TonyClient
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.e1rahabok.tonypipro.core.TonyBatteryEstimates
import com.e1rahabok.tonypipro.core.TonyHistoryJson
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.abs

private enum class Section(val label: String, val metrics: List<String>) {
    BATTERY("Battery", listOf("pct")),
    CPU("CPU and memory", listOf("cpu_pct", "temp_c", "mem_pct")),
    WIFI("Wi-Fi", listOf("wifi_dbm")),
    SERVICES("Services", emptyList()),
    GEMINI("Gemini", listOf("gemini_calls", "gemini_errors")),
    RUNS("Runs", emptyList()),
}

private val RANGES = listOf("session" to "This run", "24h" to "24 hours", "7d" to "7 days", "30d" to "30 days")

/**
 * The full-screen health view. It opens from the health card on the dashboard. Charts and run lists come from the history that
 * E2 keeps on the robot, so they cover runs when the phone was not there. If E2 does not answer, the app shows its last saved copy.
 */
@Composable
fun HealthScreen(session: RobotSession, onBack: () -> Unit, onWifi: (() -> Unit)?, offline: Boolean = false) {
    BackHandler(onBack = onBack)
    val scope = rememberCoroutineScope()
    var sectionName by rememberSaveable { mutableStateOf(Section.BATTERY.name) }
    var range by rememberSaveable { mutableStateOf("session") }
    var series by remember { mutableStateOf<Map<String, Loaded<HistorySeries>>>(emptyMap()) }
    var sessions by remember { mutableStateOf<Loaded<SessionsReply>?>(null) }
    var services by remember { mutableStateOf<Loaded<ServicesReply>?>(null) }
    var problem by remember { mutableStateOf<String?>(null) }
    var tick by remember { mutableIntStateOf(0) }
    var chatFor by remember { mutableStateOf<SessionInfo?>(null) }
    var confirmClear by remember { mutableStateOf(false) }
    var cleared by remember { mutableStateOf(false) }
    val section = Section.valueOf(sectionName)
    val liveBattery by session.battery.collectAsStateWithLifecycle()
    val liveTony by session.tony.collectAsStateWithLifecycle()

    LaunchedEffect(sectionName, range, tick) {
        try {
            when (section) {
                Section.SERVICES -> services = session.tonyRead(TonyClient.SERVICES_PATH, TonyHistoryJson::parseServices, offline)
                Section.RUNS -> sessions = session.tonyRead(TonyClient.sessionsPath(30), TonyHistoryJson::parseSessions, offline)
                else -> {
                    val got = mutableMapOf<String, Loaded<HistorySeries>>()
                    for (m in section.metrics) got["$m|$range"] = session.tonyRead(TonyClient.historyPath(m, range), TonyHistoryJson::parseSeries, offline)
                    series = series + got
                }
            }
            problem = null
        } catch (e: Exception) {
            problem = if (offline) "There is no saved copy of this yet. Connect to E2 once, and the app saves it." else "E2 is not answering, and there is no saved copy of this yet."
        }
    }
    LaunchedEffect(sectionName, range) {
        while (!offline) { delay(if (range == "session") 15_000 else 60_000); tick++ }
    }

    val savedAt: Long? = when (section) {
        Section.SERVICES -> services?.savedAt
        Section.RUNS -> sessions?.savedAt
        else -> section.metrics.mapNotNull { series["$it|$range"]?.savedAt }.maxOrNull()
    }

    BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding()) {
        val wide = maxWidth >= 700.dp
        // On a big screen the charts grow, so the page is not half empty. On a small one they stay short and the page scrolls.
        val chartHeight = if (wide) (maxHeight * 0.42f).coerceIn(190.dp, 380.dp) else 190.dp
        CompositionLocalProvider(LocalChartHeight provides chartHeight) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                SoftButton("Back", onClick = onBack, height = 32.dp)
                Spacer(Modifier.width(12.dp))
                Text("Health", fontSize = 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                if (section.metrics.isNotEmpty()) {
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        for ((key, label) in RANGES) Chip(label, range == key) { range = key }
                    }
                }
            }
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp, vertical = 2.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for (s in Section.entries) Chip(s.label, s == section) { sectionName = s.name }
            }
            problem?.let { Text(it, color = Brand.Coral, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)) }
            if (savedAt != null) {
                Text(
                    if (offline) "Saved copy. Last updated ${FriendlyTime.dayAndTime(savedAt)}. Connect to E2 to see newer data."
                    else "E2 is not answering. This is a saved copy, last updated ${FriendlyTime.dayAndTime(savedAt)}.",
                    color = WarnAmber, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp),
                )
            }
            BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            CompositionLocalProvider(LocalFill provides (maxHeight - 8.dp)) {
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 8.dp, vertical = 4.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when (section) {
                    Section.BATTERY -> BatterySection(series["pct|$range"]?.value, wide, range == "session", liveTony?.battery?.estimates ?: liveBattery?.estimates)
                    Section.CPU -> CpuSection(series["cpu_pct|$range"]?.value, series["temp_c|$range"]?.value, series["mem_pct|$range"]?.value, wide)
                    Section.WIFI -> WifiSection(series["wifi_dbm|$range"]?.value, wide, onWifi.takeIf { !offline })
                    Section.SERVICES -> ServicesSection(services?.value, wide)
                    Section.GEMINI -> GeminiSection(series["gemini_calls|$range"]?.value, series["gemini_errors|$range"]?.value, wide)
                    Section.RUNS -> RunsSection(sessions?.value, wide, onOpen = { chatFor = it }, onClear = { confirmClear = true }, cleared = cleared, canClear = !offline)
                }
            }
            }
            }
        }
        }
    }

    chatFor?.let { run -> ChatDialog(session, run, offline) { chatFor = null } }

    if (confirmClear) {
        AlertDialog(
            onDismissRequest = { confirmClear = false },
            title = { Text("Delete the history?") },
            text = { Text("This deletes every chart reading, run and chat line on the robot, except the run that is going now. It cannot be undone.") },
            confirmButton = {
                TextButton(onClick = {
                    confirmClear = false
                    scope.launch {
                        try {
                            session.tonyChange { it.clearHistory() }
                            session.clearHistoryCopies()
                            series = emptyMap(); sessions = null; cleared = true; tick++
                        } catch (e: Exception) { problem = "E2 did not answer, so nothing was deleted." }
                    }
                }) { Text("Delete") }
            },
            dismissButton = { TextButton(onClick = { confirmClear = false }) { Text("Cancel") } },
        )
    }
}

// ---------- sections ----------

@Composable
private fun BatterySection(s: HistorySeries?, wide: Boolean, thisRun: Boolean, estimates: TonyBatteryEstimates?) {
    val now = s?.last
    // The drain rate and the forecast mean something only for the run that is going. Over days the battery is a saw-tooth of many runs.
    val slope = if (thisRun) s?.slopePerHourSinceLastNote() else null
    val color = when { now == null -> Brand.Cyan; now >= 30 -> GoodGreen; now >= 20 -> WarnAmber; else -> StopRed }
    val chart = @Composable { m: Modifier ->
        LineChart("Battery (estimate)", "%", s, color, m, fixed = 0.0 to 100.0,
            guides = listOf(ChartGuide(30.0, "warns at 30", WarnAmber), ChartGuide(20.0, "shuts down at 20", StopRed)),
            markerKinds = setOf("volts", "charged"), estimate = true)
    }
    val nowTile = Triple("Now", now?.let { "~${"%.0f".format(it)} %" } ?: "–", color)
    val tiles = if (thisRun) listOf(
        nowTile,
        Triple("Change", slope?.let { if (abs(it) < 1.0) "steady" else "${if (it < 0) "−" else "+"}${"%.0f".format(abs(it))} %/h" } ?: "No trend yet", Brand.Cyan),
        // Time to the 20 % line for each kind of use. How fast the pack runs down depends on what E2 does, so there is no single answer.
        Triple("Left, asleep", estimateText(estimates?.asleep), Brand.Mint),
        Triple("Left, idle", estimateText(estimates?.waiting), Brand.Mint),
        Triple("Left, chatting", estimateText(estimates?.active), WarnAmber),
        Triple("Left, moving", estimateText(estimates?.moving), StopRed),
    ) else listOf(nowTile, Triple("Lowest", s?.lowest?.let { "~${"%.0f".format(it)} %" } ?: "–", Brand.Muted))
    val noteTitle = "Typed voltages and charges"
    val noteEmpty = "Nothing typed or charged in this range. Tap Set voltage on the dashboard after you read the robot's display."
    if (wide) {
        // Chart on the left. Tiles and the notes fill the right column to the bottom of the page.
        Row(Modifier.fillMaxWidth().height(LocalFill.current), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            chart(Modifier.weight(2f).fillMaxHeight())
            Column(Modifier.weight(1f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                TileGrid(tiles, Modifier.weight(1.2f).fillMaxWidth(), fill = true)
                Notes(s, setOf("volts", "charged"), noteTitle, noteEmpty, Modifier.weight(1f).fillMaxWidth())
            }
        }
    } else {
        chart(Modifier.fillMaxWidth().height(LocalChartHeight.current))
        TileGrid(tiles, Modifier.fillMaxWidth(), fill = false)
        Notes(s, setOf("volts", "charged"), noteTitle, noteEmpty)
    }
}

@Composable
private fun CpuSection(cpu: HistorySeries?, temp: HistorySeries?, mem: HistorySeries?, wide: Boolean) {
    val a = @Composable { m: Modifier -> LineChart("CPU use", "%", cpu, Brand.Cyan, m, fixed = 0.0 to 100.0) }
    val b = @Composable { m: Modifier ->
        LineChart("CPU temperature", "°C", temp, Brand.Magenta, m, guides = listOf(ChartGuide(70.0, "hot 70", WarnAmber), ChartGuide(80.0, "too hot 80", StopRed)))
    }
    val c = @Composable { m: Modifier -> LineChart("Memory used", "%", mem, Brand.Violet, m, fixed = 0.0 to 100.0) }
    if (wide) {
        // Use and memory stacked on the left, the temperature tall on the right.
        Row(Modifier.fillMaxWidth().height(LocalFill.current), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Column(Modifier.weight(1f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                a(Modifier.weight(1f).fillMaxWidth()); c(Modifier.weight(1f).fillMaxWidth())
            }
            b(Modifier.weight(1f).fillMaxHeight())
        }
    } else {
        val h = LocalChartHeight.current
        a(Modifier.fillMaxWidth().height(h)); b(Modifier.fillMaxWidth().height(h)); c(Modifier.fillMaxWidth().height(h))
    }
}

@Composable
private fun WifiSection(s: HistorySeries?, wide: Boolean, onWifi: (() -> Unit)?) {
    val chart = @Composable { m: Modifier ->
        LineChart("Wi-Fi signal", "dBm", s, Brand.Cyan, m,
            guides = listOf(ChartGuide(-60.0, "good above −60", GoodGreen), ChartGuide(-70.0, "weak below −70", WarnAmber)),
            markerKinds = setOf("wifi"))
    }
    val now = s?.last?.let { "${"%.0f".format(it)} dBm" } ?: "–"
    val weakest = s?.lowest?.let { "${"%.0f".format(it)} dBm" } ?: "–"
    val noteTitle = "Wi-Fi steps that failed"
    val noteEmpty = "No failed Wi-Fi step in this range."
    if (wide) {
        Row(Modifier.fillMaxWidth().height(LocalFill.current), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            chart(Modifier.weight(2f).fillMaxHeight())
            Column(Modifier.weight(1f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(Modifier.weight(0.7f).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatTile("Now", now, Brand.Cyan, Modifier.weight(1f).fillMaxHeight())
                    StatTile("Weakest", weakest, WarnAmber, Modifier.weight(1f).fillMaxHeight())
                }
                Notes(s, setOf("wifi"), noteTitle, noteEmpty, Modifier.weight(1.3f).fillMaxWidth())
                if (onWifi != null) SoftButton("Open the Wi-Fi screen", onClick = onWifi, modifier = Modifier.fillMaxWidth())
            }
        }
    } else {
        chart(Modifier.fillMaxWidth().height(LocalChartHeight.current))
        TileGrid(listOf(Triple("Now", now, Brand.Cyan), Triple("Weakest", weakest, WarnAmber)), Modifier.fillMaxWidth(), fill = false)
        if (onWifi != null) SoftButton("Open the Wi-Fi screen", onClick = onWifi, modifier = Modifier.fillMaxWidth())
        Notes(s, setOf("wifi"), noteTitle, noteEmpty)
    }
}

@Composable
private fun GeminiSection(calls: HistorySeries?, errors: HistorySeries?, wide: Boolean) {
    val a = @Composable { m: Modifier -> LineChart("Gemini calls since E2 started", "calls", calls, Brand.Violet, m, fixed = countAxis(calls)) }
    val b = @Composable { m: Modifier -> LineChart("Gemini errors since E2 started", "errors", errors, StopRed, m, fixed = countAxis(errors)) }
    val note = "Each count starts again at 0 when E2 starts. A rise in errors means Gemini refused or did not answer. See the decoder in the docs."
    if (wide) {
        Column(Modifier.fillMaxWidth().height(LocalFill.current), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth().weight(1f), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                a(Modifier.weight(1f).fillMaxHeight()); b(Modifier.weight(1f).fillMaxHeight())
            }
            Text(note, fontSize = 12.sp, color = Brand.Muted, modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp))
        }
    } else {
        val h = LocalChartHeight.current
        a(Modifier.fillMaxWidth().height(h)); b(Modifier.fillMaxWidth().height(h))
        Text(note, fontSize = 12.sp, color = Brand.Muted, modifier = Modifier.padding(horizontal = 6.dp))
    }
}

@Composable
private fun ServicesSection(r: ServicesReply?, wide: Boolean) {
    if (r == null) { Text("Loading…", color = Brand.Muted, modifier = Modifier.padding(12.dp)); return }
    val groups = listOf(
        "e2" to "E2 AND THE FACTORY SOFTWARE",
        "network" to "NETWORK, CLOCK AND REMOTE ACCESS",
        "sound" to "SOUND",
    )
    val lists = @Composable { m: Modifier ->
        Column(m, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((key, title) in groups) {
                val rows = r.services.filter { it.group == key }
                if (rows.isEmpty()) continue
                GlassCard(Modifier.fillMaxWidth(), accent = Brand.Violet) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(title, fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
                        for (s in rows) ServiceRow(s)
                    }
                }
            }
        }
    }
    val sys = r.system
    val tiles = listOf(
        Triple("CPU now", sys.cpuPercent?.let { "${"%.0f".format(it)} %" } ?: "–", Brand.Cyan),
        Triple("Memory", sys.memPercent?.let { "${"%.0f".format(it)} % of ${(sys.memTotalMb ?: 0) / 1024} GB" } ?: "–", Brand.Violet),
        Triple("Disk free", sys.diskFreeMb?.let { "${"%.1f".format(it / 1024.0)} GB" } ?: "–", Brand.Mint),
        Triple("Up for", sys.uptimeSeconds?.let { FriendlyTime.duration(it * 1000) } ?: "–", Brand.Amber),
        Triple("History file", sizeText(r.history.dbBytes) + if (r.history.on) "" else " (off)", Brand.Muted),
    )
    val others = @Composable { m: Modifier ->
        if (r.others.isNotEmpty()) {
            GlassCard(m, accent = Brand.Muted) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("OTHER SERVICES RUNNING (${r.others.size})", fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
                    Text(r.others.joinToString(", "), fontSize = 12.sp)
                    Text("Part of the Raspberry Pi desktop system. E2 does not need most of them, for example printing and a mobile modem. We have not switched any off.", fontSize = 11.sp, color = Brand.Muted)
                }
            }
        }
    }
    if (wide) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Top) {
            lists(Modifier.weight(2f))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                TileGrid(tiles, Modifier.fillMaxWidth().height(260.dp), fill = true)
                others(Modifier.fillMaxWidth())
            }
        }
    } else {
        TileGrid(tiles, Modifier.fillMaxWidth(), fill = false)
        lists(Modifier.fillMaxWidth())
        others(Modifier.fillMaxWidth())
    }
}

@Composable
private fun ServiceRow(s: ServiceInfo) {
    val color = when { s.active -> GoodGreen; s.state == "failed" -> StopRed; else -> Brand.Muted }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        LiveDot(color)
        Column(Modifier.weight(1f)) {
            Text(serviceWords(s.name), fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            val bits = buildList {
                add(if (s.active) "running" else s.state)
                s.sinceSeconds?.let { add("for ${FriendlyTime.duration(it * 1000)}") }
                if (s.restarts > 0) add("${s.restarts} restart${if (s.restarts == 1) "" else "s"}")
                if (s.enabled.isNotEmpty()) add("at boot: ${if (s.enabled == "enabled") "yes" else "no"}")
            }
            Text(bits.joinToString(", "), fontSize = 12.sp, color = Brand.Muted)
        }
        Text(s.unit.removeSuffix(".service"), fontSize = 10.sp, color = Brand.Muted)
    }
}

/** A count never goes below 0, so its axis starts at 0 and has room above the highest value. */
private fun countAxis(s: HistorySeries?): Pair<Double, Double> = 0.0 to maxOf(2.0, (s?.highest ?: 0.0) * 1.15)

private fun serviceWords(name: String) = when (name) {
    "tony" -> "E2 (our program)"
    "tonypi" -> "Factory control software"
    "wifi" -> "Factory Wi-Fi service"
    "joystick" -> "Joystick service"
    "remote" -> "Factory remote service"
    "button_scan" -> "Factory button scan"
    "find_device" -> "Factory device finder"
    "multi_control_server" -> "Control of several robots, server"
    "multi_control_client" -> "Control of several robots, client"
    "NetworkManager" -> "Network manager"
    "wpa_supplicant" -> "Wi-Fi connection"
    "systemd-timesyncd" -> "Clock sync from the internet"
    "fake-hwclock" -> "Clock saved at shutdown"
    "ssh" -> "Remote login (SSH)"
    "avahi-daemon" -> "Name discovery on the network"
    "wayvnc" -> "Remote desktop (VNC)"
    "pipewire" -> "Sound server"
    "pipewire-pulse" -> "Sound for programs"
    "wireplumber" -> "Sound routing"
    else -> name
}

@Composable
private fun RunsSection(r: SessionsReply?, wide: Boolean, onOpen: (SessionInfo) -> Unit, onClear: () -> Unit, cleared: Boolean, canClear: Boolean) {
    if (r == null) { Text(if (cleared) "History deleted." else "Loading…", color = Brand.Muted, modifier = Modifier.padding(12.dp)); return }
    if (r.sessions.isEmpty()) Text("No runs yet.", color = Brand.Muted, modifier = Modifier.padding(12.dp))
    if (wide && r.sessions.isNotEmpty()) RunColumns()
    // One list, newest first, with a heading for each day.
    for ((day, runs) in r.sessions.groupBy { FriendlyTime.dayHeading((it.start * 1000).toLong()) }) {
        Text(day.uppercase(), fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 8.dp, top = 4.dp))
        GlassCard(Modifier.fillMaxWidth(), accent = Brand.Violet, radius = 14.dp) {
            runs.forEachIndexed { i, run ->
                if (i > 0) HorizontalDivider(color = Color(0x1FFFFFFF))
                RunRow(run, wide, onOpen)
            }
        }
    }
    GlassCard(Modifier.fillMaxWidth(), accent = Brand.Muted) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("The robot keeps ${r.detailDays} days of readings and ${r.chatDays} days of chat. The file is ${sizeText(r.dbBytes)}. It is only on the robot, never in the project files.", fontSize = 12.sp, color = Brand.Muted)
            if (canClear) SoftButton("Delete the history", onClick = onClear, color = StopRed)
        }
    }
}

/** The widths of the run table's columns, as shares of the row. The heading and every row use the same ones. */
private val RUN_WEIGHTS = listOf(1.2f, 0.9f, 1.3f, 0.6f, 1.1f, 0.8f, 1.3f)
private val RUN_HEADINGS = listOf("Started", "Ran", "Battery", "Chat", "Gemini", "CPU max", "Ended")

@Composable
private fun RunColumns() {
    Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp)) {
        RUN_HEADINGS.forEachIndexed { i, name ->
            Text(name, fontSize = 11.sp, color = Brand.Muted, fontWeight = FontWeight.Bold, modifier = Modifier.weight(RUN_WEIGHTS[i]))
        }
        Spacer(Modifier.width(12.dp))
    }
}

/** One run. On a wide screen it is one line of the table. On a narrow one the figures sit under the time, each with its name. */
@Composable
private fun RunRow(run: SessionInfo, wide: Boolean, onOpen: (SessionInfo) -> Unit) {
    val color = when { run.running -> Brand.Cyan; run.endedBadly -> StopRed; run.reason.startsWith("low battery") -> WarnAmber; run.reason == "clean shutdown" -> GoodGreen; else -> Brand.Muted }
    val started = FriendlyTime.clockTime((run.start * 1000).toLong())
    val ran = if (run.durationSeconds < 60) "< 1 min" else FriendlyTime.duration(run.durationSeconds * 1000)
    val battery = if (run.startPercent != null && run.endPercent != null) "${"%.0f".format(run.startPercent)} → ${"%.0f".format(run.endPercent)} %" else "–"
    val gemini = if (run.geminiErrors > 0) "${run.geminiErrors} failed" else "${run.geminiCalls} ok"
    val geminiColor = if (run.geminiErrors > 0) StopRed else Color.Unspecified
    val temp = run.tempMax?.let { "${"%.0f".format(it)} °C" } ?: "–"
    val more = if (run.lines > 0) "›" else ""
    Column(Modifier.fillMaxWidth().clickable(enabled = run.lines > 0) { onOpen(run) }.padding(horizontal = 12.dp, vertical = 10.dp)) {
        if (wide) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(started, fontSize = 14.sp, fontWeight = FontWeight.Bold, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[0]))
                Text(ran, fontSize = 13.sp, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[1]))
                Text(battery, fontSize = 13.sp, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[2]))
                Text("${run.lines}", fontSize = 13.sp, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[3]))
                Text(gemini, fontSize = 13.sp, color = geminiColor, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[4]))
                Text(temp, fontSize = 13.sp, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[5]))
                Text(run.endedShort, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = color, maxLines = 1, modifier = Modifier.weight(RUN_WEIGHTS[6]))
                Text(more, fontSize = 18.sp, color = Brand.Cyan, modifier = Modifier.width(12.dp))
            }
        } else {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(started, fontSize = 15.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                Text(run.endedShort, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = color)
                Text(more, fontSize = 18.sp, color = Brand.Cyan, textAlign = TextAlign.End, modifier = Modifier.width(16.dp))
            }
            Row(Modifier.fillMaxWidth().padding(top = 4.dp)) {
                RunFigure("Ran", ran, Modifier.weight(1f))
                RunFigure("Battery", battery, Modifier.weight(1.3f))
                RunFigure("Chat", "${run.lines}", Modifier.weight(0.6f))
                RunFigure("Gemini", gemini, Modifier.weight(1f), geminiColor)
                RunFigure("CPU max", temp, Modifier.weight(0.9f))
            }
        }
    }
}

@Composable
private fun RunFigure(name: String, value: String, modifier: Modifier, color: Color = Color.Unspecified) {
    Column(modifier) {
        Text(name, fontSize = 10.sp, color = Brand.Muted, maxLines = 1)
        Text(value, fontSize = 12.sp, color = color, maxLines = 1)
    }
}

@Composable
private fun ChatDialog(session: RobotSession, run: SessionInfo, offline: Boolean, onClose: () -> Unit) {
    var lines by remember { mutableStateOf<Loaded<com.e1rahabok.tonypipro.core.ChatReply>?>(null) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(run.id) {
        try { lines = session.tonyRead(TonyClient.chatPath(run.id), TonyHistoryJson::parseChat, offline) } catch (e: Exception) { failed = true }
    }
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text("Chat, " + FriendlyTime.dayAndTime((run.start * 1000).toLong())) },
        text = {
            when {
                failed -> Text("E2 did not answer, and there is no saved copy of this chat.")
                lines == null -> Text("Loading…")
                lines!!.value.lines.isEmpty() -> Text("No chat in this run.")
                else -> LazyColumn(Modifier.fillMaxWidth().height(320.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(lines!!.value.lines) { l ->
                        val heard = l.kind == "heard"
                        Column {
                            Text((if (heard) "Heard" else "E2 said") + "  ·  " + FriendlyTime.clockTime((l.at * 1000).toLong()), fontSize = 10.sp, color = if (heard) Brand.Cyan else Brand.Violet)
                            Text(l.text, fontSize = 14.sp)
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text("Close") } },
    )
}

// ---------- small parts ----------

/** The height of the page area under the section chips. On a wide screen a section fills it, so nothing is left empty below. */
private val LocalFill = compositionLocalOf { 400.dp }

/** Stat tiles, two to a row. With [fill] the rows share the height they are given, so the tiles reach the bottom of the page. */
@Composable
private fun TileGrid(items: List<Triple<String, String, Color>>, modifier: Modifier, fill: Boolean) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (pair in items.chunked(2)) {
            Row(
                (if (fill) Modifier.weight(1f) else Modifier.height(IntrinsicSize.Min)).fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                for ((label, value, color) in pair) StatTile(label, value, color, Modifier.weight(1f).fillMaxHeight())
            }
        }
    }
}

/** How tall a chart is on this screen. Set by [HealthScreen]. */
private val LocalChartHeight = compositionLocalOf { 190.dp }

/** Two parts side by side on a wide screen (chart twice as wide), stacked on a narrow one. */
@Composable
private fun Adaptive(wide: Boolean, left: @Composable (Modifier) -> Unit, right: @Composable (Modifier) -> Unit, chart: Boolean = true) {
    val h = LocalChartHeight.current
    if (wide) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            // A chart has a set height. A list (the services) is as tall as it needs to be.
            left(Modifier.weight(2f).then(if (chart) Modifier.height(h) else Modifier)); right(Modifier.weight(1f))
        }
    } else {
        left(Modifier.fillMaxWidth().then(if (chart) Modifier.height(h) else Modifier)); right(Modifier.fillMaxWidth())
    }
}

@Composable
private fun StatTile(label: String, value: String, color: Color, modifier: Modifier = Modifier) {
    GlassCard(modifier, accent = color, radius = 14.dp) {
        Column(Modifier.fillMaxHeight().padding(horizontal = 12.dp, vertical = 8.dp), verticalArrangement = Arrangement.SpaceBetween) {
            Text(label.uppercase(), fontSize = 9.sp, letterSpacing = 1.2.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
            Text(value, fontSize = 16.sp, fontWeight = FontWeight.Bold, color = color)
        }
    }
}

/** A list of the notes of the given kinds, newest first, under a chart. */
@Composable
private fun Notes(s: HistorySeries?, kinds: Set<String>, title: String, empty: String, modifier: Modifier = Modifier.fillMaxWidth()) {
    val notes = s?.markers.orEmpty().filter { it.kind in kinds }.reversed()
    GlassCard(modifier, accent = Brand.Muted) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title.uppercase(), fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
            if (s != null && notes.isEmpty()) Text(empty, fontSize = 12.sp, color = Brand.Muted)
            for (n in notes.take(12)) {
                Text(FriendlyTime.dayAndTime((n.at * 1000).toLong()) + "  ·  " + n.text, fontSize = 13.sp)
            }
        }
    }
}

@Composable
private fun Chip(text: String, selected: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(50)
    Text(
        text, fontSize = 12.sp, fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
        color = if (selected) Brand.Cyan else Brand.Muted,
        modifier = Modifier.clip(shape)
            .background(if (selected) Brand.Cyan.copy(alpha = 0.16f) else Color(0x0DFFFFFF))
            .border(BorderStroke(1.dp, if (selected) Brand.Cyan.copy(alpha = 0.6f) else Color(0x22FFFFFF)), shape)
            .clickable(onClick = onClick).padding(horizontal = 12.dp, vertical = 6.dp),
    )
}

private fun sizeText(bytes: Long): String = when {
    bytes < 1024 -> "$bytes bytes"
    bytes < 1024 * 1024 -> "${"%.0f".format(bytes / 1024.0)} KB"
    else -> "${"%.1f".format(bytes / 1048576.0)} MB"
}
