package com.e1rahabok.tonypipro.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.put
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicInteger

/** The network could not be reached, or the robot answered with something that is not JSON-RPC. */
class RobotIoException(message: String, cause: Throwable? = null) : IOException(message, cause)

/** The robot's reply: usually `[ok, data]` or `[ok, data, methodName]`, and a bare value for `echo`. */
data class RpcResult(val ok: Boolean, val data: JsonElement, val method: String?) {
    /** The error text when [ok] is false. */
    val errorText: String get() = (data as? JsonPrimitive)?.contentOrNull ?: data.toString()
}

/** Anything that can make a JSON-RPC call. The robot API is built on this, and tests fake it. */
fun interface RpcTransport {
    /** Blocking. Call from a background thread. Throws [RobotIoException] when the robot cannot be reached. */
    fun call(method: String, params: List<JsonElement>): RpcResult
}

/**
 * JSON-RPC 2.0 over HTTP to the robot (port 9030), with positional parameters.
 *
 * [open] opens the HTTP connection. On Android, pass a function that uses the Wi-Fi network's
 * `openConnection`, so the traffic stays on the robot's network.
 */
class JsonRpcClient(
    private val host: String,
    private val port: Int = DEFAULT_PORT,
    private val connectTimeoutMs: Int = 3000,
    private val readTimeoutMs: Int = 5000,
    private val open: (URL) -> HttpURLConnection = { it.openConnection() as HttpURLConnection },
) : RpcTransport {
    private val ids = AtomicInteger(1)

    override fun call(method: String, params: List<JsonElement>): RpcResult {
        val request = buildJsonObject {
            put("jsonrpc", "2.0")
            put("method", method)
            put("params", JsonArray(params))
            put("id", ids.getAndIncrement())
        }
        val body = request.toString().toByteArray(Charsets.UTF_8)
        val connection = try {
            open(java.net.URI.create("http://$host:$port/").toURL())
        } catch (e: IOException) {
            throw RobotIoException("Cannot open a connection to $host:$port", e)
        }
        try {
            connection.requestMethod = "POST"
            connection.connectTimeout = connectTimeoutMs
            connection.readTimeout = readTimeoutMs
            connection.doOutput = true
            connection.useCaches = false
            connection.setRequestProperty("Content-Type", "application/json")
            // A new connection per call. The robot's server closes each connection after replying,
            // and reusing a pooled one that it just closed made the next call fail.
            connection.setRequestProperty("Connection", "close")
            connection.setFixedLengthStreamingMode(body.size)
            connection.outputStream.use { it.write(body) }
            val code = connection.responseCode
            if (code != 200) throw RobotIoException("The robot answered HTTP $code")
            val text = connection.inputStream.use { it.readBytes() }.toString(Charsets.UTF_8)
            return parseResponse(text)
        } catch (e: RobotIoException) {
            throw e
        } catch (e: IOException) {
            throw RobotIoException("Cannot reach the robot at $host:$port (${e.javaClass.simpleName}: ${e.message})", e)
        } finally {
            connection.disconnect()
        }
    }

    companion object {
        const val DEFAULT_PORT = 9030
        private val json = Json { ignoreUnknownKeys = true }

        /** Parses a JSON-RPC response. See [RpcResult] for the shapes the robot uses. */
        fun parseResponse(text: String): RpcResult {
            val root = try {
                json.parseToJsonElement(text)
            } catch (e: Exception) {
                throw RobotIoException("The robot's reply is not JSON", e)
            }
            val obj = root as? JsonObject ?: throw RobotIoException("The robot's reply is not a JSON object")
            val error = obj["error"]
            if (error != null && error !is JsonNull) {
                return RpcResult(ok = false, data = error, method = null)
            }
            val raw = obj["result"] ?: throw RobotIoException("The robot's reply has no result")
            // Real replies seen: a bare value (echo), `[ok, data]`, and `[ok, data, methodName]`.
            val result = raw as? JsonArray ?: return RpcResult(ok = true, data = raw, method = null)
            val ok = (result.getOrNull(0) as? JsonPrimitive)?.booleanOrNull
                ?: throw RobotIoException("The robot's reply has no ok flag")
            val data = result.getOrNull(1) ?: JsonNull
            val method = (result.getOrNull(2) as? JsonPrimitive)?.contentOrNull
            return RpcResult(ok, data, method)
        }
    }
}
