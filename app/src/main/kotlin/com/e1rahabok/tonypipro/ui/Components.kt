package com.e1rahabok.tonypipro.ui

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** The backdrop behind every screen: navy to black, with a violet glow top-left and a cyan glow bottom-right. */
@Composable
fun AppBackground(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    Box(
        modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(Brand.Navy, Brand.Ink)))
            .drawBehind {
                val r1 = size.minDimension * 0.95f
                val c1 = Offset(size.width * 0.1f, size.height * 0.02f)
                drawCircle(Brush.radialGradient(listOf(Brand.Violet.copy(alpha = 0.38f), Color.Transparent), c1, r1), r1, c1)
                val r2 = size.minDimension * 0.85f
                val c2 = Offset(size.width * 0.98f, size.height * 0.98f)
                drawCircle(Brush.radialGradient(listOf(Brand.Cyan.copy(alpha = 0.24f), Color.Transparent), c2, r2), r2, c2)
            },
        content = content,
    )
}

/** A frosted-glass panel: a faint white wash, with a cyan-to-violet edge light. */
@Composable
fun GlassCard(
    modifier: Modifier = Modifier,
    accent: Color = Brand.Cyan,
    radius: Dp = 20.dp,
    tint: Color = Color.Transparent,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(radius)
    Column(
        modifier
            .clip(shape)
            .background(tint)
            .background(Brush.linearGradient(listOf(Brand.GlassHi, Brand.GlassLo)))
            .border(1.dp, Brush.linearGradient(listOf(accent.copy(alpha = 0.6f), Color(0x1AFFFFFF), Brand.Violet.copy(alpha = 0.4f))), shape),
        content = content,
    )
}

/** A small label with a status dot: "listening", "Wi-Fi strong", and so on. */
/** The words on screen for E2's state. They follow docs/glossary.md: "idle" is "waiting", "sleeping" is "asleep". */
fun stateWord(state: String): String = when (state) {
    "idle" -> "waiting"
    "sleeping" -> "asleep"
    else -> state
}

@Composable
fun Pill(text: String, color: Color, modifier: Modifier = Modifier, pulse: Boolean = false, dot: Boolean = true) {
    val shape = RoundedCornerShape(50)
    Row(
        modifier.clip(shape).background(color.copy(alpha = 0.14f)).border(1.dp, color.copy(alpha = 0.45f), shape)
            .padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (dot) {
            LiveDot(color, pulse)
            Spacer(Modifier.width(6.dp))
        }
        Text(text, color = color, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}

/** A dot with a soft halo. With [pulse] the halo breathes, which is the "alive" cue. */
@Composable
fun LiveDot(color: Color, pulse: Boolean = false, diameter: Dp = 8.dp) {
    val transition = rememberInfiniteTransition(label = "dot")
    val breathe by transition.animateFloat(0.25f, 1f, infiniteRepeatable(tween(900, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "halo")
    Box(
        Modifier.size(diameter).drawBehind {
            drawCircle(color.copy(alpha = 0.35f * (if (pulse) breathe else 1f)), radius = size.minDimension * 0.95f)
            drawCircle(color)
        },
    )
}

/** Text filled with the signature gradient, for the wordmark. */
@Composable
fun GradientText(text: String, fontSize: TextUnit, modifier: Modifier = Modifier, weight: FontWeight = FontWeight.Black, spacing: TextUnit = (-1).sp) {
    Text(
        text, modifier = modifier,
        style = TextStyle(brush = Brand.Signature, fontSize = fontSize, fontWeight = weight, letterSpacing = spacing),
    )
}

/** The primary action: a gradient pill with a coloured glow under it. */
@Composable
fun GlowButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    colors: List<Color> = listOf(Brand.Cyan, Brand.Violet),
    height: Dp = 46.dp,
    textColor: Color = Color(0xFF04101F),
    textSize: TextUnit = 15.sp,
) {
    val shape = RoundedCornerShape(50)
    val fill = if (enabled) Brush.horizontalGradient(colors) else Brush.horizontalGradient(listOf(Color(0xFF252E52), Color(0xFF252E52)))
    Box(
        modifier
            .height(height)
            .then(if (enabled) Modifier.shadow(14.dp, shape, ambientColor = colors.first(), spotColor = colors.last()) else Modifier)
            .clip(shape).background(fill).clickable(enabled = enabled, onClick = onClick).padding(horizontal = 22.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text, color = if (enabled) textColor else Color(0xFF6C7799), fontWeight = FontWeight.Bold, fontSize = textSize, maxLines = 1)
    }
}

/** A quiet secondary action: an outlined pill. */
@Composable
fun SoftButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, color: Color = Brand.Cyan, height: Dp = 36.dp, textSize: TextUnit = 13.sp, padding: Dp = 16.dp) {
    val shape = RoundedCornerShape(50)
    val c = if (enabled) color else Brand.Muted.copy(alpha = 0.5f)
    Box(
        modifier.height(height).clip(shape).background(c.copy(alpha = 0.10f)).border(1.dp, c.copy(alpha = 0.5f), shape)
            .clickable(enabled = enabled, onClick = onClick).padding(horizontal = padding),
        contentAlignment = Alignment.Center,
    ) { Text(text, color = c, fontWeight = FontWeight.Bold, fontSize = textSize, maxLines = 1) }
}

/**
 * The battery as a 270-degree ring that sweeps to its value, with a glow in the status colour.
 * [percent] null draws an empty ring (no reading).
 */
@Composable
fun BatteryGauge(percent: Int?, color: Color, centerText: String, modifier: Modifier = Modifier, sub: String? = null) {
    val target = (percent ?: 0).coerceIn(0, 100) / 100f
    val sweep by animateFloatAsState(target, tween(900, easing = FastOutSlowInEasing), label = "gauge")
    Box(modifier, contentAlignment = Alignment.Center) {
        Canvas(Modifier.fillMaxSize()) {
            val stroke = size.minDimension * 0.10f
            val pad = stroke * 0.5f + size.minDimension * 0.04f
            val arc = Size(size.minDimension - 2 * pad, size.minDimension - 2 * pad)
            val topLeft = Offset((size.width - arc.width) / 2f, (size.height - arc.height) / 2f)
            drawArc(Color(0x26FFFFFF), 135f, 270f, false, topLeft, arc, style = Stroke(stroke, cap = StrokeCap.Round))
            if (percent != null && sweep > 0.001f) {
                drawArc(color.copy(alpha = 0.22f), 135f, 270f * sweep, false, topLeft, arc, style = Stroke(stroke * 2.0f, cap = StrokeCap.Round))
                drawArc(color, 135f, 270f * sweep, false, topLeft, arc, style = Stroke(stroke, cap = StrokeCap.Round))
            }
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(centerText, color = color, fontWeight = FontWeight.Black, fontSize = 15.sp, maxLines = 1)
            if (sub != null) Text(sub, color = Brand.Muted, fontSize = 9.sp, maxLines = 1)
        }
    }
}
