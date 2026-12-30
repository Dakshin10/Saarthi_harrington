package ai.saarthi.action.core

import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

/**
 * Decides a run on the phone, without a server or a model. It takes the place of the backend for
 * the requests of [LocalTasks]: it reads the same screens and sends the same commands, and
 * [ActionRunCore] checks each of them as it checks the server's.
 *
 * Only a receipt for the command that was sent last, with a new screen, leads to the next one.
 */
class LocalDecisionLink private constructor(
    private val route: LocalRoute,
    private val language: String,
    private val reply: (JSONObject) -> Unit,
) : ActionLink {
    private val runId = "local_" + UUID.randomUUID()
    private val past = LocalPast()
    private var previous: String? = null
    private var closed = false
    private var command = 0
    private var misses = 0
    private var stuck = 0

    /** The keys of the steps that are on their way. */
    private var sent: List<String> = emptyList()

    /** The run begins by opening a page, whatever is on the screen. */
    val opensFirst: Boolean = route.opensFirst

    override fun send(message: JSONObject) {
        if (closed) return
        when (message.optString("type")) {
            "action_control" -> {
                if (message.optString("command") == "STOP") closed = true else end(route.giveUp("local_new_request"))
                return
            }
            "action_start" -> if (command != 0) return
            "action_result" -> {
                if (message.optString("run_id") != runId || message.optString("command_id") != "local_$command" || command == 0) return
                if (!receive(message)) return
            }
            else -> return
        }
        val page = message.optJSONObject("screen")?.let(::LocalPage)
        if (page == null || page.id.isBlank() || page.app.isBlank() || page.id == previous || page.sensitive) {
            end(route.giveUp("local_screen_unreadable"))
            return
        }
        previous = page.id
        // A page of a protected app is left by opening the right one, never read.
        val move = if (LocalActionSafety.isDeniedPackage(page.app) && past.count("open") > 0) route.giveUp("local_protected_app") else route.next(page, past)
        past.missed = null
        when (move) {
            is LocalMove.End -> end(move)
            is LocalMove.Go -> go(page.id, move)
        }
    }

    /** Takes in what happened to the last command. False when the run has ended. */
    private fun receive(message: JSONObject): Boolean {
        val done = message.optInt("executed").coerceIn(0, sent.size)
        past.done += sent.take(done)
        // A receipt that contradicts itself is worth nothing.
        val outcome = message.optString("outcome").takeUnless { it == "DONE" && done == 0 }
        val reason = message.textOrNull("reason_code")
        when (outcome) {
            "DONE" -> Unit
            "INVALID", "REFUSED" -> {
                past.missed = reason ?: outcome.lowercase()
                if (reason == "open_intent_failed" || reason == "open_app_failed") past.openRefused++
                val final = (outcome == "REFUSED" && reason !in GOES_ON) || (reason == GuideExecutor.USER_STUCK && ++stuck > 1)
                if (final || ++misses > MISSES || message.textOrNull("confirm") != null) {
                    end(route.giveUp(if (final) "local_refused" else "local_too_many_misses"))
                    return false
                }
            }
            // It may or may not have happened: nothing is pressed after that.
            else -> {
                end(LocalMove.End("failed", "local_unknown", LocalWords.UNKNOWN.say(language)))
                return false
            }
        }
        return true
    }

    private fun go(snapshotId: String, move: LocalMove.Go) {
        if (command >= route.limit) return end(route.giveUp("local_too_many_steps"))
        sent = move.steps.map { move.key }
        reply(
            JSONObject().put("type", "action_step").put("run_id", runId).put("command_id", "local_${++command}")
                .put("snapshot_id", snapshotId).put("rung", "recipe").put("steps", JSONArray(move.steps))
                .put("speech_text", move.speech).put("caption_text", move.caption),
        )
    }

    private fun end(end: LocalMove.End) {
        closed = true
        reply(
            JSONObject().put("type", "action_done").put("run_id", runId).put("outcome", end.outcome)
                .put("reason_code", end.reason).put("speech_text", end.speech).put("caption_text", end.speech)
                .put("chips", JSONArray(end.chips)),
        )
    }

    companion object {
        /** Steps that did not happen, before the run gives up. */
        private const val MISSES = 6

        /** Refusals that a route has another way for. */
        private val GOES_ON = setOf("open_intent_failed", "slider_at_end", "torch_not_confirmed")

        /** The phone can carry this out by itself. */
        fun knows(goal: String): Boolean = LocalTasks.match(goal) != null

        fun create(goal: String, language: String, guide: Boolean, reply: (JSONObject) -> Unit): LocalDecisionLink? {
            val route = when (val task = LocalTasks.match(goal)) {
                null -> return null
                is LocalTask.ShowPage -> ShowPageRoute(task.topic, language, guide)
                is LocalTask.Switch -> SwitchRoute(task.topic, task.on, language, guide)
                is LocalTask.TextSize -> TextSizeRoute(task.bigger, language, guide)
                is LocalTask.Brightness -> SliderRoute(SliderRoute.What.BRIGHTNESS, task.up, language, guide)
                is LocalTask.RingVolume -> SliderRoute(SliderRoute.What.RING, task.up, language, guide)
                is LocalTask.Torch -> TorchRoute(task.on, language, guide)
                is LocalTask.Alarm -> AlarmRoute(task.hour, task.minute, language, guide)
                is LocalTask.AlarmDetail -> AlarmDetailRoute(task.missing, language, guide)
                is LocalTask.Sum -> SumRoute(task.keys, language, guide)
            }
            return LocalDecisionLink(route, language, reply)
        }
    }
}
