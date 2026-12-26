package ai.saarthi.action.core

/** What guide mode may know about the torch: its state, and where its button is. It switches nothing. */
interface TorchWatch {
    fun begin()

    /** Null until the phone has reported it. */
    fun isOn(): Boolean?

    /** Normalized bounds of the torch button, while the quick panel shows it. */
    fun button(): List<Float>?

    fun end()

    companion object {
        /** The corner the quick panel is pulled down from. */
        val CORNER = listOf(0.7f, 0f, 1f, 0.05f)

        private val NAMES = listOf(
            "torch", "flashlight", "டார்ச்", "ஒளிவிளக்கு", "टॉर्च", "फ़्लैशलाइट", "ಟಾರ್ಚ್", "టార్చ్", "ടോർച്ച്",
        )

        /** The button says its name first, and then perhaps its state: "Torch, Off, Button". */
        fun names(label: String?): Boolean {
            val said = label?.trim()?.lowercase() ?: return false
            return NAMES.any { said == it || said.startsWith("$it,") || said.startsWith("$it ") }
        }

        val NONE = object : TorchWatch {
            override fun begin() = Unit

            override fun isOn(): Boolean? = null

            override fun button(): List<Float>? = null

            override fun end() = Unit
        }
    }
}
