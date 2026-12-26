package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.e1rahabok.tonypipro.Link
import com.e1rahabok.tonypipro.RobotSession
import com.e1rahabok.tonypipro.SessionRecord
import com.e1rahabok.tonypipro.core.FriendlyTime
import com.e1rahabok.tonypipro.core.RobotInfo
import kotlinx.coroutines.delay

private val Panel = Color(0x80070B22)      // the dark, see-through tint behind every panel on this screen

/**
 * The screen you see before connecting. There is exactly one robot, E2, so there is no list: the screen quietly
 * looks for him every few seconds and says whether he is on the network and when he was last seen, shows how the
 * last session went, and has one big Connect button. The photo of the robot fills the screen behind everything and the
 * panels are see-through glass on top. Designed for the unfolded Honor Magic V3 (robot left, panels right) and it
 * also works on the narrow cover screen (robot behind, panels over its legs).
 */
@Composable
fun ConnectScreen(session: RobotSession, onOpenAppSettings: () -> Unit, onSavedHistory: () -> Unit = {}) {
    val link by session.link.collectAsStateWithLifecycle()
    val found by session.found.collectAsStateWithLifecycle()
    val scanning by session.scanning.collectAsStateWithLifecycle()
    val permissionOk by session.localNetworkGranted.collectAsStateWithLifecycle()
    val lastSeen by session.lastSeen.collectAsStateWithLifecycle()
    val lastSession by session.lastSession.collectAsStateWithLifecycle()
    val last = session.lastRobot
    var manual by rememberSaveable { mutableStateOf("") }
    var manualOpen by rememberSaveable { mutableStateOf(false) }
    val connecting = link is Link.Connecting
    val detected = found.isNotEmpty()
    // The one robot. A freshly discovered address wins (the router hands out new ones), else the last good address.
    val target: RobotInfo? = found.firstOrNull { last?.serial != null && it.serial == last.serial } ?: found.firstOrNull() ?: last
    val showManual = manualOpen || (target == null && !scanning)

    // Keep looking quietly while this screen is up: quickly while E2 is not found (he may still be starting), slowly once he is.
    LaunchedEffect(permissionOk) {
        while (permissionOk) {
            session.scan()
            delay(if (session.found.value.isEmpty()) 2_000 else 12_000)
            while (session.scanning.value) delay(250)
        }
    }

    BoxWithConstraints(Modifier.fillMaxSize()) {
        val wide = maxWidth >= 600.dp
        val screenHeight = maxHeight
        RobotBackdrop(wide = wide)
        val content: @Composable () -> Unit = {
            Header()
            if (!permissionOk) {
                GlassCard(accent = Brand.Amber, tint = Panel, modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("Local network access is off", style = MaterialTheme.typography.titleMedium, color = Brand.Amber)
                        Text(
                            "Android 17 blocks apps from talking to devices on your home network until you allow it. Without it E2 cannot be found or reached.",
                            color = Brand.Muted, fontSize = 13.sp,
                        )
                        GlowButton("Open app settings", onOpenAppSettings, colors = listOf(Brand.Amber, Brand.Magenta), height = 40.dp)
                    }
                }
            }
            StatusBlock(link)
            DetectionCard(detected = detected, scanning = scanning, lastSeen = lastSeen, host = target?.host, onTap = { session.scan() })
            GlowButton(
                "Connect to E2", onClick = { target?.let { session.connect(it) } },
                enabled = target != null && permissionOk && !connecting, height = 66.dp, textSize = 19.sp,
                modifier = Modifier.fillMaxWidth(),
            )
            // Both work with no robot, so they sit high on the screen.
            Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                HistoryCard(savedAt = remember(link) { session.historySavedAt() }, onOpen = onSavedHistory, modifier = Modifier.weight(1f).fillMaxHeight())
                DemoCard(
                    enabled = link is Link.Disconnected || link is Link.RobotOff, onStart = { session.startDemo() },
                    modifier = Modifier.weight(1f).fillMaxHeight(),
                )
            }
            if (!showManual) AddressLink(onAddress = { manualOpen = true })
            if (showManual) {
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        value = manual,
                        onValueChange = { manual = it.trim() },
                        placeholder = { Text("E2's IP address, e.g. 192.168.1.26", color = Brand.Muted) },
                        singleLine = true,
                        shape = RoundedCornerShape(50),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = Brand.Cyan, unfocusedBorderColor = Color(0x44FFFFFF), cursorColor = Brand.Cyan,
                            focusedContainerColor = Panel, unfocusedContainerColor = Panel,
                        ),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                        modifier = Modifier.weight(1f),
                    )
                    GlowButton("Go", onClick = { session.connect(RobotInfo(manual)) }, enabled = manual.isNotBlank() && !connecting, height = 50.dp)
                }
            }
            LastSessionCard(lastSession)
            Footer()
        }
        if (wide) {
            Box(Modifier.fillMaxSize().safeDrawingPadding().padding(horizontal = 32.dp, vertical = 20.dp)) {
                Column(
                    Modifier.align(Alignment.CenterEnd).fillMaxWidth(0.50f).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                ) { content() }
            }
        } else {
            Column(
                Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(horizontal = 18.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Spacer(Modifier.height(screenHeight * 0.30f))
                content()
            }
        }
    }
}

