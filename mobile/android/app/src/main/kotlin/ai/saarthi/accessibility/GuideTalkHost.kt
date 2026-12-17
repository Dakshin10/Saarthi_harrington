package ai.saarthi.accessibility

import ai.saarthi.MainActivity
import ai.saarthi.companion.CompanionBridge
import ai.saarthi.net.BackendClient
import ai.saarthi.overlay.GuidedStrings
import ai.saarthi.settings.NativeSettings
import ai.saarthi.voice.DeviceSpeechRecognizer
import ai.saarthi.voice.GuideVoiceController
import ai.saarthi.voice.PendingAppRequest
import ai.saarthi.voice.TtsSpeaker
import android.content.Intent
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Connects [GuideVoiceController] to the accessibility service without growing the service:
 * the service passes small getters, this file does the Android work (TTS, media check, opening
 * the app, ending the backend session on a task switch).
 */
internal object GuideTalkHost {
    private val io = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    fun controller(
        service: SaarthiAccessibilityService,
        language: () -> String,
        guideActive: () -> Boolean,
        sessionId: () -> String?,
        stepIndex: () -> Int,
        backend: () -> BackendClient?,
        tts: () -> TtsSpeaker?,
        repeatStep: () -> Unit,
        setListening: (Boolean) -> Unit,
        stopGuide: () -> Unit,
    ): GuideVoiceController {
        val med by lazy { CompanionBridge.medBridgeFor(service) }
        val deviceStt by lazy { DeviceSpeechRecognizer(service, Handler(Looper.getMainLooper())) }
        val host = object : GuideVoiceController.GuideHost {
            override val language: String get() = language()
            override fun guideActive() = guideActive()
            override fun sessionId() = sessionId()
            override fun stepIndex() = stepIndex()
            override fun handleControl(text: String) = service.handleVoiceControlCommand(text)
            override fun speak(text: String, deviceOnly: Boolean) {
                val locale = GuidedStrings.localeFor(language())
                if (deviceOnly) tts()?.speakOnDevice(text, locale) else tts()?.speak(text, locale)
            }
            override fun recognizeOnDevice(language: String, done: (String?) -> Unit) {
                deviceStt.recognize(language, clip = null, onPartial = {}, onLevel = {}) { r -> done(r.text) }
            }
            override fun isSpeaking() = tts()?.isSpeaking() == true
            override fun stopSpeaking() {
                tts()?.stop()
            }
            override fun repeatStep() = repeatStep()
            override fun isMediaPlaying(): Boolean =
                runCatching { (service.getSystemService(AudioManager::class.java)).isMusicActive }.getOrDefault(false)
            override fun keepListeningAfterQuestion() = NativeSettings.keepListening(service)
            override fun setListening(listening: Boolean) = setListening(listening)

            override fun switchTask(request: String) {
                // The old session ends; the app starts the new request with a new session id.
                val client = backend()
                val oldSession = sessionId()
                if (client != null && oldSession != null) {
                    io.launch { runCatching { client.endSession(oldSession) } }
                }
                PendingAppRequest.set(request)
                stopGuide() // restores the bubble and opens the main screen
            }

            override fun openApp(request: String) {
                PendingAppRequest.set(request)
                val launch = Intent(service, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                runCatching { service.startActivity(launch) }
            }

            override suspend fun ask(sessionId: String, question: String, language: String, stepIndex: Int?): GuideVoiceController.AskReply? =
                backend()?.ask(sessionId, question, language, stepIndex)?.let { GuideVoiceController.AskReply(it.text, it.resume) }
        }
        return GuideVoiceController(host) { text, lang ->
            med.handle("med.route", mapOf("text" to text, "lang" to lang)) as? Map<*, *>
        }
    }
}
