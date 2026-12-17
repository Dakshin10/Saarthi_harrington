package ai.saarthi.overlay

/**
 * U8 — window C: the only touchable guidance window. Small controls; the full-screen spotlight (A)
 * and the callout (B) never take touches. See docs/OVERLAY_ARCHITECTURE.md.
 */
object GuidanceControls {
    /** TALK: tap and speak mid-guide ("where is it?", "what is this button?"). First when offered. */
    enum class Id { TALK, PAUSE, RESUME, REPEAT, SLOWER, HELP, STOP, MORE, MOVE }

    /**
     * Phase 1b A3: compact controls. [main] is always shown (Talk when offered, Help, Stop, More); [extras] (Pause,
     * Repeat, Slower, Move) appear only after the user taps More. Voice commands reach every control
     * either way (ControlGrammar). Move (A6) puts the card on the other side of the screen.
     */
    data class Layout(val main: List<Button>, val extras: List<Button>)

    fun layout(lang: String, paused: Boolean, available: Available, expanded: Boolean): Layout {
        val full = buttons(lang, paused, available)
        if (paused) return Layout(full, emptyList())
        val tucked = setOf(Id.PAUSE, Id.REPEAT, Id.SLOWER)
        val more = Button(
            Id.MORE,
            t(lang, "More", "மேலும்", "और", "ಇನ್ನಷ್ಟು", "మరిన్ని", "കൂടുതൽ"),
            if (expanded) {
                t(lang, "Hide more controls", "கூடுதல் பொத்தான்களை மறை", "और बटन छिपाएँ", "ಹೆಚ್ಚಿನ ಬಟನ್‌ಗಳನ್ನು ಮರೆಮಾಡಿ", "అదనపు బటన్‌లను దాచు", "കൂടുതൽ ബട്ടണുകൾ മറയ്ക്കൂ")
            } else {
                t(lang, "Show more controls: pause, repeat, slower, move", "கூடுதல் பொத்தான்கள்: இடைநிறுத்து, மீண்டும், மெதுவாக, நகர்த்து", "और बटन: रुकें, दोहराएँ, धीरे, खिसकाएँ", "ಹೆಚ್ಚಿನ ಬಟನ್‌ಗಳು: ತಡೆ, ಮತ್ತೆ, ನಿಧಾನ, ಸರಿಸು", "అదనపు బటన్‌లు: ఆపు, మళ్ళీ, నెమ్మదిగా, జరుపు", "കൂടുതൽ ബട്ടണുകൾ: നിർത്തിവെക്കുക, വീണ്ടും, പതുക്കെ, നീക്കുക")
            },
        )
        val move = Button(
            Id.MOVE,
            t(lang, "Move", "நகர்த்து", "खिसकाएँ", "ಸರಿಸಿ", "జరుపు", "നീക്കുക"),
            t(lang, "Move the guide to the other side of the screen", "வழிகாட்டியைத் திரையின் மறுபக்கத்துக்கு நகர்த்து", "गाइड को स्क्रीन के दूसरी तरफ़ ले जाएँ", "ಮಾರ್ಗದರ್ಶಿಯನ್ನು ಪರದೆಯ ಇನ್ನೊಂದು ಬದಿಗೆ ಸರಿಸಿ", "గైడ్‌ను స్క్రీన్ మరో వైపుకు జరపండి", "ഗൈഡ് സ്ക്രീനിന്റെ മറുവശത്തേക്ക് നീക്കുക"),
        )
        val main = full.filter { it.id !in tucked } + more
        val extras = if (expanded) full.filter { it.id in tucked } + move else emptyList()
        return Layout(main, extras)
    }

    data class Button(val id: Id, val label: String, val contentDescription: String)

    /** Which optional handlers the guidance session provides. Repeat and Stop are always available. */
    data class Available(
        val pause: Boolean = false,
        val slower: Boolean = false,
        val help: Boolean = false,
        val talk: Boolean = false,
        /** The mic is open after a Talk tap: the button reads "Listening" and a tap stops it. */
        val talkListening: Boolean = false,
    )

