import unittest
from ml.calibrate import choose, measure, score_pairs


class Calibration(unittest.TestCase):
    def test_excludes_test_pairs(self):
        records = [dict(id=k, text=k) for k in ("a", "b", "c")]
        pairs = [dict(split="test", left="unseen", right="other", duplicate="0"),
                 dict(split="validation", left="a", right="b", duplicate="1"),
                 dict(split="validation", left="a", right="c", duplicate="0")]
        calls = []
        def encode(text):
            calls.append(text)
            return text
        rows = score_pairs("validation", records, pairs, encode,
                           lambda a,b: .95 if b=="b" else .88)
        self.assertEqual(calls, ["a", "b", "c"])
        self.assertEqual(choose(rows)["threshold"], .95)
        self.assertEqual(measure(rows, .84)["fp"], 1)
        self.assertEqual(measure(rows, .95)["fp"], 0)

    def test_invalid_input(self):
        for rows in [[], [(0,.2)], [(0,.2),(1,float("nan"))]]:
            with self.assertRaises(ValueError):
                choose(rows)
