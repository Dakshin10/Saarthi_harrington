package ai.saarthi.perception

import ai.saarthi.overlay.CardPlacement
import kotlin.math.abs
import kotlin.math.ceil

/**
 * Visual intelligence Phase 3 — fail-closed, on-device redaction of a screen crop before any cloud upload.
 *
 * Replaces (for cloud vision) the older Circle blur, which skipped clickable rows and could not see
 * text without accessibility nodes. Rules:
 * - Needs a real OCR result from an engine marked [OcrEngine.verifiedForRedaction]; otherwise BLOCKED.
 * - Every OCR text line in the crop is pixelated. No word is treated as safe (no allowlist).
 * - Accessibility text/input/web regions passed in [protectedBoxesPx] are pixelated too.
 * - Edge-dense areas (likely text) not covered by OCR, protected boxes, icon-shaped visual candidates or
 *   a candidate's outline band are measured; above [maxUncoveredRatio] the upload is BLOCKED (text OCR may have missed).
 * - A frame showing Saarthi's own overlay is BLOCKED.
 * - Output: a crop around the candidates, long edge ≤ [maxLongEdgePx], plus numbered marks.
 *
 * Selective Cloud Vision (redactor v2):
 * - With a [ScreenRiskClassifier.RedactionPlan] only the plan's lines (private values, content text) and
 *   editable fields are SOLID-filled; short control labels stay readable. Without a plan every text line
 *   is redacted (legacy, stricter).
 * - The engine must report its exact [OcrEngine.identity]; the plan must belong to this frame.
 * - After filling, and again after downscaling, every filled region is re-read from the actual pixels;
 *   one unfilled pixel blocks the upload. Filled regions are reported (output px) so the transport can
 *   repaint them after drawing marks and the server can re-check them in the JPEG.
 * Pure Kotlin; JPEG encoding and mark numbers are drawn by the Android transport.
 */
object ScreenshotRedactor {
    const val VERSION = "2"
    const val MODE_PRIVATE_VALUES = "private_values"
    const val MODE_ALL_TEXT = "all_text"
    const val MAX_REGIONS = 256
    const val BLOCK_PX = 12
    const val PAD_PX = 32
    const val DEFAULT_MAX_LONG_EDGE = 768

    enum class BlockReason {
        INVALID_FRAME, OVERLAY_IN_FRAME, NO_OCR_ENGINE, OCR_ENGINE_NOT_VERIFIED, OCR_FAILED,
        NO_CANDIDATES, TEXT_NOT_COVERED, NO_ENGINE_IDENTITY, PLAN_STALE, REDACTION_NOT_VERIFIED, TOO_MANY_REGIONS,
    }

    data class Mark(val number: Int, val candidateId: String, val boxInCrop: CardPlacement.RectF)

    data class Attestation(
        val engineId: String,
        val verified: Boolean,
        val ocrLinesRedacted: Int,
        val uncoveredTextRatio: Float,
        val redactorVersion: String = VERSION,
        val engineVersion: String = "",
        val modelSha256: String = "",
        val mode: String = MODE_ALL_TEXT,
        /** Solid-filled regions in output image px (exact, after downscaling). */
        val regions: List<CardPlacement.RectF> = emptyList(),
    )

    sealed interface Result {
        class Redacted(
            val width: Int,
            val height: Int,
            /** Row-major ARGB of the redacted, downscaled crop. In memory only. */
            val argb: IntArray,
            val marks: List<Mark>,
            val attestation: Attestation,
            /** The crop's rectangle in display px: maps a box in this image back to the screen. */
            val cropDisplayPx: CardPlacement.RectF? = null,
        ) : Result

        data class Blocked(val reason: BlockReason) : Result
    }

