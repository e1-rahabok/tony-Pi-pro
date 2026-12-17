package com.e1rahabok.tonypipro.core

import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL

/** The video server has no frame ready (HTTP 503), for example before any mode has run. */
class NoFrameAvailableException : IOException("No frame available")

/**
 * Cuts a stream of bytes into JPEG frames by finding the start (FF D8) and end (FF D9) markers.
 * The multipart boundary text between frames is ignored.
 */
class JpegFrameSplitter(private val maxFrameBytes: Int = 4 * 1024 * 1024) {
    private var buf = ByteArray(64 * 1024)
    private var len = 0
    private var inFrame = false
    private var prev = -1

    /** Feeds bytes and returns every frame that completed. */
    fun feed(data: ByteArray, offset: Int = 0, count: Int = data.size - offset): List<ByteArray> {
        var out: MutableList<ByteArray>? = null
        for (i in offset until offset + count) {
            val b = data[i].toInt() and 0xFF
            if (!inFrame) {
                if (prev == 0xFF && b == 0xD8) {
                    inFrame = true
                    len = 0
                    append(0xFF)
                    append(0xD8)
                }
            } else {
                append(b)
                if (prev == 0xFF && b == 0xD9) {
                    if (out == null) out = mutableListOf()
                    out.add(buf.copyOf(len))
                    inFrame = false
                    len = 0
                    prev = -1
                    continue
                }
                if (len >= maxFrameBytes) {
                    // A runaway frame: drop it and look for the next start marker.
                    inFrame = false
                    len = 0
                }
            }
            prev = b
        }
        return out ?: emptyList()
    }

    private fun append(b: Int) {
        if (len == buf.size) buf = buf.copyOf(buf.size * 2)
        buf[len++] = b.toByte()
    }
}

object MjpegReader {
    const val DEFAULT_PORT = 8080

    /**
     * Opens the stream and calls [onFrame] for each JPEG until [shouldContinue] returns false
     * or the stream ends. Blocking: run on a background thread. Close by interrupting or by
     * returning false (checked once per read, so at most one read timeout late).
     *
     * Throws [NoFrameAvailableException] on HTTP 503 and [RobotIoException] on other failures.
     */
    fun readFrames(
        host: String,
        port: Int = DEFAULT_PORT,
        path: String = "/?action=stream",
        open: (URL) -> HttpURLConnection = { it.openConnection() as HttpURLConnection },
        shouldContinue: () -> Boolean = { true },
        onFrame: (ByteArray) -> Unit,
    ) {
        val connection = try {
            open(java.net.URI.create("http://$host:$port$path").toURL())
        } catch (e: IOException) {
            throw RobotIoException("Cannot open the video connection", e)
        }
        try {
            connection.setRequestProperty("Connection", "close")
            connection.connectTimeout = 3000
            connection.readTimeout = 4000
            when (val code = connection.responseCode) {
                200 -> {}
                503 -> throw NoFrameAvailableException()
                else -> throw RobotIoException("The video server answered HTTP $code")
            }
            readFrom(connection.inputStream, shouldContinue, onFrame)
        } catch (e: NoFrameAvailableException) {
            throw e
        } catch (e: RobotIoException) {
            throw e
        } catch (e: IOException) {
            throw RobotIoException("The video stream broke (${e.javaClass.simpleName})", e)
        } finally {
            connection.disconnect()
        }
    }

    /** Reads frames from any stream. Split out so it can be tested without a network. */
    fun readFrom(stream: InputStream, shouldContinue: () -> Boolean, onFrame: (ByteArray) -> Unit) {
        val splitter = JpegFrameSplitter()
        val chunk = ByteArray(16 * 1024)
        stream.use {
            while (shouldContinue()) {
                val n = it.read(chunk)
                if (n < 0) return
                for (frame in splitter.feed(chunk, 0, n)) {
                    if (!shouldContinue()) return
                    onFrame(frame)
                }
            }
        }
    }
}
