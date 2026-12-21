package com.e1rahabok.tonypipro.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/** What Tony's own service reports on port 9040 (see robot/tony/status.py). Unknown fields are ignored. */
@Serializable
data class TonyBattery(
    val percent: Int? = null,
    @SerialName("minutes_left") val minutesLeft: Int? = null,
    @SerialName("minutes_measured") val minutesMeasured: Boolean = false,
    val charging: Boolean = false,
    val level: String = "unknown",
    val source: String = "", // "board" or "run-time estimate"
    val volts: Double? = null, // for debugging only, never the headline (and not trusted unless source is "board")
    /** True when the owner said the robot was charged (or gave a voltage) since the last flat or unclean end. */
    val confirmed: Boolean = false,
    @SerialName("run_minutes") val runMinutes: Int? = null,
    @SerialName("needs_check") val needsCheck: Boolean = false,
    /** Minutes to the shutdown line if E2 only did one kind of thing from now on. Null from older robots. */
    val estimates: TonyBatteryEstimates? = null,
)

@Serializable
data class TonyBatteryEstimates(val asleep: Int? = null, val waiting: Int? = null, val active: Int? = null, val moving: Int? = null)

/** Tony's own battery numbers, in the shape the app already shows. Null until Tony has a reading. */
fun TonyBattery.toState(): BatteryState? {
    val pct = percent ?: return null
    val lvl = when (level) {
        "low" -> BatteryLevel.LOW
        "critical", "stop" -> BatteryLevel.CRITICAL
        else -> BatteryLevel.OK
    }
    return BatteryState(volts ?: 0.0, pct, lvl, minutesLeft, minutesMeasured, charging, estimated = source == "run-time estimate",
        confirmed = confirmed, runMinutes = runMinutes, needsCheck = needsCheck, estimates = estimates)
}

@Serializable
data class TonyGemini(
    val calls: Int = 0,
    val errors: Int = 0,
    @SerialName("last_error") val lastError: String = "",
    @SerialName("last_error_s_ago") val lastErrorSecondsAgo: Int? = null,
    @SerialName("quota_blocked") val quotaBlocked: Boolean = false,
    /** Error 402: the Google credit is used up. */
    @SerialName("credit_gone") val creditGone: Boolean = false,
    /** When E2 can make new spoken sentences again (Unix seconds). Null when he can now. */
    @SerialName("voice_back_at") val voiceBackAt: Long? = null,
)

/** What to tell the owner while E2's voice is used up for the day, or null. The time is shown in the phone's own time zone. */
fun TonyGemini.voiceNotice(zone: ZoneId): String? {
    val back = voiceBackAt ?: return null
    val at = DateTimeFormatter.ofPattern("h:mm a", Locale.US).format(Instant.ofEpochSecond(back).atZone(zone)).lowercase(Locale.US)
    return "E2's voice is used up for today. It should be back at about $at. Until then you may hear only saved sentences or beeps."
}

@Serializable
data class TonyMotion(
    @SerialName("last_gesture") val lastGesture: String = "",
    @SerialName("paused_s") val pausedSeconds: Int = 0,
    @SerialName("last_error") val lastError: String = "",
    @SerialName("legs_enabled") val legsEnabled: Boolean = false,
    val fidgets: Int = 0,
)

@Serializable
data class TonyShutdownStep(val t: String = "", val text: String = "")

/** The robot's own report while it powers off: each step it really completed, in order. */
@Serializable
data class TonyShutdown(val active: Boolean = false, val steps: List<TonyShutdownStep> = emptyList())

@Serializable
data class TonyHealth(
    @SerialName("cpu_temp_c") val cpuTempC: Double? = null,
    @SerialName("wifi_dbm") val wifiDbm: Int? = null,
    val load1: Double? = null,
)

/** The dances E2 offers. [now] is the id of the one running, or empty. */
@Serializable
data class TonyDances(val now: String = "", val list: List<TonyDance> = emptyList())

@Serializable
data class TonyDance(val id: String = "", val label: String = "", val seconds: Int = 0)

@Serializable
data class TonyStatus(
    val version: String = "",
    val state: String = "unknown",
    val time: String = "",
    @SerialName("uptime_s") val uptimeSeconds: Long = 0,
    val muted: Boolean = false,
    val speaking: Boolean = false,
    val who: String? = null,
    @SerialName("last_heard") val lastHeard: String = "",
    @SerialName("last_said") val lastSaid: String = "",
    @SerialName("last_wake_s_ago") val lastWakeSecondsAgo: Int? = null,
    val battery: TonyBattery = TonyBattery(),
    val gemini: TonyGemini = TonyGemini(),
    @SerialName("camera_ok") val cameraOk: Boolean = false,
    val asleep: Boolean = false,
    @SerialName("faces_ready") val facesReady: Boolean = false,
    @SerialName("photos_signed_in") val photosSignedIn: Boolean = false,
    val motion: TonyMotion = TonyMotion(),
    val health: TonyHealth = TonyHealth(),
    val shutdown: TonyShutdown = TonyShutdown(),
    val dance: TonyDances = TonyDances(),
    /** "real time" or "turn by turn" while E2 is in a conversation, else empty. */
    @SerialName("talk_mode") val talkMode: String = "",
    /** Whether the next "Hey E2" is expected to be real time. Older robots do not say: assume yes. */
    @SerialName("real_time") val realTime: Boolean = true,
)

/** One line that says how E2 is talking, or will talk, so the owner knows how long to wait. */
fun TonyStatus.talkModeText(): String = when {
    talkMode == "real time" -> "Real time: he answers about a second after you stop."
    talkMode == "turn by turn" -> "Turn by turn: his answer takes longer."
    realTime -> "\"Hey E2\" is real time. Typing is turn by turn (slower)."
    else -> "Real time is not working, so \"Hey E2\" is turn by turn too (slower)."
}

@Serializable
data class TonyLine(val at: Double = 0.0, val kind: String = "", val text: String = "")

object TonyJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }
    fun parseStatus(text: String): TonyStatus = json.decodeFromString(TonyStatus.serializer(), text)
    fun parseTranscript(text: String): List<TonyLine> =
        json.decodeFromString(kotlinx.serialization.builtins.ListSerializer(TonyLine.serializer()), text)
}
