package com.e1rahabok.tonypipro.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/** The palette: deep navy with electric cyan, violet and magenta. Dark only, as decided by the owner. */
object Brand {
    val Ink = Color(0xFF05070F)
    val Navy = Color(0xFF0C1233)
    val Cyan = Color(0xFF22D3EE)
    val Violet = Color(0xFF8B5CF6)
    val Magenta = Color(0xFFF472B6)
    val Mint = Color(0xFF34D399)
    val Amber = Color(0xFFFBBF24)
    val Coral = Color(0xFFFF4D6D)
    val Muted = Color(0xFF9AA6C7)
    val GlassHi = Color(0x26FFFFFF)
    val GlassLo = Color(0x0AFFFFFF)

    /** The signature gradient used on the wordmark, primary buttons and highlights. */
    val Signature: Brush get() = Brush.linearGradient(listOf(Cyan, Violet, Magenta))
}

val StopRed = Brand.Coral
val WarnAmber = Brand.Amber
val GoodGreen = Brand.Mint

private val Colors = darkColorScheme(
    primary = Brand.Cyan,
    onPrimary = Color(0xFF021019),
    secondary = Brand.Violet,
    tertiary = Brand.Magenta,
    background = Brand.Ink,
    onBackground = Color(0xFFEAF0FF),
    surface = Color(0xFF111833),
    onSurface = Color(0xFFEAF0FF),
    surfaceVariant = Color(0xFF1B2447),
    onSurfaceVariant = Brand.Muted,
    surfaceContainerHigh = Color(0xFF161F44),
    surfaceContainer = Color(0xFF131B3C),
    outline = Color(0x55FFFFFF),
    error = Brand.Coral,
)

private val Type = Typography().let { base ->
    base.copy(
        headlineMedium = base.headlineMedium.copy(fontWeight = FontWeight.Black, letterSpacing = (-0.5).sp),
        titleLarge = base.titleLarge.copy(fontWeight = FontWeight.Bold),
        titleMedium = base.titleMedium.copy(fontWeight = FontWeight.SemiBold),
        // Small caps-style section labels: "HEALTH", "GEMINI CHAT".
        titleSmall = base.titleSmall.copy(fontWeight = FontWeight.Bold, letterSpacing = 1.6.sp, fontSize = 11.sp, color = Brand.Cyan),
        labelMedium = base.labelMedium.copy(letterSpacing = 1.2.sp, fontWeight = FontWeight.SemiBold),
    )
}

@Composable
fun TonyPiTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Colors, typography = Type, content = content)
}
