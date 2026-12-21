package com.e1rahabok.tonypipro

import android.content.Context
import android.net.ConnectivityManager
import android.net.LinkProperties
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import com.e1rahabok.tonypipro.core.Discovery
import java.net.DatagramSocket
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.URL

/**
 * Keeps the app's robot traffic on the Wi-Fi network, even when Honor's smart network switching
 * would prefer mobile data. Loopback addresses (used with `adb reverse` for testing) are left alone.
 */
class NetworkBinder(context: Context) {
    private val cm = context.getSystemService(ConnectivityManager::class.java)

    @Volatile private var wifi: Network? = null
    @Volatile private var props: LinkProperties? = null

    init {
        val request = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .build()
        cm.registerNetworkCallback(request, object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                wifi = network
            }

            override fun onLinkPropertiesChanged(network: Network, linkProperties: LinkProperties) {
                wifi = network
                props = linkProperties
            }

            override fun onLost(network: Network) {
                if (wifi == network) {
                    wifi = null
                    props = null
                }
            }
        })
    }

    val hasWifi: Boolean get() = wifi != null

    /** Opens an HTTP connection on the Wi-Fi network (or the default one for loopback). */
    fun open(url: URL): HttpURLConnection {
        val net = wifi
        val loopback = url.host == "localhost" || url.host.startsWith("127.")
        val connection = if (net != null && !loopback) net.openConnection(url) else url.openConnection()
        return connection as HttpURLConnection
    }

    /** Binds a UDP socket to the Wi-Fi network. */
    fun bind(socket: DatagramSocket) {
        wifi?.bindSocket(socket)
    }

    /** The Wi-Fi subnet's broadcast address (for example 192.168.1.255), plus the general one. */
    fun broadcastTargets(): List<InetAddress> {
        val targets = LinkedHashSet<InetAddress>()
        props?.linkAddresses?.forEach { la ->
            val addr = la.address
            if (addr is Inet4Address && la.prefixLength in 1..30) {
                val bytes = addr.address
                val mask = (-1 shl (32 - la.prefixLength))
                var ip = 0
                for (b in bytes) ip = (ip shl 8) or (b.toInt() and 0xFF)
                val broadcast = ip or mask.inv()
                targets += InetAddress.getByAddress(
                    byteArrayOf(
                        (broadcast ushr 24).toByte(), (broadcast ushr 16).toByte(),
                        (broadcast ushr 8).toByte(), broadcast.toByte(),
                    ),
                )
            }
        }
        // When this phone IS the hotspot, that network is not a "Wi-Fi network" to Android, so ask the interfaces too.
        targets += localBroadcasts()
        targets += InetAddress.getByName("255.255.255.255")
        return targets.toList()
    }

    /**
     * A direct message address for every other host of the subnet. The second pass of a search uses it, because a broadcast
     * into a phone hotspot is often dropped and a direct message is not. On a Wi-Fi network it covers that network; when this
     * phone is the hotspot (no Wi-Fi network to Android) it covers the phone's own private networks, but not the mobile data one.
     */
    fun sweepTargets(): List<InetAddress> {
        val out = LinkedHashSet<InetAddress>()
        if (wifi != null) {
            props?.linkAddresses?.forEach { la ->
                val a = la.address
                if (a is Inet4Address) out += Discovery.sweepHosts(a.address, la.prefixLength)
            }
        } else {
            runCatching {
                NetworkInterface.getNetworkInterfaces().toList()
                    .filter { it.isUp && !it.isLoopback && MOBILE_PREFIXES.none { p -> it.name.startsWith(p) } }
                    .flatMap { it.interfaceAddresses }
                    .filter { it.address is Inet4Address && it.address.isSiteLocalAddress }
                    .forEach { out += Discovery.sweepHosts(it.address.address, it.networkPrefixLength.toInt()) }
            }
        }
        return out.take(1000)
    }

    /** Broadcast addresses of every private IPv4 network this phone is on, its own hotspot included. */
    private fun localBroadcasts(): List<InetAddress> = runCatching {
        NetworkInterface.getNetworkInterfaces().toList()
            .filter { it.isUp && !it.isLoopback }
            .flatMap { it.interfaceAddresses }
            .filter { it.address is Inet4Address && it.address.isSiteLocalAddress }
            .mapNotNull { it.broadcast }
    }.getOrDefault(emptyList())

    private companion object {
        /** Mobile data, tunnels and the like: never a place where the robot is. */
        val MOBILE_PREFIXES = listOf("rmnet", "ccmni", "v4-", "tun", "dummy", "ppp", "clat")
    }
}
