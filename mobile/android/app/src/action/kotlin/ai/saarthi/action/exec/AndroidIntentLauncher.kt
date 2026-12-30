package ai.saarthi.action.exec

import ai.saarthi.action.core.HandlerApp
import ai.saarthi.action.core.IntentHandlers
import ai.saarthi.action.core.IntentLauncher
import ai.saarthi.action.core.IntentPlans
import ai.saarthi.action.core.PhoneApps
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import androidx.core.net.toUri
import java.time.ZoneId

/** Opens apps and the allow-listed intents built by [IntentPlans]. Returns false, never throws. */
class AndroidIntentLauncher(private val context: Context) : IntentLauncher {
    override fun openApp(packageName: String): Boolean {
        val intent = PhoneApps.candidates(packageName)
            .firstNotNullOfOrNull { context.packageManager.getLaunchIntentForPackage(it) } ?: return false
        return start(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    override fun openIntent(spec: Map<String, Any?>): Boolean {
        val plan = IntentPlans.plan(spec, ZoneId.systemDefault()) ?: return false
        val intent = Intent(plan.action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        intent.setDataAndType(plan.data?.toUri(), plan.mimeType)
        plan.packageName?.let { intent.setPackage(it) }
        for ((key, value) in plan.extras) {
            when (value) {
                is String -> intent.putExtra(key, value)
                is Long -> intent.putExtra(key, value)
                is Int -> intent.putExtra(key, value)
                is Boolean -> intent.putExtra(key, value)
                else -> return false
            }
        }
        // Phones before Android 13 have no text size page of their own: it is inside Display.
        if (plan.action == IntentPlans.TEXT_SIZE_PAGE && intent.resolveActivity(context.packageManager) == null) {
            intent.action = IntentPlans.DISPLAY_PAGE
        }
        val resolved = intent.resolveActivity(context.packageManager) ?: return false
        if (plan.packageName == null) {
            IntentHandlers.choose(resolved.packageName, handlersOf(intent))?.let { intent.setPackage(it) }
        }
        return start(intent, settingsPage = spec["kind"] == "OPEN_SETTINGS")
    }

    private fun handlersOf(intent: Intent): List<HandlerApp> =
        context.packageManager.queryIntentActivities(intent, PackageManager.MATCH_DEFAULT_ONLY).map {
            val app = it.activityInfo.applicationInfo
            HandlerApp(app.packageName, preinstalled = app.flags and ApplicationInfo.FLAG_SYSTEM != 0)
        }

    private fun start(intent: Intent, settingsPage: Boolean = false): Boolean {
        // Settings otherwise comes back on whatever page was open last. It keeps no drafts, so a
        // fresh start loses nothing. Other apps may hold unsent text and are left as they are.
        // A phone maker may keep a settings page in an app of its own: MIUI showed Storage for Battery.
        val target = intent.component?.packageName ?: intent.resolveActivity(context.packageManager)?.packageName
        if (settingsPage || target == SETTINGS_PACKAGE) intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK)
        return runCatching { context.startActivity(intent) }.isSuccess
    }

    private companion object {
        const val SETTINGS_PACKAGE = "com.android.settings"
    }
}
