package ai.saarthi.action

import ai.saarthi.action.core.AppOpening
import ai.saarthi.action.core.AppOpeningText
import ai.saarthi.action.core.AppOpeningView
import ai.saarthi.action.core.FoundApp
import ai.saarthi.action.core.OpeningAnswer
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.PhoneAppList
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.SwipeWay
import ai.saarthi.action.core.ViewElement
import ai.saarthi.mode.UserEvent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** In Guide the user opens the app; Saarthi opens it only after a yes. */
class AppOpeningTest {
    private val sched = ManualScheduler()
    private val shown = mutableListOf<String>()
    private val opened = mutableListOf<String>()
    private val ended = mutableListOf<Pair<Outcome, String?>>()
    private var now: SnapshotView? = null
    private var controllable = true
    private var app: FoundApp? = FoundApp(YOUTUBE, "YouTube")
    private var sideways = false
    private var openWorks = true
    private var atEnd = false
    private lateinit var opening: AppOpening

    private val phone = object : PhoneAppList {
        override fun find(packageName: String) = app
        override fun isHome(packageName: String) = packageName == HOME
        override fun pagesSideways() = sideways
        override fun atEndOfList() = atEnd
        override fun open(packageName: String): Boolean {
            opened += packageName
            return openWorks
        }
        override fun openStorePage(packageName: String): Boolean {
            opened += "store:$packageName"
            return true
        }
    }
    private val view = object : AppOpeningView {
        override fun tell(line: AppOpeningText.Line, app: String, helpButton: Boolean) {
            shown += "tell:$line${if (helpButton) "+help" else ""}"
        }
        override fun ring(boundsNorm: List<Float>) {
            shown += "ring"
        }
        override fun arrow(way: SwipeWay) {
            shown += "arrow:$way"
        }
        override fun clearMarks() {
            if (shown.lastOrNull() == "tell:TAP+help") shown += "cleared"
        }
        override fun ask(line: AppOpeningText.Line, app: String) {
            shown += "ask:$line"
        }
        override fun closeQuestion() {
            shown += "close"
        }
    }

    private val home = view("home", HOME, el("e0", "Phone"), el("e1", "Camera", row = 1), el("e2", "Gallery", row = 2))
    private val homeWithIcon = view("home2", HOME, el("e0", "Phone"), small("e9", "YouTube"))
    private val field = el("s", "Search", row = 6)
    private val list = view("list", HOME, el("e0", "Clock"), el("e1", "Maps", row = 1), el("e2", "Files", row = 2), field)
    private val list2 = view("list2", HOME, el("e0", "Notes"), el("e1", "Photos", row = 1), el("e2", "Weather", row = 2), field)
    private val inside = view("yt", YOUTUBE, el("e0", "Home"))
    private val wrong = view("wrong", "com.example.one", el("e0", "One"))
    private val wrong2 = view("wrong2", "com.example.two", el("e0", "Two"))

    private fun small(id: String, label: String, role: String = "text") = ViewElement(
        id = id, role = role, text = label, desc = null, clickable = true, visible = true,
        boundsNorm = listOf(0.1f, 0.5f, 0.3f, 0.6f), clickableAncestorId = null,
    )

    @Before
    fun setUp() {
        opening = AppOpening({ now?.copy(capturedAtMs = sched.now) }, { controllable }, phone, view, sched)
    }

    private fun begin(screen: SnapshotView = home) {
        now = screen
        opening.begin(YOUTUBE, "YouTube") { outcome, why -> ended += outcome to why }
    }

    private fun beginStuckThenNo(screen: SnapshotView = home) {
        begin(screen)
        opening.answer(OpeningAnswer.STUCK)
        opening.answer(OpeningAnswer.NO)
    }

    private fun asks() = shown.count { it == "ask:OFFER" }

    @Test
    fun anAppThatIsAlreadyOpenIsNotAskedFor() {
        begin(inside)
        assertEquals(listOf(Outcome.DONE to null), ended)
        assertTrue(shown.none { it.startsWith("tell") })
        assertEquals(emptyList<String>(), opened)
    }

    @Test
    fun anIconOnTheScreenIsRingedAfterTwoLooksAndNeverOpened() {
        begin(homeWithIcon)
        assertTrue(shown.isEmpty())
        sched.advance(AppOpening.LOOK_MS)
        assertEquals(listOf("ring", "tell:TAP+help"), shown)
        sched.advance(60_000)
        assertEquals(emptyList<String>(), opened)
    }

