package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.resolve.StepResolver
import ai.saarthi.screen.RedactedSnapshot

/**
 * Visual intelligence Phase 1 — local-first routing of a step target through perception levels.
 *
 * Phase 1 runs Level 1 (accessibility, via the existing [StepResolver]) only and returns exactly
 * what StepResolver decides, re-described as [PerceptionResolution]. Levels 2 (on-device OCR /
 * vision) and 3 (consented cloud selection) are extension points ([LocalVisualStage],
 * [CloudSelectionStage]) that later phases plug in; with none installed nothing changes.
 *
 * Gemini-primary mode ([cloudPrimary], D15): the cloud stage (Gemini grounding) runs on every eligible
 * observation, whether or not Level 1 or Level 2 resolved, and its proposal is reconciled with them
 * ([reconcile]). Privacy gates live inside the stage itself; when it declines or fails, the local answer
 * stands unchanged, so local guidance is never blocked.
 *
 * The coordinator never acts on the phone and never invents geometry: it only describes evidence.
 */
class PerceptionCoordinator(
    private val localVisual: LocalVisualStage? = null,
    private val cloudSelection: CloudSelectionStage? = null,
    private val cloudPrimary: Boolean = false,
) {

    /** Level 2 hook: on-device OCR / region proposals. Phase 2. */
    fun interface LocalVisualStage {
        fun resolve(spec: TargetSpecDto, a11y: PerceptionResolution, observation: ObservationId): PerceptionResolution?
    }

    /** Level 3 hook: consented cloud selection among existing candidates. Phase 3. */
    fun interface CloudSelectionStage {
        fun select(spec: TargetSpecDto, local: PerceptionResolution, observation: ObservationId): PerceptionResolution?
    }

    fun resolve(
        spec: TargetSpecDto,
        snapshot: RedactedSnapshot,
        observation: ObservationId,
        oem: String? = null,
    ): PerceptionResolution {
        val a11y = resolveAccessibility(spec, snapshot, observation, oem)
        val cloud = cloudSelection
        if (cloudPrimary && cloud != null) {
            val local = if (a11y.status == PerceptionResolution.Status.RESOLVED) a11y else localVisual?.resolve(spec, a11y, observation) ?: a11y
            return reconcile(local, cloud.select(spec, local, observation))
        }
        if (a11y.status == PerceptionResolution.Status.RESOLVED) return a11y

        val local = localVisual?.resolve(spec, a11y, observation) ?: a11y
        if (local.status == PerceptionResolution.Status.RESOLVED) return local

        return cloudSelection?.select(spec, local, observation) ?: local
    }

    companion object {
        /**
         * Gemini-primary reconciliation of the local answer with the cloud proposal:
         * - no usable cloud answer (declined, failed, not found): the local answer, unchanged;
         * - nothing resolved locally: the cloud answer (already fused with device evidence by GroundingFusion);
         * - both point at the same control (same id or IoU >= [GroundingFusion.SNAP_IOU]): the local answer,
         *   so device geometry is kept, marked `cloud_confirmed`;
         * - they disagree: an accessibility match (native evidence, verified label) is kept, marked
         *   `cloud_disagrees`; a weaker on-device visual guess gives way to the cloud answer.
         */
        fun reconcile(local: PerceptionResolution, cloud: PerceptionResolution?): PerceptionResolution {
            val c = cloud?.target
            if (cloud == null || cloud.status != PerceptionResolution.Status.RESOLVED || c == null) return local
            val l = local.target
            if (local.status != PerceptionResolution.Status.RESOLVED || l == null) return cloud
            val lb = l.boundsPx
            val cb = c.boundsPx
            val same = l.id == c.id || (lb != null && cb != null && BoxMath.iou(lb, cb) >= GroundingFusion.SNAP_IOU)
            return when {
                same -> local.copy(reason = "cloud_confirmed")
                local.level == PerceptionResolution.Level.ACCESSIBILITY -> local.copy(reason = "cloud_disagrees")
                else -> cloud.copy(reason = "${cloud.reason}_over_local")
            }
        }

        /** Level 1 only: StepResolver's decision, unchanged, with its target as a candidate. */
        fun resolveAccessibility(
            spec: TargetSpecDto,
            snapshot: RedactedSnapshot,
            observation: ObservationId,
            oem: String? = null,
        ): PerceptionResolution {
            val r = StepResolver.resolve(spec, snapshot, oem)
            val status = when (r.status) {
                StepResolver.Status.RESOLVED -> PerceptionResolution.Status.RESOLVED
                StepResolver.Status.AMBIGUOUS -> PerceptionResolution.Status.AMBIGUOUS
                StepResolver.Status.NOT_FOUND -> PerceptionResolution.Status.NOT_FOUND
            }
            val target = if (status == PerceptionResolution.Status.RESOLVED) {
                snapshot.elements.firstOrNull { it.id == r.elementId }
                    ?.let { AccessibilityCandidates.fromElement(it, observation, confidence = r.score.coerceIn(0f, 1f)) }
            } else {
                null
            }
            return PerceptionResolution(
                status = if (status == PerceptionResolution.Status.RESOLVED && target == null) {
                    PerceptionResolution.Status.NOT_FOUND
                } else {
                    status
                },
                target = target,
                level = PerceptionResolution.Level.ACCESSIBILITY,
                reason = r.reason,
            )
        }
    }
}
