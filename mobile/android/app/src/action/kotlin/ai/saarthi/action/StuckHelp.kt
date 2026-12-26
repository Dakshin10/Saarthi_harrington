package ai.saarthi.action

import ai.saarthi.action.core.AppOpeningText
import ai.saarthi.action.core.OverlayText
import ai.saarthi.voice.ControlGrammar

/** What [StuckHelp] shows and says. */
internal interface StuckHelpView {
    fun showHelp(label: String, talk: String, onHelp: () -> Unit, onTalk: () -> Unit)

    fun hideHelp()

    fun say(line: String)
}

/**
 * Guide mode, after two reminders without an act: the user may press "I can't find it" or say what
 * is wrong. Either way the step ends and the server looks for another one; the task goes on.
 */
internal class StuckHelp(
    private val view: StuckHelpView,
    private val language: String,
    private val anotherWay: () -> Unit,
    private val steer: (String) -> Unit,
    private val stop: () -> Unit,
    newMic: (onHeard: (String) -> Unit, onUnread: () -> Unit) -> AnswerMic,
) {
    private val mic = newMic(::told, ::unread)
    private val label = AppOpeningText.get(AppOpeningText.Line.CANT_FIND, language)
    private val talk = AppOpeningText.get(AppOpeningText.Line.TALK, language)

    fun offer(instruction: String) {
        view.showHelp(label, talk, onHelp = anotherWay, onTalk = mic::toggle)
        view.say("$instruction ${line(OverlayText.Key.STUCK_HELP, label)}".trim())
    }

    fun close() {
        mic.quiet()
        view.hideHelp()
    }

    private fun told(heard: String) {
        if (ControlGrammar.match(heard) in ENDS) {
            stop()
            return
        }
        steer(heard)
        anotherWay()
    }

    private fun unread() = view.say(line(OverlayText.Key.NOT_HEARD, talk))

    private fun line(key: OverlayText.Key, button: String) = OverlayText.get(key, language).replace("{x}", button)

    private companion object {
        val ENDS = setOf(ControlGrammar.Command.STOP, ControlGrammar.Command.NO)
    }
}
