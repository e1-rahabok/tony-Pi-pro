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
    fun sweepListsEveryOtherHostOfTheSubnet() {
        val hosts = Discovery.sweepHosts(byteArrayOf(192.toByte(), 168.toByte(), 1, 1), 24).map { it.hostAddress }
        assertEquals(253, hosts.size)
        assertFalse("192.168.1.1" in hosts)      // the phone itself
        assertFalse("192.168.1.0" in hosts)      // the network address
        assertFalse("192.168.1.255" in hosts)    // the broadcast address
        assertTrue("192.168.1.125" in hosts)
    }

    @Test
    fun sweepStaysInsideTheSmallerSubnetAndCapsBigOnes() {
        val small = Discovery.sweepHosts(byteArrayOf(192.toByte(), 168.toByte(), 1, 5), 28).map { it.hostAddress }
        assertEquals(13, small.size)             // 16 addresses, minus network, broadcast and the phone
        assertTrue(small.all { it.startsWith("192.168.1.") && it.substringAfterLast('.').toInt() in 1..14 })
        assertEquals(253, Discovery.sweepHosts(byteArrayOf(10, 0, 3, 9), 16).size)   // a /16 is swept as the /24 around the phone
        assertTrue(Discovery.sweepHosts(byteArrayOf(10, 0, 0, 1), 31).isEmpty())
        assertTrue(Discovery.sweepHosts(byteArrayOf(10, 0, 0, 1), 32).isEmpty())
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
