import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FrontendContractTestCase(unittest.TestCase):
    def test_live_camera_consumes_results_array(self):
        script = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")

        self.assertIn("data.results", script)
        self.assertNotIn("data.emotion_confidence > 0.4", script)

    def test_live_camera_does_not_use_fixed_interval(self):
        script = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")

        self.assertNotIn("setInterval(processLiveFrame", script)
        self.assertIn("await sendLiveFrame(file, sessionId)", script)

    def test_live_camera_downscales_frames_and_pauses_in_background(self):
        script = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")

        self.assertIn("LIVE_MAX_DIMENSION", script)
        self.assertIn("visibilitychange", script)
        self.assertIn("document.hidden", script)

    def test_modal_has_focus_management_and_language_support(self):
        script = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")
        html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        self.assertIn("pageContainer.inert = true", script)
        self.assertIn("currentLanguage === 'en' ? 'id' : 'en'", script)
        self.assertIn("data-i18n=", html)
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertNotIn("cdnjs.cloudflare.com", html)

    def test_reduced_motion_is_supported(self):
        css = (PROJECT_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")

        self.assertIn("prefers-reduced-motion", css)


if __name__ == "__main__":
    unittest.main()
