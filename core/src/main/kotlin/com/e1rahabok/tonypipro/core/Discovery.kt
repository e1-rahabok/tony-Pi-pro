package com.e1rahabok.tonypipro.core

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.SocketTimeoutException

/** A robot found by discovery or typed in by hand. */
data class RobotInfo(
    val host: String,
    /** The model name from the discovery reply, for example `TONYPIPRO_2.0`. Null for a typed-in address. */
    val name: String? = null,
    /** The 32-character serial from the discovery reply. Null for a typed-in address. */
    val serial: String? = null,
) {
    /** The first 8 characters of the serial, which is what the robot's own hotspot name uses. */
    val shortSerial: String? get() = serial?.take(8)
}

object Discovery {
    const val PORT = 9027
    const val REQUEST = "LOBOT_NET_DISCOVER"

    /** Parses `TONYPIPRO_2.0:<serial>`; returns null for anything else. */
    fun parseReply(text: String, host: String): RobotInfo? {
        val trimmed = text.trim()
        val i = trimmed.indexOf(':')
        if (i <= 0 || i == trimmed.length - 1) return null
        val name = trimmed.substring(0, i)
        val serial = trimmed.substring(i + 1)
        if (!name.startsWith("TONYPI", ignoreCase = true)) return null
        return RobotInfo(host = host, name = name, serial = serial)
    }

    /**
     * Every host address in the subnet around [address] (at most a /24, so at most 254 hosts), without the phone's own address
     * and without the network and broadcast addresses. A broadcast into a phone hotspot can be dropped; a direct message to each
     * address is not. Empty for a subnet too small to hold a robot (/31, /32).
     */
    fun sweepHosts(address: ByteArray, prefixLength: Int): List<InetAddress> {
        if (address.size != 4 || prefixLength > 30) return emptyList()
        val prefix = prefixLength.coerceAtLeast(24)
        var own = 0
        for (b in address) own = (own shl 8) or (b.toInt() and 0xFF)
        val base = own and (-1 shl (32 - prefix))
        val size = 1 shl (32 - prefix)
        val out = ArrayList<InetAddress>(size - 2)
        for (i in 1 until size - 1) {
            val ip = base + i
            if (ip == own) continue
            out += InetAddress.getByAddress(
                byteArrayOf((ip ushr 24).toByte(), (ip ushr 16).toByte(), (ip ushr 8).toByte(), ip.toByte()),
            )
        }
        return out
    }

    /**
     * Broadcasts the discovery request and collects replies until [timeoutMs] has passed.
     *
     * [targets] are the addresses to send to; pass the Wi-Fi subnet's broadcast address plus
     * 255.255.255.255. [configure] lets the caller bind the socket to a particular network.
     */
    fun scan(
        targets: List<InetAddress> = listOf(InetAddress.getByName("255.255.255.255")),
        port: Int = PORT,
        timeoutMs: Int = 2500,
        configure: (DatagramSocket) -> Unit = {},
    ): List<RobotInfo> {
        val found = LinkedHashMap<String, RobotInfo>()
        DatagramSocket().use { socket ->
            configure(socket)
            socket.broadcast = true
            socket.soTimeout = 300
            val payload = REQUEST.toByteArray()
            val deadline = System.currentTimeMillis() + timeoutMs
            var lastSend = 0L
            val buf = ByteArray(512)
            while (System.currentTimeMillis() < deadline) {
                val now = System.currentTimeMillis()
                // Send again every second: UDP broadcast can be dropped by Wi-Fi.
                if (now - lastSend >= 1000) {
                    for (t in targets) {
                        try {
                            socket.send(DatagramPacket(payload, payload.size, t, port))
                        } catch (_: java.io.IOException) {
                            // One unreachable target must not stop the others.
                        }
                    }
                    lastSend = now
                }
                try {
                    val packet = DatagramPacket(buf, buf.size)
                    socket.receive(packet)
                    val host = packet.address.hostAddress ?: continue
                    val info = parseReply(String(packet.data, 0, packet.length, Charsets.UTF_8), host)
                    if (info != null) found[host] = info
                } catch (_: SocketTimeoutException) {
                    // Keep waiting until the deadline.
                }
            }
        }
        return found.values.toList()
    }
}
