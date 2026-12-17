package ai.saarthi.perception.privacy

import ai.saarthi.perception.ScreenshotRedactor
import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest
import java.util.Base64

/**
 * Selective Cloud Vision — the redaction provenance and screen policy every cloud-vision request carries.
 * Shared by /vision/ground and /vision/select. Shapes match backend `app/vision/schemas.py`.
 *
 * The server does not take these as proof on their own: it checks the engine token against its own
 * allowlist, the image hash against the bytes it received, the declared filled regions against the
 * decoded JPEG pixels, and the screen policy for internal consistency.
 */
object ProvenanceJson {

    fun redaction(a: ScreenshotRedactor.Attestation, observationId: String, jpegBase64: String): JSONObject = JSONObject().apply {
        put("engine_id", a.engineId)
        put("engine_version", a.engineVersion)
        put("model_sha256", a.modelSha256)
        put("verified", a.verified)
        put("ocr_lines_redacted", a.ocrLinesRedacted)
        put("uncovered_text_ratio", a.uncoveredTextRatio.toDouble())
        put("redactor_version", a.redactorVersion)
        put("mode", a.mode)
        put("regions", JSONArray().apply {
            a.regions.forEach { r ->
                put(JSONArray().apply {
                    put(r.left.toInt())
                    put(r.top.toInt())
                    put(r.right.toInt())
                    put(r.bottom.toInt())
                })
            }
        })
        put("image_sha256", sha256OfBase64(jpegBase64))
        put("observation_id", observationId)
    }

    fun screenPolicy(p: ScreenRiskClassifier.Result?): Any = p?.let {
        JSONObject().apply {
            put("policy_version", it.policyVersion)
            put("decision", it.decision.name)
            put("reasons", JSONArray().apply { it.reasons.forEach { r -> put(r.name.lowercase()) } })
            put("private_value_lines", it.plan?.privateValueLines ?: 0)
            put("content_lines", it.plan?.contentLines ?: 0)
            put("kept_label_lines", it.plan?.keptLabelLines ?: 0)
        }
    } ?: JSONObject.NULL

    fun sha256OfBase64(b64: String): String {
        val bytes = runCatching { Base64.getDecoder().decode(b64) }.getOrDefault(ByteArray(0))
        return MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
    }
}
