package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.runtime.remember
import com.e1rahabok.tonypipro.core.TonyDances
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalContext
import android.widget.Toast
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.clickable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.e1rahabok.tonypipro.RobotSession
import kotlinx.coroutines.launch
import com.e1rahabok.tonypipro.VideoStatus
import com.e1rahabok.tonypipro.core.AiMode
import com.e1rahabok.tonypipro.core.BatteryLevel
import com.e1rahabok.tonypipro.core.BatteryState
import com.e1rahabok.tonypipro.core.Phase
import com.e1rahabok.tonypipro.core.RobotInfo
import com.e1rahabok.tonypipro.core.TonyLine
import com.e1rahabok.tonypipro.core.TonyStatus
import java.time.ZoneId
import com.e1rahabok.tonypipro.core.talkModeText
import com.e1rahabok.tonypipro.core.voiceNotice
import com.e1rahabok.tonypipro.core.toState

private enum class PowerAction { SHUTDOWN, REBOOT, GET_UP }

/**
 * The connected screen has three displays: a small camera, a live health panel, and the Gemini chat (what Tony heard
 * and said). The vendor modes sit behind a button, and Stop is always visible. One column when narrow, two when
 * wide, and split at the hinge when half-folded.
 */
@Composable
fun MainScreen(session: RobotSession, robot: RobotInfo, posture: FoldPosture) {
    var showWifi by rememberSaveable { mutableStateOf(false) }
    var showPersonality by rememberSaveable { mutableStateOf(false) }
    var showHealth by rememberSaveable { mutableStateOf(false) }
    val demo by session.demo.collectAsStateWithLifecycle()
    when {
        showWifi -> WithDemoBar(session, demo) { WifiScreen(session, onBack = { showWifi = false }) }
        showPersonality -> WithDemoBar(session, demo) { PersonalityScreen(session, onBack = { showPersonality = false }) }
        showHealth -> WithDemoBar(session, demo) { HealthScreen(session, onBack = { showHealth = false }, onWifi = { showHealth = false; showWifi = true }) }
        else -> Dashboard(session, robot, posture, onWifi = { showWifi = true }, onPersonality = { showPersonality = true }, onHealth = { showHealth = true })
    }
}

/** The demo bar above a full screen. The bar takes the space of the status bar, so the screen below does not leave it free again. */
@Composable
private fun WithDemoBar(session: RobotSession, demo: Boolean, screen: @Composable () -> Unit) {
    if (!demo) return screen()
    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        DemoBar(session)
        Box(Modifier.weight(1f).fillMaxWidth()) { screen() }
    }
}

/** Always on screen while the demo runs, so nobody takes the made-up data for real. The switch ends the demo. */
@Composable
private fun DemoBar(session: RobotSession) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically) {
        LiveDot(Brand.Amber)
        Spacer(Modifier.width(10.dp))
        Text("Demo mode: sample data, no robot", color = Brand.Amber, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Switch(checked = true, onCheckedChange = { session.disconnect() })
    }
}

