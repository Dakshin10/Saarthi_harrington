package ai.saarthi.resolve

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri

/**
 * Phase 8: App launch, home-screen drawer hint, and not-installed Play Store fallback.
 */
object AppLaunchHelper {

    enum class AppLaunchStatus {
        FOUND_INSTALLED,
        NOT_INSTALLED,
    }

    data class AppLaunchPlan(
        val status: AppLaunchStatus,
        val packageName: String,
        val hasLaunchIntent: Boolean,
        val playStoreUri: String,
        val instruction: String,
        val actionButtonLabel: String,
        val launchIntent: Intent? = null,
    )

    private val START_FRESH = setOf("com.android.settings", "com.whatsapp", "com.whatsapp.w4b")

    /**
     * Flags for starting a guided task in [packageName]. Settings resumes on the last sub-page
     * it showed (real-user test 2026-12-11: a "Brighter screen" lesson opened on the Bluetooth
     * page and found nothing to highlight), so it is started fresh at its main screen.
     * WhatsApp too: it resumes on the "Send to..." list that a declined message left open.
     */
    fun startFlags(packageName: String): Int =
        if (packageName in START_FRESH) {
            Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        } else {
            Intent.FLAG_ACTIVITY_NEW_TASK
        }

    fun buildPlayStoreIntent(packageName: String): Intent {
        return Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$packageName")).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
    }

    fun inspectApp(
        packageManager: PackageManager,
        packageName: String,
        appLabel: String,
        language: String = "en",
        onHomeScreen: Boolean = false,
    ): AppLaunchPlan {
        val launchIntent = packageManager.getLaunchIntentForPackage(packageName)?.apply {
            addFlags(startFlags(packageName))
        }
        return inspectLaunchResult(
            isInstalled = launchIntent != null,
            launchIntent = launchIntent,
            packageName = packageName,
            appLabel = appLabel,
            language = language,
            onHomeScreen = onHomeScreen,
        )
    }

    fun inspectLaunchResult(
        isInstalled: Boolean,
        launchIntent: Intent? = null,
        packageName: String,
        appLabel: String,
        language: String = "en",
        onHomeScreen: Boolean = false,
    ): AppLaunchPlan {
        val playStoreUri = "market://details?id=$packageName"
        if (isInstalled) {
            val instruction = when (language) {
                "ta" -> if (onHomeScreen) {
                    "$appLabel திறக்க 'நானே திறக்கிறேன்' அழுத்துங்கள் அல்லது மேலே ஸ்வைப் செய்யுங்கள்"
                } else {
                    "$appLabel திறக்க அழுத்துங்கள்"
                }
                "hi" -> if (onHomeScreen) {
                    "$appLabel खोलने के लिए 'मेरे लिए खोलें' दबाएँ या ऊपर स्वाइप करें"
                } else {
                    "$appLabel खोलने के लिए दबाएँ"
                }
                "kn" -> if (onHomeScreen) {
                    "$appLabel ತೆರೆಯಲು 'ನನಗಾಗಿ ತೆರೆಯಿರಿ' ಒತ್ತಿ ಅಥವಾ ಮೇಲಕ್ಕೆ ಸ್ವೈಪ್ ಮಾಡಿ"
                } else {
                    "$appLabel ತೆರೆಯಲು ಒತ್ತಿ"
                }
                "te" -> if (onHomeScreen) {
                    "$appLabel తెరవడానికి 'నా కోసం తెరవండి' నొక్కండి లేదా పైకి స్వైప్ చేయండి"
                } else {
                    "$appLabel తెరవడానికి నొక్కండి"
                }
                "ml" -> if (onHomeScreen) {
                    "$appLabel തുറക്കാൻ 'എനിക്കായി തുറക്കൂ' തൊടൂ, അല്ലെങ്കിൽ മുകളിലേക്ക് സ്വൈപ്പ് ചെയ്യൂ"
                } else {
                    "$appLabel തുറക്കാൻ തൊടൂ"
                }
                else -> if (onHomeScreen) {
                    "Swipe up to see all apps, or tap Open it for me"
                } else {
                    "Tap Open it for me to open $appLabel"
                }
            }
            val btnLabel = when (language) {
                "ta" -> "நானே திறக்கிறேன்"
                "hi" -> "मेरे लिए खोलें"
                "kn" -> "ನನಗಾಗಿ ತೆರೆಯಿರಿ"
                "te" -> "నా కోసం తెరవండి"
                "ml" -> "എനിക്കായി തുറക്കൂ"
                else -> "Open it for me"
            }
            return AppLaunchPlan(
                status = AppLaunchStatus.FOUND_INSTALLED,
                packageName = packageName,
                hasLaunchIntent = true,
                playStoreUri = playStoreUri,
                instruction = instruction,
                actionButtonLabel = btnLabel,
                launchIntent = launchIntent,
            )
        }

        val notInstalledMsg = when (language) {
            "ta" -> "$appLabel போனில் இல்லை. Play Store-ல் நிறுவலாமா?"
            "hi" -> "$appLabel फ़ोन में नहीं है। Play Store से इंस्टॉल करें?"
            "kn" -> "$appLabel ಫೋನ್‌ನಲ್ಲಿ ಇಲ್ಲ. Play Store ನಿಂದ ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡೋಣವೇ?"
            "te" -> "$appLabel ఫోన్‌లో లేదు. Play Store నుండి ఇన్‌స్టాల్ చేద్దామా?"
            "ml" -> "$appLabel ഫോണിൽ ഇല്ല. Play Store-ൽ നിന്ന് ഇൻസ്റ്റാൾ ചെയ്യട്ടെ?"
            else -> "$appLabel is not installed. Open Play Store to install?"
        }
        val installBtn = when (language) {
            "ta" -> "Play Store திற"
            "hi" -> "Play Store खोलें"
            "kn" -> "Play Store ತೆರೆಯಿರಿ"
            "te" -> "Play Store తెరవండి"
            "ml" -> "Play Store തുറക്കൂ"
            else -> "Open Play Store"
        }
        return AppLaunchPlan(
            status = AppLaunchStatus.NOT_INSTALLED,
            packageName = packageName,
            hasLaunchIntent = false,
            playStoreUri = playStoreUri,
            instruction = notInstalledMsg,
            actionButtonLabel = installBtn,
            launchIntent = null,
        )
    }

