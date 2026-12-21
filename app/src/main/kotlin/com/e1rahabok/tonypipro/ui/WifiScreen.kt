package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.e1rahabok.tonypipro.RobotSession
import com.e1rahabok.tonypipro.core.BluetoothInfo
import com.e1rahabok.tonypipro.core.WifiInfo
import com.e1rahabok.tonypipro.core.WifiKind
import com.e1rahabok.tonypipro.core.WifiLink
import com.e1rahabok.tonypipro.core.WifiNetwork
import com.e1rahabok.tonypipro.core.WifiReply
import com.e1rahabok.tonypipro.core.WifiScan
import kotlinx.coroutines.launch

private const val UNREACHABLE = "Cannot reach E2 now. Check that the robot is on and on the same Wi-Fi as this phone."

/**
 * Manage the robot's Wi-Fi: what it uses now, the saved networks, and nearby networks to add.
 * Passwords live only in the dialog while it is open, and are sent once in the request. They are never saved or logged.
 */
@Composable
fun WifiScreen(session: RobotSession, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var info by remember { mutableStateOf<WifiInfo?>(null) }
    var scan by remember { mutableStateOf<WifiScan?>(null) }
    var busy by remember { mutableIntStateOf(0) }
    var message by remember { mutableStateOf<String?>(null) }
    var problem by remember { mutableStateOf<String?>(null) }
    var forgetName by remember { mutableStateOf<String?>(null) }
    var joinNet by remember { mutableStateOf<WifiNetwork?>(null) }
    var bt by remember { mutableStateOf<BluetoothInfo?>(null) }
    var forgetPhone by remember { mutableStateOf(false) }

    /** Runs [block] off the main thread. Shows one plain message if the robot cannot be reached. */
    fun <T> call(block: (com.e1rahabok.tonypipro.core.TonyClient) -> T, onResult: (T) -> Unit) {
        scope.launch {
            busy++
            try {
                val r = session.tonyWifi(block)
                problem = null
                onResult(r)
            } catch (e: Exception) {
                problem = UNREACHABLE
            } finally {
                busy--
            }
        }
    }

    fun refresh() = call({ it.wifi() }) { info = it }
    fun rescan() = call({ it.wifiScan() }) { scan = it }
    fun after(reply: WifiReply, ok: String) {
        if (reply.ok) { message = ok; problem = null } else { problem = reply.error.ifBlank { "E2 did not accept that." } }
    }

    fun btCall(block: (com.e1rahabok.tonypipro.core.TonyClient) -> BluetoothInfo) =
        call(block) { r -> bt = r; if (!r.ok) problem = r.error.ifBlank { "E2 did not accept that." } }

    LaunchedEffect(Unit) { refresh(); rescan(); btCall { it.bluetooth() } }
    // While pairing or connecting, look again every 2 seconds, so the card follows what E2 does.
    LaunchedEffect(bt?.pairing_seconds?.let { it > 0 }, bt?.connecting) {
        while (bt?.let { it.pairing_seconds > 0 || it.connecting } == true) {
            kotlinx.coroutines.delay(2000)
            btCall { it.bluetooth() }
        }
    }

    BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding()) {
        val wide = maxWidth >= 600.dp
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                SoftButton("Back", onClick = onBack, height = 32.dp)
                Spacer(Modifier.width(12.dp))
                Text("Wi-Fi", fontSize = 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                if (busy > 0) CircularProgressIndicator(Modifier.size(20.dp), color = Brand.Cyan, strokeWidth = 2.dp)
            }
            problem?.let { Text(it, color = Brand.Coral, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)) }
            message?.let { Text(it, color = Brand.Mint, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)) }

            val now = @Composable { NowCard(info); StepsCard(info?.link) }
            val saved = @Composable {
                SavedCard(
                    info, busy > 0,
                    onUse = { name -> call({ it.wifiUse(name) }) { after(it, "E2 is switching to $name. The app may lose contact for about 30 seconds.") } },
                    onForget = { forgetName = it },
                    onKind = { name, kind -> call({ it.wifiKind(name, kind) }) { r -> after(r, "\"$name\" is now: ${kind.label}."); if (r.ok) refresh() } },
                )
            }
            val bluetooth = @Composable {
                BluetoothCard(
                    bt, busy > 0,
                    onPair = { btCall { it.bluetoothPair() } },
                    onCancel = { btCall { it.bluetoothStop() } },
                    onConnect = { btCall { it.bluetoothConnect() } },
                    onForget = { forgetPhone = true },
                )
            }
            val nearby = @Composable {
                NearbyCard(scan, info, busy > 0, onScan = { rescan() }, onPick = { joinNet = it })
            }
            val help = @Composable { HelpCard() }

            if (wide) {
                Row(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        now(); help()
                    }
                    Column(Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        saved(); bluetooth(); nearby()
                    }
                }
            } else {
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    now(); saved(); bluetooth(); nearby(); help()
                }
            }
        }
    }

    if (forgetPhone) {
        AlertDialog(
            onDismissRequest = { forgetPhone = false },
            title = { Text("Forget the phone?") },
            text = { Text("E2 will no longer use this phone's Bluetooth. You can pair it again later.") },
            confirmButton = { TextButton(onClick = { forgetPhone = false; btCall { it.bluetoothForget() } }) { Text("Forget") } },
            dismissButton = { TextButton(onClick = { forgetPhone = false }) { Text("Cancel") } },
        )
    }

    forgetName?.let { name ->
        AlertDialog(
            onDismissRequest = { forgetName = null },
            title = { Text("Forget \"$name\"?") },
            text = { Text("E2 will no longer join this network by itself. You can add it again later.") },
            confirmButton = {
                TextButton(onClick = {
                    forgetName = null
                    call({ it.wifiForget(name) }) { r -> after(r, "Forgot \"$name\"."); if (r.ok) refresh(); if (r.ok) rescan() }
                }) { Text("Forget") }
            },
            dismissButton = { TextButton(onClick = { forgetName = null }) { Text("Cancel") } },
        )
    }

    joinNet?.let { net ->
        JoinDialog(
            net,
            onDismiss = { joinNet = null },
            onSave = { pw, useNow, kind ->
                joinNet = null
                call({ c ->
                    val added = c.wifiAdd(net.ssid, pw, kind)
                    if (added.ok && useNow) c.wifiUse(net.ssid) else added
                }) { r ->
                    after(r, if (useNow) "Saved. E2 is switching to \"${net.ssid}\". The app may lose contact for about 30 seconds." else "Saved \"${net.ssid}\".")
                    if (r.ok) { refresh(); rescan() }
                }
            },
        )
    }
}