@Composable
private fun Dashboard(session: RobotSession, robot: RobotInfo, posture: FoldPosture, onWifi: () -> Unit, onPersonality: () -> Unit, onHealth: () -> Unit) {
    val demo by session.demo.collectAsStateWithLifecycle()
    val battery by session.battery.collectAsStateWithLifecycle()
    val batteryAvailable by session.batteryAvailable.collectAsStateWithLifecycle()
    val tony by session.tony.collectAsStateWithLifecycle()
    val tonyLines by session.tonyLines.collectAsStateWithLifecycle()
    val shownBattery = tony?.battery?.toState() ?: battery
    val shownAvailable = batteryAvailable || tony?.battery?.percent != null
    var pendingMover by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingPower by rememberSaveable { mutableStateOf<String?>(null) }
    var criticalPrompt by rememberSaveable { mutableStateOf(false) }
    var showModes by rememberSaveable { mutableStateOf(false) }
    var showVolume by rememberSaveable { mutableStateOf(false) }
    if (showVolume) VolumeDialog(session, onClose = { showVolume = false })

    LaunchedEffect(shownBattery?.level) { if (shownBattery?.level == BatteryLevel.CRITICAL) criticalPrompt = true }

    val header = @Composable {
        Column {
            if (demo) DemoBar(session)
            Header(robot, demo, onWifi = onWifi, onPersonality = onPersonality, onVolume = { showVolume = true }, onPower = { pendingPower = it.name }, onDisconnect = { session.disconnect() })
            tony?.gemini?.voiceNotice(ZoneId.systemDefault())?.let { Box(Modifier.padding(horizontal = 8.dp, vertical = 2.dp)) { Banner(it, WarnAmber) } }
        }
    }
    val camera = @Composable { mod: Modifier -> CameraPane(session, asleep = tony?.asleep == true, mod) }
    val health = @Composable { mod: Modifier ->
        HealthPane(session, tony, shownBattery, shownAvailable, showModes, onToggleModes = { showModes = !showModes }, onOpen = onHealth, mod = mod)
    }
    val main = @Composable { mod: Modifier ->
        val t = tony
        if (t != null && !showModes) {
            ChatPane(t, tonyLines, onMute = { session.tonyMute(it) }, onAsk = { session.tonyAsk(it) }, onWake = { session.tonyWake() }, onDance = { session.tonyDance(it) }, mod = mod)
        } else {
            ModesPane(session, mod, onStart = { mode -> if (mode.movesRobot) pendingMover = mode.name else session.startMode(mode) })
        }
    }

    BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding()) {
        val density = LocalDensity.current
        val wide = maxWidth >= 600.dp
        // The window height, not the space left over: when the keyboard opens, maxHeight shrinks, and choosing the layout from
        // it would swap layouts, rebuild the text field and close the keyboard straight away.
        val shortScreen = LocalConfiguration.current.screenHeightDp < 520
        when {
            posture is FoldPosture.Tabletop -> {
                val topDp = with(density) { posture.hinge.top.toDp() }.coerceIn(140.dp, (maxHeight - 200.dp).coerceAtLeast(140.dp))
                val hingeDp = with(density) { (posture.hinge.bottom - posture.hinge.top).toDp() }
                Column(Modifier.fillMaxSize()) {
                    Column(Modifier.fillMaxWidth().height(topDp)) {
                        header()
                        Row(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            camera(Modifier.fillMaxHeight().aspectRatio(4f / 3f))
                            health(Modifier.weight(1f).fillMaxHeight())
                        }
                    }
                    Spacer(Modifier.height(hingeDp))
                    main(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp))
                    StopBar(session)
                }
            }
            posture is FoldPosture.Book -> {
                val leftDp = with(density) { posture.hinge.left.toDp() }.coerceIn(200.dp, (maxWidth - 200.dp).coerceAtLeast(200.dp))
                val hingeDp = with(density) { (posture.hinge.right - posture.hinge.left).toDp() }
                Row(Modifier.fillMaxSize()) {
                    Column(Modifier.width(leftDp).fillMaxHeight().padding(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        camera(Modifier.fillMaxWidth().aspectRatio(4f / 3f))
                        health(Modifier.weight(1f).fillMaxWidth())
                    }
                    Spacer(Modifier.width(hingeDp))
                    Column(Modifier.weight(1f).fillMaxHeight()) {
                        header()
                        main(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp))
                        StopBar(session)
                    }
                }
            }
            wide && shortScreen -> Column(Modifier.fillMaxSize()) {
                // A short landscape screen: the three displays side by side, so nothing is squashed.
                header()
                Row(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(0.27f).fillMaxHeight()) { camera(Modifier.fillMaxWidth().aspectRatio(4f / 3f)) }
                    health(Modifier.weight(0.25f).fillMaxHeight())
                    main(Modifier.weight(0.48f).fillMaxHeight())
                }
                StopBar(session)
            }
            wide -> Column(Modifier.fillMaxSize()) {
                header()
                Row(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    // The camera is about half the width it had before; the health panel sits under it.
                    Column(Modifier.weight(0.3f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        camera(Modifier.fillMaxWidth().aspectRatio(4f / 3f))
                        health(Modifier.weight(1f).fillMaxWidth())
                    }
                    main(Modifier.weight(0.7f).fillMaxHeight())
                }
                StopBar(session)
            }
            else -> {
                val cameraHeight = maxWidth / 2 * 3 / 4
                Column(Modifier.fillMaxSize()) {
                    header()
                    Row(Modifier.fillMaxWidth().height(cameraHeight).padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        camera(Modifier.weight(1f).fillMaxHeight())
                        health(Modifier.weight(1f).fillMaxHeight())
                    }
                    Spacer(Modifier.height(8.dp))
                    main(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp))
                    StopBar(session)
                }
            }
        }
    }

    pendingMover?.let { name ->
        val mode = AiMode.valueOf(name)
        AlertDialog(
            onDismissRequest = { pendingMover = null },
            title = { Text("${mode.title} can move the robot") },
            text = { Text("Is the robot on its stand with its feet off the ground? The Stop button stops it.") },
            confirmButton = {
                TextButton(onClick = { pendingMover = null; session.startMode(mode) }) { Text("Yes, start") }
            },
            dismissButton = { TextButton(onClick = { pendingMover = null }) { Text("Cancel") } },
        )
    }

    pendingPower?.let { name ->
        val action = PowerAction.valueOf(name)
        AlertDialog(
            onDismissRequest = { pendingPower = null },
            title = { Text(when (action) { PowerAction.SHUTDOWN -> "Shut down the robot?"; PowerAction.REBOOT -> "Restart the robot?"; PowerAction.GET_UP -> "Make E2 get up?" }) },
            text = {
                Text(
                    if (action == PowerAction.GET_UP) {
                        "E2 stands up from lying on his front or back, using the robot's own get-up routine. Keep hands and objects clear, with about half a metre of space. The Stop button stops it."
                    } else if (action == PowerAction.SHUTDOWN) {
                        "The robot shuts down cleanly. The app lists each step the robot reports and says it is off only once the robot stops answering, which can take up to 30 seconds. Switch its power switch off only after its lights go out. To turn it on again, flip the switch off, then on. Any running mode is stopped first."
                    } else {
                        "The robot restarts and is back in about a minute. Any running mode is stopped first, and the app reconnects by itself."
                    },
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    pendingPower = null
                    when (action) { PowerAction.SHUTDOWN -> session.shutdown(); PowerAction.REBOOT -> session.reboot(); PowerAction.GET_UP -> session.tonyGetUp() }
                }) { Text(when (action) { PowerAction.SHUTDOWN -> "Shut down"; PowerAction.REBOOT -> "Restart"; PowerAction.GET_UP -> "Get up" }) }
            },
            dismissButton = { TextButton(onClick = { pendingPower = null }) { Text("Cancel") } },
        )
    }

    if (criticalPrompt) {
        AlertDialog(
            onDismissRequest = { criticalPrompt = false },
            title = { Text("Battery critical", color = StopRed) },
            text = { Text("About ${shownBattery?.percent ?: 0}% left. Any running mode was stopped. Shut the robot down now?") },
            confirmButton = {
                TextButton(onClick = { criticalPrompt = false; pendingPower = PowerAction.SHUTDOWN.name }) { Text("Shut down now") }
            },
            dismissButton = { TextButton(onClick = { criticalPrompt = false }) { Text("Not now") } },
        )
    }
}

