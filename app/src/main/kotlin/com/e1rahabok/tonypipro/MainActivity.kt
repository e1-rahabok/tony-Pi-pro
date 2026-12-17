package com.e1rahabok.tonypipro

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.setValue
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.window.layout.FoldingFeature
import androidx.window.layout.WindowInfoTracker
import com.e1rahabok.tonypipro.ui.FoldPosture
import com.e1rahabok.tonypipro.ui.HingeBounds
import com.e1rahabok.tonypipro.ui.RootScreen
import com.e1rahabok.tonypipro.ui.TonyPiTheme
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private val session get() = (application as TonyPiApp).session
    private var posture by mutableStateOf<FoldPosture>(FoldPosture.Flat)

    private val localNetworkPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            session.setLocalNetworkGranted(granted)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        val granted = checkSelfPermission(LOCAL_NETWORK) == PackageManager.PERMISSION_GRANTED
        session.setLocalNetworkGranted(granted)
        if (!granted) localNetworkPermission.launch(LOCAL_NETWORK)

        // Fold posture: tabletop and book layouts split at the hinge.
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                WindowInfoTracker.getOrCreate(this@MainActivity).windowLayoutInfo(this@MainActivity).collect { info ->
                    val fold = info.displayFeatures.filterIsInstance<FoldingFeature>().firstOrNull()
                    posture = when {
                        fold == null || fold.state != FoldingFeature.State.HALF_OPENED -> FoldPosture.Flat
                        fold.orientation == FoldingFeature.Orientation.HORIZONTAL ->
                            FoldPosture.Tabletop(HingeBounds(fold.bounds.left, fold.bounds.top, fold.bounds.right, fold.bounds.bottom))
                        else ->
                            FoldPosture.Book(HingeBounds(fold.bounds.left, fold.bounds.top, fold.bounds.right, fold.bounds.bottom))
                    }
                }
            }
        }

        setContent {
            TonyPiTheme {
                val modeState by session.modeState.collectAsState()
                // The screen stays awake while a mode runs.
                LaunchedEffect(modeState.loaded) {
                    if (modeState.loaded) {
                        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    } else {
                        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    }
                }
                RootScreen(
                    session = session,
                    posture = posture,
                    onOpenAppSettings = {
                        startActivity(
                            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)),
                        )
                    },
                )
            }
        }
    }

    companion object {
        const val LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK"
    }
}
