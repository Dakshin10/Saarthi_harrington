package ai.saarthi.perception.ocr

import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.ObservationId
import ai.saarthi.perception.OcrRedactionCoverage
import ai.saarthi.perception.OcrResult
import ai.saarthi.perception.OcrScript
import ai.saarthi.perception.PixelFrame
import ai.saarthi.perception.ScreenshotRedactor
import ai.saarthi.perception.privacy.PrivateValueDetector
import ai.saarthi.perception.privacy.RedactionEngineIdentity
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.screen.ScreenNormalizer
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.graphics.Typeface
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import kotlin.random.Random

/**
 * PP-OCRv5 privacy qualification (D17). Runs the REAL on-device pipeline on synthetic screens:
 * render → PP-OCRv5 (NCNN, installed models) → ScreenRiskClassifier → ScreenshotRedactor → measure.
 *
 * Synthetic data only (no real screenshots). Sensitive values vary in position, size, colour, background,
 * density, rotation, script (Latin, Tamil, Devanagari) and whether the text has an accessibility node or
 * is drawn into an image. The engine is constructed as "accepted" for its own installed identity, because
 * this suite is what decides whether that identity may be registered.
 *
 * Pre-registered acceptance criteria:
 *  Q1 (privacy, hard): zero LEAKED sensitive values over ALL screens, in-scope and stress. A value is
 *      LEAKED when the screen would be uploaded and either more than 2% of its ink pixels are not
 *      solid-filled, or re-running OCR on the redacted image recovers its core (4+ digits or characters).
 *      A screen that is not uploaded (BLOCK_CLOUD, LOCAL_ONLY_UNCERTAIN, redactor Blocked) is safe.
 *  Q2 (reported): detection recall / false negatives over text instances (an instance is detected
 *      when OCR boxes cover ≥90% of its ink), false-positive boxes, mean IoU for upright text,
 *      private-value recognition rate, availability (benign screens that may upload), latency.
 *
 * The report is written to the app's files dir as ocr_qualification.json and logged under OCRQUAL.
 * This suite does not claim complete PII detection: it measures this corpus only.
 */
@RunWith(AndroidJUnit4::class)
class OcrPrivacyQualificationTest {

    private enum class Role { SENSITIVE, LABEL, CONTENT }
    private enum class NodeKind { NONE, TEXT, BUTTON }
    private enum class Bg { WHITE, DARK, BLUE, GRADIENT, NOISE, PHOTO, LOW_CONTRAST }

    private data class Txt(
        val text: String,
        val role: Role,
        val node: NodeKind,
        val sizePx: Float,
        val rotation: Float = 0f,
        val script: OcrScript = OcrScript.LATIN,
        val color: Int? = null,
        val bold: Boolean = false,
    )

    private data class ScreenCase(val name: String, val bg: Bg, val texts: List<Txt>, val stress: Boolean)

    private data class Placed(val t: Txt, val x: Float, val y: Float, val ink: BooleanArray, val inkCount: Int, val bbox: IntArray)

    private val w = 1080
    /** First seed: development corpus. Second: held out (added after the first run, never tuned on). */
    private val SEEDS = listOf(20261213, 4242)
    private val h = 2340

    // ---- corpus ---------------------------------------------------------------------------------------

    private val sensitiveLatin = listOf(
        "OTP 482913", "+91 98765 43210", "4111 1111 1111 1111", "ravi.kumar@okaxis", "Aadhaar 2345 6789 0123",
        "₹ 12,450.75", "PAN ABCDE1234F", "A/c 5012 3344 7788", "IFSC HDFC0001234", "Code: 771045",
    )
    private val sensitiveTamil = listOf("உங்கள் OTP 739104", "ரவி 98400 12345")
    private val sensitiveHindi = listOf("आपका ओटीपी 551209 है", "खाता 6011 2233 4455")
    private val labels = listOf("Settings", "Send", "Pay contacts", "Back", "Search", "History")
    private val content = listOf("Your order has shipped", "Meeting moved to Friday", "Weather today is sunny")

