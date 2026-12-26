package ai.saarthi.action

import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.SocketPolicy
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

class ActionBackendLinkTest {
    private val server = MockWebServer()
    private val heard = LinkedBlockingQueue<String>()
    private val link by lazy {
        ActionBackendLink(server.url("/").toString(), "token", { heard += it.getString("type") }, { heard += "failed:$it" }, againAfterMs = 1)
    }

    @After
    fun tearDown() {
        link.close()
        server.shutdown()
    }

    private fun next() = heard.poll(5, TimeUnit.SECONDS)

    private fun opened() {
        server.enqueue(MockResponse().setBody("""{"session_id":"sess_1"}"""))
        link.open("en-IN")
        server.takeRequest(5, TimeUnit.SECONDS)
    }

    private fun broken() = MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST)

    @Test
    fun `a broken connection is tried once more with the same message`() {
        opened()
        server.enqueue(broken())
        server.enqueue(MockResponse().setBody("""{"messages":[{"type":"action_done"}]}"""))
        link.send(JSONObject().put("seq", 7))
        assertEquals("action_done", next())
        val sent = List(2) { server.takeRequest(5, TimeUnit.SECONDS)!!.body.readUtf8() }
        assertEquals(sent[0], sent[1])
        assertNull("nothing else is told", heard.poll(100, TimeUnit.MILLISECONDS))
    }

    @Test
    fun `a break of several tries is survived and told before the answer`() {
        val restoring = ActionBackendLink(
            server.url("/").toString(), "token", { heard += it.getString("type") }, { heard += "failed:$it" },
            againAfterMs = 1, onRestored = { heard += "restored" },
        )
        server.enqueue(MockResponse().setBody("""{"session_id":"sess_1"}"""))
        restoring.open("en-IN")
        repeat(3) { server.enqueue(broken()) }
        repeat(2) { server.enqueue(MockResponse().setBody("""{"messages":[{"type":"action_step"}]}""")) }
        restoring.send(JSONObject().put("seq", 7))
        assertEquals("restored", next())
        assertEquals("action_step", next())
        restoring.send(JSONObject().put("seq", 8))
        assertEquals("an unbroken answer needs no new look", "action_step", next())
        restoring.close()
    }

    @Test
    fun `a refusal of the server is not repeated`() {
        opened()
        server.enqueue(MockResponse().setResponseCode(409))
        link.send(JSONObject().put("seq", 7))
        assertEquals("failed:network", next())
        assertEquals(2, server.requestCount)
    }

    @Test
    fun `a connection that stays broken is reported once`() {
        opened()
        repeat(4) { server.enqueue(broken()) }
        link.send(JSONObject().put("seq", 7))
        assertEquals("failed:network", next())
        assertNull(heard.poll(100, TimeUnit.MILLISECONDS))
    }
}
