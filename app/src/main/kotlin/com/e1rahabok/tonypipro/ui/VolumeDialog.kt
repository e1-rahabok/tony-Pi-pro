package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.e1rahabok.tonypipro.RobotSession
import com.e1rahabok.tonypipro.core.TonySettings
import com.e1rahabok.tonypipro.core.TonySettingsJson
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** How loud E2 speaks. The level is E2's speaker itself, so it changes his voice and his sounds. It is saved on the robot. */
@Composable
fun VolumeDialog(session: RobotSession, onClose: () -> Unit) {
    val scope = rememberCoroutineScope()
    var level by remember { mutableFloatStateOf(0f) }
    var range by remember { mutableStateOf(10f..100f) }
    var known by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }

    fun show(s: TonySettings) {
        range = s.volume_min.toFloat()..s.volume_max.toFloat()
        level = s.volume.toFloat().coerceIn(range)
        known = s.volume > 0
        problem = if (known) null else "E2 could not tell the level of his speaker."
    }

    fun call(block: (com.e1rahabok.tonypipro.core.TonyClient) -> TonySettings) {
        scope.launch {
            try {
                val reply = session.tonyWifi(block)
                if (reply.ok) show(reply) else problem = reply.error
            } catch (e: Exception) {
                problem = "Cannot reach E2 now. Check that the robot is on and on the same Wi-Fi as this phone."
            }
        }
    }

    /** Sends the level. E2 answers with a short sentence, so the person hears it. */
    fun send(percent: Int) = call { it.saveSettings(TonySettingsJson.changes(volume = percent)) }

    LaunchedEffect(Unit) { call { it.settings() } }

    AlertDialog(
        onDismissRequest = onClose,
        title = { Text("Volume", fontWeight = FontWeight.Bold) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(if (known) "${level.roundToInt()} %" else "...", fontSize = 28.sp, fontWeight = FontWeight.Bold)
                Slider(
                    value = level,
                    onValueChange = { level = it },
                    onValueChangeFinished = { send(level.roundToInt()) },
                    valueRange = range,
                    enabled = known,
                )
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    for ((name, percent) in listOf("Soft" to 30, "Normal" to 60, "Loud" to 100)) {
                        SoftButton(name, onClick = { level = percent.toFloat(); send(percent) }, height = 36.dp, modifier = Modifier.weight(1f))
                    }
                }
                problem?.let { Text(it, color = Brand.Coral, fontSize = 13.sp) }
                Text("E2 says a short sentence after each change, so you can hear it.", color = Brand.Muted, fontSize = 12.sp)
            }
        },
        confirmButton = { TextButton(onClick = onClose) { Text("Done") } },
    )
}
