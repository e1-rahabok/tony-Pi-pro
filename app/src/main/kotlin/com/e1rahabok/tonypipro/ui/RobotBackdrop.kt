package com.e1rahabok.tonypipro.ui

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.res.imageResource
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import com.e1rahabok.tonypipro.R

/**
 * The owner's studio photo of the TonyPi Pro as a full-screen backdrop. It was shot on black, so it is drawn with the
 * Screen blend mode: black adds nothing and the screen's own gradient shows through, leaving only the robot. Behind it
 * a violet and cyan glow breathes slowly and a pool of light sits under its feet; the robot itself floats a few pixels.
 * [wide] puts the robot on the left of an unfolded screen with room for panels on the right; otherwise it is centred
 * and the panels sit over its legs.
 */
@Composable
fun RobotBackdrop(wide: Boolean, modifier: Modifier = Modifier) {
    val photo: ImageBitmap = ImageBitmap.imageResource(R.drawable.robot_photo)
    val alive = rememberInfiniteTransition(label = "alive")
    val breathe by alive.animateFloat(0.55f, 1f, infiniteRepeatable(tween(3800, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "glow")
    val drift by alive.animateFloat(-1f, 1f, infiniteRepeatable(tween(5400, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "float")
    Box(modifier.fillMaxSize()) {
        Canvas(Modifier.fillMaxSize()) {
            val h = size.height * if (wide) 1.06f else 0.84f
            val w = h * photo.width / photo.height
            val cx = size.width * if (wide) 0.24f else 0.5f
            val top = size.height * (if (wide) -0.05f else 0.0f) + drift * 5.dp.toPx()
            // The glow behind the robot.
            val glowCentre = Offset(cx, top + h * 0.46f)
            val glowRadius = h * 0.62f
            drawCircle(
                Brush.radialGradient(
                    listOf(Brand.Violet.copy(alpha = 0.46f * breathe), Brand.Cyan.copy(alpha = 0.14f * breathe), Color.Transparent),
                    center = glowCentre, radius = glowRadius,
                ),
                radius = glowRadius, center = glowCentre,
            )
            // A pool of light on the floor under the feet.
            val poolW = w * 0.95f
            val poolH = h * 0.09f
            val poolCentre = Offset(cx, top + h * 0.855f)
            drawOval(
                Brush.radialGradient(
                    listOf(Brand.Cyan.copy(alpha = 0.34f * breathe), Brand.Violet.copy(alpha = 0.12f * breathe), Color.Transparent),
                    center = poolCentre, radius = poolW / 2,
                ),
                topLeft = Offset(poolCentre.x - poolW / 2, poolCentre.y - poolH / 2), size = Size(poolW, poolH),
            )
            drawImage(
                photo,
                dstOffset = IntOffset((cx - w / 2).toInt(), top.toInt()),
                dstSize = IntSize(w.toInt(), h.toInt()),
                blendMode = BlendMode.Screen,
            )
        }
    }
}