/** One slim row: the gradient wordmark, the robot's name, a live pill, and the power menu. */
@Composable
private fun Header(robot: RobotInfo, demo: Boolean, onWifi: () -> Unit, onPersonality: () -> Unit, onVolume: () -> Unit, onPower: (PowerAction) -> Unit, onDisconnect: () -> Unit) {
    var menu by remember { mutableStateOf(false) }
    BoxWithConstraints(Modifier.fillMaxWidth()) {
    val narrow = maxWidth < 520.dp                       // a phone held upright: the pill shrinks to a dot and the buttons to less padding
    val pad = if (narrow) 10.dp else 16.dp
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        GradientText("E2", fontSize = 30.sp, spacing = (-1).sp)
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text(robot.name ?: "Robot", fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(if (demo) "Sample data" else robot.host, fontSize = 11.sp, color = Brand.Muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        if (!demo) { if (narrow) LiveDot(Brand.Mint, true) else Pill("Control open", Brand.Mint, pulse = true) }
        Spacer(Modifier.width(8.dp))
        SoftButton("Volume", onClick = onVolume, height = 32.dp, padding = pad)
        Spacer(Modifier.width(6.dp))
        SoftButton("Character", onClick = onPersonality, height = 32.dp, padding = pad)
        Spacer(Modifier.width(6.dp))
        SoftButton("Wi-Fi", onClick = onWifi, height = 32.dp, padding = pad)
        Spacer(Modifier.width(8.dp))
        Box {
            SoftButton("Power", onClick = { menu = true }, height = 32.dp, padding = pad)
            DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                DropdownMenuItem(text = { Text("Get up") }, onClick = { menu = false; onPower(PowerAction.GET_UP) })
                DropdownMenuItem(text = { Text("Restart robot") }, onClick = { menu = false; onPower(PowerAction.REBOOT) })
                DropdownMenuItem(text = { Text("Shut down robot") }, onClick = { menu = false; onPower(PowerAction.SHUTDOWN) })
                DropdownMenuItem(text = { Text(if (demo) "End the demo" else "Disconnect") }, onClick = { menu = false; onDisconnect() })
            }
        }
    }
    }
}

/** Display 1: the camera, kept to its real 4:3 shape, with a glowing edge and a LIVE badge. A tap opens it full screen. */
@Composable
private fun CameraPane(session: RobotSession, asleep: Boolean, modifier: Modifier) {
    var full by remember { mutableStateOf(false) }
    CameraBox(session, asleep, modifier.clickable { full = true }, showFocus = !full)
    if (full) {
        androidx.compose.ui.window.Dialog(
            onDismissRequest = { full = false },
            properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false),
        ) {
            CameraBox(session, asleep, Modifier.fillMaxSize().clickable { full = false }, showFocus = true, rounded = false)
        }
    }
}