    @Test
    fun scrollImmediatelyHidesRingUntilTheSameIconSettles() {
        begin(homeWithIcon)
        sched.advance(AppOpening.LOOK_MS)
        opening.onUserEvent(ai.saarthi.mode.UserEvent.Scrolled)
        assertEquals("cleared", shown.last())
        sched.advance(AppOpening.LOOK_MS)
        now = homeWithIcon.copy(elements = listOf(small("e9", "YouTube").copy(
            boundsNorm = listOf(0.1f, 0.2f, 0.3f, 0.3f))))
        sched.advance(AppOpening.LOOK_MS)
        assertEquals(1, shown.count { it == "ring" })
        sched.advance(AppOpening.LOOK_MS)
        assertEquals(2, shown.count { it == "ring" })
    }

    @Test
    fun withoutAnIconTheUserIsAskedToOpenTheApp() {
        begin()
        assertEquals(listOf("tell:OPEN+help"), shown)
    }

    @Test
    fun theStepEndsWhenTheAppOpensByAnyRoute() {
        begin()
        now = inside
        sched.advance(1_000)
        assertEquals(listOf(Outcome.DONE to null), ended)
        sched.advance(60_000)
        assertEquals(1, ended.size)
        assertEquals(0, asks())
    }

    @Test
    fun theButtonOffersAtOnceAndAYesOpensTheApp() {
        begin()
        opening.answer(OpeningAnswer.STUCK)
        assertEquals(1, asks())
        assertEquals(emptyList<String>(), opened)
        opening.answer(OpeningAnswer.YES)
        assertEquals(listOf(YOUTUBE), opened)
        assertEquals("tell:OPENING", shown.last())
        assertTrue(ended.isEmpty())
        now = inside
        sched.advance(1_000)
        assertEquals(listOf(Outcome.DONE to null), ended)
    }

    @Test
    fun aYesWithoutAQuestionOpensNothing() {
        begin()
        opening.answer(OpeningAnswer.YES)
        opening.answer(OpeningAnswer.NO)
        sched.advance(1_000)
        assertEquals(emptyList<String>(), opened)
        assertEquals(0, asks())
    }

    @Test
    fun twelveQuietSecondsBringTheOfferOnce() {
        begin()
        sched.advance(11_000)
        assertEquals(0, asks())
        sched.advance(1_500)
        assertEquals(1, asks())
        opening.answer(OpeningAnswer.NO)
        sched.advance(5_000)
        assertEquals(1, asks())
    }

    @Test
    fun movingThroughPagesRestartsTheTimer() {
        begin()
        sched.advance(10_000)
        now = list
        sched.advance(10_000)
        assertEquals(0, asks())
        opening.onUserEvent(UserEvent.Scrolled)
        sched.advance(10_000)
        assertEquals(0, asks())
        sched.advance(3_000)
        assertEquals(1, asks())
    }

    @Test
    fun noAnswerRepeatsTheQuestionOnceAndNeverOpens() {
        begin()
        opening.answer(OpeningAnswer.STUCK)
        sched.advance(14_000)
        assertEquals(1, asks())
        sched.advance(2_000)
        assertEquals(2, asks())
        sched.advance(300_000)
        assertEquals(2, asks())
        assertEquals(emptyList<String>(), opened)
        assertTrue(ended.isEmpty())
    }

    @Test
    fun openingTheAppWhileTheQuestionIsOpenClosesIt() {
        begin()
        opening.answer(OpeningAnswer.STUCK)
        now = inside
        sched.advance(1_000)
        assertTrue("close" in shown)
        assertEquals(listOf(Outcome.DONE to null), ended)
    }

    @Test
    fun aWrongAppIsNamedAndTheSecondOneBringsTheOffer() {
        begin()
        now = wrong
        sched.advance(1_500)
        assertEquals("tell:WRONG_APP+help", shown.last())
        assertEquals(0, asks())
        now = home
        sched.advance(1_000)
        assertEquals("tell:OPEN+help", shown.last())
        now = wrong2
        sched.advance(1_500)
        assertEquals(1, asks())
    }

