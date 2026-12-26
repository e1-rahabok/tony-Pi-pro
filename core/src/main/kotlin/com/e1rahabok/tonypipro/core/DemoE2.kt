package com.e1rahabok.tonypipro.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonArrayBuilder
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonObjectBuilder
import kotlinx.serialization.json.add
import kotlinx.serialization.json.addJsonArray
import kotlinx.serialization.json.addJsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import kotlinx.serialization.json.putJsonObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * A pretend E2 inside the app, for showing the app with no robot. Give [open] to a [TonyClient] and every screen works as usual,
 * but nothing leaves the phone: the answers are made here, in the same JSON as the robot's own (port 9040).
 * All names, chats and readings are made up. It forgets everything when the demo ends.
 */
class DemoE2(private val nowMs: () -> Long = System::currentTimeMillis) {
    private class Run(val id: Int, val start: Double, val minutes: Int, val from: Double, val to: Double, val reason: String, val chat: List<TonyLine>)

    private val began = now()
    private var muted = false
    private var asleep = false
    private var dance = ""
    private var danceEnds = 0.0
    private var chargeAt = began
    private var chargePercent = 78.0
    private val notes = mutableListOf<HistoryMarker>()
    private val talk = mutableListOf<TonyLine>()
    private val settings = mutableMapOf<String, JsonElement>()
    private val networks = linkedMapOf(HOME to "home", PHONE to "phone")
    private var network = HOME
    private var phonePaired = true
    private var earlier: List<Run> = earlierRuns()

    init {
        talk += lines(began - 90, "Hello! What do you see?", "I see a desk, a green plant and a very tall coffee cup. Is it yours?", "Tell me a short joke.", "Why did the robot go to school? To improve its byte!")
    }

    private fun now() = nowMs() / 1000.0

    /** Stands in for opening a real connection. It never touches the network. */
    fun open(url: URL): HttpURLConnection = object : HttpURLConnection(url) {
        private val sent = ByteArrayOutputStream()
        private val reply: String? by lazy { answer(requestMethod, url.file, sent.toString("UTF-8")) }
        override fun connect() {}
        override fun disconnect() {}
        override fun usingProxy() = false
        override fun getOutputStream() = sent
        override fun getResponseCode() = if (reply == null) 404 else 200
        override fun getInputStream(): InputStream = ByteArrayInputStream(reply.orEmpty().toByteArray())
    }

    /** The JSON for one request, or null when the demo does not know the path. */
    @Synchronized
    internal fun answer(method: String, pathAndQuery: String, body: String): String? {
        val path = pathAndQuery.substringBefore('?')
        val query = pathAndQuery.substringAfter('?', "").split('&').associate { it.substringBefore('=') to it.substringAfter('=', "") }
        val sent = if (body.isBlank()) JsonObject(emptyMap()) else Json.parseToJsonElement(body) as JsonObject
        fun text(key: String) = sent[key]?.jsonPrimitive?.contentOrNull.orEmpty()
        if (path.startsWith("/sessions/")) return chat(path.removePrefix("/sessions/").substringBefore('/').toIntOrNull() ?: 0).toString()
        val reply: JsonElement? = when ("$method $path") {
            "GET /status" -> status()
            "GET /transcript" -> transcript()
            "GET /sharpness" -> buildJsonObject { put("sharpness", 140 + 15 * sin(now())) }
            "GET /history" -> history(query["metric"] ?: "pct", query["range"] ?: "session")
            "GET /sessions" -> sessions()
            "GET /services" -> services()
            "GET /settings" -> settings()
            "GET /wifi" -> wifi()
            "GET /wifi/scan" -> nearby()
            "GET /bluetooth" -> bluetooth()
            "POST /ask" -> { ask(text("text")); done() }
            "POST /stop" -> { dance = ""; talk.removeAll { it.at > now() }; done() }
            "POST /mute" -> { muted = text("muted") == "true"; done() }
            "POST /wake" -> { asleep = false; done() }
            "POST /getup" -> done()
            "POST /dance" -> dance(text("name"))
            "POST /battery/charged" -> { setBattery(100.0); note("charged", "charged, estimate set to 100 %"); battery() }
            "POST /battery/volts" -> volts(sent["volts"]?.jsonPrimitive?.doubleOrNull ?: 0.0)
            "POST /history/clear" -> { earlier = emptyList(); done() }
            "POST /settings" -> { change(sent); settings() }
            "POST /wifi/add" -> { networks[text("ssid")] = text("kind").ifEmpty { "other" }; done() }
            "POST /wifi/kind" -> { networks[text("ssid")] = text("kind"); done() }
            "POST /wifi/use" -> { network = text("ssid"); buildJsonObject { put("ok", true); put("started", true) } }
            "POST /wifi/forget" -> { networks.remove(text("ssid")); done() }
            "POST /bluetooth/forget" -> { phonePaired = false; bluetooth() }
            "POST /bluetooth/stop" -> bluetooth()
            "POST /bluetooth/pair", "POST /bluetooth/connect" -> buildJsonObject {
                bluetoothFields(); put("ok", false); put("error", "The demo has no robot, so it cannot use Bluetooth.")
            }
            else -> null
        }
        return reply?.toString()
    }