@Composable
private fun NowCard(info: WifiInfo?) {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            SectionLabel("NOW")
            when {
                info == null -> Text("Loading...", color = Brand.Muted, fontSize = 13.sp)
                info.connected && info.mode == "client" -> {
                    Text(info.ssid.ifBlank { "Joined" }, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    SignalBar(info.signal)
                    if (info.ip.isNotBlank()) Text("IP address: ${info.ip}", fontSize = 13.sp, color = Brand.Muted)
                }
                else -> Text("E2 has not joined any Wi-Fi.", fontSize = 14.sp, color = Brand.Amber)
            }
        }
    }
}

/** The five Wi-Fi steps with a tick, a cross or a dot (not checked yet). The first cross is the step to look at. */
@Composable
private fun StepsCard(link: WifiLink?) {
    if (link == null || (link.steps.isEmpty() && link.summary.isBlank())) return
    GlassCard(Modifier.fillMaxWidth(), accent = if (link.failed.isNotBlank()) Brand.Coral else Brand.Mint) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            SectionLabel("WI-FI STEPS")
            link.steps.forEach { s ->
                val (mark, color) = when {
                    !s.checked -> "\u00B7" to Brand.Muted
                    s.ok -> "\u2713" to Brand.Mint
                    else -> "\u2717" to Brand.Coral
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Top) {
                    Text(mark, color = color, fontSize = 15.sp, fontWeight = FontWeight.Bold, modifier = Modifier.width(16.dp))
                    Column(Modifier.weight(1f)) {
                        Text(s.label, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = if (s.checked) Color.Unspecified else Brand.Muted)
                        if (s.checked && (!s.ok || s.key == "address_given" || s.key == "joined")) Text(s.text, fontSize = 12.sp, color = Brand.Muted)
                    }
                }
            }
            if (link.summary.isNotBlank()) Text(link.summary, fontSize = 12.sp, color = if (link.failed.isBlank()) Brand.Mint else Brand.Coral)
        }
    }
}

