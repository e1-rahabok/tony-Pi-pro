package com.e1rahabok.tonypipro.core

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import kotlin.concurrent.thread

class DiscoveryTest {
    @Test
    fun parsesRealReply() {
        val r = Discovery.parseReply("TONYPIPRO_2.0:A1B2C3D4000000000000000000000000\n", "192.168.1.17")!!
        assertEquals("TONYPIPRO_2.0", r.name)
        assertEquals("A1B2C3D4", r.shortSerial)
        assertEquals("192.168.1.17", r.host)
    }

    @Test
    fun rejectsOtherReplies() {
        assertNull(Discovery.parseReply("", "h"))
        assertNull(Discovery.parseReply("hello", "h"))
        assertNull(Discovery.parseReply("OTHER:123", "h"))
        assertNull(Discovery.parseReply("TONYPIPRO_2.0:", "h"))
    }

    @Test
    fun scanFindsAFakeRobotOnLoopback() {
        val server = DatagramSocket(0, InetAddress.getByName("127.0.0.1"))
        server.soTimeout = 3000
        val t = thread {
            val buf = ByteArray(128)
            val p = DatagramPacket(buf, buf.size)
            server.receive(p)
            if (String(p.data, 0, p.length) == Discovery.REQUEST) {
                val reply = "TONYPIPRO_2.0:ABCDEF12000000000000000000000000\n".toByteArray()
                server.send(DatagramPacket(reply, reply.size, p.socketAddress))
            }
        }
        val found = Discovery.scan(listOf(InetAddress.getByName("127.0.0.1")), server.localPort, 1500)
        t.join()
        server.close()
        assertEquals(1, found.size)
        assertEquals("ABCDEF12", found[0].shortSerial)
    }
}
