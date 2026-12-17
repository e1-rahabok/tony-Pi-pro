package com.e1rahabok.tonypipro.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The robot's answer to POST /battery/charged and POST /battery/volts. */
@Serializable
data class BatteryReply(val ok: Boolean = false, val percent: Int? = null, val error: String = "")

internal object TonyBatteryJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }
    fun parseReply(text: String): BatteryReply = json.decodeFromString(BatteryReply.serializer(), text)
}