    private fun done() = buildJsonObject { put("ok", true) }

    // ---- now ----

    /** The battery falls by a third of a percent a minute, and stays above the low-battery warnings, so a long demo is not interrupted. */
    private fun percent(at: Double = now()): Double =
        if (at < chargeAt) min(100.0, FIRST_PERCENT + (began - at) / 60 * DRAIN)
        else chargePercent - min(max(0.0, chargePercent - FLOOR), (at - chargeAt) / 60 * DRAIN)

    private fun setBattery(percent: Double) {
        chargePercent = percent
        chargeAt = now()
    }

    private fun note(kind: String, text: String) { notes += HistoryMarker(now(), kind, text) }

    private fun battery() = buildJsonObject { put("ok", true); put("percent", percent().roundToInt()) }

    private fun volts(v: Double): JsonObject {
        setBattery(((v - 9.9) / 2.7 * 100).coerceIn(0.0, 100.0))
        note("volts", "display $v V, estimate set to ${chargePercent.roundToInt()} %")
        return battery()
    }

    private fun status(): JsonObject {
        val t = now()
        if (t > danceEnds) dance = ""
        val pct = percent().roundToInt()
        val active = max(0, ((pct - 20) * 0.6).roundToInt())       // one full pack is 60 minutes of chatting, and 20 % is the end
        val answering = talk.lastOrNull()?.takeIf { it.kind == "said" && t < it.at + 3 && it.at > began }
        val speaking = answering != null && t >= answering.at && !muted
        return buildJsonObject {
            put("version", "demo")
            put("state", when { asleep -> "sleeping"; speaking -> "speaking"; answering != null && t < answering.at -> "thinking"; else -> "idle" })
            put("uptime_s", (t - began).toLong() + LIVE_MINUTES * 60)
            put("muted", muted); put("speaking", speaking); put("asleep", asleep)
            put("who", "Alex"); put("last_wake_s_ago", (t - began).toInt() + 90)
            putJsonObject("battery") {
                put("percent", pct); put("minutes_left", active); put("charging", false)
                put("level", when { pct <= 20 -> "critical"; pct <= 30 -> "low"; else -> "ok" })
                put("source", "run-time estimate"); put("confirmed", true)
                put("run_minutes", if (chargeAt > began) ((t - chargeAt) / 60).toInt() else ((t - began) / 60).toInt() + LIVE_MINUTES)
                putJsonObject("estimates") { put("asleep", active * 4); put("waiting", active * 10 / 7); put("active", active); put("moving", active * 10 / 17) }
            }
            putJsonObject("gemini") { put("calls", reading("gemini_calls", t, LIVE_ID, began - LIVE_MINUTES * 60).toInt()); put("errors", 0) }
            put("camera_ok", !asleep); put("faces_ready", true); put("photos_signed_in", true)
            putJsonObject("health") { put("cpu_temp_c", 54 + 2 * sin(t / 40)); put("wifi_dbm", -50 - (2 * sin(t / 25)).roundToInt()); put("load1", 0.4) }
            putJsonObject("dance") {
                put("now", dance)
                putJsonArray("list") { for ((id, label, seconds) in DANCES) addJsonObject { put("id", id); put("label", label); put("seconds", seconds) } }
            }
        }
    }