@Composable
private fun SignalBar(signal: Int?) {
    val pct = signal?.coerceIn(0, 100)
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.width(90.dp).height(6.dp).clip(RoundedCornerShape(50)).background(Brand.Muted.copy(alpha = 0.25f))) {
            if (pct != null) Box(Modifier.fillMaxHeight().fillMaxWidth(pct / 100f).background(if (pct < 30) Brand.Amber else Brand.Mint))
        }
        Text(if (pct == null) "Signal unknown" else "Signal $pct%", fontSize = 12.sp, color = Brand.Muted)
    }
}

@Composable
private fun SectionLabel(text: String) =
    Text(text, fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = FontWeight.Bold)

@Composable
private fun SavedCard(info: WifiInfo?, busy: Boolean, onUse: (String) -> Unit, onForget: (String) -> Unit, onKind: (String, WifiKind) -> Unit) {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SectionLabel("SAVED NETWORKS")
            Text("E2 joins the highest one in range: Home, then Phone hotspot, then Other. Tap a label to change it.", fontSize = 11.sp, color = Brand.Muted)
            val list = info?.saved.orEmpty()
            if (list.isEmpty()) Text("None yet.", color = Brand.Muted, fontSize = 13.sp)
            list.forEach { s ->
                Text(s.name, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (s.active) Pill("in use", Brand.Mint)
                    // Tap the chip to change what this network is for: Home, then Phone hotspot, then Other.
                    Box(Modifier.clip(RoundedCornerShape(50)).clickable(enabled = !busy) { onKind(s.name, s.kindOf.next()) }) {
                        Pill(s.kindOf.label, if (s.kindOf == WifiKind.HOME) Brand.Cyan else Brand.Muted, dot = false)
                    }
                    Spacer(Modifier.weight(1f))
                    SoftButton("Use", onClick = { onUse(s.name) }, enabled = !s.active && !busy, height = 30.dp)
                    SoftButton("Forget", onClick = { onForget(s.name) }, enabled = !busy, color = Brand.Coral, height = 30.dp)
                }
            }
        }
    }
}

@Composable
private fun BluetoothCard(info: BluetoothInfo?, busy: Boolean, onPair: () -> Unit, onCancel: () -> Unit, onConnect: () -> Unit, onForget: () -> Unit) {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SectionLabel("BLUETOOTH, FOR PLACES WITH NO WI-FI")
            if (info == null) { Text("Reading...", color = Brand.Muted, fontSize = 13.sp); return@Column }
            Text(info.summary(), fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            if (info.pairing_seconds > 0) {
                Text("On the phone: open Settings, then Bluetooth, tap \"E2\" and accept. Then turn on Bluetooth tethering (in the hotspot settings).", fontSize = 12.sp, color = Brand.Muted)
            }
            if (info.note.isNotBlank()) Text(info.note, fontSize = 12.sp, color = Brand.Muted)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    info.pairing_seconds > 0 -> SoftButton("Cancel", onClick = onCancel, height = 30.dp)
                    info.saved -> {
                        SoftButton("Connect now", onClick = onConnect, enabled = !info.active && !info.connecting && !busy, height = 30.dp)
                        SoftButton("Forget", onClick = onForget, enabled = !busy, color = Brand.Coral, height = 30.dp)
                    }
                    else -> SoftButton("Pair my phone", onClick = onPair, enabled = info.adapter && !busy, height = 30.dp)
                }
            }
            if (!info.saved && info.pairing_seconds == 0) {
                Text("Do this once, with the phone next to E2. He accepts a pairing for 2 minutes only.", fontSize = 11.sp, color = Brand.Muted)
            }
        }
    }
}

