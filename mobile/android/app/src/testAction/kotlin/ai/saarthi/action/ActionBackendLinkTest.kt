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
        ActionBackendLink(server.url("/").toString(), "token", { heard += it.getString("type") }, { heard += "failed:$it" })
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
    fun nextDecisionGetsAFreshConnectionWithoutRetrying() {
        opened()
        server.enqueue(MockResponse().setBody("""{"messages":[{"type":"action_done"}]}"""))
        link.send(JSONObject().put("seq", 2))
        assertEquals(0, checkNotNull(server.takeRequest(5, TimeUnit.SECONDS)).sequenceNumber)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun disconnectCancelsQueuedWorkWithoutReplayingTheCommand() {
        opened()
        server.enqueue(broken())
        server.enqueue(MockResponse().setBody("""{"messages":[{"type":"action_step"}]}"""))
        link.send(JSONObject().put("seq", 7))
        link.send(JSONObject().put("seq", 8))
        assertEquals("failed:network", next())
        assertNull(heard.poll(150, TimeUnit.MILLISECONDS))
        assertEquals(2, server.requestCount)
    }

    @Test
    fun stopCanInterruptAnUnansweredDecision() {
        opened()
        server.enqueue(MockResponse().setSocketPolicy(SocketPolicy.NO_RESPONSE))
        link.send(JSONObject().put("seq", 7))
        checkNotNull(server.takeRequest(5, TimeUnit.SECONDS))
        link.send(JSONObject().put("command", "STOP"))
        assertNull(heard.poll(150, TimeUnit.MILLISECONDS))
    }

    @Test
    fun `a refusal of the server is not repeated`() {
        opened()
        server.enqueue(MockResponse().setResponseCode(409))
        link.send(JSONObject().put("seq", 7))
        assertEquals("failed:http_409", next())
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

    /** "Check the internet" is wrong advice when the server itself said no. */
    @Test
    fun `a session that cannot be opened keeps its real cause`() {
        server.enqueue(MockResponse().setResponseCode(401))
        link.open("en-IN")
        assertEquals("failed:http_401", next())
    }

    @Test
    fun `no answer at all while opening is the network`() {
        server.enqueue(broken())
        link.open("en-IN")
        assertEquals("failed:network", next())
    }
}