    private fun dance(id: String): JsonObject {
        val d = DANCES.firstOrNull { it.first == id }
        if (d != null) { dance = id; danceEnds = now() + d.third }
        return buildJsonObject { put("ok", d != null); if (d == null) put("error", "E2 does not know that dance.") }
    }

    // ---- talking ----

    private fun lines(at: Double, vararg text: String) = text.mapIndexed { i, s -> TonyLine(at + i * 8, if (i % 2 == 0) "heard" else "said", s) }

    private fun ask(text: String) {
        asleep = false
        talk += TonyLine(now(), "heard", text)
        val t = text.lowercase()
        fun has(vararg words: String) = words.any { it in t }
        val reply = when {
            has("joke", "funny") -> "Why was the robot so tired? It had a hard drive! Hee hee!"
            has("see", "look") -> "I see a desk, a green plant and a tall coffee cup."
            has("battery", "charge") -> "I think I have about ${percent().roundToInt()} percent left."
            has("dance") -> "I love dancing! Tap the Dance button."
            has("who", "name") -> "I am E2! I am a small robot with a big brain."
            has("hello", "hi ", "hey") || t == "hi" -> "Hello! Nice to meet you!"
            else -> "This is a demo, so I can only play-act. Ask me for a joke!"
        }
        talk += TonyLine(now() + 2, "said", reply)
    }

    private fun JsonArrayBuilder.addLines(lines: List<TonyLine>) {
        for (l in lines) addJsonObject { put("at", l.at); put("kind", l.kind); put("text", l.text) }
    }

    /** A reply is added with a time 2 seconds ahead, and shows only when that time has come. */
    private fun spoken() = talk.filter { it.at <= now() }

    private fun transcript(): JsonArray = buildJsonArray { addLines(spoken().takeLast(30)) }

    private fun chat(id: Int) = buildJsonObject {
        put("session", id)
        putJsonArray("lines") { addLines(if (id == LIVE_ID) spoken() else earlier.firstOrNull { it.id == id }?.chat.orEmpty()) }
    }

    // ---- history ----

    private fun earlierRuns(): List<Run> {
        val h = 3600.0
        fun run(id: Int, hoursAgo: Double, minutes: Int, from: Double, to: Double, reason: String, vararg talk: String): Run {
            val start = began - hoursAgo * h
            return Run(id, start, minutes, from, to, reason, lines(start + 300, *talk))
        }
        return listOf(
            run(1, 262.0, 58, 100.0, 21.0, "low battery, clean shutdown", "Good morning, E2.", "Good morning! Did you bring me a snack? I like electricity."),
            run(2, 191.0, 44, 100.0, 40.0, "clean shutdown", "How far away is the Moon?", "About 384,000 kilometres. That is a very long walk! Want more?"),
            run(3, 122.0, 35, 92.0, 47.0, "clean shutdown", "Say good evening in French.", "Bonsoir!"),
            run(4, 75.0, 62, 100.0, 20.0, "low battery, clean shutdown", "Please wave to our guests.", "Hello, guests! I am waving with my best arm."),
            run(5, 27.0, 25, 78.0, 55.0, "no clean stop (power cut or crash)", "What is the capital of Australia?", "It is Canberra. Many people say Sydney!"),
            run(6, 8.0, 48, 100.0, 38.0, "clean shutdown", "What is on my screen?", "A chart that goes down, like my battery."),
        )
    }

