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

}