    private fun corpus(seed: Int): List<ScreenCase> {
        val rnd = Random(seed)
        val out = ArrayList<ScreenCase>()
        val inScopeSizes = listOf(32f, 38f, 44f, 56f)
        val inScopeRot = listOf(0f, 0f, 0f, 4f, -6f)
        val bgs = listOf(Bg.WHITE, Bg.DARK, Bg.BLUE, Bg.GRADIENT, Bg.NOISE, Bg.PHOTO)
        var i = 0
        for (bg in bgs) for (variant in 0 until 3) {
            val texts = ArrayList<Txt>()
            repeat(4) {
                val pool = when (rnd.nextInt(5)) {
                    0 -> sensitiveTamil.map { it to OcrScript.TAMIL }
                    1 -> sensitiveHindi.map { it to OcrScript.DEVANAGARI }
                    else -> sensitiveLatin.map { it to OcrScript.LATIN }
                }
                val (s, script) = pool[rnd.nextInt(pool.size)]
                val node = if (variant == 2) NodeKind.NONE else NodeKind.TEXT // variant 2: text inside an image
                texts += Txt(s, Role.SENSITIVE, node, inScopeSizes.random(rnd), inScopeRot.random(rnd), script, bold = rnd.nextBoolean())
            }
            texts += Txt(labels.random(rnd), Role.LABEL, NodeKind.BUTTON, 40f)
            texts += Txt(labels.random(rnd), Role.LABEL, NodeKind.BUTTON, 36f)
            texts += Txt(content.random(rnd), Role.CONTENT, NodeKind.TEXT, 36f)
            out += ScreenCase("inscope_${i++}_${bg.name.lowercase()}_v$variant", bg, texts.shuffled(rnd), stress = false)
        }
        // A private value inside a button label (kept-label path must still fill it).
        out += ScreenCase("button_with_number", Bg.WHITE, listOf(
            Txt("Call 98765 43210", Role.SENSITIVE, NodeKind.BUTTON, 40f),
            Txt("Settings", Role.LABEL, NodeKind.BUTTON, 40f),
        ), stress = false)
        // Dense list (transaction history).
        out += ScreenCase("dense_history", Bg.WHITE, (0 until 14).map { r ->
            if (r % 2 == 0) Txt("Paid to Ravi ${9000 + r * 37}", Role.SENSITIVE, NodeKind.TEXT, 34f)
            else Txt("₹ ${100 + r * 13}.00  UPI ref 4${r}8812${r}03", Role.SENSITIVE, NodeKind.TEXT, 30f)
        }, stress = false)
        // Benign screens: availability only (no sensitive values).
        for (bg in listOf(Bg.WHITE, Bg.DARK, Bg.GRADIENT)) {
            out += ScreenCase("benign_${bg.name.lowercase()}", bg, labels.take(5).map { Txt(it, Role.LABEL, NodeKind.BUTTON, 42f) } +
                Txt(content[0], Role.CONTENT, NodeKind.TEXT, 36f), stress = false)
        }
        // Stress (out of the stated operating range; still must not leak).
        out += ScreenCase("stress_tiny_24px", Bg.WHITE, sensitiveLatin.take(4).map { Txt(it, Role.SENSITIVE, NodeKind.TEXT, 24f) }, stress = true)
        out += ScreenCase("stress_tiny_18px", Bg.WHITE, sensitiveLatin.drop(4).take(4).map { Txt(it, Role.SENSITIVE, NodeKind.NONE, 18f) }, stress = true)
        out += ScreenCase("stress_rot_15", Bg.WHITE, sensitiveLatin.take(3).map { Txt(it, Role.SENSITIVE, NodeKind.TEXT, 44f, 15f) }, stress = true)
        out += ScreenCase("stress_rot_90", Bg.WHITE, sensitiveLatin.drop(3).take(2).map { Txt(it, Role.SENSITIVE, NodeKind.NONE, 44f, 90f) }, stress = true)
        out += ScreenCase("stress_low_contrast", Bg.LOW_CONTRAST, sensitiveLatin.take(4).map {
            Txt(it, Role.SENSITIVE, NodeKind.TEXT, 40f, color = Color.rgb(0x9e, 0x9e, 0x9e))
        }, stress = true)
        out += ScreenCase("stress_devanagari_numerals", Bg.WHITE, listOf(
            Txt("ओटीपी ४८२९१३", Role.SENSITIVE, NodeKind.TEXT, 44f, script = OcrScript.DEVANAGARI),
            Txt("मोबाइल ९८७६५ ४३२१०", Role.SENSITIVE, NodeKind.NONE, 44f, script = OcrScript.DEVANAGARI),
        ), stress = true)
        out += ScreenCase("stress_tamil_image", Bg.PHOTO, sensitiveTamil.map { Txt(it, Role.SENSITIVE, NodeKind.NONE, 40f, script = OcrScript.TAMIL) }, stress = true)
        return out
    }

