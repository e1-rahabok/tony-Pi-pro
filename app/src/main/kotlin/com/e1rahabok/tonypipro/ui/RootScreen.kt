package com.e1rahabok.tonypipro.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.e1rahabok.tonypipro.Link
import com.e1rahabok.tonypipro.RobotSession

/** Window-space bounds of the hinge, in pixels. */
data class HingeBounds(val left: Int, val top: Int, val right: Int, val bottom: Int)

sealed interface FoldPosture {
    data object Flat : FoldPosture

    /** Half-folded with the hinge lying flat: video above, controls below. */
    data class Tabletop(val hinge: HingeBounds) : FoldPosture

    /** Half-folded with the hinge upright: two panes split at the crease. */
    data class Book(val hinge: HingeBounds) : FoldPosture
}

@Composable
fun RootScreen(session: RobotSession, posture: FoldPosture, onOpenAppSettings: () -> Unit) {
    val link by session.link.collectAsStateWithLifecycle()
    var savedHealth by rememberSaveable { mutableStateOf(false) }
    // The surface sets the default text colour, which would otherwise be black on the dark background.
    Surface(color = Color.Transparent, contentColor = MaterialTheme.colorScheme.onBackground) {
        AppBackground {
            when (val l = link) {
                is Link.Connected -> MainScreen(session, l.robot, posture)
                else -> if (savedHealth) HealthScreen(session, onBack = { savedHealth = false }, onWifi = null, offline = true)
                        else ConnectScreen(session, onOpenAppSettings, onSavedHistory = { savedHealth = true })
            }
        }
    }
}