/** The wordmark. */
@Composable
private fun Header() {
    Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        GradientText("E2", fontSize = 88.sp, spacing = (-3).sp)
        Text("TonyPi Pro", color = Brand.Muted, fontSize = 17.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 1.sp, modifier = Modifier.padding(bottom = 16.dp))
    }
}

/** Is E2 on the network right now, and when did he last answer? Tap to look again. */
@Composable
private fun DetectionCard(detected: Boolean, scanning: Boolean, lastSeen: Long?, host: String?, onTap: () -> Unit) {
    val looking = !detected && scanning && lastSeen == null
    val color = when { detected -> Brand.Mint; looking -> Brand.Cyan; else -> Brand.Amber }
    val title = when { detected -> "E2 is on this network"; looking -> "Looking for E2\u2026"; else -> "E2 not detected" }
    val detail = when {
        detected -> "Detected at ${FriendlyTime.clockTime(lastSeen ?: System.currentTimeMillis())}" + (host?.let { "  \u00B7  $it" } ?: "")
        looking -> "Searching the Wi-Fi"
        lastSeen != null -> "Last seen ${FriendlyTime.dayAndTime(lastSeen)}"
        else -> "Not seen by this phone yet"
    }
    GlassCard(accent = color, tint = Panel, modifier = Modifier.fillMaxWidth().clickable { onTap() }) {
        Row(Modifier.padding(horizontal = 20.dp, vertical = 18.dp), verticalAlignment = Alignment.CenterVertically) {
            LiveDot(color, pulse = detected || looking, diameter = 14.dp)
            Spacer(Modifier.width(16.dp))
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(title, fontSize = 22.sp, fontWeight = FontWeight.Bold)
                Text(detail, color = Brand.Muted, fontSize = 15.sp)
                if (!detected && !looking) Text("Switch him on and keep this phone on the same Wi-Fi", color = Brand.Muted.copy(alpha = 0.8f), fontSize = 13.sp)
            }
        }
    }
}