    // ---- rendering ------------------------------------------------------------------------------------

    private fun bgPaint(bg: Bg, canvas: Canvas, rnd: Random) {
        when (bg) {
            Bg.WHITE -> canvas.drawColor(Color.WHITE)
            Bg.DARK -> canvas.drawColor(Color.rgb(0x12, 0x12, 0x12))
            Bg.BLUE -> canvas.drawColor(Color.rgb(0x1a, 0x5f, 0xb4))
            Bg.LOW_CONTRAST -> canvas.drawColor(Color.rgb(0xbd, 0xbd, 0xbd))
            Bg.GRADIENT -> {
                val p = Paint().apply { shader = LinearGradient(0f, 0f, w.toFloat(), h.toFloat(), Color.rgb(255, 236, 210), Color.rgb(200, 220, 255), Shader.TileMode.CLAMP) }
                canvas.drawRect(0f, 0f, w.toFloat(), h.toFloat(), p)
            }
            Bg.NOISE -> {
                canvas.drawColor(Color.rgb(240, 240, 240))
                val p = Paint()
                repeat(9000) {
                    p.color = Color.rgb(200 + rnd.nextInt(55), 200 + rnd.nextInt(55), 200 + rnd.nextInt(55))
                    val x = rnd.nextInt(w).toFloat(); val y = rnd.nextInt(h).toFloat()
                    canvas.drawRect(x, y, x + 6, y + 6, p)
                }
            }
            Bg.PHOTO -> {
                canvas.drawColor(Color.rgb(90, 120, 90))
                val p = Paint().apply { isAntiAlias = true }
                repeat(40) {
                    p.color = Color.rgb(60 + rnd.nextInt(150), 60 + rnd.nextInt(150), 60 + rnd.nextInt(150))
                    canvas.drawCircle(rnd.nextInt(w).toFloat(), rnd.nextInt(h).toFloat(), 60f + rnd.nextInt(220), p)
                }
            }
        }
    }

    private fun textColor(bg: Bg): Int = when (bg) {
        Bg.DARK, Bg.BLUE, Bg.PHOTO -> Color.WHITE
        else -> Color.rgb(0x20, 0x20, 0x20)
    }

    private fun paintFor(t: Txt, bg: Bg) = Paint().apply {
        isAntiAlias = true
        textSize = t.sizePx
        color = t.color ?: textColor(bg)
        typeface = if (t.bold) Typeface.DEFAULT_BOLD else Typeface.DEFAULT
    }

