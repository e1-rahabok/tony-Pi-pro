package com.e1rahabok.tonypipro.core

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Reads Tony's status feed. Tony runs on the robot and does not need the app; this is only a viewer,
 * plus two small writes: Stop and Mute. [open] lets the Android app keep traffic on the Wi-Fi network.
 */
class TonyClient(
    private val host: String,
    private val port: Int = DEFAULT_PORT,
    private val open: (URL) -> HttpURLConnection = { it.openConnection() as HttpURLConnection },
) {
    fun status(): TonyStatus = TonyJson.parseStatus(request("GET", "/status", null))

    /** How sharp the camera picture is now (higher is sharper), or null while there is no picture. For turning the lens by hand. */
    fun sharpness(): Double? {
        val reply = kotlinx.serialization.json.Json.parseToJsonElement(request("GET", "/sharpness", null, readTimeoutMs = 2000)) as kotlinx.serialization.json.JsonObject
        return (reply["sharpness"] as? kotlinx.serialization.json.JsonPrimitive)?.content?.toDoubleOrNull()
    }

    fun transcript(count: Int = 20): List<TonyLine> = TonyJson.parseTranscript(request("GET", "/transcript?n=$count", null))

    fun stop() {
        request("POST", "/stop", "{}")
    }

    /** Typed message to Tony. Same path as speech on the robot. Throws if Tony is busy with another one. */
    fun ask(text: String) {
        val escaped = kotlinx.serialization.json.JsonPrimitive(text).toString()
        request("POST", "/ask", """{"text":$escaped}""")
    }

    /** Clean power-off in logged steps. Returns at once; the steps appear in [status] under `shutdown`. */
    fun shutdown() {
        request("POST", "/shutdown", "{}")
    }

    /** Ask E2 to run one dance, once. Returns null when it started, or E2's reason for refusing. [stop] ends it. */
    fun dance(id: String): String? {
        val body = """{"name":${kotlinx.serialization.json.JsonPrimitive(id)}}"""
        val reply = kotlinx.serialization.json.Json.parseToJsonElement(request("POST", "/dance", body)) as kotlinx.serialization.json.JsonObject
        if ((reply["ok"] as? kotlinx.serialization.json.JsonPrimitive)?.content == "true") return null
        return (reply["error"] as? kotlinx.serialization.json.JsonPrimitive)?.content ?: "E2 did not say why."
    }

    /** Wake E2 from sleep: camera back on. */
    fun wake() {
        request("POST", "/wake", "{}")
    }

    /** Ask E2 to get up from a fall. Returns at once; the get-up shows as state "getting up" in the status feed. */
    fun getUp() {
        request("POST", "/getup", "{}")
    }

    fun mute(on: Boolean) {
        request("POST", "/mute", """{"muted":$on}""")
    }

    /** Tell E2 the battery was fully charged. Resets its run-time ledger. */
    fun batteryCharged(): BatteryReply = TonyBatteryJson.parseReply(request("POST", "/battery/charged", "{}"))

    /** Tell E2 the voltage on the robot's own display (9.0 to 12.7). On ok=false, [BatteryReply.error] has the reason. */
    fun batteryVolts(volts: Double): BatteryReply =
        TonyBatteryJson.parseReply(request("POST", "/battery/volts", """{"volts":$volts}"""))

    /** A chart's data. [metric] is one of pct, run_min, minutes_left, cpu_pct, load1, temp_c, mem_pct, disk_free_mb, wifi_dbm, gemini_calls, gemini_errors. [range] is session, 24h, 7d or 30d. */
    fun history(metric: String, range: String, points: Int = 120): HistorySeries =
        TonyHistoryJson.parseSeries(getRaw(historyPath(metric, range, points)))

    fun sessions(count: Int = 30): SessionsReply = TonyHistoryJson.parseSessions(getRaw(sessionsPath(count)))

    fun sessionChat(id: Int): ChatReply = TonyHistoryJson.parseChat(getRaw(chatPath(id)))

    fun services(): ServicesReply = TonyHistoryJson.parseServices(getRaw(SERVICES_PATH))

    /** Deletes the history on the robot, except the run that is going now. */
    fun clearHistory() {
        request("POST", "/history/clear", "{}")
    }

    /** The text of a GET. The app keeps this text as a saved copy, so a chart still shows when the robot is not answering. */
    fun getRaw(path: String): String = request("GET", path, null, readTimeoutMs = 8000)

    /** What can be changed without a new install. */
    fun settings(): TonySettings = TonySettingsJson.parse(request("GET", "/settings", null))

    /** Sends changes made with [TonySettingsJson.changes]. A refusal comes back as ok=false with the reason. */
    fun saveSettings(changes: String): TonySettings = TonySettingsJson.parse(request("POST", "/settings", changes, acceptRefusal = true))

    /** The robot's Wi-Fi state. */
    fun wifi(): WifiInfo = TonyWifiJson.parseInfo(request("GET", "/wifi", null))

    /** Nearby networks. The robot scans for about 6 seconds, so this call waits longer. */
    fun wifiScan(): WifiScan = TonyWifiJson.parseScan(request("GET", "/wifi/scan", null, readTimeoutMs = SCAN_TIMEOUT_MS))

    /** Saves a network. Does not switch to it. The password goes only into the request body. */
    fun wifiAdd(ssid: String, password: String, kind: WifiKind = WifiKind.OTHER): WifiReply =
        TonyWifiJson.parseReply(request("POST", "/wifi/add", wifiBody(ssid, password, kind)))

    /** Says what a saved network is for: home, phone hotspot or other. This sets which one the robot prefers. */
    fun wifiKind(ssid: String, kind: WifiKind): WifiReply =
        TonyWifiJson.parseReply(request("POST", "/wifi/kind", wifiBody(ssid, null, kind)))

    /** Switches in the background. The robot may leave the network for about 30 seconds. */
    fun wifiUse(ssid: String): WifiReply = TonyWifiJson.parseReply(request("POST", "/wifi/use", wifiBody(ssid, null)))

    /** The Bluetooth link to the owner's phone. */
    fun bluetooth(): BluetoothInfo = TonyBluetoothJson.parse(request("GET", "/bluetooth", null))

    /** Opens a short window in which the phone can pair. */
    fun bluetoothPair(): BluetoothInfo = TonyBluetoothJson.parse(request("POST", "/bluetooth/pair", "{}", acceptRefusal = true))

    fun bluetoothStop(): BluetoothInfo = TonyBluetoothJson.parse(request("POST", "/bluetooth/stop", "{}"))

    /** Starts joining the phone's network. It takes up to 45 seconds, so poll [bluetooth]. */
    fun bluetoothConnect(): BluetoothInfo = TonyBluetoothJson.parse(request("POST", "/bluetooth/connect", "{}"))

    fun bluetoothForget(): BluetoothInfo = TonyBluetoothJson.parse(request("POST", "/bluetooth/forget", "{}"))

    fun wifiForget(ssid: String): WifiReply = TonyWifiJson.parseReply(request("POST", "/wifi/forget", wifiBody(ssid, null)))

    private fun wifiBody(ssid: String, password: String?, kind: WifiKind? = null): String {
        val s = kotlinx.serialization.json.JsonPrimitive(ssid).toString()
        val parts = mutableListOf("\"ssid\":$s")
        if (password != null) parts += "\"password\":${kotlinx.serialization.json.JsonPrimitive(password)}"
        if (kind != null) parts += "\"kind\":\"${kind.wire}\""
        return "{" + parts.joinToString(",") + "}"
    }

    private fun request(method: String, path: String, body: String?, readTimeoutMs: Int = 3000, acceptRefusal: Boolean = false): String {
        val connection = try {
            open(java.net.URI.create("http://$host:$port$path").toURL())
        } catch (e: IOException) {
            throw RobotIoException("Cannot reach Tony at $host:$port", e)
        }
        try {
            connection.requestMethod = method
            connection.connectTimeout = 2500
            connection.readTimeout = readTimeoutMs
            connection.setRequestProperty("Connection", "close")
            if (body != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toByteArray()) }
            }
            val code = connection.responseCode
            if (code == 400 && acceptRefusal) return connection.errorStream.bufferedReader().use { it.readText() }
            if (code != 200) throw RobotIoException("Tony answered HTTP $code")
            return connection.inputStream.bufferedReader().use { it.readText() }
        } catch (e: RobotIoException) {
            throw e
        } catch (e: IOException) {
            throw RobotIoException("Tony did not answer (${e.javaClass.simpleName})", e)
        } catch (e: kotlinx.serialization.SerializationException) {
            throw RobotIoException("Tony sent something unreadable", e)
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        const val DEFAULT_PORT = 9040
        const val SCAN_TIMEOUT_MS = 12000
        const val VIDEO_PATH = "/video"
        const val SERVICES_PATH = "/services"
        /** The readings the Health screen draws. */
        val CHART_METRICS = listOf("pct", "cpu_pct", "temp_c", "mem_pct", "wifi_dbm", "gemini_calls", "gemini_errors")
        /** How many points a chart asks for. Longer ranges ask for more, so the line keeps its shape. */
        fun pointsFor(range: String) = if (range == "session" || range == "24h") 120 else 240
        fun historyPath(metric: String, range: String, points: Int = pointsFor(range)) = "/history?metric=$metric&range=$range&points=$points"
        fun sessionsPath(count: Int = 30) = "/sessions?n=$count"
        fun chatPath(id: Int) = "/sessions/$id/chat"
    }
}