@Composable
private fun CameraBox(session: RobotSession, asleep: Boolean, modifier: Modifier, showFocus: Boolean, rounded: Boolean = true) {
    val frame by session.frame.collectAsStateWithLifecycle()
    val status by session.videoStatus.collectAsStateWithLifecycle()
    val shape = RoundedCornerShape(if (rounded) 18.dp else 0.dp)
    Box(
        modifier.clip(shape).background(Color.Black)
            .border(1.dp, Brush.linearGradient(listOf(Brand.Cyan.copy(alpha = 0.7f), Color(0x22FFFFFF), Brand.Violet.copy(alpha = 0.6f))), shape),
        contentAlignment = Alignment.Center,
    ) {
        val f = frame
        if (asleep) {
            Text("E2 is asleep and his camera is off.\nSay \"Hey E2\" or \"Hello Hiwonder\" to wake him.", color = Brand.Muted, fontSize = 12.sp, textAlign = TextAlign.Center, modifier = Modifier.padding(12.dp))
            if (showFocus) FocusHelper(session)      // opening it wakes him
            return@Box
        }
        if (f != null && status != VideoStatus.IDLE) {
            Image(f, contentDescription = "Live video from the robot", contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize())
        }
        val label = when (status) {
            VideoStatus.IDLE -> "No video"
            VideoStatus.WAITING -> "Waiting for the camera…"
            VideoStatus.RETRYING -> "Video interrupted. Trying again…"
            VideoStatus.LIVE, VideoStatus.SAMPLE -> null
        }
        if (label != null) Text(label, color = Brand.Muted, fontSize = 12.sp, modifier = Modifier.padding(8.dp))
        if (status == VideoStatus.LIVE) {
            Pill("LIVE", Brand.Coral, pulse = true, modifier = Modifier.align(Alignment.TopStart).padding(8.dp))
        }
        if (showFocus) FocusHelper(session)
    }
}

/** A button on the camera picture. Open, it shows how sharp the picture is, four times a second, so the lens can be turned by hand.
 *  The numbers sit in a small pill and the bar is a thin line along the bottom edge, so the picture stays clear. */
@Composable
private fun BoxScope.FocusHelper(session: RobotSession) {
    var open by remember { mutableStateOf(false) }
    var score by remember { mutableStateOf<Double?>(null) }
    var best by remember { mutableStateOf(0.0) }
    LaunchedEffect(open) {
        if (!open) return@LaunchedEffect
        score = null; best = 0.0
        val recent = ArrayDeque<Double>()
        while (true) {
            val s = runCatching { session.tonyWifi { it.sharpness() } }.getOrNull()
            if (s == null) { score = null; recent.clear() } else {
                recent.addLast(s); if (recent.size > 8) recent.removeFirst()
                val smooth = recent.sorted()[recent.size / 2]          // the middle of the last two seconds: one odd picture counts for nothing
                score = smooth
                if (recent.size >= 5 && smooth > best) best = smooth
            }
            kotlinx.coroutines.delay(250)
        }
    }
    Row(Modifier.align(Alignment.TopEnd).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        if (open) {
            val s = score
            Pill(if (s == null) "…" else "${if (best > 0.0) (100 * s / best).toInt().coerceAtMost(100) else 0}% · best ${"%.0f".format(best)}", Brand.Cyan, dot = false,
                modifier = Modifier.clickable { best = 0.0 })              // a tap starts the best again
        }
        Pill(if (open) "✕" else "Focus", Brand.Cyan, dot = false, modifier = Modifier.clickable { open = !open })
    }
    if (open) {
        val s = score
        LinearProgressIndicator(progress = { if (s == null || best <= 0.0) 0f else (s / best).toFloat().coerceIn(0f, 1f) },
            modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(6.dp), color = GoodGreen, trackColor = Color(0x55000000))
    }
}

