package ai.saarthi.action

import ai.saarthi.action.core.AppNames
import ai.saarthi.action.core.FoundApp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AppNamesTest {
    private val apps = listOf(
        FoundApp("com.google.android.gm", "Gmail"),
        FoundApp("in.swiggy.android", "Swiggy : Food & Instamart"),
        FoundApp("com.rapido.passenger", "Rapido: Bike-Taxi & Auto"),
        FoundApp("com.ubercab", "Uber"),
        FoundApp("com.google.android.youtube", "YouTube"),
        FoundApp("com.google.android.apps.youtube.music", "YouTube Music"),
        FoundApp("com.samsung.android.dialer", "Phone"),
        FoundApp("com.sec.android.gallery3d", "Gallery"),
        FoundApp("com.google.android.googlequicksearchbox", "Google"),
        FoundApp("com.phonepe.app", "PhonePe"),
        FoundApp("ai.saarthi.action", "Saarthi"),
    )

    private fun found(request: String) = AppNames.find(request, apps)?.name

    @Test
    fun theAppAfterAnOpeningWordOrAPreposition() {
        assertEquals("Gmail", found("Open Gmail"))
        assertEquals("Gmail", found("Please open my Gmail and tap Compose."))
        assertEquals("Rapido", found("Book a taxi to Gandhipuram on Rapido"))
        assertEquals("Swiggy", found("Search for biryani on Swiggy"))
        assertEquals("YouTube Music", found("play a song on YouTube Music"))
    }

    @Test
    fun anIndianEndingCountsToo() {
        assertEquals("Swiggy", found("Swiggy-la biryani thedu"))
        assertEquals("Rapido", found("Rapido திற"))
        assertEquals("Uber", found("uber mein taxi book karo"))
    }

    @Test
    fun theOpenedAppWinsOverAnotherOne() {
        assertEquals("Gmail", found("Open Gmail and write that I will come with Uber"))
    }

    @Test
    fun wordsOfTheTaskAreNotApps() {
        assertNull(found("What Android version is on my phone?"))
        assertNull(found("Call Ravi on phone"))
        assertNull(found("message Uber Singh"))
        assertNull(found("search the weather on Google"))
        assertEquals("Phone", found("open phone"))
    }

    @Test
    fun aDeniedAppIsNeverSent() {
        assertNull(found("Open PhonePe"))
        assertNull(found("Open Saarthi"))
    }

    @Test
    fun twoAppsWithOneNameAreLeftToTheServer() {
        val twice = apps + FoundApp("com.other.gallery", "Gallery")
        assertNull(AppNames.find("open Gallery", twice))
    }

    @Test
    fun aNameThatIsNoEverydayWordCountsAnywhere() {
        val more = apps + FoundApp("com.openai.chatgpt", "ChatGPT") + FoundApp("com.miui.weather2", "Weather")
        assertEquals("ChatGPT", AppNames.find("how to change chatgpt to light mode", more)?.name)
        assertEquals("ChatGPT", AppNames.find("Turn on ChatGPT's light mode", more)?.name)
        assertEquals("YouTube Music", AppNames.find("make YouTube Music dark", more)?.name)
        assertNull(AppNames.find("how is the weather today", more))
        assertNull(AppNames.find("show Swiggy or Rapido", more)) // two apps: not clear which
        assertNull(AppNames.find("change PhonePe to dark mode", more))
    }
}