    /** A made-up reading that is the same each time it is asked for, so a chart does not change when it is opened again. */
    private fun reading(metric: String, at: Double, id: Int, start: Double): Double {
        val m = (at - start) / 60
        val wave = (sin(m * 0.7 + id) + sin(m * 0.23 + id * 2)) / 2       // -1 to 1
        return when (metric) {
            "cpu_pct" -> 20 + 12 * wave
            "temp_c" -> 55 + 5 * wave
            "mem_pct" -> 42 + wave
            "wifi_dbm" -> -50 + 5 * wave - (if (id == WEAK_WIFI_RUN && m in 18.0..22.0) 24 else 0)
            "gemini_calls" -> (m / 2).toInt().toDouble()
            else -> 0.0                                                    // gemini_errors
        }
    }

    private fun history(metric: String, range: String): JsonObject {
        val t = now()
        val liveStart = began - LIVE_MINUTES * 60
        val since = when (range) { "24h" -> t - 86400; "7d" -> t - 7 * 86400; "30d" -> t - 30 * 86400; else -> liveStart }
        val step = if (range == "session") max(60.0, (t - liveStart) / 120) else 300.0
        val points = mutableListOf<HistoryPoint>()
        for (r in earlier) {
            var at = r.start
            while (at <= r.start + r.minutes * 60) {
                val value = if (metric == "pct") r.from + (r.to - r.from) * (at - r.start) / (r.minutes * 60) else reading(metric, at, r.id, r.start)
                if (at >= since) points += HistoryPoint(at, value)
                at += step
            }
        }
        var at = liveStart
        while (at <= t) {
            if (at >= since) points += HistoryPoint(at, if (metric == "pct") percent(at) else reading(metric, at, LIVE_ID, liveStart))
            at += step
        }
        val weak = earlier.filter { it.id == WEAK_WIFI_RUN }.map { HistoryMarker(it.start + 18 * 60, "wifi", "Wi-Fi: address given failed (joined, no address)") }
        return buildJsonObject {
            put("metric", metric); put("range", range); put("since", since); put("until", t)
            putJsonArray("points") { for (p in points) addJsonArray { add(p.t); add(p.v) } }
            putJsonArray("markers") { for (n in (weak + notes).filter { it.at >= since }) addJsonObject { put("at", n.at); put("kind", n.kind); put("text", n.text) } }
        }
    }

    private fun sessions() = buildJsonObject {
        val t = now()
        putJsonArray("sessions") {
            val liveStart = began - LIVE_MINUTES * 60
            addJsonObject {
                put("id", LIVE_ID); put("start", liveStart); put("running", true); put("duration_s", (t - liveStart).toLong())
                put("start_pct", percent(liveStart)); put("end_pct", percent()); put("reason", "running now"); put("lines", spoken().size)
                put("gemini_calls", reading("gemini_calls", t, LIVE_ID, liveStart).toInt()); put("temp_max", 60.0)
            }
            for (r in earlier.reversed()) addJsonObject {
                put("id", r.id); put("start", r.start); put("end", r.start + r.minutes * 60); put("duration_s", r.minutes * 60)
                put("start_pct", r.from); put("end_pct", r.to); put("reason", r.reason); put("lines", r.chat.size)
                put("gemini_calls", r.minutes / 2); put("temp_max", 58.0 + r.id)
            }
        }
        put("db_bytes", 412_000); put("detail_days", 30); put("chat_days", 90)
    }

    private fun services() = buildJsonObject {
        val up = (now() - began).toLong() + LIVE_MINUTES * 60
        putJsonArray("services") {
            for ((group, names) in SERVICES) for (name in names) addJsonObject {
                put("name", name); put("unit", "$name.service"); put("group", group); put("state", "active"); put("detail", "running")
                put("enabled", "enabled"); put("since_s", up)
            }
        }
        putJsonObject("system") {
            put("cpu_pct", 14.2); put("mem_pct", 42.0); put("mem_total_mb", 8062); put("disk_free_mb", 50000); put("disk_total_mb", 117000)
            put("load1", 0.4); put("uptime_s", up); put("cpus", 4)
        }
        putJsonObject("history") { put("on", true); put("db_bytes", 412_000) }
    }