    @Test
    fun theAppTheRequestCameFromIsNotAWrongOne() {
        begin(wrong)
        assertEquals("tell:OPEN+help", shown.last())
        sched.advance(5_000)
        assertFalse(shown.any { "WRONG_APP" in it })
    }

    @Test
    fun aNoLeadsThroughTheListThenSearchThenTheResult() {
        beginStuckThenNo()
        assertEquals(listOf("arrow:UP", "tell:SWIPE_UP+help"), shown.takeLast(2))
        now = list
        sched.advance(1_000)
        assertEquals(listOf("arrow:UP", "tell:MORE_UP+help"), shown.takeLast(2))
        now = list2
        sched.advance(1_000)
        now = list
        sched.advance(1_000)
        assertEquals(listOf("ring", "tell:SEARCH+help"), shown.takeLast(2))
        now = view("typed", HOME, el("s", "YouTube", role = "edit_text", row = 6), small("r", "YouTube"))
        sched.advance(1_000)
        assertEquals(listOf("ring", "tell:TAP+help"), shown.takeLast(2))
        assertEquals(emptyList<String>(), opened)
        assertEquals(1, asks())
    }

    @Test
    fun aListThatTurnsSidewaysIsShownWithALeftSwipe() {
        sideways = true
        beginStuckThenNo()
        now = list
        sched.advance(1_000)
        assertEquals(listOf("arrow:LEFT", "tell:MORE_LEFT+help"), shown.takeLast(2))
    }

    @Test
    fun aPhoneWithoutAnAppListIsShownItsHomePages() {
        beginStuckThenNo()
        opening.onUserEvent(UserEvent.Scrolled) // swiped, and the same home page is still there
        sched.advance(4_000)
        assertEquals(listOf("arrow:LEFT", "tell:MORE_LEFT+help"), shown.takeLast(2))
    }

    @Test
    fun theButtonMovesOnToTheNextWayAndTheLastOneOffersOnceMore() {
        beginStuckThenNo(list)
        assertEquals("tell:SWIPE_UP+help", shown.last())
        opening.answer(OpeningAnswer.STUCK)
        assertEquals("tell:MORE_LEFT+help", shown.last())
        opening.answer(OpeningAnswer.STUCK)
        assertEquals("tell:SEARCH+help", shown.last())
        opening.answer(OpeningAnswer.STUCK)
        assertEquals(2, asks())
        opening.answer(OpeningAnswer.NO)
        repeat(5) { opening.answer(OpeningAnswer.STUCK) }
        sched.advance(100_000)
        assertEquals(2, asks())
        assertEquals(emptyList<String>(), opened)
    }

    @Test
    fun showingStartsAtTheHomeScreen() {
        beginStuckThenNo(wrong)
        assertEquals("tell:GO_HOME+help", shown.last())
        now = home
        sched.advance(1_000)
        assertEquals("tell:SWIPE_UP+help", shown.last())
    }

    @Test
    fun aMissingAppIsSaidAndNothingIsInstalled() {
        app = null
        begin()
        assertEquals(listOf("ask:NOT_INSTALLED"), shown)
        opening.answer(OpeningAnswer.NO)
        assertEquals(listOf(Outcome.REFUSED to AppOpening.NOT_INSTALLED), ended)
        assertEquals(emptyList<String>(), opened)
    }

    @Test
    fun aYesForAMissingAppOpensItsStorePageOnly() {
        app = null
        begin()
        opening.answer(OpeningAnswer.YES)
        assertEquals(listOf("store:$YOUTUBE"), opened)
        assertEquals(listOf(Outcome.REFUSED to AppOpening.STORE_PAGE), ended)
    }

    @Test
    fun aDeniedAppIsNeitherShownNorOffered() {
        app = FoundApp("com.phonepe.app", "PhonePe")
        now = home
        opening.begin("com.phonepe.app", "PhonePe") { outcome, why -> ended += outcome to why }
        opening.answer(OpeningAnswer.STUCK)
        opening.answer(OpeningAnswer.YES)
        assertEquals(listOf(Outcome.REFUSED to AppOpening.DENIED), ended)
        assertEquals(emptyList<String>(), shown + opened)
    }

    @Test
    fun anAppThatDoesNotComeUpAfterAYesIsAFailure() {
        openWorks = false
        begin()
        opening.answer(OpeningAnswer.STUCK)
        opening.answer(OpeningAnswer.YES)
        assertEquals(listOf(Outcome.REFUSED to AppOpening.OPEN_FAILED), ended)
    }

