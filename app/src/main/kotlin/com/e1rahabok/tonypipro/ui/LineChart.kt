package com.e1rahabok.tonypipro.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.e1rahabok.tonypipro.core.ChartMath
import com.e1rahabok.tonypipro.core.FriendlyTime
import com.e1rahabok.tonypipro.core.HistorySeries

/** A horizontal reference line on a chart, for example the 20 % shutdown line. */
data class ChartGuide(val value: Double, val label: String, val color: Color)

/** The colour of a chart note, by kind. Kinds not listed are not drawn. */
private fun markerColor(kind: String): Color? = when (kind) {
    "volts" -> Brand.Cyan
    "charged" -> GoodGreen
    "wifi" -> StopRed
    "getup" -> WarnAmber
    else -> null
}

/**
 * A line chart on a glass card. The title and the latest value are in the header. Touch or drag on the chart to read a value and its time.
 * A gap in the readings (the robot was off) is a gap in the line. [markerKinds] chooses which notes are drawn as vertical lines.
 */
@Composable
fun LineChart(
    title: String,
    unit: String,
    series: HistorySeries?,
    color: Color,
    modifier: Modifier = Modifier,
    fixed: Pair<Double, Double>? = null,
    guides: List<ChartGuide> = emptyList(),
    markerKinds: Set<String> = emptySet(),
    format: (Double) -> String = { "%.0f".format(it) },
    estimate: Boolean = false,
) {
    var touchT by remember { mutableStateOf<Double?>(null) }
    val measurer = rememberTextMeasurer()
    val label = TextStyle(color = Brand.Muted, fontSize = 10.sp)
    val points = series?.points.orEmpty()
    val selected = touchT?.let { t -> ChartMath.nearest(points, t)?.let { points[it] } }
    val shown = selected ?: points.lastOrNull()
    val prefix = if (estimate) "~" else ""

    GlassCard(modifier, accent = color) {
        Column(Modifier.fillMaxSize().padding(horizontal = 12.dp, vertical = 10.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Text(title.uppercase(), fontSize = 10.sp, letterSpacing = 1.4.sp, color = Brand.Muted, fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)
                if (shown != null) {
                    val whenText = if (selected != null) "  " + axisTime((shown.t * 1000).toLong(), series?.range.orEmpty()) else ""
                    Text("$prefix${format(shown.v)} $unit$whenText", color = color, fontSize = 13.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold)
                }
            }
            Box(Modifier.fillMaxWidth().weight(1f).padding(top = 6.dp)) {
                if (series == null) {
                    Text("Loading…", Modifier.align(Alignment.Center), color = Brand.Muted, fontSize = 12.sp)
                } else if (points.isEmpty()) {
                    Text("No readings in this range yet.", Modifier.align(Alignment.Center), color = Brand.Muted, fontSize = 12.sp)
                } else {
                    Canvas(
                        Modifier.fillMaxSize()
                            .pointerInput(series) {
                                detectTapGestures(onPress = { o -> touchT = timeAt(o.x, size.width.toFloat(), series, 34.dp.toPx()); tryAwaitRelease(); touchT = null })
                            }
                            .pointerInput(series) {
                                detectDragGestures(
                                    onDragStart = { o -> touchT = timeAt(o.x, size.width.toFloat(), series, 34.dp.toPx()) },
                                    onDrag = { change, _ -> touchT = timeAt(change.position.x, size.width.toFloat(), series, 34.dp.toPx()) },
                                    onDragEnd = { touchT = null },
                                    onDragCancel = { touchT = null },
                                )
                            },
                    ) {
                        val left = 34.dp.toPx()
                        val bottom = 14.dp.toPx()
                        val top = 4.dp.toPx()
                        val w = size.width - left - 4.dp.toPx()
                        val h = size.height - bottom - top
                        val span = (series.until - series.since).coerceAtLeast(1.0)
                        val (lo, hi) = fixed ?: ChartMath.bounds(series.lowest ?: 0.0, series.highest ?: 1.0, guides.map { it.value })
                        fun x(t: Double) = left + (((t - series.since) / span).coerceIn(0.0, 1.0) * w).toFloat()
                        fun y(v: Double) = top + (h - ((v - lo) / (hi - lo)).coerceIn(0.0, 1.0) * h).toFloat()

                        // grid and value labels
                        for (i in 0..2) {
                            val v = lo + (hi - lo) * i / 2.0
                            val yy = y(v)
                            drawLine(Color(0x1FFFFFFF), Offset(left, yy), Offset(left + w, yy), 1.dp.toPx())
                            val t = measurer.measure(format(v), label)
                            drawText(t, topLeft = Offset(left - 4.dp.toPx() - t.size.width, yy - t.size.height / 2f))
                        }
                        // guide lines (dashed)
                        for (g in guides) {
                            if (g.value < lo || g.value > hi) continue
                            val yy = y(g.value)
                            drawLine(g.color.copy(alpha = 0.7f), Offset(left, yy), Offset(left + w, yy), 1.2.dp.toPx(),
                                pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f)))
                            val t = measurer.measure(g.label, label.copy(color = g.color))
                            drawText(t, topLeft = Offset(left + w - t.size.width - 2.dp.toPx(), yy - t.size.height - 1.dp.toPx()))
                        }
                        // time labels
                        val t0 = measurer.measure(axisTime((series.since * 1000).toLong(), series.range), label)
                        val t1 = measurer.measure(axisTime((series.until * 1000).toLong(), series.range), label)
                        drawText(t0, topLeft = Offset(left, size.height - t0.size.height))
                        drawText(t1, topLeft = Offset(left + w - t1.size.width, size.height - t1.size.height))
                        // notes
                        for (m in series.markers) {
                            val c = markerColor(m.kind)
                            if (c == null || m.kind !in markerKinds || m.at < series.since) continue
                            drawLine(c.copy(alpha = 0.75f), Offset(x(m.at), top), Offset(x(m.at), top + h), 1.2.dp.toPx(),
                                pathEffect = PathEffect.dashPathEffect(floatArrayOf(4f, 6f)))
                            drawCircle(c, 3.dp.toPx(), Offset(x(m.at), top + 3.dp.toPx()))
                        }
                        // the line, one run at a time, so a gap stays a gap
                        for (run in ChartMath.runs(points, ChartMath.gapSeconds(points))) {
                            if (run.size == 1) {
                                drawCircle(color, 2.5.dp.toPx(), Offset(x(run[0].t), y(run[0].v)))
                                continue
                            }
                            val line = Path().apply { moveTo(x(run[0].t), y(run[0].v)); for (p in run.drop(1)) lineTo(x(p.t), y(p.v)) }
                            val fill = Path().apply {
                                addPath(line); lineTo(x(run.last().t), top + h); lineTo(x(run.first().t), top + h); close()
                            }
                            drawPath(fill, Brush.verticalGradient(listOf(color.copy(alpha = 0.28f), Color.Transparent), top, top + h))
                            drawPath(line, color, style = Stroke(2.2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                        }
                        // the latest or touched point
                        shown?.let {
                            if (selected != null) drawLine(Color(0x66FFFFFF), Offset(x(it.t), top), Offset(x(it.t), top + h), 1.dp.toPx())
                            drawCircle(Color.Black.copy(alpha = 0.5f), 5.5.dp.toPx(), Offset(x(it.t), y(it.v)))
                            drawCircle(color, 4.dp.toPx(), Offset(x(it.t), y(it.v)))
                        }
                    }
                }
            }
        }
    }
}

/** The time under a touch at horizontal position [px], on the chart's own time axis. */
private fun timeAt(px: Float, width: Float, series: HistorySeries, leftPx: Float): Double {
    val w = (width - leftPx - 4f).coerceAtLeast(1f)
    val f = ((px - leftPx) / w).toDouble().coerceIn(0.0, 1.0)
    return series.since + f * (series.until - series.since)
}

/** Time words for a chart's axis: a clock time for a day or less, a date for longer. */
fun axisTime(ms: Long, range: String): String =
    if (range == "7d" || range == "30d") FriendlyTime.dayMonth(ms) else FriendlyTime.clockTime(ms)
