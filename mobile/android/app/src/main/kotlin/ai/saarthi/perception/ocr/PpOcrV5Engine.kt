package ai.saarthi.perception.ocr

import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.OcrEngine
import ai.saarthi.perception.OcrFailure
import ai.saarthi.perception.OcrLine
import ai.saarthi.perception.OcrResult
import ai.saarthi.perception.OcrScript
import ai.saarthi.perception.PixelFrame
import ai.saarthi.perception.ScriptDetector
import ai.saarthi.perception.privacy.RedactionEngineIdentity
import ai.saarthi.perception.privacy.RedactionEngineRegistry
import android.content.ComponentCallbacks2
import java.util.concurrent.Callable
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

/**
 * On-device PP-OCRv5 mobile engine backed by Tencent NCNN (CPU-only).
 *
 * - Runs lazily on a single dedicated background worker thread with a 1,500 ms per-frame budget.
 * - Drops late results if a newer observation has started ([latestFrameSeq]).
 * - Keeps at most 2 script recognizers in memory via [OcrScriptRouter] (LRU).
 * - Releases native models on `onTrimMemory(TRIM_MEMORY_RUNNING_LOW+)` or [release].
 * - Never throws past [recognize]; degrades cleanly via [OcrResult.Failure].
 * - [verifiedForRedaction] is true only when the exact [identity] (engine id, installed model version and
 *   a SHA-256 over every installed model file) is in [acceptedIdentities]. Production builds pass an empty
 *   set (BuildConfig.REDACTION_ENGINES_ACCEPTED = ""), so the engine stays unverified there.
 */
