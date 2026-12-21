package com.e1rahabok.tonypipro.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/** What the owner can change on E2 without a new install (`GET` and `POST /settings`). */
@Serializable
data class TonySettings(
    val presenting: Boolean = false,
    val live: Boolean = true,
    val steps: Boolean = true,
    val hey_e2: Boolean = true,
    val voice: String = "",
    val pitch: Double = 1.0,
    val volume: Int = 0,
    val volume_min: Int = 10,
    val volume_max: Int = 100,
    val voices: List<String> = emptyList(),
    val character: String = "",
    val character_changed: Boolean = false,
    val max_character: Int = 4000,
    val ok: Boolean = true,
    val error: String = "",
)

object TonySettingsJson {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }

    fun parse(text: String): TonySettings = json.decodeFromString(TonySettings.serializer(), text)

    /** Only what is given is sent. [builtInCharacter] true asks E2 to go back to his built-in character text. */
    fun changes(
        presenting: Boolean? = null,
        live: Boolean? = null,
        voice: String? = null,
        pitch: Double? = null,
        character: String? = null,
        builtInCharacter: Boolean = false,
        steps: Boolean? = null,
        heyE2: Boolean? = null,
        volume: Int? = null,
    ): String {
        val body = buildMap {
            presenting?.let { put("presenting", JsonPrimitive(it)) }
            live?.let { put("live", JsonPrimitive(it)) }
            heyE2?.let { put("hey_e2", JsonPrimitive(it)) }
            steps?.let { put("steps", JsonPrimitive(it)) }
            voice?.let { put("voice", JsonPrimitive(it)) }
            pitch?.let { put("pitch", JsonPrimitive(it)) }
            volume?.let { put("volume", JsonPrimitive(it)) }
            if (builtInCharacter) put("character", JsonNull) else character?.let { put("character", JsonPrimitive(it)) }
        }
        return JsonObject(body).toString()
    }
}