    fun launchOrOpenStore(context: Context, plan: AppLaunchPlan): Boolean {
        val intent = if (plan.status == AppLaunchStatus.FOUND_INSTALLED) {
            plan.launchIntent ?: buildPlayStoreIntent(plan.packageName)
        } else {
            buildPlayStoreIntent(plan.packageName)
        }
        return runCatching {
            context.startActivity(intent)
            true
        }.getOrDefault(false)
    }
}

/**
 * Row 20 (Guidance Engine v2): is the task's app installed, and is its versionName inside the
 * plan's `app_version_range`? Pure, so it is unit-tested; the service supplies PackageManager data.
 */
object AppCompatibility {

    sealed class Result {
        data object Ok : Result()
        data object NotInstalled : Result()
        data class Unsupported(val installed: String, val min: String?, val max: String?) : Result()
    }

    /** Not real apps for this check: Settings is always present, the launcher is a recipe placeholder. */
    private val ALWAYS_OK = setOf("com.android.settings", "com.android.launcher")

    fun check(packageName: String?, isInstalled: Boolean, installedVersion: String?, min: String?, max: String?): Result {
        if (packageName.isNullOrBlank() || packageName in ALWAYS_OK) return Result.Ok
        if (!isInstalled) return Result.NotInstalled
        val v = installedVersion?.takeIf { it.isNotBlank() } ?: return Result.Ok
        val tooOld = !min.isNullOrBlank() && compareVersions(v, min) < 0
        val tooNew = !max.isNullOrBlank() && compareVersions(v, max) > 0
        return if (tooOld || tooNew) Result.Unsupported(v, min, max) else Result.Ok
    }

    /** Numeric, segment-wise comparison: "2.24.10.3" > "2.24.9"; non-numeric suffixes are ignored. */
    fun compareVersions(a: String, b: String): Int {
        val pa = segments(a)
        val pb = segments(b)
        for (i in 0 until maxOf(pa.size, pb.size)) {
            val x = pa.getOrElse(i) { 0 }
            val y = pb.getOrElse(i) { 0 }
            if (x != y) return x.compareTo(y)
        }
        return 0
    }

    private fun segments(v: String): List<Int> =
        v.split('.', '-', '_', ' ')
            .map { part -> part.takeWhile(Char::isDigit) }
            .takeWhile { it.isNotEmpty() }
            .map { it.toIntOrNull() ?: 0 }

    /** Parses the D4 wire form {"min": ..., "max": ...}; a bare string (legacy) is a minimum, "*" means any. */
    fun parseRange(raw: String?): Pair<String?, String?> {
        if (raw.isNullOrBlank()) return null to null
        val obj = runCatching { org.json.JSONObject(raw) }.getOrNull()
            ?: return raw.trim().takeIf { it != "*" } to null
        return obj.versionOrNull("min") to obj.versionOrNull("max")
    }

    private fun org.json.JSONObject.versionOrNull(key: String): String? =
        if (!has(key) || isNull(key)) null else optString(key, "").takeIf { it.isNotEmpty() && it != "null" && it != "*" }
}