@Composable
private fun NearbyCard(scan: WifiScan?, info: WifiInfo?, busy: Boolean, onScan: () -> Unit, onPick: (WifiNetwork) -> Unit) {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.weight(1f)) { SectionLabel("NEARBY NETWORKS") }
                SoftButton("Scan again", onClick = onScan, enabled = !busy, height = 30.dp)
            }
            val savedNames = info?.saved.orEmpty().map { it.name }.toSet()
            val nets = scan?.networks.orEmpty()
                .filter { it.ssid.isNotBlank() && !it.saved && it.ssid !in savedNames }
                .distinctBy { it.ssid }
                .sortedByDescending { it.signal ?: -1 }
            when {
                scan == null -> Text("Scanning takes about 6 seconds.", color = Brand.Muted, fontSize = 13.sp)
                nets.isEmpty() -> Text("No new networks found.", color = Brand.Muted, fontSize = 13.sp)
            }
            nets.forEach { n ->
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).clickable(enabled = !busy) { onPick(n) }.padding(vertical = 8.dp, horizontal = 4.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(n.ssid, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                    Text(if (n.secured) "password" else "open", fontSize = 11.sp, color = Brand.Muted)
                    Text(n.signal?.let { "$it%" } ?: "", fontSize = 11.sp, color = Brand.Muted)
                }
            }
        }
    }
}

@Composable
private fun HelpCard() {
    GlassCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            SectionLabel("AT A NEW PLACE")
            Text(
                "Save your phone hotspot here once, while E2 is on your home Wi-Fi, and mark it Phone hotspot. " +
                    "At a new place, switch the hotspot on. E2 looks for it every 10 seconds and joins it by himself. " +
                    "This phone is on the same network then, so this app finds him.",
                fontSize = 13.sp,
            )
        }
    }
}

@Composable
private fun JoinDialog(net: WifiNetwork, onDismiss: () -> Unit, onSave: (password: String, useNow: Boolean, kind: WifiKind) -> Unit) {
    var password by remember { mutableStateOf("") }
    var kind by remember { mutableStateOf(WifiKind.OTHER) }
    var show by remember { mutableStateOf(false) }
    val ready = !net.secured || password.length >= 8
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(net.ssid) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (net.secured) {
                    OutlinedTextField(
                        value = password, onValueChange = { password = it }, singleLine = true,
                        label = { Text("Wi-Fi password") },
                        visualTransformation = if (show) VisualTransformation.None else PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                    )
                    TextButton(onClick = { show = !show }) { Text(if (show) "Hide password" else "Show password") }
                    if (!ready) Text("A Wi-Fi password has at least 8 characters.", fontSize = 12.sp, color = Brand.Muted)
                } else {
                    Text("This network is open. It needs no password.", fontSize = 13.sp)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("This is:", fontSize = 12.sp, color = Brand.Muted)
                    WifiKind.entries.forEach { k ->
                        Box(Modifier.clip(RoundedCornerShape(50)).clickable { kind = k }) {
                            Pill(k.label, if (k == kind) Brand.Cyan else Brand.Muted, dot = k == kind)
                        }
                    }
                }
                Text(
                    "\"Save and use now\" may disconnect this app for about 30 seconds. " +
                        "If the new network does not work, E2 goes back to the old one.",
                    fontSize = 12.sp, color = Brand.Muted,
                )
            }
        },
        confirmButton = {
            Row {
                TextButton(enabled = ready, onClick = { onSave(password, false, kind) }) { Text("Save") }
                TextButton(enabled = ready, onClick = { onSave(password, true, kind) }) { Text("Save and use now") }
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
    )
}