    fun redact(
        frame: PixelFrame,
        engine: OcrEngine?,
        ocr: OcrResult?,
        candidates: List<PerceptionCandidate>,
        protectedBoxesPx: List<CardPlacement.RectF> = emptyList(),
        maxLongEdgePx: Int = DEFAULT_MAX_LONG_EDGE,
        maxUncoveredRatio: Float = 0f,
        plan: ai.saarthi.perception.privacy.ScreenRiskClassifier.RedactionPlan? = null,
        /**
         * Gemini-primary grounding: upload the whole frame (still redacted) so the model can find targets the
         * phone has no candidate for. Device candidates are then optional: they become marks and tell the
         * uncovered-text check which edges are controls, not missed text.
         */
        fullFrame: Boolean = false,
    ): Result {
        if (!frame.isValid) return Result.Blocked(BlockReason.INVALID_FRAME)
        if (frame.observation.overlayInFrame) return Result.Blocked(BlockReason.OVERLAY_IN_FRAME)
        if (engine == null) return Result.Blocked(BlockReason.NO_OCR_ENGINE)
        if (!engine.verifiedForRedaction) return Result.Blocked(BlockReason.OCR_ENGINE_NOT_VERIFIED)
        if (ocr !is OcrResult.Success) return Result.Blocked(BlockReason.OCR_FAILED)
        val identity = engine.identity ?: return Result.Blocked(BlockReason.NO_ENGINE_IDENTITY)
        if (plan != null && plan.observation != frame.observation) return Result.Blocked(BlockReason.PLAN_STALE)

        val cands = candidates.filter { BoxMath.isValid(it.boundsPx) && it.visible }
        if (cands.isEmpty() && !fullFrame) return Result.Blocked(BlockReason.NO_CANDIDATES)
        val coverage = OcrRedactionCoverage.verify(frame, engine, ocr, cands)
        if (coverage !is OcrRedactionCoverage.CoverageResult.Verified) {
            return Result.Blocked(BlockReason.OCR_FAILED)
        }

        // Display px → frame px.
        val sx = frame.width.toFloat() / frame.observation.displayWidthPx.coerceAtLeast(1)
        val sy = frame.height.toFloat() / frame.observation.displayHeightPx.coerceAtLeast(1)
        fun toFrame(r: CardPlacement.RectF) = CardPlacement.RectF(r.left * sx, r.top * sy, r.right * sx, r.bottom * sy)
        val candBoxes = cands.map { toFrame(it.boundsPx!!) }

        val union = if (fullFrame) {
            CardPlacement.RectF(0f, 0f, frame.width.toFloat(), frame.height.toFloat())
        } else {
            CardPlacement.RectF(
                candBoxes.minOf { it.left } - PAD_PX,
                candBoxes.minOf { it.top } - PAD_PX,
                candBoxes.maxOf { it.right } + PAD_PX,
                candBoxes.maxOf { it.bottom } + PAD_PX,
            )
        }
        val crop = BoxMath.clipToScreen(union, frame.width, frame.height) ?: return Result.Blocked(BlockReason.NO_CANDIDATES)
        val cx = crop.left.toInt()
        val cy = crop.top.toInt()
        val cw = (crop.right.toInt() - cx).coerceAtLeast(1)
        val ch = (crop.bottom.toInt() - cy).coerceAtLeast(1)

        val textBoxes = ocr.lines.map { it.boxPx }.filter { BoxMath.isValid(it) }
        val protectedFrame = protectedBoxesPx.filter { BoxMath.isValid(it) }.map(::toFrame)
        // Icon-shaped visual candidates are what we ask about; their strokes are not text.
        val iconBoxes = cands.zip(candBoxes)
            .filter { (c, b) -> c.interactivity == Interactivity.VISUAL_CONTROL && isIconShaped(b) }
            .map { it.second }
        // Other candidates (buttons, rows): only their outline is exempt; text inside must be OCR-covered.
        val outlines = cands.zip(candBoxes).filter { (c, b) -> !(c.interactivity == Interactivity.VISUAL_CONTROL && isIconShaped(b)) }.map { it.second }

        // 1. Uncovered-text check on the original pixels.
        val uncovered = uncoveredEdgeRatio(frame, cx, cy, cw, ch, textBoxes + protectedFrame + iconBoxes, outlines)
        if (uncovered > maxUncoveredRatio) return Result.Blocked(BlockReason.TEXT_NOT_COVERED)

        // 2. Copy the crop. Pixelate first (legacy candidate text), then solid-fill, so no fill is averaged away.
        val px = IntArray(cw * ch)
        for (y in 0 until ch) System.arraycopy(frame.argb, (cy + y) * frame.width + cx, px, y * cw, cw)
        val solidFrame: List<CardPlacement.RectF>
        val pixelFrame: List<CardPlacement.RectF>
        if (plan != null) {
            solidFrame = plan.ocrBoxesFramePx.filter { BoxMath.isValid(it) } + protectedFrame +
                plan.protectedDisplayPx.filter { BoxMath.isValid(it) }.map(::toFrame)
            pixelFrame = emptyList()
        } else {
            solidFrame = coverage.nonCandidateBoxes
            pixelFrame = coverage.candidateBoxes + protectedFrame
        }
        for (b in pixelFrame) {
            val c = clipToCrop(b, cx, cy, cw, ch) ?: continue
            pixelate(px, cw, ch, c[0], c[1], c[2], c[3])
        }
        val solidCrop = solidFrame.mapNotNull { clipToCrop(it, cx, cy, cw, ch) }
        for (c in solidCrop) fill(px, cw, c)
        if (!allFilled(px, cw, solidCrop)) return Result.Blocked(BlockReason.REDACTION_NOT_VERIFIED)
        val redactedLines = plan?.let { it.ocrBoxesFramePx.size } ?: (coverage.nonCandidateBoxes.size + coverage.candidateBoxes.size)

        // 3. Downscale to the long-edge cap (nearest neighbour: filled pixels stay exactly filled).
        val scale = minOf(1f, maxLongEdgePx.toFloat() / maxOf(cw, ch))
        val ow = maxOf(1, (cw * scale).toInt())
        val oh = maxOf(1, (ch * scale).toInt())
        val out = if (scale >= 1f) px else downscale(px, cw, ch, ow, oh)
        val regions = if (scale >= 1f) solidCrop else solidCrop.mapNotNull { mapRegion(it, cw, ch, ow, oh) }
        if (regions.size > MAX_REGIONS) return Result.Blocked(BlockReason.TOO_MANY_REGIONS)
        if (!allFilled(out, ow, regions)) return Result.Blocked(BlockReason.REDACTION_NOT_VERIFIED)

        // 4. Marks in output coordinates, numbered top-to-bottom, left-to-right.
        val marks = cands.zip(candBoxes)
            .sortedWith(compareBy({ it.second.top }, { it.second.left }))
            .mapIndexed { i, (c, b) ->
                Mark(
                    i + 1,
                    c.id,
                    CardPlacement.RectF((b.left - cx) * scale, (b.top - cy) * scale, (b.right - cx) * scale, (b.bottom - cy) * scale),
                )
            }
        val cropDisplay = CardPlacement.RectF(cx / sx, cy / sy, (cx + cw) / sx, (cy + ch) / sy)
        val attestation = Attestation(
            engineId = identity.engineId,
            verified = true,
            ocrLinesRedacted = redactedLines,
            uncoveredTextRatio = uncovered,
            engineVersion = identity.engineVersion,
            modelSha256 = identity.modelSha256,
            mode = if (plan != null) MODE_PRIVATE_VALUES else MODE_ALL_TEXT,
            regions = regions.map { CardPlacement.RectF(it[0].toFloat(), it[1].toFloat(), it[2].toFloat(), it[3].toFloat()) },
        )
        return Result.Redacted(ow, oh, out, marks, attestation, cropDisplay)
    }

