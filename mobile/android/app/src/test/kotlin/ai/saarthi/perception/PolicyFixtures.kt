package ai.saarthi.perception

import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.screen.ScreenNormalizer

/** SYNTHETIC screen-policy fixtures for Selective Cloud Vision tests. Not real screens. */
object PolicyFixtures {

    /** An ordinary screen with no plan: the redactor uses its stricter all-text mode. */
    fun allowAllText(o: ObservationId) =
        ScreenRiskClassifier.Result(ScreenRiskClassifier.Decision.ALLOW_CLOUD, emptyList(), o, plan = null)

    /** A raw accessibility node; [b] = normalized [l, t, r, b]. */
    fun n(
        text: String? = null,
        desc: String? = null,
        role: String = "text",
        clickable: Boolean = false,
        editable: Boolean = false,
        password: Boolean = false,
        b: List<Double> = listOf(0.1, 0.1, 0.9, 0.15),
        viewId: String? = null,
        ancestor: String? = null,
        chat: Boolean = false,
    ) = ScreenNormalizer.RawNode(
        text = text,
        desc = desc,
        viewId = viewId,
        role = role,
        boundsNorm = b,
        clickable = clickable,
        checked = null,
        visible = true,
        isPassword = password,
        clickableAncestorId = ancestor,
        editable = editable,
        fromChatContainer = chat,
    )

    fun button(text: String, b: List<Double> = listOf(0.1, 0.1, 0.9, 0.15)) = n(text = text, role = "button", clickable = true, b = b)
    fun row(text: String, b: List<Double> = listOf(0.1, 0.1, 0.9, 0.15)) = n(text = text, ancestor = "row", b = b)
    fun field(text: String?, viewId: String? = null, b: List<Double> = listOf(0.1, 0.3, 0.9, 0.36)) =
        n(text = text, role = "edit_text", editable = true, viewId = viewId, b = b)
}