    @Test
    fun stopSilencesEverything() {
        begin()
        opening.cancel()
        opening.answer(OpeningAnswer.STUCK)
        now = inside
        sched.advance(60_000)
        assertTrue(ended.isEmpty())
        assertEquals(0, asks())
    }

    @Test
    fun aLockedPhoneIsNotAStuckUser() {
        begin()
        controllable = false
        sched.advance(60_000)
        assertEquals(0, asks())
        controllable = true
        sched.advance(11_000)
        assertEquals(0, asks())
    }

    @Test
    fun theUsersOwnIconIsTakenBeforeACopy() {
        val folder = small("f", "YouTube").copy(desc = "Folder: YouTube")
        val copy = small("w", "Work YouTube")
        val typed = small("t", "YouTube", role = "edit_text")
        val widget = small("g", "YouTube").copy(boundsNorm = listOf(0f, 0.1f, 1f, 0.5f))
        val hidden = small("h", "YouTube").copy(boundsNorm = listOf(1.1f, 0.5f, 1.3f, 0.6f))
        assertNull(AppOpening.iconOf("YouTube", view("x", HOME, folder, copy, typed, widget, hidden), searching = false))
        val badge = small("b", "").copy(text = null, desc = "YouTube, 3 new notifications")
        assertEquals("b", AppOpening.iconOf("YouTube", view("y", HOME, copy, badge), searching = false)?.id)
        val own = small("o", "YouTube")
        assertEquals("o", AppOpening.iconOf("youtube", view("z", HOME, copy, badge, own), searching = false)?.id)
    }

    @Test
    fun thePhonesOwnPermissionBoxIsLeftToTheUserForAsLongAsSheNeeds() {
        begin()
        opening.answer(OpeningAnswer.STUCK)
        opening.answer(OpeningAnswer.YES)
        now = view("box", "com.google.android.permissioncontroller", el("e0", "Allow"))
        sched.advance(60_000)
        assertEquals("the app did open: its question is on top of it", emptyList<Any>(), ended)
        now = inside
        sched.advance(1_000)
        assertEquals(listOf(Outcome.DONE to null), ended)
    }

    @Test
    fun theWholeSearchBarIsRingedAndNotItsMicrophone() {
        fun part(id: String, label: String?, left: Float, right: Float, parent: String? = null) = ViewElement(
            id = id, role = "text", text = null, desc = label, clickable = parent == null, visible = true,
            boundsNorm = listOf(left, 0.92f, right, 0.97f), clickableAncestorId = parent,
        )
        val bar = part("bar", null, 0.22f, 0.78f)
        val mic = part("mic", "Search with your voice", 0.68f, 0.77f)
        val words = part("words", "Search", 0.32f, 0.45f, parent = "bar")
        assertEquals("bar", AppOpening.searchField(view("s", HOME, bar, mic, words))?.id)
        assertEquals("words", AppOpening.searchField(view("t", HOME, mic, words))?.id)
    }

    @Test
    fun atTheEndOfTheAppListTheSearchIsNextAndNotAnotherSwipe() {
        beginStuckThenNo()
        now = list
        atEnd = true
        sched.advance(3_000)
        assertEquals("tell:SEARCH+help", shown.last())
    }

    @Test
    fun anIconInAWideDockIsFoundAndRingedAroundItsMiddle() {
        fun part(top: Float) = ViewElement(
            id = "camera", role = "other", text = null, desc = "Camera", clickable = true, visible = true,
            boundsNorm = listOf(0.5f, top, 0.96f, top + 0.11f), clickableAncestorId = null,
        )
        val found = AppOpening.iconOf("Camera", view("dock", HOME, part(0.87f)), searching = false)!!
        assertEquals(0.73f, (found.boundsNorm[0] + found.boundsNorm[2]) / 2, 0.001f)
        assertTrue(found.boundsNorm[2] - found.boundsNorm[0] < 0.3f)
        assertEquals(null, AppOpening.iconOf("Camera", view("widget", HOME, part(0.4f)), searching = false))
    }

    private companion object {
        const val YOUTUBE = "com.google.android.youtube"
        const val HOME = "com.sec.android.app.launcher"
    }
}