/** Display 2: real-time health. A battery ring on top, then one tidy row per signal. Refreshes every two seconds. */
@Composable
private fun HealthPane(
    session: RobotSession,
    t: TonyStatus?,
    battery: BatteryState?,
    batteryAvailable: Boolean,
    showModes: Boolean,
    onToggleModes: () -> Unit,
    onOpen: () -> Unit,
    mod: Modifier,
) {
    val log by session.log.collectAsStateWithLifecycle()
    val modeState by session.modeState.collectAsStateWithLifecycle()
    GlassCard(mod.clickable(onClick = onOpen), accent = Brand.Violet) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("HEALTH", style = MaterialTheme.typography.titleSmall)
                Text("Trends and history ›", fontSize = 11.sp, color = Brand.Cyan, fontWeight = FontWeight.SemiBold)
            }
            val batteryColor = when {
                !batteryAvailable || battery == null -> Brand.Muted
                battery.level == BatteryLevel.CRITICAL -> StopRed
                battery.level == BatteryLevel.LOW -> WarnAmber
                else -> GoodGreen
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                BatteryGauge(
                    percent = if (batteryAvailable) battery?.percent else null,
                    color = batteryColor,
                    centerText = if (!batteryAvailable) "n/a" else if (battery == null) "…" else percentText(battery),
                    modifier = Modifier.size(84.dp),
                )
                Column {
                    Text("BATTERY", fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
                    Text(batteryMinutesText(battery) ?: if (batteryAvailable) "" else "not available", color = batteryColor, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, lineHeight = 16.sp)
                }
            }
            battery?.estimates?.let { e ->
                Text("TIME LEFT, IF HE ONLY…", fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)
                HealthRow("is idle", estimateText(e.waiting), Brand.Cyan)
                HealthRow("chats and watches", estimateText(e.active), Brand.Cyan)
                HealthRow("moves a lot", estimateText(e.moving), Brand.Cyan)
            }
            if (t != null) BatteryConfirm(session, battery)
            if (battery?.level == BatteryLevel.LOW) Banner("Battery low. Recharge soon.", WarnAmber)
            if (battery?.level == BatteryLevel.CRITICAL) Banner("Battery critical. Shut down and recharge.", StopRed)
            modeState.message?.takeIf { modeState.phase == Phase.FAILED }?.let { Banner(it, StopRed) }
            if (t == null) {
                Text("E2 is not answering. The robot answers, but E2's own software does not.", fontSize = 12.sp, color = Brand.Muted)
            } else {
                val state = when {
                    t.muted -> "muted" to WarnAmber
                    t.speaking -> "speaking" to GoodGreen
                    else -> stateWord(t.state) to GoodGreen
                }
                HealthRow("E2", state.first, state.second)
                t.health.wifiDbm?.let { HealthRow("Wi-Fi", "$it dBm", if (it >= -60) GoodGreen else if (it >= -70) WarnAmber else StopRed) }
                t.health.cpuTempC?.let { HealthRow("CPU", "${"%.0f".format(it)} °C", if (it < 70) GoodGreen else if (it < 80) WarnAmber else StopRed) }
                HealthRow("Gemini", "${t.gemini.calls} calls, ${t.gemini.errors} err", if (t.gemini.quotaBlocked || t.gemini.creditGone) StopRed else GoodGreen)
                HealthRow("Camera", if (t.asleep) "off (asleep)" else if (t.cameraOk) "ok" else "not answering", if (t.asleep) Brand.Muted else if (t.cameraOk) GoodGreen else WarnAmber)
                HealthRow("Sees", t.who ?: "nobody known", Brand.Cyan)
                t.lastWakeSecondsAgo?.let { HealthRow("Woken", agoText(it) + " ago") }
                HealthRow("Faces", if (t.facesReady) "ready" else "off", if (t.facesReady) GoodGreen else Brand.Muted)
                HealthRow("Photos", if (t.photosSignedIn) "signed in" else "not signed in", if (t.photosSignedIn) GoodGreen else Brand.Muted)
                if (t.motion.lastError.isNotEmpty()) Banner("Motion: ${t.motion.lastError}", WarnAmber)
            }
            log.take(3).forEach {
                Text("${it.time}  ${it.text}", fontSize = 10.sp, color = Brand.Muted.copy(alpha = 0.7f))
            }
            if (t != null) {
                SoftButton(if (showModes) "Back to chat" else "Developer modes", onClick = onToggleModes, color = Brand.Violet, height = 32.dp)
            }
        }
    }
}

/** The line under the battery gauge about the charge ledger. Null when there is nothing to say. */
internal fun batteryConfirmText(state: BatteryState?): String? {
    if (state == null) return null
    if (state.needsCheck || !state.confirmed) return "Charge not confirmed. Tap Charged after you charge E2."
    return state.runMinutes?.let { "Ran $it min since the last charge." }
}

