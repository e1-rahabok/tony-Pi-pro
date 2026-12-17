package com.e1rahabok.tonypipro

import android.app.Application
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.display.DisplayManager
import android.view.Display
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class TonyPiApp : Application() {
    lateinit var session: RobotSession
        private set

    private val scope = CoroutineScope(Dispatchers.Main.immediate)
    private var pendingHide: Job? = null

    override fun onCreate() {
        super.onCreate()
        session = RobotSession(this)

        // Safety: stop a running mode when the app is no longer visible on any screen.
        // The short wait means a fold or unfold, which briefly hides the activity, does not stop it.
        ProcessLifecycleOwner.get().lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStart(owner: LifecycleOwner) {
                pendingHide?.cancel()
            }

            override fun onStop(owner: LifecycleOwner) {
                pendingHide?.cancel()
                pendingHide = scope.launch {
                    delay(HIDE_GRACE_MS)
                    session.onHidden("App left the screen")
                }
            }
        })

        // Safety: the phone was locked (screen off). Folding the phone turns one display off and
        // the other on, so only stop when every display is off.
        registerReceiver(
            object : BroadcastReceiver() {
                override fun onReceive(context: Context, intent: Intent) {
                    val dm = getSystemService(DisplayManager::class.java)
                    val anyOn = dm.displays.any { it.state == Display.STATE_ON }
                    if (!anyOn) session.onHidden("Phone locked")
                }
            },
            IntentFilter(Intent.ACTION_SCREEN_OFF),
            RECEIVER_NOT_EXPORTED,
        )
    }

    companion object {
        const val HIDE_GRACE_MS = 1500L
    }
}