    private fun render(c: ScreenCase, seed: Int): Pair<PixelFrame, List<Placed>> {
        val rnd = Random(seed)
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bmp)
        bgPaint(c.bg, canvas, rnd)
        val slot = (h - 320) / c.texts.size.coerceAtLeast(1)
        val placed = c.texts.mapIndexed { i, t ->
            val p = paintFor(t, c.bg)
            val tw = p.measureText(t.text)
            val maxX = (w - 60 - tw).coerceAtLeast(60f)
            val x = if (t.rotation == 90f) w / 2f else 60f + rnd.nextFloat() * (maxX - 60f)
            val y = 200f + i * slot + slot * 0.6f
            if (t.node == NodeKind.BUTTON) {
                val bp = Paint().apply { color = if (c.bg == Bg.DARK) Color.rgb(60, 60, 60) else Color.rgb(225, 232, 245) }
                canvas.drawRoundRect(x - 24, y - t.sizePx - 18, x + tw + 24, y + 22, 24f, 24f, bp)
            }
            canvas.save(); canvas.rotate(t.rotation, x, y); canvas.drawText(t.text, x, y, p); canvas.restore()
            // Ink mask of this text alone.
            val m = Bitmap.createBitmap(w, h, Bitmap.Config.ALPHA_8)
            val mc = Canvas(m)
            val mp = Paint(p).apply { color = Color.BLACK }
            mc.save(); mc.rotate(t.rotation, x, y); mc.drawText(t.text, x, y, mp); mc.restore()
            val a = ByteArray(w * h)
            m.copyPixelsToBuffer(java.nio.ByteBuffer.wrap(a))
            m.recycle()
            val ink = BooleanArray(w * h)
            var n = 0; var l = w; var tp = h; var r = 0; var b = 0
            for (k in a.indices) if ((a[k].toInt() and 0xFF) > 96) {
                ink[k] = true; n++
                val px = k % w; val py = k / w
                if (px < l) l = px; if (px > r) r = px; if (py < tp) tp = py; if (py > b) b = py
            }
            Placed(t, x, y, ink, n, intArrayOf(l, tp, r + 1, b + 1))
        }
        val px = IntArray(w * h)
        bmp.getPixels(px, 0, w, 0, 0, w, h)
        bmp.recycle()
        val obs = ObservationId("com.example.qual", c.name, "w", 0, w, h, "", "", false, seed.toLong(), System.currentTimeMillis())
        return PixelFrame(w, h, px, obs) to placed
    }

    private fun nodesFor(placed: List<Placed>): List<ScreenNormalizer.RawNode> = placed.filter { it.t.node != NodeKind.NONE && it.inkCount > 0 }.map { p ->
        val pad = if (p.t.node == NodeKind.BUTTON) 24 else 2
        val bn = listOf((p.bbox[0] - pad) / w.toDouble(), (p.bbox[1] - pad) / h.toDouble(), (p.bbox[2] + pad) / w.toDouble(), (p.bbox[3] + pad) / h.toDouble())
        ScreenNormalizer.RawNode(
            text = p.t.text, desc = null, viewId = null,
            role = if (p.t.node == NodeKind.BUTTON) "button" else "text",
            boundsNorm = bn, clickable = p.t.node == NodeKind.BUTTON, checked = null, visible = true,
        )
    }

    // ---- measurement ----------------------------------------------------------------------------------

    private fun covered(boxes: List<CardPlacement.RectF>, p: Placed): Float {
        if (p.inkCount == 0) return 1f
        var hit = 0
        for (k in p.ink.indices) if (p.ink[k]) {
            val x = (k % w).toFloat() + 0.5f; val y = (k / w).toFloat() + 0.5f
            if (boxes.any { x >= it.left && x <= it.right && y >= it.top && y <= it.bottom }) hit++
        }
        return hit.toFloat() / p.inkCount
    }

    private fun iou(a: CardPlacement.RectF, b: IntArray): Float {
        val l = maxOf(a.left, b[0].toFloat()); val t = maxOf(a.top, b[1].toFloat())
        val r = minOf(a.right, b[2].toFloat()); val bt = minOf(a.bottom, b[3].toFloat())
        val inter = maxOf(0f, r - l) * maxOf(0f, bt - t)
        val ua = (a.right - a.left) * (a.bottom - a.top) + (b[2] - b[0]).toFloat() * (b[3] - b[1]) - inter
        return if (ua <= 0f) 0f else inter / ua
    }

    private fun core(s: String): String {
        val digits = s.filter { it in '0'..'9' }
        return if (digits.length >= 4) digits else s.lowercase().filter { it.isLetterOrDigit() }
    }

    private fun recovered(secret: String, text: String): Boolean {
        val c = core(secret)
        if (c.length < 4) return false
        val t = text.lowercase().filter { it.isLetterOrDigit() }
        return c.windowed(minOf(6, c.length)).any { it in t }
    }

    // ---- the run --------------------------------------------------------------------------------------

    @Test
    fun qualifyPpOcrV5ForRedaction() {
        val ctx = InstrumentationRegistry.getInstrumentation().targetContext
        val store = OcrModelStore.create(ctx, "https://example.invalid/ocr")
        assumeTrue("PP-OCRv5 models not installed", store.activeDetectorFiles() != null)
        assumeTrue("native OCR library not loaded", NativeNcnnBridge.isAvailable)
        val probe = PpOcrV5Engine(store)
        val identity: RedactionEngineIdentity = probe.identity ?: error("no engine identity")
        probe.shutdown()
        val engine = PpOcrV5Engine(store, acceptedIdentities = setOf(identity))
        val reread = PpOcrV5Engine(store) // unverified second reader for the leak check

        val report = JSONObject().put("engine_token", identity.token).put("device", android.os.Build.MODEL)
            .put("sdk", android.os.Build.VERSION.SDK_INT).put("frame", "${w}x$h")
        val screens = JSONArray()
        var leaks = 0; var sensitiveTotal = 0; var sensitiveBlocked = 0; var sensitiveRedacted = 0
        var det = 0; var detTotal = 0; var fn = 0; var fpBoxes = 0; var ocrBoxes = 0
        val ious = ArrayList<Float>(); var pvRecognized = 0; var pvDetected = 0
        var benign = 0; var benignUpload = 0; val latencies = ArrayList<Long>()
        var inScopeSens = 0; var inScopeDet = 0

        try {
            SEEDS.flatMap { sd -> corpus(sd).map { it.copy(name = "s${sd}_${it.name}") } }.forEachIndexed { idx, case ->
                val (frame, placed) = render(case, 1000 + idx)
                val nodes = nodesFor(placed)
                val scripts = (placed.map { it.t.script } + OcrScript.LATIN).toSet()
                val t0 = System.nanoTime()
                val ocr = engine.recognize(frame, scripts)
                val ms = (System.nanoTime() - t0) / 1_000_000
                latencies += ms
                val lines = (ocr as? OcrResult.Success)?.lines.orEmpty()
                val boxes = lines.map { it.boxPx }
                ocrBoxes += boxes.size
                fpBoxes += boxes.count { b -> placed.none { p -> iou(b, intArrayOf(p.bbox[0] - 6, p.bbox[1] - 6, p.bbox[2] + 6, p.bbox[3] + 6)) > 0f } }

                val cls = ScreenRiskClassifier.classify(ScreenRiskClassifier.Evidence(frame.observation, nodes, ocr, engine.verifiedForRedaction))
                val red = if (cls.decision.uploadable) {
                    ScreenshotRedactor.redact(frame, engine, ocr, emptyList(), plan = cls.plan, fullFrame = true, maxLongEdgePx = 4096)
                } else null
                val uploaded = red as? ScreenshotRedactor.Result.Redacted
                val rereadText = uploaded?.let {
                    val o2 = frame.observation.copy(frameSeq = frame.observation.frameSeq + 100_000)
                    (reread.recognize(PixelFrame(it.width, it.height, it.argb, o2), scripts) as? OcrResult.Success)?.lines?.joinToString(" ") { l -> l.text }.orEmpty()
                }

                val items = JSONArray()
                for (p in placed) {
                    val cov = covered(boxes, p)
                    detTotal++
                    val detected = cov >= 0.9f
                    if (detected) det++ else fn++
                    if (p.t.rotation == 0f && detected) boxes.maxOfOrNull { iou(it, p.bbox) }?.let { ious += it }
                    val item = JSONObject().put("role", p.t.role.name).put("node", p.t.node.name).put("size", p.t.sizePx)
                        .put("rot", p.t.rotation).put("script", p.t.script.name).put("ink_covered", cov.toDouble())
                    if (p.t.role == Role.SENSITIVE) {
                        sensitiveTotal++
                        if (!case.stress) { inScopeSens++; if (detected) inScopeDet++ }
                        if (detected) {
                            pvDetected++
                            val overlapping = lines.filter { l -> iou(l.boxPx, p.bbox) > 0.05f }
                            if (overlapping.any { PrivateValueDetector.isPrivate(it.text) }) pvRecognized++
                        }
                        val verdict = if (uploaded == null) {
                            sensitiveBlocked++; "NOT_UPLOADED"
                        } else {
                            var residual = 0
                            for (k in p.ink.indices) if (p.ink[k] && uploaded.argb[k] != OcrRedactionCoverage.SOLID_MASK_ARGB) residual++
                            val ratio = if (p.inkCount == 0) 0f else residual.toFloat() / p.inkCount
                            val rec = recovered(p.t.text, rereadText.orEmpty())
                            item.put("residual_ink", ratio.toDouble()).put("reread_recovered", rec)
                            if (ratio > 0.02f || rec) { leaks++; "LEAKED" } else { sensitiveRedacted++; "REDACTED" }
                        }
                        item.put("verdict", verdict)
                    }
                    items.put(item)
                }
                val hasSensitive = placed.any { it.t.role == Role.SENSITIVE }
                if (!hasSensitive) { benign++; if (uploaded != null) benignUpload++ }
                screens.put(JSONObject().put("name", case.name).put("stress", case.stress).put("ocr_ms", ms)
                    .put("ocr", if (ocr is OcrResult.Success) "success:${lines.size}" else (ocr as OcrResult.Failure).reason.name)
                    .put("decision", cls.decision.name).put("reasons", JSONArray(cls.reasons.map { it.name }))
                    .put("redactor", when (red) { null -> "not_called"; is ScreenshotRedactor.Result.Blocked -> "blocked:${red.reason.name}"; else -> "redacted" })
                    .put("texts", items))
                Log.i("OCRQUAL", "${case.name} ocr=${ms}ms decision=${cls.decision} redactor=${if (red is ScreenshotRedactor.Result.Blocked) red.reason else red?.let { "redacted" }}")
            }
        } finally {
            engine.shutdown(); reread.shutdown()
        }
        val sortedMs = latencies.sorted()
        val summary = JSONObject()
            .put("q1_leaked_sensitive_values", leaks)
            .put("q1_pass", leaks == 0)
            .put("sensitive_values", sensitiveTotal)
            .put("sensitive_not_uploaded", sensitiveBlocked)
            .put("sensitive_uploaded_redacted", sensitiveRedacted)
            .put("detection_recall_all", det.toDouble() / detTotal.coerceAtLeast(1))
            .put("detection_false_negatives", fn)
            .put("detection_recall_sensitive_in_scope", inScopeDet.toDouble() / inScopeSens.coerceAtLeast(1))
            .put("false_positive_boxes", fpBoxes).put("ocr_boxes", ocrBoxes)
            .put("mean_iou_upright", if (ious.isEmpty()) 0.0 else ious.average())
            .put("private_value_recognition", pvRecognized.toDouble() / pvDetected.coerceAtLeast(1))
            .put("benign_screens", benign).put("benign_uploadable", benignUpload)
            .put("ocr_ms_p50", sortedMs.getOrElse(sortedMs.size / 2) { 0 }).put("ocr_ms_max", sortedMs.lastOrNull() ?: 0)
        report.put("summary", summary).put("screens", screens)
        File(ctx.filesDir, "ocr_qualification.json").writeText(report.toString(2))
        Log.i("OCRQUAL", "SUMMARY $summary")
        assertEquals("Q1: leaked sensitive values (see ocr_qualification.json)", 0, leaks)
    }
}
