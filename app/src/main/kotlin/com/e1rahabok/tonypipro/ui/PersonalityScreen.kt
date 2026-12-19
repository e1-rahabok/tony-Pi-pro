package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.e1rahabok.tonypipro.RobotSession
import com.e1rahabok.tonypipro.core.TonyClient
import com.e1rahabok.tonypipro.core.TonySettings
import com.e1rahabok.tonypipro.core.TonySettingsJson
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** Who E2 is: his character text, his voice, and how he behaves. Changes are saved on the robot and used from the next sentence. */
@Composable
fun PersonalityScreen(session: RobotSession, onBack: () -> Unit) {
    val scope = rememberCoroutineScope()
    var now by remember { mutableStateOf<TonySettings?>(null) }
    var text by remember { mutableStateOf("") }
    var pitch by remember { mutableFloatStateOf(1f) }
    var busy by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }
    var message by remember { mutableStateOf<String?>(null) }

    fun show(s: TonySettings) {
        now = s
        text = s.character
        pitch = s.pitch.toFloat()
    }

    /** One call to E2. [done] is shown when it worked. A refusal keeps what was typed. */
    fun call(done: String?, block: (TonyClient) -> TonySettings) {
        scope.launch {
            busy = true
            try {
                val reply = session.tonyWifi(block)
                if (reply.ok) {
                    show(reply); problem = null; message = done
                } else {
                    problem = reply.error; message = null
                }
            } catch (e: Exception) {
                problem = "Cannot reach E2 now. Check that the robot is on and on the same Wi-Fi as this phone."
                message = null
            } finally {
                busy = false
            }
        }
    }

    fun change(done: String, body: String) = call(done) { it.saveSettings(body) }

    LaunchedEffect(Unit) { call(null) { it.settings() } }

    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            SoftButton("Back", onClick = onBack, height = 32.dp)
            Spacer(Modifier.width(12.dp))
            Text("Character", fontSize = 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
            if (busy) CircularProgressIndicator(Modifier.size(20.dp), color = Brand.Cyan, strokeWidth = 2.dp)
        }
        problem?.let { Text(it, color = Brand.Coral, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)) }
        message?.let { Text(it, color = Brand.Mint, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp)) }
        val s = now ?: return@Column

        Column(
            Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            GlassCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp)) {
                    SwitchRow("Presenting mode", "Quiet and short, for a talk or a customer.", s.presenting, !busy) {
                        change(if (it) "Presenting mode is on." else "Playtime.", TonySettingsJson.changes(presenting = it))
                    }
                    SwitchRow("Little steps", "One step forward and back now and then. Turn off when he stands on a table.", s.steps, !busy) {
                        change(if (it) "Little steps are on." else "He keeps his feet still.", TonySettingsJson.changes(steps = it))
                    }
                    SwitchRow("\"Hey E2\"", "Wakes him too, not only \"Hello Hiwonder\". Turn off if other talk wakes him.", s.hey_e2, !busy) {
                        change(if (it) "He listens for Hey E2." else "Only Hello Hiwonder wakes him.", TonySettingsJson.changes(heyE2 = it))
                    }
                    SwitchRow("Live voice", "Answers in about a second. Say \"Hello Hiwonder\" to cut in.", s.live, !busy) {
                        change(if (it) "Live voice is on." else "Live voice is off.", TonySettingsJson.changes(live = it))
                    }
                }
            }
            GlassCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp)) {
                    Text("Voice", fontWeight = FontWeight.Bold)
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        s.voices.forEach { name ->
                            SoftButton(name, onClick = { change("Voice: $name.", TonySettingsJson.changes(voice = name)) }, enabled = !busy,
                                color = if (name == s.voice) Brand.Mint else Brand.Muted, height = 32.dp)
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    Text("Pitch ${"%.2f".format(pitch)} (higher sounds smaller)", fontSize = 13.sp, color = Brand.Muted)
                    Slider(
                        value = pitch, onValueChange = { pitch = it }, valueRange = 0.8f..1.4f, enabled = !busy,
                        onValueChangeFinished = { change("Pitch saved.", TonySettingsJson.changes(pitch = (pitch * 100).roundToInt() / 100.0)) },
                    )
                }
            }
            GlassCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Who he is", fontWeight = FontWeight.Bold)
                    Text("This text tells Gemini how E2 talks and behaves.", fontSize = 13.sp, color = Brand.Muted)
                    OutlinedTextField(
                        value = text, onValueChange = { if (it.length <= s.max_character) text = it },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 160.dp, max = 360.dp),
                        supportingText = { Text("${text.length} of ${s.max_character}") },
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        SoftButton("Save", onClick = { change("Saved.", TonySettingsJson.changes(character = text)) }, enabled = !busy && text != s.character, height = 36.dp)
                        SoftButton("Use built-in", onClick = { change("Back to the built-in text.", TonySettingsJson.changes(builtInCharacter = true)) },
                            enabled = !busy && s.character_changed, color = Brand.Violet, height = 36.dp)
                    }
                }
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

@Composable
private fun SwitchRow(title: String, about: String, on: Boolean, enabled: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(title, fontWeight = FontWeight.Bold)
            Text(about, fontSize = 13.sp, color = Brand.Muted)
        }
        Switch(checked = on, onCheckedChange = onChange, enabled = enabled)
    }
}