    private fun t(lang: String, en: String, ta: String, hi: String, kn: String, te: String, ml: String) =
        GuidedStrings.pick(lang, en, ta, hi, kn, te, ml)

    fun buttons(lang: String, paused: Boolean, available: Available): List<Button> = buildList {
        if (paused) {
            // Paused: only Resume and Stop (docs/GUIDANCE_CYCLE.md).
            add(Button(Id.RESUME, t(lang, "Resume", "தொடர்", "जारी", "ಮುಂದುವರಿಸಿ", "కొనసాగించు", "തുടരുക"), t(lang, "Resume guidance", "வழிகாட்டலைத் தொடர்", "गाइड जारी रखें", "ಮಾರ್ಗದರ್ಶನ ಮುಂದುವರಿಸಿ", "గైడ్ కొనసాగించండి", "ഗൈഡ് തുടരുക")))
            add(Button(Id.STOP, t(lang, "Stop", "முடி", "बंद", "ನಿಲ್ಲಿಸಿ", "ఆపు", "നിർത്തുക"), t(lang, "Stop guidance", "வழிகாட்டலை முடி", "गाइड बंद करें", "ಮಾರ್ಗದರ್ಶನ ನಿಲ್ಲಿಸಿ", "గైడ్ ఆపండి", "ഗൈഡ് നിർത്തുക")))
            return@buildList
        }
        if (available.talk && available.talkListening) {
            add(
                Button(
                    Id.TALK,
                    t(lang, "Listening", "கேட்கிறேன்", "सुन रहा हूँ", "ಕೇಳುತ್ತಿದ್ದೇನೆ", "వింటున్నాను", "കേൾക്കുന്നു"),
                    t(lang, "Listening. Tap to stop", "கேட்கிறேன். நிறுத்த தட்டவும்", "सुन रहा हूँ। रोकने के लिए दबाएँ", "ಕೇಳುತ್ತಿದ್ದೇನೆ. ನಿಲ್ಲಿಸಲು ಒತ್ತಿ", "వింటున్నాను. ఆపడానికి నొక్కండి", "കേൾക്കുന്നു. നിർത്താൻ തൊടുക"),
                ),
            )
        } else if (available.talk) {
            add(
                Button(
                    Id.TALK,
                    t(lang, "Talk", "பேசு", "बोलें", "ಮಾತನಾಡಿ", "మాట్లాడండి", "സംസാരിക്കൂ"),
                    t(lang, "Talk to Saarthi", "சாரதியிடம் பேசு", "सारथी से बात करें", "ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಿ", "సారథితో మాట్లాడండి", "സാരഥിയോട് സംസാരിക്കൂ"),
                ),
            )
        }
        if (available.pause) {
            add(
                if (paused) {
                    Button(Id.RESUME, t(lang, "Resume", "தொடர்", "जारी", "ಮುಂದುವರಿಸಿ", "కొనసాగించు", "തുടരുക"), t(lang, "Resume guidance", "வழிகாட்டலைத் தொடர்", "गाइड जारी रखें", "ಮಾರ್ಗದರ್ಶನ ಮುಂದುವರಿಸಿ", "గైడ్ కొనసాగించండి", "ഗൈഡ് തുടരുക"))
                } else {
                    Button(Id.PAUSE, t(lang, "Pause", "இடைநிறுத்து", "रुकें", "ತಡೆಯಿರಿ", "ఆగు", "നിർത്തിവെക്കുക"), t(lang, "Pause guidance", "வழிகாட்டலை இடைநிறுத்து", "गाइड रोकें", "ಮಾರ್ಗದರ್ಶನವನ್ನು ತಡೆಯಿರಿ", "గైడ్‌ను కాసేపు ఆపండి", "ഗൈഡ് താൽക്കാലികമായി നിർത്തുക"))
                },
            )
        }
        add(Button(Id.REPEAT, t(lang, "Repeat", "மீண்டும்", "दोहराएँ", "ಮತ್ತೆ", "మళ్ళీ", "വീണ്ടും"), t(lang, "Repeat the instruction", "வழிமுறையை மீண்டும் சொல்", "निर्देश दोहराएँ", "ಸೂಚನೆಯನ್ನು ಮತ್ತೆ ಹೇಳಿ", "సూచనను మళ్ళీ చెప్పండి", "നിർദ്ദേശം വീണ്ടും പറയൂ")))
        if (available.slower) {
            add(Button(Id.SLOWER, t(lang, "Slower", "மெதுவாக", "धीरे", "ನಿಧಾನ", "నెమ్మదిగా", "പതുക്കെ"), t(lang, "Speak slower", "மெதுவாகப் பேசு", "धीरे बोलें", "ನಿಧಾನವಾಗಿ ಮಾತನಾಡಿ", "నెమ్మదిగా మాట్లాడండి", "പതുക്കെ സംസാരിക്കൂ")))
        }
        if (available.help) {
            add(Button(Id.HELP, t(lang, "Help", "உதவி", "मदद", "ಸಹಾಯ", "సహాయం", "സഹായം"), t(lang, "I need help", "எனக்கு உதவி வேண்டும்", "मुझे मदद चाहिए", "ನನಗೆ ಸಹಾಯ ಬೇಕು", "నాకు సహాయం కావాలి", "എനിക്ക് സഹായം വേണം")))
        }
        add(Button(Id.STOP, t(lang, "Stop", "முடி", "बंद", "ನಿಲ್ಲಿಸಿ", "ఆపు", "നിർത്തുക"), t(lang, "Stop guidance", "வழிகாட்டலை முடி", "गाइड बंद करें", "ಮಾರ್ಗದರ್ಶನ ನಿಲ್ಲಿಸಿ", "గైడ్ ఆపండి", "ഗൈഡ് നിർത്തുക")))
    }
}

