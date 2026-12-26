package com.e1rahabok.tonypipro

import java.io.File

/**
 * A saved copy of the last answer for each history request, so a chart still shows when E2 is not answering.
 * The copy is the robot's own JSON text. Its age is the file's time.
 */
class HistoryCache(private val dir: File) {
    private fun file(key: String) = File(dir, key.replace(Regex("[^A-Za-z0-9]+"), "_").take(120) + ".json")

    @Synchronized
    fun put(key: String, text: String) {
        runCatching {
            dir.mkdirs()
            val tmp = File(dir, "tmp.part")
            tmp.writeText(text)
            tmp.renameTo(file(key))
        }
    }

    /** The saved text and when it was saved (milliseconds), or null. */
    fun get(key: String): Pair<String, Long>? {
        val f = file(key)
        return if (f.exists()) runCatching { f.readText() to f.lastModified() }.getOrNull() else null
    }

    /** When the copy was saved (milliseconds), or null when there is none. */
    fun savedAt(key: String): Long? = file(key).lastModified().takeIf { it > 0 }

    fun clear() {
        runCatching { dir.listFiles()?.forEach { it.delete() } }
    }
}