    // ---- settings and networks ----

    private fun change(sent: JsonObject) {
        for ((key, value) in sent) if (value is JsonNull) settings.remove(key) else settings[key] = value
    }

    private fun settings() = buildJsonObject {
        put("presenting", false); put("live", true); put("steps", true); put("hey_e2", true)
        put("voice", "Leda"); put("pitch", 1.1); put("volume", 60)
        putJsonArray("voices") { for (v in listOf("Leda", "Puck", "Kore", "Zephyr")) add(v) }
        put("character", "You are E2, a small robot who sits on a desk. You are kind, curious and funny. You use short sentences.")
        put("character_changed", "character" in settings)
        for ((key, value) in settings) put(key, value)
    }

    private fun wifi() = buildJsonObject {
        put("connected", true); put("ssid", network); put("signal", 72); put("mode", "client")
        putJsonArray("saved") { for ((name, kind) in networks) addJsonObject { put("name", name); put("active", name == network); put("kind", kind) } }
        putJsonObject("link") {
            put("summary", "All five steps work."); put("mode", "client")
            putJsonArray("steps") {
                for ((key, label, text) in listOf(
                    Triple("seen", "Seen", "The network name is in the scan list."), Triple("joined", "Joined", "Joined $network."),
                    Triple("address_given", "Address given", "The router gave an address."), Triple("gateway_reached", "Gateway reached", "The router answers."),
                    Triple("internet_reached", "Internet reached", "The internet answers."),
                )) addJsonObject { put("key", key); put("label", label); put("ok", true); put("checked", true); put("text", text) }
            }
        }
    }

    private fun nearby() = buildJsonObject {
        putJsonArray("networks") {
            for ((name, signal) in listOf("Hotel guest" to 61, "Office" to 48)) addJsonObject { put("ssid", name); put("signal", signal); put("secured", true); put("saved", name in networks) }
        }
    }

    private fun JsonObjectBuilder.bluetoothFields() { put("adapter", true); put("saved", phonePaired); put("phone", if (phonePaired) "My phone" else "") }

    private fun bluetooth() = buildJsonObject { put("ok", true); bluetoothFields() }

    companion object {
        /** The address shown for the demo. It is not a real one, and nothing ever connects to it. */
        val ROBOT = RobotInfo(host = "demo", name = "Demo E2")

        private const val HOME = "Home Wi-Fi"
        private const val PHONE = "My phone hotspot"
        private const val LIVE_ID = 7
        private const val LIVE_MINUTES = 40
        private const val WEAK_WIFI_RUN = 4
        private const val FIRST_PERCENT = 78.0
        private const val DRAIN = 0.33
        private const val FLOOR = 35.0
        private val DANCES = listOf(Triple("dance1", "Dance 1 (music)", 51), Triple("dance2", "Dance 2 (music)", 68), Triple("wave", "Wave", 4), Triple("bow", "Bow", 4))
        private val SERVICES = listOf(
            "e2" to listOf("tony", "tonypi", "remote", "find_device"),
            "network" to listOf("NetworkManager", "wpa_supplicant", "systemd-timesyncd", "ssh"),
            "sound" to listOf("pipewire", "wireplumber"),
        )
    }
}

/** The factory side of the demo. Every command works and does nothing. */
class DemoRobotApi : RobotApi {
    override fun echo(text: String) = true
    override fun loadFunc(id: Int) {}
    override fun startFunc() {}
    override fun stopFunc() {}
    override fun unloadFunc() {}
    override fun heartbeat() {}
    override fun stopActionGroup() {}
    override fun getBatteryVolts(): Double? = null
    override fun shutdown() {}
    override fun reboot() {}
}