/** Places window C inside the safe area, next to the callout, never over the target or the callout. */
object ControlsPlacement {
    fun place(
        screenWidth: Float,
        screenHeight: Float,
        insets: CardPlacement.Insets,
        cardRect: CardPlacement.RectF,
        target: CardPlacement.RectF?,
        controlsWidth: Float,
        controlsHeight: Float,
        keyboardTopPx: Float?,
        gapPx: Float,
    ): CardPlacement.RectF {
        val safe = CardPlacement.computeSafeBounds(
            screenWidth, screenHeight, 0f, 0f, insets,
            keyboardVisible = keyboardTopPx != null,
            keyboardTopScreenY = keyboardTopPx ?: screenHeight,
        )
        val w = controlsWidth.coerceAtMost(safe.right - safe.left)
        // Centred under (or over) the callout, which is centred on screen unless the user dragged it (§23.6).
        val left = ((cardRect.left + cardRect.right) / 2f - w / 2f).coerceIn(safe.left, (safe.right - w).coerceAtLeast(safe.left))
        val avoidTarget = target?.let {
            CardPlacement.RectF(it.left - gapPx, it.top - gapPx, it.right + gapPx, it.bottom + gapPx)
        }
        val candidates = listOf(
            cardRect.bottom + gapPx,
            cardRect.top - gapPx - controlsHeight,
            safe.top + gapPx,
            safe.bottom - gapPx - controlsHeight,
        )
        for (top in candidates) {
            val r = CardPlacement.RectF(left, top, left + w, top + controlsHeight)
            if (r.top < safe.top || r.bottom > safe.bottom) continue
            if (overlaps(r, cardRect)) continue
            if (avoidTarget != null && overlaps(r, avoidTarget)) continue
            return r
        }
        // Nothing is clear (tiny screen + keyboard): keep it reachable at the bottom of the safe area.
        val top = (safe.bottom - controlsHeight).coerceAtLeast(safe.top)
        return CardPlacement.RectF(left, top, left + w, top + controlsHeight)
    }

    private fun overlaps(a: CardPlacement.RectF, b: CardPlacement.RectF) =
        a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
}
