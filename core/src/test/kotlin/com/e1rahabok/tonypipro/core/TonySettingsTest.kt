package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Test
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue

class TonySettingsTest {
    @Test
    fun readsTheSettingsAndIgnoresWhatItDoesNotKnow() {
        val s = TonySettingsJson.parse("""{"presenting":true,"voice":"Leda","pitch":1.1,"voices":["Leda","Puck"],"character":"Hi","style":"x"}""")
        assertTrue(s.presenting)
        assertEquals("Leda", s.voice)
        assertEquals(listOf("Leda", "Puck"), s.voices)
    }

    @Test
    fun sendsOnlyWhatChanged() {
        assertEquals("""{"voice":"Puck"}""", TonySettingsJson.changes(voice = "Puck"))
        assertEquals("""{"presenting":false,"pitch":1.2}""", TonySettingsJson.changes(presenting = false, pitch = 1.2))
    }

    @Test
    fun theVolumeIsSentAsAWholeNumberAndReadBack() {
        assertEquals("""{"volume":55}""", TonySettingsJson.changes(volume = 55))
        val s = TonySettingsJson.parse("""{"volume":80,"volume_min":10,"volume_max":100}""")
        assertEquals(80, s.volume)
        assertEquals(10, s.volume_min)
        assertEquals(100, s.volume_max)
        assertEquals(0, TonySettingsJson.parse("""{"ok":true}""").volume)   // an older E2 does not know the volume
    }

    @Test
    fun goingBackToTheBuiltInCharacterSendsNull() {
        assertEquals("""{"character":null}""", TonySettingsJson.changes(character = "ignored", builtInCharacter = true))
    }

    @Test
    fun aRefusalKeepsTheReason() {
        val s = TonySettingsJson.parse("""{"ok":false,"error":"I do not have that voice."}""")
        assertEquals(false, s.ok)
        assertEquals("I do not have that voice.", s.error)
    }
}