/** Tells E2 the battery was charged, or what the robot's display shows. E2 keeps the run-time ledger. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BatteryConfirm(session: RobotSession, battery: BatteryState?) {
    val scope = rememberCoroutineScope()
    var confirmCharged by remember { mutableStateOf(false) }
    var askVolts by remember { mutableStateOf(false) }
    var voltsText by remember { mutableStateOf("") }
    var problem by remember { mutableStateOf<String?>(null) }
    var done by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    fun send(block: (com.e1rahabok.tonypipro.core.TonyClient) -> com.e1rahabok.tonypipro.core.BatteryReply) {
        scope.launch {
            busy = true
            try {
                val r = session.tonyWifi(block)
                if (r.ok) { problem = null; done = r.percent?.let { "E2 now shows $it%." } ?: "Done." }
                else { done = null; problem = r.error.ifBlank { "E2 did not accept that." } }
            } catch (e: Exception) {
                done = null; problem = "Cannot reach E2 now."
            } finally {
                busy = false
            }
        }
    }

    batteryConfirmText(battery)?.let { Text(it, fontSize = 12.sp, color = if (battery?.needsCheck == true || battery?.confirmed == false) WarnAmber else Brand.Muted) }
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        SoftButton("Charged", onClick = { confirmCharged = true }, enabled = !busy, color = Brand.Violet, height = 32.dp)
        SoftButton("Set voltage", onClick = { voltsText = ""; problem = null; askVolts = true }, enabled = !busy, color = Brand.Violet, height = 32.dp)
    }
    problem?.let { Text(it, fontSize = 12.sp, color = Brand.Coral) }
    done?.let { Text(it, fontSize = 12.sp, color = Brand.Mint) }

    if (confirmCharged) {
        AlertDialog(
            onDismissRequest = { confirmCharged = false },
            title = { Text("Tell E2 the battery was fully charged?") },
            confirmButton = { TextButton(onClick = { confirmCharged = false; send { it.batteryCharged() } }) { Text("Yes") } },
            dismissButton = { TextButton(onClick = { confirmCharged = false }) { Text("Cancel") } },
        )
    }
    if (askVolts) {
        val volts = voltsText.trim().replace(',', '.').toDoubleOrNull()
        val valid = volts != null && volts in 9.0..12.7
        AlertDialog(
            onDismissRequest = { askVolts = false },
            title = { Text("Set voltage") },
            text = {
                OutlinedTextField(
                    value = voltsText, onValueChange = { voltsText = it.take(6) }, singleLine = true,
                    label = { Text("Volts (9.0 to 12.7)") },
                    supportingText = { Text("The voltage on the robot's display, for example 11.5") },
                    isError = voltsText.isNotBlank() && !valid,
                    keyboardOptions = KeyboardOptions(keyboardType = androidx.compose.ui.text.input.KeyboardType.Decimal),
                )
            },
            confirmButton = {
                TextButton(enabled = valid, onClick = { val v = volts!!; askVolts = false; send { it.batteryVolts(v) } }) { Text("Send") }
            },
            dismissButton = { TextButton(onClick = { askVolts = false }) { Text("Cancel") } },
        )
    }
}

/** A label, a status dot and the value, on one line. */
@Composable
private fun HealthRow(label: String, value: String, color: Color? = null) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(6.dp).clip(RoundedCornerShape(50)).background(color ?: Brand.Muted.copy(alpha = 0.4f)))
        Spacer(Modifier.width(8.dp))
        Text(label, fontSize = 12.sp, color = Brand.Muted, modifier = Modifier.weight(1f))
        Text(value, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = color ?: MaterialTheme.colorScheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

/** Display 3: the Gemini chat. What E2 heard is shown first, so you can see it understood the spoken words. */
@Composable
private fun ChatPane(t: TonyStatus, lines: List<TonyLine>, onMute: (Boolean) -> Unit, onAsk: (String) -> Unit, onWake: () -> Unit, onDance: suspend (String) -> String?, mod: Modifier) {
    var typed by rememberSaveable { mutableStateOf("") }
    val chat = lines.filter { it.kind == "heard" || it.kind == "said" || it.kind == "listen" || it.kind == "error" }
    val listState = rememberLazyListState()
    LaunchedEffect(chat.size) { if (chat.isNotEmpty()) listState.scrollToItem(chat.lastIndex) }
    GlassCard(mod, accent = Brand.Cyan) {
        Column(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("GEMINI CHAT", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                val (label, color) = when {
                    t.muted -> "muted" to WarnAmber
                    t.speaking -> "speaking" to GoodGreen
                    t.state == "listening" -> "listening" to Brand.Cyan
                    else -> stateWord(t.state) to Brand.Muted
                }
                Pill(label, color, pulse = t.speaking || t.state == "listening")
                if (t.asleep) SoftButton("Wake", onClick = onWake, height = 30.dp)
                SoftButton(if (t.muted) "Unmute" else "Mute", onClick = { onMute(!t.muted) }, color = if (t.muted) Brand.Amber else Brand.Muted, height = 30.dp)
            }
            Text(t.talkModeText(), fontSize = 12.sp, color = when {
                t.talkMode == "real time" -> Brand.Cyan
                t.talkMode == "turn by turn" || !t.realTime -> WarnAmber
                else -> Brand.Muted
            })
            if (t.gemini.creditGone) Banner("Your Google credit has run out (error 402). E2 cannot think or talk until you add credit in Google AI Studio.", StopRed)
            else if (t.gemini.voiceBackAt == null && t.gemini.quotaBlocked) Banner("Google refused the last request because of a usage limit. E2 tries again by himself.", WarnAmber)
            else if (t.gemini.voiceBackAt == null && t.gemini.errors > 0 && (t.gemini.lastErrorSecondsAgo ?: Int.MAX_VALUE) < 300) Banner("Gemini error: ${t.gemini.lastError}", WarnAmber)
            LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = listState, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (chat.isEmpty()) item { Text("Nothing said yet. Say the wake word, or type below.", color = Brand.Muted, fontSize = 13.sp) }
                items(chat) { Bubble(it) }
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (t.dance.list.isNotEmpty()) DanceButton(t.dance, onDance)
                OutlinedTextField(
                    value = typed, onValueChange = { typed = it.take(300) }, singleLine = true,
                    placeholder = { Text("Type to E2", color = Brand.Muted) },
                    shape = RoundedCornerShape(50),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = Brand.Cyan, unfocusedBorderColor = Color(0x44FFFFFF), cursorColor = Brand.Cyan,
                        focusedContainerColor = Color(0x14FFFFFF), unfocusedContainerColor = Color(0x0DFFFFFF),
                    ),
                    modifier = Modifier.weight(1f),
                )
                GlowButton("Send", onClick = { onAsk(typed); typed = "" }, enabled = typed.isNotBlank(), height = 48.dp)
            }
        }
    }
}