/** How the previous stay connected to E2 went: just the facts, in four small fields. */
@Composable
private fun LastSessionCard(rec: SessionRecord?) {
    GlassCard(accent = Brand.Violet, tint = Panel, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = 20.dp, vertical = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("LAST SESSION", color = Brand.Muted, fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
            if (rec == null) {
                Text("None yet. How your next session goes will show here.", color = Brand.Muted, fontSize = 15.sp)
                return@Column
            }
            Row(Modifier.fillMaxWidth()) {
                Stat("Ended", FriendlyTime.dayAndTime(rec.endedAt), Modifier.weight(1f))
                Stat("Lasted", FriendlyTime.duration(rec.endedAt - rec.startedAt), Modifier.weight(1f))
            }
            Row(Modifier.fillMaxWidth()) {
                Stat("How it ended", rec.how.ifBlank { "unknown" }, Modifier.weight(1f))
                Stat("Battery then", rec.batteryPercent?.let { (if (rec.batteryEstimated) "~" else "") + "$it %" } ?: "not read", Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun Stat(label: String, value: String, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(label.uppercase(), color = Brand.Muted.copy(alpha = 0.85f), fontSize = 11.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 1.sp)
        Text(value, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
    }
}

/** What this app is for, and the one escape hatch (a typed address, for a venue where discovery cannot see E2). */
@Composable
private fun Footer() {
    Text(
        "Built for Honor Magic foldables",
        color = Brand.Muted.copy(alpha = 0.8f), fontSize = 12.sp, modifier = Modifier.padding(top = 2.dp),
    )
}

/** The copy of E2's history kept on this phone. It opens with E2 switched off. */
@Composable
private fun HistoryCard(savedAt: Long?, onOpen: () -> Unit, modifier: Modifier) {
    GlassCard(accent = Brand.Cyan, tint = Panel, modifier = modifier.clickable(enabled = savedAt != null, onClick = onOpen)) {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(if (savedAt != null) "Saved history \u203A" else "Saved history", color = if (savedAt != null) Brand.Cyan else Brand.Muted, fontSize = 16.sp, fontWeight = FontWeight.Bold)
            Text(
                if (savedAt != null) "Last updated ${FriendlyTime.dayAndTime(savedAt)}" else "Empty. Connect to E2 once to save it.",
                color = Brand.Muted, fontSize = 13.sp,
            )
        }
    }
}

/** Turns on the demo, which opens the dashboard with made-up data. */
@Composable
private fun DemoCard(enabled: Boolean, onStart: () -> Unit, modifier: Modifier) {
    GlassCard(accent = Brand.Violet, tint = Panel, modifier = modifier.clickable(enabled = enabled, onClick = onStart)) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Demo mode", fontSize = 16.sp, fontWeight = FontWeight.Bold)
                Text("Sample data, no robot", color = Brand.Muted, fontSize = 13.sp)
            }
            Switch(checked = false, onCheckedChange = { onStart() }, enabled = enabled)
        }
    }
}

/** A quiet link to type E2's address. */
@Composable
private fun AddressLink(onAddress: () -> Unit) {
    Text(
        "Enter address", color = Brand.Cyan, fontSize = 15.sp, fontWeight = FontWeight.SemiBold,
        modifier = Modifier.clickable { onAddress() }.padding(vertical = 6.dp),
    )
}

/** The single status message. Quiet when idle; a coloured card only when something needs attention. */
@Composable
private fun StatusBlock(link: Link) {
    when (link) {
        is Link.Connecting -> Pill("Connecting to ${link.host}…", Brand.Cyan, pulse = true)
        is Link.Connected -> Pill("Control open to ${link.robot.host}", Brand.Mint, pulse = true)
        is Link.Restarting -> Pill("E2 is restarting…", Brand.Amber, pulse = true)
        is Link.ShuttingDown -> ShutdownCard(link.steps, done = false)
        is Link.RobotOff -> ShutdownCard(link.steps, done = true)
        is Link.Disconnected -> if (link.message != null) {
            GlassCard(accent = Brand.Coral, tint = Panel, modifier = Modifier.fillMaxWidth()) {
                Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                    LiveDot(Brand.Coral)
                    Spacer(Modifier.size(12.dp))
                    Text(link.message, color = Color(0xFFFFB4C0), fontSize = 14.sp)
                }
            }
        }
    }
}

/** What the robot reported while powering off, then (only once it stopped answering) the final line. */
@Composable
private fun ShutdownCard(steps: List<String>, done: Boolean) {
    GlassCard(accent = if (done) Brand.Mint else Brand.Amber, tint = Panel, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Pill(if (done) "Robot stopped answering" else "Shutting down…", if (done) Brand.Mint else Brand.Amber, pulse = !done)
            steps.forEach { Text("\u2713  $it", color = Brand.Muted, fontSize = 13.sp) }
            Text(
                if (done) "It stopped answering, so it should be off. Wait until the lights on the robot go out, then switch its power switch off."
                else "Waiting for the robot to stop answering. This is the only proof it is off, and it can take up to 30 seconds.",
                color = if (done) Brand.Mint else Brand.Amber, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
            )
        }
    }
}
