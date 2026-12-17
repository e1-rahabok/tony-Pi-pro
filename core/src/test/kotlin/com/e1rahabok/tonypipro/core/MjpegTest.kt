package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import java.io.ByteArrayInputStream

class MjpegTest {
    private fun jpeg(size: Int, fill: Int): ByteArray {
        // Body bytes avoid 0xFF so they cannot form a marker.
        val body = ByteArray(size) { fill.toByte() }
        return byteArrayOf(0xFF.toByte(), 0xD8.toByte()) + body + byteArrayOf(0xFF.toByte(), 0xD9.toByte())
    }

    private fun part(j: ByteArray) =
        ("--boundarydonotcross\r\nContent-Type: image/jpeg\r\nContent-Length: ${j.size}\r\n\r\n").toByteArray() + j + "\r\n".toByteArray()

    @Test
    fun splitsFramesAcrossArbitraryChunks() {
        val a = jpeg(100, 1)
        val b = jpeg(5000, 2)
        val stream = part(a) + part(b)
        val splitter = JpegFrameSplitter()
        val frames = mutableListOf<ByteArray>()
        var i = 0
        while (i < stream.size) {
            val n = minOf(7, stream.size - i)
            frames += splitter.feed(stream, i, n)
            i += n
        }
        assertEquals(2, frames.size)
        assertArrayEquals(a, frames[0])
        assertArrayEquals(b, frames[1])
    }

    @Test
    fun readFromStopsWhenAskedAndAtEnd() {
        val stream = part(jpeg(50, 3)) + part(jpeg(60, 4))
        val got = mutableListOf<ByteArray>()
        MjpegReader.readFrom(ByteArrayInputStream(stream), { true }) { got += it }
        assertEquals(2, got.size)

        val got2 = mutableListOf<ByteArray>()
        MjpegReader.readFrom(ByteArrayInputStream(stream), { got2.isEmpty() }) { got2 += it }
        assertEquals(1, got2.size)
    }

    @Test
    fun noFrameOn503() {
        val server = com.sun.net.httpserver.HttpServer.create(java.net.InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { ex ->
            val msg = "No frame available".toByteArray()
            ex.sendResponseHeaders(503, msg.size.toLong())
            ex.responseBody.use { it.write(msg) }
        }
        server.start()
        try {
            assertThrows(NoFrameAvailableException::class.java) {
                MjpegReader.readFrames("127.0.0.1", server.address.port) {}
            }
        } finally {
            server.stop(0)
        }
    }
}
