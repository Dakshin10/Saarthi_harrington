package ai.saarthi.perception

import ai.saarthi.overlay.CardPlacement

/**
 * Gemini visual grounding — maps a model's normalized box onto the screen and fuses it with device
 * evidence. Pure Kotlin; no Android types.
 *
 * Coordinates: the model answers in 0..1000 `[y_min, x_min, y_max, x_max]` over the uploaded image.
 * That image is the redactor's crop of the frame, downscaled. [normalizedToImage] gives image px;
 * [imageToDisplay] maps image px through the crop rectangle (in display px) to the screen. Rotation,
 * display size and window changes are not mapped: they change the [ObservationId], so the answer is
 * stale and dropped. Status / navigation bars, cutouts and the keyboard are handled later by
 * [CandidateValidator] via TargetGeometryValidator.
 *
 * Fusion policy, in order (each decision carries a [Decision.rule] for diagnostics):
 * 1. The model named a submitted mark: accept that device candidate only if the box agrees with it
 *    (IoU ≥ [HINT_IOU] or the box sits inside it). If they disagree, reject: neither side is trusted blindly.
 * 2. The box matches a device candidate (IoU ≥ [SNAP_IOU]): that candidate, device geometry kept.
 * 3. The box sits inside a clickable accessibility node no more than [HOST_AREA_RATIO]× its size
 *    (e.g. an icon or label inside a row): the clickable node.
 * 4. The box partly overlaps device evidence (IoU in ([UNCLEAR_IOU], [SNAP_IOU])): reject, unclear.
 * 5. No device evidence there: a model-only candidate, only with confidence ≥ [MIN_MODEL_ONLY_CONFIDENCE]
 *    and area ≤ [MAX_MODEL_ONLY_AREA] of the screen. OCR text inside the box is kept as provenance.
 */
object GroundingFusion {
    const val NORMALIZED_MAX = 1000f
    const val HINT_IOU = 0.3f
    const val SNAP_IOU = 0.5f
    const val UNCLEAR_IOU = 0.1f
    const val INSIDE = 0.85f
    const val HOST_AREA_RATIO = 25f
    const val MIN_MODEL_ONLY_CONFIDENCE = 0.8f
    const val MAX_MODEL_ONLY_AREA = 0.15f

    data class NormalizedBox(val yMin: Int, val xMin: Int, val yMax: Int, val xMax: Int) {
        val isValid: Boolean
            get() = listOf(yMin, xMin, yMax, xMax).all { it in 0..NORMALIZED_MAX.toInt() } && yMin < yMax && xMin < xMax
    }

    data class ModelTarget(
        val box: NormalizedBox,
        val confidence: Float,
        val candidateId: String?,
    )

    sealed interface Decision {
        val rule: String

        data class Accepted(val candidate: PerceptionCandidate, override val rule: String) : Decision
        data class Rejected(override val rule: String) : Decision
    }

    fun normalizedToImage(b: NormalizedBox, imageW: Int, imageH: Int): CardPlacement.RectF? {
        if (!b.isValid || imageW <= 0 || imageH <= 0) return null
        return CardPlacement.RectF(
            b.xMin / NORMALIZED_MAX * imageW,
            b.yMin / NORMALIZED_MAX * imageH,
            b.xMax / NORMALIZED_MAX * imageW,
            b.yMax / NORMALIZED_MAX * imageH,
        )
    }

    /** Image px (the uploaded crop) to display px, through the crop rectangle in display px. */
    fun imageToDisplay(box: CardPlacement.RectF, imageW: Int, imageH: Int, cropDisplay: CardPlacement.RectF): CardPlacement.RectF? {
        if (imageW <= 0 || imageH <= 0 || !BoxMath.isValid(cropDisplay)) return null
        val sx = (cropDisplay.right - cropDisplay.left) / imageW
        val sy = (cropDisplay.bottom - cropDisplay.top) / imageH
        return CardPlacement.RectF(
            cropDisplay.left + box.left * sx,
            cropDisplay.top + box.top * sy,
            cropDisplay.left + box.right * sx,
            cropDisplay.top + box.bottom * sy,
        )
    }

