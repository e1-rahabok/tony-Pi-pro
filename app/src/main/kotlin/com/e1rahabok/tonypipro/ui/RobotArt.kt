package com.e1rahabok.tonypipro.ui

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.unit.Dp

/**
 * A drawn picture of the TonyPi Pro: a small humanoid with a visor face and glowing eyes. It is our own artwork
 * (not Hiwonder's), laid out on a 200 x 300 grid and scaled to [width]. The eyes breathe slowly.
 */
@Composable
fun RobotArt(width: Dp, modifier: Modifier = Modifier) {
    val breathe by rememberInfiniteTransition(label = "eyes").animateFloat(
        initialValue = 0.55f, targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(1800, easing = LinearEasing), RepeatMode.Reverse), label = "eyes",
    )
    Canvas(modifier.size(width, width * 1.5f)) {
        val u = size.width / 200f
        fun DrawScope.box(x: Float, y: Float, w: Float, h: Float, r: Float, brush: Brush) =
            drawRoundRect(brush, Offset(x * u, y * u), Size(w * u, h * u), CornerRadius(r * u, r * u))

        val metal = Brush.verticalGradient(listOf(Color(0xFF5B6AA8), Color(0xFF2A3470)))
        val dark = Brush.verticalGradient(listOf(Color(0xFF1B2250), Color(0xFF0B1030)))
        val limb = Brush.verticalGradient(listOf(Color(0xFF4B5AA0), Color(0xFF232B66)))

        // Glow behind the robot.
        drawCircle(
            Brush.radialGradient(listOf(Brand.Violet.copy(alpha = 0.45f), Color.Transparent), Offset(100 * u, 150 * u), 150 * u),
            radius = 150 * u, center = Offset(100 * u, 150 * u),
        )
        // Floor shadow.
        drawOval(Color(0x66000000), Offset(46 * u, 284 * u), Size(108 * u, 14 * u))

        // Legs and feet.
        box(70f, 200f, 25f, 80f, 10f, limb); box(105f, 200f, 25f, 80f, 10f, limb)
        box(62f, 274f, 38f, 16f, 8f, metal); box(100f, 274f, 38f, 16f, 8f, metal)
        // Knees.
        drawCircle(Brand.Cyan.copy(alpha = 0.8f), 4 * u, Offset(82.5f * u, 238 * u)); drawCircle(Brand.Cyan.copy(alpha = 0.8f), 4 * u, Offset(117.5f * u, 238 * u))
        // Arms: upper arm, hand, shoulder joint.
        box(36f, 120f, 20f, 82f, 10f, limb); box(144f, 120f, 20f, 82f, 10f, limb)
        drawCircle(Brush.verticalGradient(listOf(Brand.Cyan, Brand.Violet)), 11 * u, Offset(46 * u, 210 * u))
        drawCircle(Brush.verticalGradient(listOf(Brand.Cyan, Brand.Violet)), 11 * u, Offset(154 * u, 210 * u))
        drawCircle(metal, 12 * u, Offset(50 * u, 126 * u)); drawCircle(metal, 12 * u, Offset(150 * u, 126 * u))
        // Torso with a glowing chest light.
        box(60f, 108f, 80f, 104f, 20f, metal)
        box(72f, 124f, 56f, 40f, 10f, dark)
        drawCircle(Brand.Mint.copy(alpha = 0.35f + 0.5f * breathe), 12 * u, Offset(100 * u, 144 * u))
        drawCircle(Brand.Mint, 5 * u, Offset(100 * u, 144 * u))
        box(76f, 178f, 48f, 6f, 3f, dark); box(76f, 190f, 48f, 6f, 3f, dark)
        // Neck and head.
        box(90f, 94f, 20f, 18f, 5f, dark)
        box(52f, 52f, 8f, 26f, 4f, limb); box(140f, 52f, 8f, 26f, 4f, limb)
        box(58f, 22f, 84f, 76f, 26f, metal)
        // Visor and eyes.
        box(67f, 40f, 66f, 42f, 18f, dark)
        for (cx in listOf(85f, 115f)) {
            drawCircle(
                Brush.radialGradient(listOf(Brand.Cyan.copy(alpha = 0.55f * breathe), Color.Transparent), Offset(cx * u, 61 * u), 17 * u),
                radius = 17 * u, center = Offset(cx * u, 61 * u),
            )
            drawCircle(Brand.Cyan.copy(alpha = 0.55f + 0.45f * breathe), 7 * u, Offset(cx * u, 61 * u))
        }
        // Camera on the forehead.
        drawCircle(Color(0xFF05070F), 5 * u, Offset(100 * u, 31 * u)); drawCircle(Brand.Violet, 2.2f * u, Offset(100 * u, 31 * u))
    }
}
