package ai.saarthi.perception.privacy

/**
 * Selective Cloud Vision — the exact identity of an on-device OCR/redaction implementation.
 *
 * Token format (same string on the phone and in the server's VISION_REDACTION_ENGINES_ALLOWED):
 *   `<engine_id>@<engine_version>#<model_sha256>`
 * `model_sha256` covers every model file the engine loads (detector, recognisers, dictionaries), so a
 * changed model is a different engine and is not accepted until it is registered again.
 */
data class RedactionEngineIdentity(
    val engineId: String,
    val engineVersion: String,
    val modelSha256: String,
) {
    val token: String get() = "$engineId@$engineVersion#$modelSha256"

    companion object {
        private val TOKEN = Regex("""^([A-Za-z0-9._-]{1,64})@([A-Za-z0-9._-]{1,64})#([0-9a-f]{64})$""")

        fun parse(token: String): RedactionEngineIdentity? {
            val m = TOKEN.matchEntire(token.trim()) ?: return null
            return RedactionEngineIdentity(m.groupValues[1], m.groupValues[2], m.groupValues[3])
        }
    }
}

/**
 * Engine identities accepted for cloud-upload redaction in THIS build.
 *
 * Production builds ship with an empty list (BuildConfig.REDACTION_ENGINES_ACCEPTED = ""): no engine is
 * accepted until the privacy and security acceptance tests pass and the owner registers the exact token.
 */
object RedactionEngineRegistry {
    fun parseAccepted(raw: String): Set<RedactionEngineIdentity> =
        raw.split(',').mapNotNull { it.takeIf(String::isNotBlank)?.let(RedactionEngineIdentity::parse) }.toSet()

    fun isAccepted(identity: RedactionEngineIdentity?, accepted: Set<RedactionEngineIdentity>): Boolean =
        identity != null && identity in accepted
}
