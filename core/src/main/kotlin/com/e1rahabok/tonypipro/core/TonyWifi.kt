package com.e1rahabok.tonypipro.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The robot's Wi-Fi report (GET /wifi on port 9040). All fields are optional: older or newer robots may differ. */
@Serializable
data class WifiHotspot(
    val active: Boolean = false,
    val ssid: String = "",
    val password: String = "",
) {
    // The hotspot password is the robot's own setup password, but it still stays out of logs.
    override fun toString() = "WifiHotspot(active=$active, ssid=$ssid)"
}

/** What a saved network is for. NetworkManager joins the highest one that is in range: home 100, phone hotspot 50, other places 10. */
enum class WifiKind(val wire: String, val label: String) {
    HOME("home", "Home"), PHONE("phone", "Phone hotspot"), OTHER("other", "Other");

    fun next(): WifiKind = entries[(ordinal + 1) % entries.size]

    companion object {
        fun from(wire: String): WifiKind = entries.firstOrNull { it.wire == wire } ?: OTHER
    }
}

@Serializable
data class WifiSaved(val name: String = "", val active: Boolean = false, val kind: String = "") {
    val kindOf: WifiKind get() = WifiKind.from(kind)
}

/** One of the five Wi-Fi steps, in this order: seen, joined, address_given, gateway_reached, internet_reached. See docs/glossary.md. */
@Serializable
data class WifiStep(val key: String = "", val label: String = "", val ok: Boolean = false, val checked: Boolean = false, val text: String = "")

/** The five steps as the robot last checked them. [failed] is the key of the first step that failed, or empty. */
@Serializable
data class WifiLink(
    val steps: List<WifiStep> = emptyList(),
    val failed: String = "",
    val summary: String = "",
    val mode: String = "",
)

@Serializable
data class WifiInfo(
    val connected: Boolean = false,
    val ssid: String = "",
    val signal: Int? = null, // 0..100
    val ip: String = "",
    val mode: String = "none", // "client", "hotspot" or "none"
    val hotspot: WifiHotspot = WifiHotspot(),
    val saved: List<WifiSaved> = emptyList(),
    val link: WifiLink = WifiLink(),
)

@Serializable
data class WifiNetwork(
    val ssid: String = "",
    val signal: Int? = null,
    val secured: Boolean = true,
    val saved: Boolean = false,
    val active: Boolean = false,
)

@Serializable
data class WifiScan(val networks: List<WifiNetwork> = emptyList())

/** The answer to add, use and forget. When [ok] is false, [error] says why, in words for the user. */
@Serializable
data class WifiReply(val ok: Boolean = false, val started: Boolean = false, val error: String = "")

internal object TonyWifiJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }
    fun parseInfo(text: String): WifiInfo = json.decodeFromString(WifiInfo.serializer(), text)
    fun parseScan(text: String): WifiScan = json.decodeFromString(WifiScan.serializer(), text)
    fun parseReply(text: String): WifiReply = json.decodeFromString(WifiReply.serializer(), text)
}
