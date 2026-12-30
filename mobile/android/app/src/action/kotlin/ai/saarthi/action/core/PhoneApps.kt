package ai.saarthi.action.core

/**
 * The same everyday app under its different phone makers' names. The server only knows the common
 * package ("the calculator"); the phone opens its own one when that is not installed.
 */
object PhoneApps {
    private val FAMILIES: List<List<String>> = listOf(
        listOf(
            "com.google.android.deskclock", "com.android.deskclock", "com.sec.android.app.clockpackage",
            "com.android.BBKClock", "com.coloros.alarmclock",
        ),
        listOf(
            "com.google.android.calendar", "com.samsung.android.calendar", "com.android.calendar", "com.bbk.calendar",
            "com.coloros.calendar",
        ),
        listOf(
            "com.google.android.dialer", "com.android.dialer", "com.samsung.android.dialer",
        ),
        listOf(
            "com.google.android.calculator", "com.android.calculator2", "com.sec.android.app.popupcalculator",
            "com.android.bbkcalculator", "com.coloros.calculator", "com.miui.calculator",
        ),
        listOf(
            "com.android.camera2", "com.android.camera", "com.sec.android.app.camera",
            "com.google.android.GoogleCamera", "com.oplus.camera",
        ),
        listOf(
            "com.google.android.apps.photos", "com.sec.android.gallery3d", "com.vivo.gallery",
            "com.coloros.gallery3d",
        ),
        listOf(
            "com.google.android.contacts", "com.android.contacts", "com.samsung.android.app.contacts",
        ),
        listOf(
            "com.google.android.apps.messaging", "com.android.mms", "com.samsung.android.messaging",
        ),
        listOf(
            "com.google.android.apps.nbu.files", "com.google.android.documentsui", "com.sec.android.app.myfiles",
            "com.android.filemanager", "com.coloros.filemanager",
        ),
        listOf(
            "com.google.android.keep", "com.samsung.android.app.notes", "com.android.notes",
            "com.coloros.note",
        ),
    )

    /** [packageName] first, then the other apps that do the same job. Denied apps are never offered. */
    fun candidates(packageName: String): List<String> =
        (listOf(packageName) + FAMILIES.firstOrNull { packageName in it }.orEmpty())
            .distinct()
            .filterNot(LocalActionSafety::isDeniedPackage)
}