    /** Share of 4×4 cells in the crop that hold strong edges but lie outside every [covered] box. */
    fun uncoveredEdgeRatio(
        frame: PixelFrame,
        cx: Int,
        cy: Int,
        cw: Int,
        ch: Int,
        covered: List<CardPlacement.RectF>,
        outlineOnly: List<CardPlacement.RectF> = emptyList(),
    ): Float {
        val cell = CELL
        // One-cell tolerance: an edge pixel sits just outside the shape it outlines.
        val coveredIn = covered.map { inflate(it, cell.toFloat()) }
        val bandsOuter = outlineOnly.map { inflate(it, cell.toFloat()) }
        val bandsInner = outlineOnly.map { inflate(it, -cell.toFloat()) }
        val gw = cw / cell
        val gh = ch / cell
        if (gw < 2 || gh < 2) return 0f
        var total = 0
        var uncovered = 0
        for (gy in 0 until gh) {
            for (gx in 0 until gw) {
                total++
                val x0 = cx + gx * cell
                val y0 = cy + gy * cell
                if (!cellHasEdge(frame, x0, y0, cell)) continue
                val c = CardPlacement.RectF(x0.toFloat(), y0.toFloat(), (x0 + cell).toFloat(), (y0 + cell).toFloat())
                val inCovered = coveredIn.any { BoxMath.containment(c, it) >= 0.5f }
                val onOutline = bandsOuter.indices.any { i ->
                    BoxMath.containment(c, bandsOuter[i]) >= 0.5f && BoxMath.containment(c, bandsInner[i]) < 0.5f
                }
                if (!inCovered && !onOutline) uncovered++
            }
        }
        return if (total == 0) 0f else uncovered.toFloat() / total
    }

    private const val CELL = 4

    /** [l, t, r, b) of [b] inside the crop, in crop px; null when it misses the crop. */
    private fun clipToCrop(b: CardPlacement.RectF, cx: Int, cy: Int, cw: Int, ch: Int): IntArray? {
        val l = kotlin.math.floor(b.left - cx).toInt().coerceIn(0, cw)
        val t = kotlin.math.floor(b.top - cy).toInt().coerceIn(0, ch)
        val r = ceil(b.right - cx).toInt().coerceIn(l, cw)
        val btm = ceil(b.bottom - cy).toInt().coerceIn(t, ch)
        return if (r > l && btm > t) intArrayOf(l, t, r, btm) else null
    }