    fun decide(
        target: ModelTarget,
        boxDisplay: CardPlacement.RectF,
        candidates: List<PerceptionCandidate>,
        observation: ObservationId,
    ): Decision {
        val conf = target.confidence.coerceIn(0f, 1f)
        val box = BoxMath.clipToScreen(boxDisplay, observation.displayWidthPx, observation.displayHeightPx)
            ?: return Decision.Rejected("off_screen")
        val pool = candidates.filter {
            it.observation == observation && it.visible && it.isHighlightable && !it.isModelOnlyGeometry && BoxMath.isValid(it.boundsPx)
        }

        // 1. The model named a device candidate: box and id must agree.
        target.candidateId?.let { id ->
            val named = pool.firstOrNull { it.id == id }
            if (named != null) {
                val b = named.boundsPx!!
                return if (BoxMath.iou(box, b) >= HINT_IOU || BoxMath.containment(box, b) >= INSIDE) {
                    Decision.Accepted(named.withCloudSelection(conf), "id_and_box_agree")
                } else {
                    Decision.Rejected("provider_conflict")
                }
            }
        }

        // 2. Same control as device evidence.
        val best = pool.maxByOrNull { BoxMath.iou(box, it.boundsPx!!) }
        val bestIou = best?.let { BoxMath.iou(box, it.boundsPx!!) } ?: 0f
        if (best != null && bestIou >= SNAP_IOU) return Decision.Accepted(best.withCloudSelection(conf), "box_matches_device")

        // 3. Inside a clickable node (icon or label inside its row): the node is the tap target.
        val host = pool
            .filter { it.interactivity == Interactivity.A11Y_CLICKABLE || it.interactivity == Interactivity.A11Y_ANCESTOR }
            .filter { BoxMath.containment(box, it.boundsPx!!) >= INSIDE && BoxMath.area(it.boundsPx) <= BoxMath.area(box) * HOST_AREA_RATIO }
            .minByOrNull { BoxMath.area(it.boundsPx!!) }
        if (host != null) return Decision.Accepted(host.withCloudSelection(conf), "clickable_host")

        // 4. Partial overlap: unclear which control is meant.
        if (bestIou > UNCLEAR_IOU) return Decision.Rejected("unclear_overlap")

        // 5. Model-only proposal, strictly bounded.
        if (conf < MIN_MODEL_ONLY_CONFIDENCE) return Decision.Rejected("model_only_low_confidence")
        val screenArea = observation.displayWidthPx.toFloat() * observation.displayHeightPx
        if (BoxMath.area(box) > MAX_MODEL_ONLY_AREA * screenArea) return Decision.Rejected("model_only_too_large")
        val text = candidates.filter {
            it.observation == observation && it.interactivity == Interactivity.TEXT_ONLY &&
                it.boundsPx != null && BoxMath.containment(it.boundsPx, box) >= INSIDE
        }
        val provenance = buildList {
            add(Evidence(EvidenceSource.CLOUD_GROUNDING, conf, boxPx = box, observation = observation))
            text.forEach { t -> t.provenance.filter { it.source == EvidenceSource.LOCAL_OCR }.forEach(::add) }
        }
        val sources = if (text.isEmpty()) setOf(EvidenceSource.CLOUD_GROUNDING) else setOf(EvidenceSource.CLOUD_GROUNDING, EvidenceSource.LOCAL_OCR)
        return Decision.Accepted(
            PerceptionCandidate(
                id = "c${observation.frameSeq}-g0",
                label = null, // labels are device-side only; the step caption names the target
                sources = sources,
                boundsPx = box,
                localConfidence = 0f,
                modelSelectionConfidence = conf,
                interactivity = Interactivity.VISUAL_CONTROL,
                observation = observation,
                provenance = provenance,
            ),
            if (text.isEmpty()) "model_only" else "model_only_with_ocr",
        )
    }
}
