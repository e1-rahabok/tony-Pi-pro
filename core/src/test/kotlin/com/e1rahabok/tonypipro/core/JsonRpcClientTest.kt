package com.e1rahabok.tonypipro.core

import com.sun.net.httpserver.HttpServer
import kotlinx.serialization.json.JsonPrimitive
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import java.net.InetSocketAddress

class JsonRpcClientTest {
    private lateinit var server: HttpServer
    private val received = mutableListOf<String>()
    private var reply = """{"jsonrpc":"2.0","result":[true,"hi","echo"],"id":1}"""
    private var status = 200

    @BeforeEach
    fun up() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { ex ->
            received += ex.requestBody.readBytes().toString(Charsets.UTF_8)
            val bytes = reply.toByteArray()
            ex.sendResponseHeaders(status, bytes.size.toLong())
            ex.responseBody.use { it.write(bytes) }
        }
        server.start()
    }

    @AfterEach
    fun down() = server.stop(0)

    private fun client() = JsonRpcClient("127.0.0.1", server.address.port)

    @Test
    fun sendsPositionalParamsAndParsesTuple() {
        val r = client().call("echo", listOf(JsonPrimitive("hi")))
        assertTrue(r.ok)
        assertEquals("echo", r.method)
        assertEquals("hi", (r.data as JsonPrimitive).content)
        assertTrue(received[0].contains("\"method\":\"echo\""))
        assertTrue(received[0].contains("\"params\":[\"hi\"]"))
    }

    @Test
    fun acceptsTheShapesTheRealRobotUses() {
        val bare = JsonRpcClient.parseResponse("""{"jsonrpc":"2.0","result":"ping","id":1}""")
        assertTrue(bare.ok)
        assertEquals("ping", (bare.data as JsonPrimitive).content)
        val two = JsonRpcClient.parseResponse("""{"jsonrpc":"2.0","result":[true,[13]],"id":1}""")
        assertTrue(two.ok)
        assertNull(two.method)
    }

    @Test
    fun failureTupleIsNotOk() {
        reply = """{"jsonrpc":"2.0","result":[false,"bad thing","LoadFunc"],"id":1}"""
        val r = client().call("LoadFunc", listOf(JsonPrimitive(13)))
        assertFalse(r.ok)
        assertEquals("bad thing", r.errorText)
    }

    @Test
    fun httpErrorAndGarbageAreIoErrors() {
        status = 500
        assertThrows(RobotIoException::class.java) { client().call("echo", emptyList()) }
        status = 200
        reply = "not json"
        assertThrows(RobotIoException::class.java) { client().call("echo", emptyList()) }
    }

    @Test
    fun unreachableHostIsAnIoError() {
        val port = server.address.port
        server.stop(0)
        assertThrows(RobotIoException::class.java) { JsonRpcClient("127.0.0.1", port).call("echo", emptyList()) }
    }

    @Test
    fun apiSendsTheExactStopArgumentAndConfirmWord() {
        val api = RpcRobotApi(client())
        reply = """{"jsonrpc":"2.0","result":[true,null,"x"],"id":1}"""
        api.stopActionGroup()
        api.shutdown()
        assertTrue(received[0].contains("\"params\":[\"stopActionGroup\"]"))
        assertTrue(received[1].contains("\"params\":[\"CONFIRM\"]"))
    }

    @Test
    fun batteryParsing() {
        assertEquals(12.6, RpcRobotApi.parseVolts(JsonPrimitive(38372))!!, 0.05)
        assertEquals(11.0, RpcRobotApi.parseVolts(JsonPrimitive(33495))!!, 0.05)
        assertEquals(11.9, RpcRobotApi.parseVolts(JsonPrimitive(11.9)))
        assertNull(RpcRobotApi.parseVolts(JsonPrimitive("n/a")))
        assertNull(RpcRobotApi.parseVolts(JsonPrimitive(0)))
        assertNull(RpcRobotApi.parseVolts(JsonPrimitive(90000)))
    }
}