    private fun fill(px: IntArray, w: Int, c: IntArray) {
        for (y in c[1] until c[3]) java.util.Arrays.fill(px, y * w + c[0], y * w + c[2], OcrRedactionCoverage.SOLID_MASK_ARGB)
    }

    /** Reads the pixels back: every pixel of every region must be the solid mask colour. */
    fun allFilled(px: IntArray, w: Int, regions: List<IntArray>): Boolean = regions.all { c ->
        (c[1] until c[3]).all { y -> (c[0] until c[2]).all { x -> px[y * w + x] == OcrRedactionCoverage.SOLID_MASK_ARGB } }
    }

    /** Exact image of a source region under [downscale]'s nearest-neighbour sampling; null if no pixel samples it. */
    private fun mapRegion(c: IntArray, sw: Int, sh: Int, dw: Int, dh: Int): IntArray? {
        val x0 = ((c[0].toLong() * dw + sw - 1) / sw).toInt()
        val x1 = ((c[2].toLong() * dw - 1) / sw).toInt().coerceAtMost(dw - 1)
        val y0 = ((c[1].toLong() * dh + sh - 1) / sh).toInt()
        val y1 = ((c[3].toLong() * dh - 1) / sh).toInt().coerceAtMost(dh - 1)
        return if (x1 >= x0 && y1 >= y0) intArrayOf(x0, y0, x1 + 1, y1 + 1) else null
    }

    private fun inflate(r: CardPlacement.RectF, d: Float) = CardPlacement.RectF(r.left - d, r.top - d, r.right + d, r.bottom + d)

    /** Roughly square and small: an icon rather than a labelled button or a row. */
    private fun isIconShaped(b: CardPlacement.RectF): Boolean {
        val w = b.right - b.left
        val h = b.bottom - b.top
        return w > 0f && h > 0f && w / h in 0.5f..2f && maxOf(w, h) <= 200f
    }

    private fun lum(c: Int): Int = (299 * ((c shr 16) and 0xFF) + 587 * ((c shr 8) and 0xFF) + 114 * (c and 0xFF)) / 1000

    private fun cellHasEdge(f: PixelFrame, x0: Int, y0: Int, cell: Int): Boolean {
        for (y in y0 until minOf(y0 + cell, f.height - 1)) {
            for (x in x0 until minOf(x0 + cell, f.width - 1)) {
                val c = lum(f.argb[y * f.width + x])
                if (abs(c - lum(f.argb[y * f.width + x + 1])) > EDGE_T || abs(c - lum(f.argb[(y + 1) * f.width + x])) > EDGE_T) return true
            }
        }
        return false
    }

    private const val EDGE_T = 40

    private fun pixelate(px: IntArray, w: Int, h: Int, l0: Int, t0: Int, r0: Int, b0: Int) {
        val l = l0.coerceIn(0, w)
        val t = t0.coerceIn(0, h)
        val r = r0.coerceIn(l, w)
        val b = b0.coerceIn(t, h)
        var by = t
        while (by < b) {
            var bx = l
            val ey = minOf(by + BLOCK_PX, b)
            while (bx < r) {
                val ex = minOf(bx + BLOCK_PX, r)
                // Block average, so no original pixel value survives inside the block.
                var rs = 0L
                var gs = 0L
                var bs = 0L
                var n = 0
                for (y in by until ey) for (x in bx until ex) {
                    val c = px[y * w + x]
                    rs += (c shr 16) and 0xFF; gs += (c shr 8) and 0xFF; bs += c and 0xFF; n++
                }
                val avg = (0xFF shl 24) or ((rs / n).toInt() shl 16) or ((gs / n).toInt() shl 8) or (bs / n).toInt()
                for (y in by until ey) for (x in bx until ex) px[y * w + x] = avg
                bx += BLOCK_PX
            }
            by += BLOCK_PX
        }
    }

    private fun downscale(src: IntArray, sw: Int, sh: Int, dw: Int, dh: Int): IntArray {
        val out = IntArray(dw * dh)
        for (y in 0 until dh) {
            val syy = (y * sh / dh).coerceAtMost(sh - 1)
            for (x in 0 until dw) out[y * dw + x] = src[syy * sw + (x * sw / dw).coerceAtMost(sw - 1)]
        }
        return out
    }
}
