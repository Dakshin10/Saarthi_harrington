package ai.saarthi.action

import ai.saarthi.R
import ai.saarthi.action.core.ConfirmDetails
import ai.saarthi.action.core.MessageEdit
import ai.saarthi.action.core.OverlayText
import ai.saarthi.overlay.FlowerArt
import ai.saarthi.overlay.GlassSurfaces
import ai.saarthi.overlay.SaarthiFonts
import android.content.res.ColorStateList
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.text.InputFilter
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView

/** Builds the cards of Action Mode: the yes/no question, changing the message, and offers. */
internal class ActionCards(private val kit: OverlayKit, private val language: String) {
    private fun text(key: OverlayText.Key) = OverlayText.get(key, language)

    /**
     * [question] is the full sentence. With [details] the card shows a short title and the parts to
     * check instead. [onEdit] adds the pencil.
     */
    fun confirm(
        question: String,
        details: ConfirmDetails?,
        onEdit: (() -> Unit)?,
        onNo: () -> Unit,
        onYes: () -> Unit,
    ): FlowerCardView {
        val card = FlowerCardView(kit, FlowerArt.Mood.ASKING)
        val (title, yes) = when (details?.kind) {
            ConfirmDetails.Kind.SEND -> text(OverlayText.Key.ASK_SEND) to text(OverlayText.Key.YES_SEND)
            ConfirmDetails.Kind.SAVE -> text(OverlayText.Key.ASK_SAVE) to text(OverlayText.Key.YES_SAVE)
            else -> question to text(OverlayText.Key.YES)
        }
        card.title(title)
        if (details != null && details.kind != ConfirmDetails.Kind.PRESS) card.add(facts(details, onEdit), 16)
        card.buttons(kit.plainButton(text(OverlayText.Key.NO), onNo), kit.primaryButton(yes, onYes))
        return card
    }

    /** Who it goes to and the message, or what is saved and when. */
    private fun facts(details: ConfirmDetails, onEdit: (() -> Unit)?): View {
        val words = LinearLayout(kit.context).apply { orientation = LinearLayout.VERTICAL }
        val to = details.to?.let { name ->
            text(OverlayText.Key.TO).replace("{x}", if (details.app != null) "$name · ${details.app}" else name)
        }
        listOfNotNull(to, details.time).forEach { words.addView(kit.label(it, 17f, color = kit.palette.inkMuted), wide()) }
        details.body?.let { words.addView(body(it), wide().apply { topMargin = kit.dp(4) }) }
        val icon = if (details.kind == ConfirmDetails.Kind.SEND) R.drawable.ic_act_message else R.drawable.ic_act_calendar
        return LinearLayout(kit.context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = GlassSurfaces.pane(kit.density, 24f)
            setPadding(kit.dp(14), kit.dp(14), kit.dp(if (onEdit != null) 4 else 14), kit.dp(14))
            addView(disc(icon), LinearLayout.LayoutParams(kit.dp(48), kit.dp(48)).apply { marginEnd = kit.dp(14) })
            addView(words, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            if (onEdit != null) addView(pencil(onEdit), LinearLayout.LayoutParams(kit.dp(56), kit.dp(56)))
        }
    }

    /** The whole message can be read: a long one scrolls. */
    private fun body(value: String): View = object : ScrollView(kit.context) {
        override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) =
            super.onMeasure(widthMeasureSpec, MeasureSpec.makeMeasureSpec(kit.dp(MAX_BODY_DP), MeasureSpec.AT_MOST))
    }.apply {
        isScrollbarFadingEnabled = false
        addView(kit.label(value, 20f, bold = true))
    }

    private fun disc(icon: Int) = ImageView(kit.context).apply {
        setImageResource(icon)
        imageTintList = ColorStateList.valueOf(kit.palette.primary)
        val pad = kit.dp(12)
        setPadding(pad, pad, pad, pad)
        background = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(kit.palette.card)
        }
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    private fun pencil(onEdit: () -> Unit) = ImageView(kit.context).apply {
        setImageResource(R.drawable.ic_act_edit)
        imageTintList = ColorStateList.valueOf(kit.palette.primary)
        val pad = kit.dp(16)
        setPadding(pad, pad, pad, pad)
        contentDescription = text(OverlayText.Key.EDIT)
        isFocusable = true
        setOnClickListener { onEdit() }
    }

    /** The message in a text field. Returns the card and the field, to open the keyboard on it. */
    fun edit(message: String, onCancel: () -> Unit, onDone: (String) -> Unit): Pair<FlowerCardView, EditText> {
        val field = field(message)
        val card = FlowerCardView(kit, FlowerArt.Mood.IDLE)
        card.title(text(OverlayText.Key.EDIT))
        card.add(field, 16)
        card.buttons(
            kit.plainButton(text(OverlayText.Key.CANCEL), onCancel),
            kit.primaryButton(text(OverlayText.Key.EDIT_DONE)) {
                val value = field.text.toString()
                if (value.isNotBlank()) onDone(value)
            },
        )
        card.onBack = onCancel
        return card to field
    }

    private fun field(message: String) = EditText(kit.context).apply {
        filters = arrayOf(InputFilter.LengthFilter(MessageEdit.MAX_CHARS))
        setText(message)
        setSelection(length())
        textSize = 20f
        setTextColor(kit.palette.ink)
        SaarthiFonts.apply(this, bold = false)
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
        maxLines = 4
        hint = this@ActionCards.text(OverlayText.Key.EDIT)
        highlightColor = FlowerArt.withAlpha(kit.palette.accent, 0.4f)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) textCursorDrawable?.setTint(kit.palette.primary)
        background = GlassSurfaces.pane(kit.density, 20f)
        setPadding(kit.dp(16), kit.dp(14), kit.dp(16), kit.dp(14))
    }

    /** A question or an offer after the run, with one large button per option. */
    fun offer(question: String, options: List<String>, celebrate: Boolean, onPick: (Int) -> Unit): FlowerCardView {
        val card = FlowerCardView(kit, if (celebrate) FlowerArt.Mood.DONE else FlowerArt.Mood.ASKING)
        card.title(question)
        options.forEachIndexed { i, option ->
            if (i == 0) card.add(kit.primaryButton(option) { onPick(i) }, 20) else card.add(kit.plainButton(option) { onPick(i) }, 12)
        }
        return card
    }

    private fun wide() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    private companion object {
        const val MAX_BODY_DP = 130
    }
}
