package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.privacy.ScreenRiskClassifier

/**
 * Finds one described control ("the green play button") on one captured screen, for a build flavor
 * that asks through `ModeHost.groundOnScreen`.
 *
 * The same privacy path as guidance: the frame is read by the on-device OCR, the screen is classified
 * ([ScreenRiskClassifier]), and [CloudGroundingSelector] redacts, re-checks the live screen and consent,
 * then uploads once. Anything uncertain gives null and nothing is sent. The answer is a point only; the
 * caller runs its own safety checks on it. Blocking: worker thread only.
 */
class ScreenGrounder(
    private val pipeline: LocalVisualPipeline,
    private val ocrEngine: () -> OcrEngine,
    private val classify: (PixelFrame, OcrResult.Success?, Boolean) -> ScreenRiskClassifier.Result,
    private val gate: (ScreenRiskClassifier.Result) -> CloudVisionGate.Inputs,
    private val consentStillGranted: () -> Boolean,
    private val liveScreen: (ObservationId) -> CloudVisionGate.LiveScreen,
    private val count: (String) -> Unit = {},
) {
    data class Request(
        val description: String,
        val goal: String,
        val language: String,
        val taskKey: String,
        val expectedScripts: Set<OcrScript>,
        val nowMs: Long,
    )

    fun ground(
        request: Request,
        frame: PixelFrame,
        a11y: List<PerceptionCandidate>,
        transport: VisionGroundTransport,
    ): Pair<Float, Float>? {
        val seen = frame.observation
        val analysis = pipeline.analyze(frame, a11y, seen, request.nowMs, request.expectedScripts)
        val fused = analysis.fused ?: return miss("no_frame")
        val engine = ocrEngine().takeIf { it.verifiedForRedaction }
        val policy = classify(frame, analysis.ocr, engine != null)
        val selector = CloudGroundingSelector(
            fused = fused,
            frame = frame,
            ocrEngine = engine,
            ocrResult = analysis.ocr,
            protectedBoxesPx = emptyList(),
            gateInputs = { gate(policy) },
            consentStillGranted = consentStillGranted,
            liveScreen = { liveScreen(seen) },
            transport = transport,
            context = CloudGroundingSelector.TaskContext(
                taskKey = request.taskKey,
                task = request.goal,
                language = request.language,
                appPackage = seen.packageName,
                lastInstruction = request.description,
            ),
            onOutcome = { count("action_ground:$it") },
        )
        val none = PerceptionResolution(
            PerceptionResolution.Status.NOT_FOUND, target = null, level = PerceptionResolution.Level.LOCAL_VISUAL,
        )
        val found = selector.select(TargetSpecDto(labels = listOf(request.description)), none, seen) ?: return null
        return when (val d = GuidanceVisualPolicy.accept(found)) {
            is GuidanceVisualPolicy.Decision.Accept -> d.candidate.boundsPx?.let { centreOf(it, frame) }
            is GuidanceVisualPolicy.Decision.Reject -> miss("rejected_${d.reason.name.lowercase()}")
        }
    }

    private fun miss(reason: String): Pair<Float, Float>? {
        count("action_ground:$reason")
        return null
    }

    companion object {
        /** Centre of a box in display pixels, as a share of the display. */
        fun centreOf(box: CardPlacement.RectF, frame: PixelFrame): Pair<Float, Float>? {
            val w = frame.observation.displayWidthPx.toFloat()
            val h = frame.observation.displayHeightPx.toFloat()
            if (w <= 0f || h <= 0f) return null
            return (box.left + box.right) / 2f / w to (box.top + box.bottom) / 2f / h
        }
    }
}
