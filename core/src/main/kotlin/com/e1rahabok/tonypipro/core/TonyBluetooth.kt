package com.e1rahabok.tonypipro.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * E2's Bluetooth link to the owner's phone (`/bluetooth`): internet from the phone where he knows no Wi-Fi.
 * The phone's address never comes to the app, only its name.
 */
@Serializable
data class BluetoothInfo(
    val ok: Boolean = true,
    val adapter: Boolean = false,
    val saved: Boolean = false,
    val phone: String = "",
    val active: Boolean = false,
    val pairing_seconds: Int = 0,
    val connecting: Boolean = false,
    val note: String = "",
    val error: String = "",
) {
    /** One plain sentence for the card. */
    fun summary(): String = when {
        !adapter -> "Bluetooth is not ready on the robot."
        pairing_seconds > 0 -> "Pairing is open for $pairing_seconds more seconds."
        connecting -> "Connecting to ${phone.ifBlank { "the phone" }}..."
        saved && active -> "Online through $phone over Bluetooth."
        saved -> "$phone is paired. E2 uses it only when no Wi-Fi works and no cable is plugged in."
        else -> "No phone is paired."
    }
}

object TonyBluetoothJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }
    fun parse(text: String): BluetoothInfo = json.decodeFromString(BluetoothInfo.serializer(), text)
}
