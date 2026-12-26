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

    val all: List<WidgetButton> = listOf(smallTalk, talk)
}