/** E2's dances. E2 decides whether it is safe; its reason for refusing is shown. The Stop bar below ends a dance. */
@Composable
private fun DanceButton(dances: TonyDances, onDance: suspend (String) -> String?) {
    var open by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    Box {
        SoftButton(if (dances.now.isEmpty()) "Dance" else "Dancing", onClick = { open = true }, height = 48.dp)
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Text("He needs clear space. STOP ends a dance.", fontSize = 12.sp, color = WarnAmber, modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp))
            dances.list.forEach { d ->
                DropdownMenuItem(
                    text = { Text("${d.label}  ·  ${d.seconds} s") },
                    enabled = dances.now.isEmpty(),
                    onClick = {
                        open = false
                        scope.launch { onDance(d.id)?.let { Toast.makeText(context, it, Toast.LENGTH_LONG).show() } }
                    },
                )
            }
        }
    }
}

/** What E2 heard (mint, left) and what it said (violet to cyan, right). */
@Composable
private fun Bubble(line: TonyLine) {
    if (line.kind == "listen" || line.kind == "error") {
        Text(line.text, fontSize = 12.sp, color = WarnAmber, modifier = Modifier.padding(horizontal = 4.dp))
        return
    }
    val fromTony = line.kind == "said"
    val shape = if (fromTony) RoundedCornerShape(18.dp, 18.dp, 4.dp, 18.dp) else RoundedCornerShape(18.dp, 18.dp, 18.dp, 4.dp)
    val fill = if (fromTony) Brush.linearGradient(listOf(Brand.Violet.copy(alpha = 0.45f), Brand.Cyan.copy(alpha = 0.30f)))
    else Brush.linearGradient(listOf(Brand.Mint.copy(alpha = 0.26f), Brand.Mint.copy(alpha = 0.12f)))
    val edge = if (fromTony) Brand.Violet else Brand.Mint
    Column(Modifier.fillMaxWidth(), horizontalAlignment = if (fromTony) Alignment.End else Alignment.Start) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)) {
            LiveDot(edge, diameter = 6.dp)
            Spacer(Modifier.width(6.dp))
            Text(if (fromTony) "E2" else "HEARD", fontSize = 10.sp, letterSpacing = 1.4.sp, fontWeight = FontWeight.Bold, color = edge)
        }
        Box(Modifier.fillMaxWidth(0.88f).clip(shape).background(fill).border(1.dp, edge.copy(alpha = 0.4f), shape).padding(horizontal = 14.dp, vertical = 10.dp)) {
            Text(line.text, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

/** The vendor's own modes (Chat, Scene and so on). They need the camera and microphone, so they refuse to start while E2 runs. */
@Composable
private fun ModesPane(session: RobotSession, mod: Modifier, onStart: (AiMode) -> Unit) {
    val modeState by session.modeState.collectAsStateWithLifecycle()
    GlassCard(mod, accent = Brand.Violet) {
        LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item { Text("MODES", style = MaterialTheme.typography.titleSmall) }
            items(AiMode.entries.toList()) { mode ->
                ModeCard(
                    mode = mode,
                    active = modeState.mode == mode && modeState.phase == Phase.RUNNING,
                    starting = modeState.mode == mode && modeState.phase == Phase.STARTING,
                    enabled = modeState.phase != Phase.STARTING && modeState.phase != Phase.STOPPING,
                    onStart = { onStart(mode) },
                )
            }
        }
    }
}

internal fun agoText(seconds: Int): String = when {
    seconds < 60 -> "${seconds}s"
    seconds < 3600 -> "${seconds / 60} min"
    else -> "${seconds / 3600} h"
}

@Composable
private fun Banner(text: String, color: Color) {
    val shape = RoundedCornerShape(12.dp)
    Row(
        Modifier.fillMaxWidth().padding(top = 2.dp).clip(shape).background(color.copy(alpha = 0.16f)).border(1.dp, color.copy(alpha = 0.4f), shape).padding(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        LiveDot(color)
        Spacer(Modifier.width(10.dp))
        Text(text, color = color, fontWeight = FontWeight.Medium, fontSize = 12.sp)
    }
}

/** The line under the big percentage: minutes left, or charging. Null when there is nothing to say. */
internal fun batteryMinutesText(state: BatteryState?): String? {
    if (state == null) return null
    val minutes = state.minutesLeft
    return when {
        state.charging -> "charging"
        minutes == null -> null
        minutes <= 0 -> "charge now"
        else -> (if (state.minutesMeasured) "" else "~") + formatMinutes(minutes) + " left"
    }
}

/** Percent and minutes, never volts. The minutes are marked "about" until they come from a measured drop. */
internal fun batteryText(state: BatteryState): String {
    val minutes = state.minutesLeft
    return when {
        state.charging -> "${percentText(state)}  charging"
        minutes == null -> percentText(state)
        minutes <= 0 -> "${percentText(state)}  charge now"
        else -> percentText(state) + "  " + (if (state.minutesMeasured) "" else "~") + formatMinutes(minutes) + " left"
    }
}

/** The percentage, with a "~" in front when it is only Tony's run-time estimate. */
internal fun percentText(state: BatteryState): String = (if (state.estimated) "~" else "") + "${state.percent}%"

/** One of the "time left" figures. They are guesses until the saved history is used to measure them, so they start with "~". */
internal fun estimateText(minutes: Int?): String = if (minutes == null) "–" else if (minutes <= 0) "charge now" else "~" + formatMinutes(minutes)

internal fun formatMinutes(minutes: Int): String =
    if (minutes < 60) "$minutes min" else "${minutes / 60} h ${"%02d".format(minutes % 60)} min"

@Composable
private fun ModeCard(mode: AiMode, active: Boolean, starting: Boolean, enabled: Boolean, onStart: () -> Unit) {
    val shape = RoundedCornerShape(16.dp)
    val accent = if (active) Brand.Mint else Brand.Violet
    Row(
        Modifier.fillMaxWidth().clip(shape)
            .background(if (active) Brand.Mint.copy(alpha = 0.12f) else Color(0x0FFFFFFF))
            .border(1.dp, accent.copy(alpha = if (active) 0.6f else 0.25f), shape).padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(mode.title + if (mode.movesRobot) "  (moves)" else "", style = MaterialTheme.typography.titleMedium)
            Text(mode.blurb, fontSize = 12.sp, color = Brand.Muted)
        }
        when {
            active -> Pill("running", Brand.Mint, pulse = true)
            starting -> Pill("starting", Brand.Amber, pulse = true)
            else -> GlowButton("Start", onClick = onStart, enabled = enabled, height = 38.dp)
        }
    }
}

/** Big, always visible, always enabled. Sends StopActionGroup, StopFunc and UnloadFunc, and tells E2 to stop. */
@Composable
private fun StopBar(session: RobotSession) {
    val shape = RoundedCornerShape(18.dp)
    Box(
        Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp).height(60.dp)
            .shadow(16.dp, shape, ambientColor = Brand.Coral, spotColor = Brand.Coral)
            .clip(shape).background(Brush.horizontalGradient(listOf(Color(0xFFFF4D6D), Color(0xFFD81B60))))
            .clickable { session.stopAll("Stop pressed") },
        contentAlignment = Alignment.Center,
    ) {
        Text("STOP", color = Color.White, fontSize = 24.sp, fontWeight = FontWeight.Black, letterSpacing = 6.sp)
    }
}
