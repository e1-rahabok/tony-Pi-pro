package com.e1rahabok.tonypipro

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF

/** The demo's camera picture: a drawn desk with a plant and a coffee cup, marked as a sample. No real room is shown. */
internal fun drawDemoPicture(): Bitmap {
    val bitmap = Bitmap.createBitmap(640, 480, Bitmap.Config.ARGB_8888)
    val c = Canvas(bitmap)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    fun box(color: Long, l: Float, t: Float, r: Float, b: Float, round: Float = 0f) {
        p.color = color.toInt()
        c.drawRoundRect(RectF(l, t, r, b), round, round, p)
    }
    fun oval(color: Long, l: Float, t: Float, r: Float, b: Float) {
        p.color = color.toInt()
        c.drawOval(RectF(l, t, r, b), p)
    }
    box(0xFF33406B, 0f, 0f, 640f, 480f)                       // wall
    box(0xFFDCE6F5, 60f, 50f, 270f, 230f, 6f)                 // window
    box(0xFF8FC1EA, 70f, 60f, 160f, 220f)
    box(0xFF8FC1EA, 170f, 60f, 260f, 220f)
    box(0xFF9A6B43, 0f, 340f, 640f, 480f)                     // desk
    box(0xFFB07F54, 0f, 340f, 640f, 352f)
    oval(0xFF3F9B5B, 330f, 150f, 400f, 290f)                  // plant
    oval(0xFF57B870, 375f, 120f, 440f, 290f)
    oval(0xFF3F9B5B, 415f, 160f, 485f, 290f)
    box(0xFFD9764A, 360f, 280f, 455f, 375f, 10f)
    p.style = Paint.Style.STROKE
    p.strokeWidth = 12f
    p.color = 0xFFF2F2F2.toInt()
    c.drawOval(RectF(575f, 265f, 620f, 335f), p)              // the cup's handle
    p.style = Paint.Style.FILL
    box(0xFFF2F2F2, 510f, 210f, 590f, 390f, 14f)              // a very tall cup
    oval(0xFF5B3A22, 518f, 214f, 582f, 236f)
    p.color = 0xCCFFFFFF.toInt()
    p.textSize = 26f
    c.drawText("Sample picture", 24f, 456f, p)
    return bitmap
}
