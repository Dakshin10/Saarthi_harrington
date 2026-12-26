package ai.saarthi.action

import ai.saarthi.action.core.PrivateText
import org.junit.Assert.assertEquals
import org.junit.Test

class PrivateTextTest {
    private fun mask(label: String?, goal: String, pkg: String = "in.ride", inList: Boolean = false, isField: Boolean = false) =
        PrivateText.mask(label, pkg, inList, isField, goal)

    private fun mail(label: String, goal: String = "write to Ravi", isField: Boolean = false) =
        mask(label, goal, pkg = "com.google.android.gm", inList = true, isField = isField)

    @Test
    fun `a full address is hidden and the name of the place is kept`() {
        assertEquals("Home, [address]", mask("Home, 12 Example Street, Sample Nagar, Town 600001", "take me to the airport"))
        assertEquals("[address]", mask("12/4 Example Street, Sample Nagar, Tamil Nadu 600 001, India", "order biryani"))
        assertEquals("[address]", mask("Flat 3B, Example Towers, Sample Nagar, India", "order biryani"))
    }

    @Test
    fun `the place that the user asked for is kept`() {
        val station = "Central Station, Example Road, Town 600003, India"
        assertEquals(station, mask(station, "book a ride to central station"))
    }

    @Test
    fun `prices lists and short names are no addresses`() {
        for (label in listOf("Biryani, Raita, Salad, ₹250000", "Bike, Auto, Cab", "Sample Nagar", "4.2, 25 mins, 3 km", "1,00,000 views, 2 days ago")) {
            assertEquals(label, mask(label, "order food"))
        }
        assertEquals(null, mask(null, "x"))
    }

    @Test
    fun `mails in the list are hidden and folders are kept`() {
        assertEquals("[mail]", mail("Example Bank, Your statement is ready, Dear customer, 10:32"))
        for (place in listOf("Inbox", "Inbox, 3 unread", "Drafts 12", "Compose", "Subject", "Sent")) assertEquals(place, mail(place))
    }

    @Test
    fun `the mail that the user asked about is kept`() {
        val row = "Ravi Kumar, Trip photos, See attached"
        assertEquals(row, mail(row, goal = "open the mail about the trip photos"))
    }

    @Test
    fun `what the user typed into a field is kept for the proof`() {
        assertEquals("Reached safely", mail("Reached safely", isField = true))
    }

    @Test
    fun `the name on the account is hidden in every app`() {
        assertEquals("Signed in as [name]", mask("Signed in as Example Person", "open settings"))
        assertEquals("Profile picture of [name]", mask("Profile picture of Example Person", "open settings"))
    }
}
