package ai.saarthi.action.core

import ai.saarthi.action.core.AppOpeningText.Line
import ai.saarthi.mode.UserEvent

/** Gets an app to the front without opening it for the user, unless the user says yes. */
interface AppOpener {
    /** [name] is what the server calls the app; the phone's own name for it is used when there is one. */
    fun begin(packageName: String, name: String? = null, done: (Outcome, String?) -> Unit)

    fun cancel()
}

data class FoundApp(val packageName: String, val name: String)

/** The phone's own list of apps and what its home screen is. */
interface PhoneAppList {
    /** The installed app for [packageName] or for the same job (this phone's own clock); null when none is. */
    fun find(packageName: String): FoundApp?

    /** The home screen, the app list, and the phone's own app search. */
    fun isHome(packageName: String): Boolean

    /** Whether the page in front turns sideways rather than up and down. */
    fun pagesSideways(): Boolean

    /** The app list cannot be moved any further. False when the phone does not say. */
    fun atEndOfList(): Boolean

    fun open(packageName: String): Boolean

    /** Opens the app's page in the store. It installs nothing. */
    fun openStorePage(packageName: String): Boolean
}

enum class SwipeWay { UP, LEFT }

/** Draws and speaks. Marks are drawn before the line that talks about them. */
interface AppOpeningView {
    fun tell(line: Line, app: String, helpButton: Boolean)

    fun ring(boundsNorm: List<Float>)

    fun arrow(way: SwipeWay)

    /** Removes the ring and the arrow. */
    fun clearMarks()

    fun ask(line: Line, app: String)

    fun closeQuestion()

    /** The step is over: everything that belongs to it goes away. */
    fun ended() = Unit
}

/**
 * Guide mode: the user opens the app.
 *
 * Saarthi rings the icon when it is on the screen, or says which app to open. A user who is stuck
 * is asked once whether Saarthi should open it; after a no the way is shown: the app list, up to
 * [MAX_PAGES] more pages, then the phone's own search. The app is opened only after a yes to that
 * question. Everything is read from the phone's app list and the icons on the screen; nothing is
 * sent anywhere.
 */
