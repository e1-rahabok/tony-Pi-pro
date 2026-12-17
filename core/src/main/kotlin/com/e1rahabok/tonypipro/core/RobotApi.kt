package com.e1rahabok.tonypipro.core

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull

/** The robot understood the call and said no (`ok` was false). */
class RobotRefusedException(val method: String, message: String) : Exception("$method: $message")

/** The AI modes the app offers, in the owner's priority order. */
enum class AiMode(val id: Int, val title: String, val movesRobot: Boolean, val blurb: String) {
    CHAT(13, "Chat", false, "Talk to the robot"),
    SCENE(17, "Scene description", false, "Describe what the camera sees"),
    ACTION(14, "Action", true, "The robot performs spoken actions"),
    TRACKING(16, "Tracking", true, "Follow a target with the camera");
}

/**
 * What the app can ask of the robot. There is deliberately no `RunAction`: the app never starts
 * an action by itself, and it can never loop one forever.
 */
interface RobotApi {
    fun echo(text: String = "hello"): Boolean
    fun loadFunc(id: Int)
    fun startFunc()
    fun stopFunc()
    fun unloadFunc()
    fun heartbeat()
    fun stopActionGroup()

    /** Battery voltage in volts, or null when the robot has no reading (or no such method yet). */
    fun getBatteryVolts(): Double?
    fun shutdown()
    fun reboot()
}

class RpcRobotApi(private val rpc: RpcTransport) : RobotApi {
    private fun invoke(method: String, vararg params: JsonElement): RpcResult = rpc.call(method, params.toList())

    private fun invokeOk(method: String, vararg params: JsonElement) {
        val r = invoke(method, *params)
        if (!r.ok) throw RobotRefusedException(method, r.errorText)
    }

    override fun echo(text: String): Boolean {
        val r = invoke("echo", JsonPrimitive(text))
        return r.ok
    }

    override fun loadFunc(id: Int) = invokeOk("LoadFunc", JsonPrimitive(id))
    override fun startFunc() = invokeOk("StartFunc")
    override fun stopFunc() = invokeOk("StopFunc")
    override fun unloadFunc() = invokeOk("UnloadFunc")
    override fun heartbeat() = invokeOk("Heartbeat")
    override fun stopActionGroup() = invokeOk("StopActionGroup", JsonPrimitive("stopActionGroup"))

    override fun getBatteryVolts(): Double? {
        val r = invoke("GetBattery")
        if (!r.ok) return null
        return parseVolts(r.data)
    }

    override fun shutdown() = invokeOk("Shutdown", JsonPrimitive("CONFIRM"))
    override fun reboot() = invokeOk("Reboot", JsonPrimitive("CONFIRM"))

    companion object {
        /**
         * Raw board units per volt. The board's 16-bit battery number is not millivolts: it read
         * 38372 while the display on the robot's back showed 12.6 V, so 38372 / 12.6 = 3045. One
         * calibration point at a full pack, accurate to about 0.4 percent. Re-check at a lower charge.
         * See docs/issues.md, B1.
         */
        const val RAW_PER_VOLT = 3045.0

        /** The robot's number (raw board units) or a value already in volts, converted to volts. */
        fun parseVolts(data: JsonElement): Double? {
            val n = (data as? JsonPrimitive)?.doubleOrNull ?: return null
            if (n <= 0.0) return null
            val volts = if (n > 100.0) n / RAW_PER_VOLT else n
            // A 3S pack reads 9 to 12.6 V. Anything far outside means something is wrong, so show
            // "n/a" rather than a false percentage.
            return if (volts in 5.0..16.0) volts else null
        }
    }
}
