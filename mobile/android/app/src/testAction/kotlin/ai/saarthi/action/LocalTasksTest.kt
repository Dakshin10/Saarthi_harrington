package ai.saarthi.action

import ai.saarthi.action.core.LocalTask
import ai.saarthi.action.core.LocalTask.AlarmDetail.Missing
import ai.saarthi.action.core.LocalTasks
import ai.saarthi.action.core.LocalWords
import ai.saarthi.action.core.SettingTopic
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalTasksTest {
    private fun all(expected: LocalTask, vararg goals: String) = goals.forEach { assertEquals(it, expected, LocalTasks.match(it)) }

    @Test fun switchesInEveryLanguage() {
        all(
            LocalTask.Switch(SettingTopic.BLUETOOTH, true),
            "Turn on Bluetooth", "turn bluetooth on", "Please switch the Bluetooth on.", "bluetooth on pannu", "Bluetooth chalu karo",
            "ப்ளூடூத் ஆன் பண்ணு", "ப்ளூடூத்தை ஆன் செய்யுங்கள்", "ब्लूटूथ चालू करो", "ब्लूटूथ ऑन कर दो", "బ్లూటూత్ ఆన్ చేయండి",
            "ಬ್ಲೂಟೂತ್ ಆನ್ ಮಾಡಿ", "ബ്ലൂടൂത്ത് ഓൺ ചെയ്യൂ",
        )
        all(LocalTask.Switch(SettingTopic.BLUETOOTH, false), "turn off bluetooth", "ப்ளூடூத்தை ஆஃப் செய்", "ब्लूटूथ बंद करो")
        all(LocalTask.Switch(SettingTopic.DO_NOT_DISTURB, true), "Turn on do not disturb", "turn do not disturb on", "switch on DND")
        all(LocalTask.Switch(SettingTopic.DO_NOT_DISTURB, false), "Turn off do not disturb", "turn dnd off")
        all(LocalTask.Switch(SettingTopic.WIFI, true), "Turn on Wi-Fi", "वाई-फ़ाई चालू करें", "வைஃபை ஆன் பண்ணுங்க")
        all(LocalTask.Torch(true), "Turn on the flashlight", "torch on", "டார்ச் ஆன் பண்ணு", "टॉर्च जलाओ", "ടോർച്ച് ഓൺ ചെയ്യൂ")
        all(LocalTask.Torch(false), "turn off the torch", "टॉर्च बंद करो")
    }

    @Test fun sizesLightAndSound() {
        all(LocalTask.TextSize(true), "Make the text bigger", "make letters bigger please", "எழுத்தை பெரிதாக்கு", "अक्षर बड़े करो", "అక్షరాలు పెద్దగా చేయండి", "ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ", "അക്ഷരം വലുതാക്കൂ")
        all(LocalTask.TextSize(false), "make the text smaller", "अक्षर छोटे करो")
        all(LocalTask.Brightness(true), "Make the screen brighter", "increase brightness", "turn up the brightness", "பிரைட்னஸை கூட்டு", "ब्राइटनेस बढ़ाओ", "బ్రైట్‌నెస్ పెంచండి", "ಬ್ರೈಟ್‌ನೆಸ್ ಹೆಚ್ಚಿಸಿ", "വെളിച്ചം കൂട്ടൂ")
        all(LocalTask.Brightness(false), "dim the screen", "make the screen dimmer", "ब्राइटनेस कम करो")
        all(LocalTask.RingVolume(true), "Make the ringtone louder", "increase ring volume", "रिंगटोन की आवाज़ बढ़ाओ")
    }

    @Test fun alarms() {
        all(LocalTask.Alarm(6, 0), "Set an alarm for 6 am", "set alarm at 6:00 a.m.", "wake me up at 6 in the morning", "காலை 6 மணிக்கு அலாரம் வை", "सुबह 6 बजे का अलार्म लगाओ", "ఉదయం 6 గంటలకు అలారం పెట్టు", "ಬೆಳಿಗ್ಗೆ 6 ಗಂಟೆಗೆ ಅಲಾರಂ ಇಡಿ", "രാവിലെ 6 മണിക്ക് അലാറം വെക്കൂ")
        all(LocalTask.Alarm(18, 30), "alarm for 6.30 pm", "set alarm for 18:30")
        all(LocalTask.Alarm(0, 0), "alarm at 12 at night", "set alarm for 12 am")
        all(LocalTask.Alarm(2, 0), "alarm for 2 at night")
        all(LocalTask.AlarmDetail(Missing.HALF_OF_DAY), "set an alarm for 6")
        all(LocalTask.AlarmDetail(Missing.TIME), "set an alarm")
        for (language in listOf("en", "ta", "ta_mixed", "hi", "te", "kn", "ml")) {
            val (morning, evening) = LocalWords.halves(language)
            assertEquals(LocalTask.Alarm(6, 0), LocalTasks.match("set an alarm for 6 $morning"))
            assertEquals(LocalTask.Alarm(18, 0), LocalTasks.match("set an alarm for 6 $evening"))
        }
        assertEquals(LocalTask.Alarm(7, 0), LocalTasks.match("set an alarm ${LocalWords.TIMES[1]}"))
    }

    @Test fun sums() {
        val keys = LocalTask.Sum(listOf("C", "2", "5", "×", "4", "="))
        all(keys, "Calculate 25 times 4", "what is 25 x 4?", "25 times 4", "25 into 4 எவ்வளவு", "25 गुणा 4 कितना होता है")
        assertEquals("100", LocalTasks.workedOut(keys.keys)!!.toPlainString())
        assertEquals("14", LocalTasks.workedOut(listOf("C", "2", "+", "3", "×", "4", "="))!!.toPlainString())
        assertNull(LocalTasks.workedOut(listOf("C", "2", "÷", "0", "=")))
    }

    /** Half of a request is never done in silence, and a question or a complaint changes nothing. */
    @Test fun anythingElseIsNotTaken() {
        for (goal in listOf(
            "", "Do not turn on torch", "don't turn on bluetooth", "turn on bluetooth and connect my speaker", "is the bluetooth on",
            "turn off wifi for Swiggy", "open storage and delete files", "Open display settings and turn it up", "open date",
            "delete my 6 am alarm", "show my alarms", "set an alarm for 6 am every day", "alarm in 10 minutes", "set alarm for 14 March 6 am",
            "the screen is dim", "make the text bigger in WhatsApp", "what is 25 times 4 dollars in rupees", "5-6", "1/2",
            "call Ravi", "send 25 x 4 to Ravi", "make the ringtone louder and brighter", "set an alarm for 6 am and call Ravi",
            "turn on hotspot", "turn on bluetooth off",
        )) assertNull(goal, LocalTasks.match(goal))
    }

    /**
     * These tests run on Java's patterns, the phone on ICU's. ICU takes "[:" and ":]" for a named set
     * and throws, which once ended the whole app with its accessibility service.
     */
    @Test fun patternsAreReadableOnThePhone() {
        val sources = java.io.File("src/action/kotlin/ai/saarthi/action/core").listFiles { f -> f.name.startsWith("Local") }!!
        assertTrue(sources.size >= 4)
        for (file in sources) file.readLines().filter { "Regex(" in it }.forEach {
            assertTrue("${file.name}: $it", "[:" !in it && Regex("""(?<!\\):]""").find(it) == null)
        }
    }

    @Test fun everyLineIsSaidInEveryLanguage() {
        for (line in LocalWords.entries) for (language in listOf("en", "ta", "ta_mixed", "hi", "kn", "te", "ml")) {
            assertTrue("$line $language", line.lines.getValue(language).isNotBlank())
            assertEquals("$line $language", "{x}" in line.lines.getValue("en"), "{x}" in line.lines.getValue(language))
        }
    }
}