class PpOcrV5Engine(
    private val modelStore: OcrModelStore,
    private val backend: OcrNativeBackend = NativeNcnnBridge,
    // fp16 *storage* without fp16 arithmetic was ~4x slower on the S24 FE (Exynos 2400e): one 736x1600
    // detection took 1,988 ms vs 506 ms in fp32. FP16 weight files still load; compute runs in fp32.
    private val useFp16: Boolean = false,
    private val frameBudgetMs: Long = DEFAULT_FRAME_BUDGET_MS,
    private val minConfidence: Float = CtcDecoder.DEFAULT_MIN_CONFIDENCE,
    private val executor: ExecutorService = newSingleThreadOcrExecutor(),
    private val ownsExecutor: Boolean = true,
    private val acceptedIdentities: Set<RedactionEngineIdentity> = emptySet(),
) : OcrEngine {

    override val id: String = ENGINE_ID

    override val verifiedForRedaction: Boolean
        get() = acceptedIdentities.isNotEmpty() && RedactionEngineRegistry.isAccepted(identity, acceptedIdentities)

    @Volatile private var identityCache: Pair<String, RedactionEngineIdentity?>? = null

    /** Hashes the installed model files once per installed version (a few MB; worker thread). */
    override val identity: RedactionEngineIdentity?
        get() {
            val dir = modelStore.activeVersionDir() ?: return null
            val files = dir.listFiles()?.filter { it.isFile }?.sortedBy { it.name }.orEmpty()
            val stamp = dir.absolutePath + files.joinToString("|") { "${it.name}:${it.length()}:${it.lastModified()}" }
            identityCache?.takeIf { it.first == stamp }?.let { return it.second }
            val id = modelSetSha256(files)?.let { RedactionEngineIdentity(ENGINE_ID, dir.name, it) }
            identityCache = stamp to id
            return id
        }

    private data class RecHandle(val netHandle: Long, val dict: List<String>)

    private var detHandle: Long = 0L
    private val router = OcrScriptRouter<RecHandle>(
        maxLoaded = OcrScriptRouter.DEFAULT_MAX_RECOGNIZERS,
        loader = ::loadRecognizer,
        onEvict = { _, h -> backend.releaseNet(h.netHandle) },
    )

    // Reused across every cropped box on the single OCR worker thread to avoid per-crop allocations.
    private val cropScratch = IntArray(CropPreprocessor.REC_TARGET_HEIGHT * CropPreprocessor.REC_MAX_WIDTH)
    private val latestFrameSeq = AtomicLong(-1L)
    private var activeTask: Pair<Future<OcrResult>, AtomicBoolean>? = null

    override fun supports(script: OcrScript): Boolean =
        script in setOf(OcrScript.LATIN, OcrScript.TAMIL, OcrScript.DEVANAGARI)

    override fun recognize(frame: PixelFrame, scripts: Set<OcrScript>): OcrResult {
        if (!frame.isValid) return OcrResult.Failure(OcrFailure.INVALID_INPUT, id)
        if (!backend.isAvailable) return OcrResult.Failure(OcrFailure.MODEL_NOT_AVAILABLE, id)

        val wanted = scripts.filter(::supports).ifEmpty { listOf(OcrScript.LATIN) }
        if (modelStore.activeDetectorFiles() == null) {
            return OcrResult.Failure(OcrFailure.MODEL_NOT_AVAILABLE, id)
        }
        val anyRecOnDisk = wanted.any { modelStore.activeRecognizerFiles(it) != null }
        if (!anyRecOnDisk) {
            return OcrResult.Failure(OcrFailure.MODEL_NOT_AVAILABLE, id)
        }

        val frameSeq = frame.observation.frameSeq
        latestFrameSeq.updateAndGet { prev -> maxOf(prev, frameSeq) }
        val cancelled = AtomicBoolean(false)
        synchronized(this) {
            activeTask?.second?.set(true)
            activeTask?.first?.cancel(true)
        }

        val future = try {
            executor.submit(Callable { runFrame(frame, wanted, frameSeq, cancelled) })
        } catch (_: Exception) {
            return OcrResult.Failure(OcrFailure.INFERENCE_FAILED, id)
        }
        synchronized(this) {
            activeTask = future to cancelled
        }

        return try {
            val result = future.get(frameBudgetMs, TimeUnit.MILLISECONDS)
            if (isStaleSeq(frameSeq) || cancelled.get()) {
                OcrResult.Failure(OcrFailure.TIMEOUT, id)
            } else {
                result
            }
        } catch (_: TimeoutException) {
            cancelled.set(true)
            future.cancel(true)
            OcrResult.Failure(OcrFailure.TIMEOUT, id)
        } catch (_: Exception) {
            cancelled.set(true)
            OcrResult.Failure(OcrFailure.INFERENCE_FAILED, id)
        }
    }

    fun onTrimMemory(level: Int) {
        if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) {
            releaseModels()
        }
    }

    fun releaseModels(): Future<*>? {
        synchronized(this) {
            activeTask?.second?.set(true)
            activeTask?.first?.cancel(true)
            activeTask = null
        }
        return runCatching {
            executor.submit {
                releaseLoadedHandlesOnWorker()
            }
        }.getOrNull()
    }

    fun shutdown() {
        releaseModels()
        if (ownsExecutor) {
            runCatching {
                executor.shutdown()
                executor.awaitTermination(2, TimeUnit.SECONDS)
            }
        }
    }

    private fun runFrame(
        frame: PixelFrame,
        wantedScripts: List<OcrScript>,
        frameSeq: Long,
        cancelled: AtomicBoolean,
    ): OcrResult {
        if (cancelled.get() || isStaleSeq(frameSeq)) {
            return OcrResult.Failure(OcrFailure.TIMEOUT, id)
        }
        val det = ensureDetectorLoaded()
            ?: return OcrResult.Failure(OcrFailure.MODEL_LOAD_FAILED, id)

        val dims = CropPreprocessor.computeDetectorDims(frame.width, frame.height)
            ?: return OcrResult.Failure(OcrFailure.INVALID_INPUT, id)
        val outDims = IntArray(2)
        val probMap = backend.detect(
            det,
            frame.argb,
            frame.width,
            frame.height,
            dims.targetW,
            dims.targetH,
            dims.padW,
            dims.padH,
            outDims,
        ) ?: return OcrResult.Failure(OcrFailure.INFERENCE_FAILED, id)

        if (cancelled.get() || isStaleSeq(frameSeq)) {
            return OcrResult.Failure(OcrFailure.TIMEOUT, id)
        }

        val boxes = DbPostProcessor.extractBoxes(
            probMap = probMap,
            mapW = outDims[0],
            mapH = outDims[1],
            resizeScale = dims.scale,
            frameW = frame.width,
            frameH = frame.height,
        )
        if (boxes.isEmpty()) {
            return OcrResult.Success(emptyList(), id, frame.observation)
        }

        val primaryScript = wantedScripts.first()
        val secondaryScripts = wantedScripts.drop(1)
        val loadedPrimary = router.getOrLoad(primaryScript)
        if (loadedPrimary == null && secondaryScripts.none { router.getOrLoad(it) != null }) {
            return OcrResult.Failure(OcrFailure.MODEL_LOAD_FAILED, id)
        }

        val lines = ArrayList<OcrLine>(boxes.size)
        for (detected in boxes) {
            if (cancelled.get() || Thread.currentThread().isInterrupted || isStaleSeq(frameSeq)) {
                return OcrResult.Failure(OcrFailure.TIMEOUT, id)
            }
            val crop = CropPreprocessor.cropForRecognition(frame, detected.boxPx, scratch = cropScratch) ?: continue
            val decoded = recognizeCrop(crop, primaryScript, secondaryScripts) ?: continue
            val lineScript = ScriptDetector.detect(decoded.text).takeIf { it != OcrScript.UNKNOWN } ?: primaryScript
            lines += OcrLine(
                text = decoded.text,
                boxPx = CardPlacement.RectF(
                    detected.boxPx.left,
                    detected.boxPx.top,
                    detected.boxPx.right,
                    detected.boxPx.bottom,
                ),
                confidence = decoded.confidence,
                script = lineScript,
                observationId = frame.observation,
            )
        }
        return OcrResult.Success(lines, id, frame.observation)
    }

    private fun recognizeCrop(
        crop: CropPreprocessor.CropResult,
        primaryScript: OcrScript,
        secondaryScripts: List<OcrScript>,
    ): CtcDecoder.DecodedLine? {
        var best: CtcDecoder.DecodedLine? = null
        router.getOrLoad(primaryScript)?.let { rec ->
            val raw = backend.recognize(rec.netHandle, crop.buffer, crop.width, crop.height)
            if (raw != null) {
                best = CtcDecoder.decodePairs(raw, rec.dict, minConfidence)
            }
        }
        // For mixed screens (e.g. Tamil+English or Hindi+English), try secondary script when
        // primary yielded nothing or Latin/Indic script detection suggests another loaded recognizer.
        if (secondaryScripts.isNotEmpty() && (best == null || best!!.confidence < MIXED_RETRY_THRESHOLD)) {
            for (sec in secondaryScripts) {
                val rec = router.getOrLoad(sec) ?: continue
                val raw = backend.recognize(rec.netHandle, crop.buffer, crop.width, crop.height) ?: continue
                val cand = CtcDecoder.decodePairs(raw, rec.dict, minConfidence) ?: continue
                if (best == null || cand.confidence > best!!.confidence) {
                    best = cand
                }
            }
        }
        return best
    }

    private fun ensureDetectorLoaded(): Long? {
        if (detHandle != 0L) return detHandle
        val files = modelStore.activeDetectorFiles() ?: return null
        val h = backend.createNet(files.paramFile.absolutePath, files.binFile.absolutePath, useFp16, NUM_THREADS)
        if (h == 0L) return null
        detHandle = h
        return h
    }

    private fun loadRecognizer(script: OcrScript): RecHandle? {
        val files = modelStore.activeRecognizerFiles(script) ?: return null
        val dictFile = files.dictFile ?: return null
        val dict = CtcDecoder.loadDictionary(dictFile)
        if (dict.isEmpty()) return null
        val h = backend.createNet(files.paramFile.absolutePath, files.binFile.absolutePath, useFp16, NUM_THREADS)
        if (h == 0L) return null
        return RecHandle(h, dict)
    }

    private fun releaseLoadedHandlesOnWorker() {
        if (detHandle != 0L) {
            backend.releaseNet(detHandle)
            detHandle = 0L
        }
        router.releaseAll()
    }

    private fun isStaleSeq(seq: Long): Boolean = latestFrameSeq.get() > seq

    companion object {
        const val ENGINE_ID = "ppocrv5-ncnn-mobile"
        const val DEFAULT_FRAME_BUDGET_MS = 1_500L
        private const val MIXED_RETRY_THRESHOLD = 0.85f
        /** One inference thread: the OCR worker is single-threaded by design (battery, thermals). */
        private const val NUM_THREADS = 1

        /** SHA-256 over (name, NUL, bytes, NUL) of each file in name order; null when none or unreadable. */
        fun modelSetSha256(files: List<java.io.File>): String? = runCatching {
            if (files.isEmpty()) return null
            val md = java.security.MessageDigest.getInstance("SHA-256")
            val buf = ByteArray(64 * 1024)
            for (f in files.sortedBy { it.name }) {
                md.update(f.name.toByteArray(Charsets.UTF_8))
                md.update(0)
                f.inputStream().use { input ->
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        md.update(buf, 0, n)
                    }
                }
                md.update(0)
            }
            md.digest().joinToString("") { "%02x".format(it) }
        }.getOrNull()

        fun newSingleThreadOcrExecutor(): ExecutorService = Executors.newSingleThreadExecutor { r ->
            Thread(r, "saarthi-ocr").apply { isDaemon = true }
        }
    }
}
