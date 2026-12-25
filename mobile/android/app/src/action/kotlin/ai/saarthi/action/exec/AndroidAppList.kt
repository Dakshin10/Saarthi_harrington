package ai.saarthi.action.exec

import ai.saarthi.action.core.FoundApp
import ai.saarthi.action.core.IntentLauncher
import ai.saarthi.action.core.PhoneAppList
import ai.saarthi.action.core.PhoneApps
import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction
import androidx.core.net.toUri

/** [PhoneAppList] from the package manager and the launcher's own screen. Read-only but for the two open calls. */
class AndroidAppList(private val service: AccessibilityService, private val launcher: IntentLauncher) : PhoneAppList {
    private val packages = service.packageManager

    private val homes: Set<String> by lazy {
        val home = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
        val found = runCatching { packages.queryIntentActivities(home, 0) }.getOrDefault(emptyList())
        // Settings answers as a stand-in home while the phone starts.
        found.map { it.activityInfo.packageName }.toSet() - SETTINGS + APP_SEARCH
    }

    override fun find(packageName: String): FoundApp? = PhoneApps.candidates(packageName).firstNotNullOfOrNull { pkg ->
        val open = packages.getLaunchIntentForPackage(pkg) ?: return@firstNotNullOfOrNull null
        val name = packages.resolveActivity(open, 0)?.loadLabel(packages)?.toString()?.trim()
        FoundApp(pkg, name?.ifEmpty { null } ?: pkg)
    }

    override fun isHome(packageName: String): Boolean = packageName in homes

    /** The first list on the screen that says which way it goes. Unknown counts as up and down. */
    override fun pagesSideways(): Boolean {
        val queue = ArrayDeque<AccessibilityNodeInfo>()
        service.rootInActiveWindow?.let(queue::add)
        var read = 0
        while (queue.isNotEmpty() && read++ < MAX_NODES) {
            val node = queue.removeFirst()
            if (node.isScrollable && node.isVisibleToUser) {
                val actions = node.actionList.map { it.id }.toSet()
                if (actions.any { it in UP_DOWN }) return false
                if (actions.any { it in SIDEWAYS }) return true
            }
            for (i in 0 until node.childCount) node.getChild(i)?.let(queue::add)
        }
        return false
    }

    override fun open(packageName: String): Boolean = launcher.openApp(packageName)

    override fun openStorePage(packageName: String): Boolean = runCatching {
        service.startActivity(
            Intent(Intent.ACTION_VIEW, "market://details?id=$packageName".toUri()).setPackage(STORE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }.isSuccess

    private companion object {
        const val SETTINGS = "com.android.settings"
        const val STORE = "com.android.vending"
        const val MAX_NODES = 300

        /** The phone's own app search: part of finding an app, not a wrong app. */
        val APP_SEARCH = setOf("com.samsung.android.app.galaxyfinder", "com.vivo.globalsearch")

        val UP_DOWN = setOf(AccessibilityAction.ACTION_SCROLL_DOWN.id, AccessibilityAction.ACTION_SCROLL_UP.id)
        val SIDEWAYS = setOf(
            AccessibilityAction.ACTION_SCROLL_LEFT.id, AccessibilityAction.ACTION_SCROLL_RIGHT.id,
            AccessibilityAction.ACTION_PAGE_LEFT.id, AccessibilityAction.ACTION_PAGE_RIGHT.id,
        )
    }
}