class AppOpening(
    private val screen: ScreenSource,
    private val canControl: () -> Boolean,
    private val phone: PhoneAppList,
    private val view: AppOpeningView,
    private val scheduler: Scheduler,
) : AppOpener {
    private enum class Phase { ASKED, SHOWING, OPENING }

    private enum class Way { LIST, PAGES, SEARCH }

    /** One app being opened. Mutable on purpose: it is the state of this step and dies with it. */
    private class Task(val app: FoundApp, val installed: Boolean, val startedIn: String?, val done: (Outcome, String?) -> Unit) {
        var phase = Phase.ASKED
        var way = Way.LIST
        var question: Line? = null
        var questionAtMs = 0L
        var questionRepeated = false
        var offers = 0

        var activeAtMs = 0L
        var beenHome = false
        var onHome = false
        var wrongApp: String? = null
        var wrongApps = 0
        var elsewhereLooks = 0

        /** The page the user is on, as the set of its labels, and one that may still be moving. */
        var page: Set<String> = emptySet()
        var nextPage: Set<String>? = null
        var pagesTurned = 0
        var inList = false
        var swipedAtMs: Long? = null

        var line: Line? = null
        var mark: Any? = null
        var candidate: List<Float>? = null
        var cancelLook: () -> Unit = {}
    }

    private var task: Task? = null

    override fun begin(packageName: String, name: String?, done: (Outcome, String?) -> Unit) {
        cancel()
        if (LocalActionSafety.isDeniedPackage(packageName)) {
            done(Outcome.REFUSED, DENIED)
            return
        }
        val now = current()
        val found = phone.find(packageName)
        if (found != null && now?.packageName == found.packageName) {
            done(Outcome.DONE, null)
            return
        }
        val home = now != null && phone.isHome(now.packageName)
        val app = found ?: FoundApp(packageName, name ?: packageName.substringAfterLast('.'))
        val t = Task(app, installed = found != null, startedIn = now?.packageName?.takeIf { !home }, done = done)
        t.beenHome = home
        t.onHome = home
        t.page = now?.let(::labels).orEmpty()
        t.activeAtMs = scheduler.nowMs()
        task = t
        if (found == null) ask(t, Line.NOT_INSTALLED) else guide(t, now)
        lookLater(t)
    }

    override fun cancel() {
        val t = task ?: return
        close(t)
    }

    private fun close(t: Task) {
        task = null
        t.cancelLook()
        if (t.question != null) view.closeQuestion()
        view.clearMarks()
        view.ended()
    }

    private fun end(t: Task, outcome: Outcome, why: String? = null) {
        if (task !== t) return
        close(t)
        t.done(outcome, why)
    }

    // --- what the user says or does ---------------------------------------------------------

    /** A button, or the same thing said aloud. Yes and no count only while a question is open. */
    fun answer(answer: OpeningAnswer) {
        val t = task ?: return
        val question = t.question
        when (answer) {
            OpeningAnswer.STUCK -> if (question == null) stuck(t)
            OpeningAnswer.YES -> if (question != null) yes(t, question)
            OpeningAnswer.NO -> if (question != null) no(t, question)
            OpeningAnswer.STOP -> Unit // the whole run is stopped by its owner
        }
    }

    fun onUserEvent(event: UserEvent) {
        val t = task ?: return
        t.activeAtMs = scheduler.nowMs()
        if (event is UserEvent.Scrolled) {
            clearTarget(t)
            if (t.swipedAtMs == null) t.swipedAtMs = t.activeAtMs
        }
    }

    private fun clearTarget(t: Task) {
        t.candidate = null
        if (t.mark is List<*>) {
            t.mark = null
            view.clearMarks()
        }
    }

    private fun yes(t: Task, question: Line) {
        closeQuestion(t)
        if (question == Line.NOT_INSTALLED) {
            end(t, Outcome.REFUSED, if (phone.openStorePage(t.app.packageName)) STORE_PAGE else NOT_INSTALLED)
            return
        }
        if (!phone.open(t.app.packageName)) {
            end(t, Outcome.REFUSED, OPEN_FAILED)
            return
        }
        t.phase = Phase.OPENING
        show(t, Line.OPENING, mark = null, helpButton = false)
    }

    private fun no(t: Task, question: Line) {
        closeQuestion(t)
        if (question == Line.NOT_INSTALLED) {
            end(t, Outcome.REFUSED, NOT_INSTALLED)
            return
        }
        if (t.phase != Phase.SHOWING) {
            t.phase = Phase.SHOWING
            t.way = Way.LIST
        }
        val now = current()
        startWay(t, now)
        guide(t, now)
    }

    private fun closeQuestion(t: Task) {
        t.question = null
        t.line = null
        t.activeAtMs = scheduler.nowMs()
        view.closeQuestion()
    }

    /** "I can't find it", or nothing useful for a while: an offer first, then the next way to find it. */
    private fun stuck(t: Task) {
        t.activeAtMs = scheduler.nowMs()
        when {
            t.phase == Phase.OPENING -> Unit
            t.phase == Phase.ASKED -> ask(t, Line.OFFER)
            t.way == Way.SEARCH -> if (t.offers < MAX_OFFERS) ask(t, Line.OFFER)
            else -> {
                val now = current()
                t.way = if (t.way == Way.LIST && !t.inList) Way.PAGES else Way.SEARCH
                startWay(t, now)
                guide(t, now)
            }
        }
    }

    private fun startWay(t: Task, now: SnapshotView?) {
        t.pagesTurned = 0
        t.swipedAtMs = null
        t.nextPage = null
        t.page = now?.let(::labels) ?: t.page
    }

    private fun ask(t: Task, line: Line) {
        if (line == Line.OFFER) t.offers++
        t.question = line
        t.questionAtMs = scheduler.nowMs()
        t.questionRepeated = false
        t.mark = null
        view.clearMarks()
        view.ask(line, t.app.name)
    }

    // --- what the screen shows --------------------------------------------------------------

    private fun lookLater(t: Task) {
        t.cancelLook = scheduler.post(LOOK_MS) {
            if (task !== t) return@post
            lookLater(t)
            look(t)
        }
    }

    private fun current(): SnapshotView? = if (canControl()) screen.capture() else null

    private fun look(t: Task) {
        val time = scheduler.nowMs()
        val now = current()
        if (now == null || now.sensitive || now.packageName in PERMISSION_BOX) {
            clearTarget(t)
            // Locked, back in Saarthi, or at a question of the phone: not this step, so no time passes.
            t.activeAtMs = time
            if (t.question != null) t.questionAtMs = time
            return
        }
        if (!phone.isHome(now.packageName)) clearTarget(t)
        if (t.installed && now.packageName == t.app.packageName) {
            end(t, Outcome.DONE)
            return
        }
        when {
            t.question != null -> repeatQuestion(t, time)
            t.phase == Phase.OPENING -> if (time - t.activeAtMs >= OPEN_LIMIT_MS) end(t, Outcome.REFUSED, OPEN_FAILED)
            else -> follow(t, now, time)
        }
    }

    private fun repeatQuestion(t: Task, time: Long) {
        if (t.questionRepeated || time - t.questionAtMs < REPEAT_QUESTION_MS) return
        t.questionRepeated = true
        t.question?.let { view.ask(it, t.app.name) }
    }

    private fun follow(t: Task, now: SnapshotView, time: Long) {
        val home = phone.isHome(now.packageName)
        if (home) {
            t.beenHome = true
            t.wrongApp = null
            t.elsewhereLooks = 0
            if (t.onHome) notePage(t, now, time) else startPage(t, now)
        } else if (wrongApp(t, now)) {
            t.onHome = false
            return
        }
        t.onHome = home
        if (home || t.wrongApp == null) guide(t, now)
        if (task === t && t.question == null && time - t.activeAtMs >= QUIET_MS) stuck(t)
    }

    /** True when this look was about another app. One look is not enough: windows pass by while one opens. */
    private fun wrongApp(t: Task, now: SnapshotView): Boolean {
        val pkg = now.packageName
        if (pkg in PASSING || (pkg == t.startedIn && !t.beenHome) || pkg == t.wrongApp) return false
        if (++t.elsewhereLooks < STEADY_LOOKS) return true
        t.elsewhereLooks = 0
        t.wrongApp = pkg
        t.wrongApps++
        t.activeAtMs = scheduler.nowMs()
        if (t.wrongApps >= WRONG_APPS && t.offers == 0) ask(t, Line.OFFER) else show(t, Line.WRONG_APP, mark = null)
        return true
    }

    /** Back from another app: the page that is showing now is where the user starts. */
    private fun startPage(t: Task, now: SnapshotView) {
        t.activeAtMs = scheduler.nowMs()
        t.nextPage = null
        t.page = labels(now)
    }

    /** Counts the pages the user turned. A page counts once it has stopped moving. */
    private fun notePage(t: Task, now: SnapshotView, time: Long) {
        val labels = labels(now)
        if (labels.isEmpty() || kept(t.page, labels) >= SAME_PAGE) {
            t.nextPage = null
            return
        }
        t.activeAtMs = time
        val settled = t.nextPage?.let { kept(it, labels) >= SAME_PAGE } == true
        t.nextPage = labels
        if (!settled) return
        t.nextPage = null
        t.page = labels
        t.swipedAtMs = null
        if (t.phase != Phase.SHOWING || t.way == Way.SEARCH) return
        if (t.way == Way.LIST && !t.inList) t.inList = true else t.pagesTurned++
        if (t.pagesTurned >= MAX_PAGES) t.way = Way.SEARCH
    }

    // --- what to say now --------------------------------------------------------------------

    private fun guide(t: Task, now: SnapshotView?) {
        val home = now != null && phone.isHome(now.packageName)
        val icon = if (home) iconOf(t.app.name, now!!, searching(now)) else null
        if (icon == null && t.line == Line.TAP) clearTarget(t) else if (icon == null) t.candidate = null
        if (icon != null && t.candidate != icon.boundsNorm) {
            // A fling can move a different app underneath a single sampled point.
            clearTarget(t)
            t.candidate = icon.boundsNorm
            return
        }
        when {
            icon != null -> show(t, Line.TAP, icon.boundsNorm)
            t.phase == Phase.ASKED -> show(t, Line.OPEN, mark = null)
            !home -> show(t, Line.GO_HOME, mark = null)
            else -> showWay(t, now!!)
        }
    }

    private fun showWay(t: Task, now: SnapshotView) {
        val swiped = t.swipedAtMs
        if (t.way == Way.LIST && !t.inList && swiped != null && scheduler.nowMs() - swiped >= NO_LIST_MS) {
            t.way = Way.PAGES // swiped, and no list came: this phone keeps its apps on the home pages
            startWay(t, now)
        }
        if (t.way == Way.LIST && t.inList && phone.atEndOfList()) t.way = Way.SEARCH
        when {
            t.way == Way.SEARCH -> {
                val field = searchField(now)
                if (field != null) show(t, Line.SEARCH, field.boundsNorm) else show(t, Line.SWIPE_UP, SwipeWay.UP)
            }
            t.way == Way.PAGES -> show(t, Line.MORE_LEFT, SwipeWay.LEFT)
            !t.inList -> show(t, Line.SWIPE_UP, SwipeWay.UP)
            t.line == Line.MORE_UP || t.line == Line.MORE_LEFT -> Unit // the same way goes on
            phone.pagesSideways() -> show(t, Line.MORE_LEFT, SwipeWay.LEFT)
            else -> show(t, Line.MORE_UP, SwipeWay.UP)
        }
    }

    /** [mark] is the bounds to ring, the way to swipe, or null. Nothing is drawn or said twice. */
    private fun show(t: Task, line: Line, mark: Any?, helpButton: Boolean = true) {
        if (mark != t.mark || line != t.line) {
            t.mark = mark
            when (mark) {
                is SwipeWay -> {
                    view.clearMarks()
                    view.arrow(mark)
                }
                is List<*> -> {
                    if (line != t.line) view.clearMarks()
                    view.ring(mark.filterIsInstance<Float>())
                }
                else -> view.clearMarks()
            }
        }
        if (line == t.line) return
        t.line = line
        view.tell(line, t.app.name, helpButton)
    }

    companion object {
        const val NOT_INSTALLED = "app_not_installed"
        const val STORE_PAGE = "app_store_page"
        const val DENIED = "app_denied"
        const val OPEN_FAILED = "open_app_failed"

        const val QUIET_MS = 12_000L
        const val REPEAT_QUESTION_MS = 15_000L
        const val LOOK_MS = 400L
        const val MAX_PAGES = 2
        const val MAX_OFFERS = 2
        private const val WRONG_APPS = 2
        private const val STEADY_LOOKS = 2
        private const val NO_LIST_MS = 3_000L
        private const val OPEN_LIMIT_MS = 10_000L

        /** Share of a page's labels that must stay for it to be the same page (clocks and widgets change). */
        private const val SAME_PAGE = 0.6f

        /** Windows of the phone itself: not an app the user opened. */
        private val PASSING = setOf("android", "com.android.systemui", "com.android.intentresolver")

        /** "Allow YouTube to send notifications?": it comes over an app that did open. */
        private val PERMISSION_BOX = setOf("com.google.android.permissioncontroller", "com.android.permissioncontroller")

        private const val ICON_WIDTH = 0.45f
        private const val ICON_HEIGHT = 0.2f

        /** The dock at the bottom of a home page. With two icons each one gets half the screen. */
        private const val DOCK_TOP = 0.82f
        private const val DOCK_ICON_WIDTH = 0.25f

        // NEEDS NATIVE REVIEW: kn, te, ml.
        private val FOLDER = listOf("folder", "फ़ोल्डर", "फोल्डर", "கோப்புறை", "ஃபோல்டர்", "ಫೋಲ್ಡರ್", "ఫోల్డర్", "ഫോൾഡർ")
        private val SEARCH = listOf("search", "खोज", "தேடு", "தேடல்", "ಹುಡುಕ", "శోధ", "వెతక", "തിരയ")

        private fun labels(v: SnapshotView): Set<String> =
            v.elements.filter { onScreen(it) && it.label.isNotEmpty() }.map { it.label }.toSet()

        private fun kept(old: Set<String>, now: Set<String>): Float =
            if (old.isEmpty()) 0f else old.count { it in now } / old.size.toFloat()

        private fun onScreen(e: ViewElement): Boolean {
            if (!e.visible || e.boundsNorm.size != 4) return false
            val (l, t, r, b) = e.boundsNorm
            return (l + r) / 2 in 0f..1f && (t + b) / 2 in 0f..1f
        }

        private fun plain(s: String?) = s.orEmpty().trim().lowercase()

        private fun searching(v: SnapshotView) = v.imeVisible || v.elements.any { it.isEditable && !it.text.isNullOrBlank() }

        /**
         * The app's icon on the home screen, in the app list or among search results ([searching]:
         * results may be whole rows). The plain name comes first, then the name with a badge
         * ("YouTube, 3 new notifications"); a folder, a widget and "Work YouTube" are none of these.
         */
        fun iconOf(name: String, view: SnapshotView, searching: Boolean): ViewElement? {
            val wanted = plain(name)
            if (wanted.isEmpty()) return null
            val icons = view.elements.filter { e ->
                onScreen(e) && e.enabled && !e.isEditable && FOLDER.none { it in plain(e.text) || it in plain(e.desc) } &&
                    (searching || widthOf(e) <= ICON_WIDTH || e.boundsNorm[1] >= DOCK_TOP) && e.boundsNorm[3] - e.boundsNorm[1] <= ICON_HEIGHT
            }
            val exact = icons.filter { plain(it.text) == wanted || (it.text.isNullOrBlank() && plain(it.desc) == wanted) }
            val found = exact.ifEmpty {
                icons.filter { e -> listOf(plain(e.text), plain(e.desc)).any { it.startsWith("$wanted,") } }
            }.distinctBy { it.boundsNorm }.singleOrNull()
            return found?.let { if (!searching && widthOf(it) > ICON_WIDTH) middleOf(it) else it }
        }

        private fun widthOf(e: ViewElement) = e.boundsNorm[2] - e.boundsNorm[0]

        /** The icon itself, in the middle of its wide place in the dock. */
        private fun middleOf(e: ViewElement): ViewElement {
            val center = (e.boundsNorm[0] + e.boundsNorm[2]) / 2
            val half = DOCK_ICON_WIDTH / 2
            return e.copy(boundsNorm = listOf(center - half, e.boundsNorm[1], center + half, e.boundsNorm[3]))
        }

        /** The app list's own search. The web search box on a home page finds pages, not apps. */
        fun searchField(view: SnapshotView): ViewElement? {
            val fields = view.elements.filter { onScreen(it) && it.boundsNorm[3] - it.boundsNorm[1] <= ICON_HEIGHT }
            fields.firstOrNull { it.isEditable }?.let { return it }
            // The widest is the bar with the words; the microphone and the menu in it say "search" too.
            val named = fields.filter { e -> "google" !in plain(e.label) && SEARCH.any { it in plain(e.label) } }
                .maxByOrNull { it.boundsNorm[2] - it.boundsNorm[0] } ?: return null
            return fields.firstOrNull { it.id == named.clickableAncestorId } ?: named
        }
    }
}
