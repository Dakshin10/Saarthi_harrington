package ai.saarthi.overlay

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ElderOverlayUxAuditTest {

    @Test
    fun overlayTheme_primaryAndButtonForegroundsMeetWcagContrast() {
        val terracottaRatio = SaarthiOverlayTheme.contrastRatio(
            SaarthiOverlayTheme.WHITE,
            SaarthiOverlayTheme.TERRACOTTA,
        )
        assertTrue("Terracotta white contrast=$terracottaRatio", terracottaRatio >= 4.5)

        for (shade in GlassSurfaces.BUTTON) {
            val ratio = SaarthiOverlayTheme.contrastRatio(SaarthiOverlayTheme.WHITE, shade)
            assertTrue("Button contrast=$ratio", ratio >= 4.5)
        }
        for (shade in GlassSurfaces.SHEET + GlassSurfaces.PANE) {
            val ratio = SaarthiOverlayTheme.contrastRatio(SaarthiTokens.LIGHT.inkMuted, shade)
            assertTrue("Muted text contrast=$ratio", ratio >= 4.5)
        }

        val captionRatio = SaarthiOverlayTheme.contrastRatio(
            SaarthiOverlayTheme.INK_DARK,
            SaarthiOverlayTheme.CARD_WARM_SURFACE,
        )
        assertTrue("Caption contrast=$captionRatio", captionRatio >= 4.5)
    }

    @Test
    fun stepCardLayoutSpec_enforcesElderTargetsAndTypography() {
        assertTrue(StepCardView.MIN_TOUCH_TARGET_DP >= 48f)
        assertTrue(StepCardView.PRIMARY_CTA_MIN_HEIGHT_DP >= 56f)
        assertTrue(StepCardView.CAPTION_TEXT_SIZE_SP >= 18f)
        assertTrue(StepCardView.CAPTION_MAX_LINES >= 4)
        assertEquals(48f, StepCardView.MIN_TOUCH_TARGET_DP, 0.01f)
    }
}
