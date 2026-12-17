import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from civic import adapters


class MediaAdapters(unittest.TestCase):
    def test_sentence_mixing(self):
        with patch.object(adapters, "translate", return_value="No water.") as translate:
            for value, source in [("தண்ணீர் இல்லை.", "tam_Taml"), ("पानी नहीं है।", "hin_Deva"),
                                  ("నీరు లేదు.", "tel_Telu")]:
                result = adapters.normalize("Park tap\n" + value)
                self.assertEqual(result["source"], "mixed")
                self.assertEqual(result["text"], "Park tap No water.")
                translate.assert_called_with(value, source)

    def test_uncertain_input(self):
        with patch.object(adapters, "translate") as translate:
            for value in ["", "   ", "தமிழ் power outage", "Water. 水"]:
                with self.assertRaises(ValueError):
                    adapters.normalize(value)
            translate.assert_not_called()

    def test_speech_review(self):
        with patch.dict(os.environ, {"WHISPER_MODEL": __file__}), patch.object(adapters, "speech_model") as model:
            call = model.return_value.transcribe
            call.return_value = {"text":"  check pump  "}
            self.assertEqual(adapters.transcribe("test.wav"), "check pump")
            self.assertEqual(call.call_args.kwargs["task"], "transcribe")
            for response in [{"text":" "}, {"text":"noise", "segments":[{"no_speech_prob":.97}]}]:
                call.return_value = response
                with self.assertRaises(ValueError):
                    adapters.transcribe("test.wav")

    def test_missing_model(self):
        with patch.dict(os.environ, {"WHISPER_MODEL": ""}), patch.object(adapters, "speech_model") as model:
            with self.assertRaises(RuntimeError):
                adapters.transcribe("test.wav")
            model.assert_not_called()
