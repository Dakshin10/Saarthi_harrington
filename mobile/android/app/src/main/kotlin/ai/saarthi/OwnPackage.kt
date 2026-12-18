package ai.saarthi

/**
 * Saarthi's own package names. The guide build is `ai.saarthi`; other builds of the same app may add
 * a suffix (for example `ai.saarthi.action`). Saarthi's own windows are skipped when reading the screen.
 */
object OwnPackage {
    const val BASE = "ai.saarthi"

    fun isOwn(pkg: String?): Boolean = pkg == BASE || pkg?.startsWith("$BASE.") == true

    /** True for a view id such as `ai.saarthi:id/card` or `ai.saarthi.action:id/card`. */
    fun isOwnViewId(viewId: String?): Boolean {
        val pkg = viewId?.substringBefore(":id/", missingDelimiterValue = "") ?: return false
        return pkg.isNotEmpty() && isOwn(pkg)
    }
}
