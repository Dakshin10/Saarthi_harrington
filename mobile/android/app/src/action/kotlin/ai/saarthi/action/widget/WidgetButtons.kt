package ai.saarthi.action.widget

import ai.saarthi.voice.WidgetTap

/** One button of one widget, and the tap it sends. [opensApp] false: only the switch moves. */
data class WidgetButton(val widget: String, val action: String?, val mode: String?, val opensApp: Boolean = true) {
    /** Android tells two buttons apart by request code and data, so both differ for every button. */
    val data: String get() = "saarthi-widget://$widget/${action ?: "switch"}/${mode ?: "any"}/${if (opensApp) "app" else "here"}"

    val requestCode: Int get() = BASE_CODE + WidgetButtons.all.indexOf(this)

    private companion object {
        const val BASE_CODE = 7100
    }
}

/** Every button on the widgets. */
object WidgetButtons {
    val smallTalk = WidgetButton("small", WidgetTap.TALK, mode = null)
    val talk = WidgetButton("talk", WidgetTap.TALK, mode = null)

    val modeTalkGuide = WidgetButton("mode", WidgetTap.TALK, WidgetTap.GUIDE)
    val modeTalkAction = WidgetButton("mode", WidgetTap.TALK, WidgetTap.ACTION)
    val chooseGuide = WidgetButton("mode", action = null, mode = WidgetTap.GUIDE, opensApp = false)
    private val switchToAction = WidgetButton("mode", action = null, mode = WidgetTap.ACTION, opensApp = false)
    private val askForConsent = WidgetButton("mode", action = null, mode = WidgetTap.ACTION)

    /** Without the user's consent, Action opens the app, which shows the consent page. */
    fun chooseAction(consent: Boolean): WidgetButton = if (consent) switchToAction else askForConsent

    val shortcutsTalk = WidgetButton("shortcuts", WidgetTap.TALK, mode = null)
    val openApp = WidgetButton("shortcuts", WidgetTap.OPEN_APP, mode = null)
    val message = WidgetButton("shortcuts", WidgetTap.MESSAGE, mode = null)
    val call = WidgetButton("shortcuts", WidgetTap.CALL, mode = null)
    val event = WidgetButton("shortcuts", WidgetTap.EVENT, mode = null)

    val all: List<WidgetButton> = listOf(
        smallTalk, talk, modeTalkGuide, modeTalkAction, chooseGuide, switchToAction, askForConsent,
        shortcutsTalk, openApp, message, call, event,
    )
}
