import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FrontendContractTestCase(unittest.TestCase):
    def test_live_camera_consumes_results_array(self):
        script = (
            PROJECT_ROOT / 'static' / 'js' / 'script.js'
        ).read_text(encoding='utf-8')

        self.assertIn('data.results', script)
        self.assertNotIn('data.emotion_confidence > 0.4', script)

    def test_live_camera_does_not_use_fixed_interval(self):
        script = (
            PROJECT_ROOT / 'static' / 'js' / 'script.js'
        ).read_text(encoding='utf-8')

        self.assertNotIn('setInterval(processLiveFrame', script)
        self.assertIn('await sendLiveFrame(file, sessionId)', script)


if __name__ == '__main__':
    unittest.main()
