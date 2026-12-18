import tempfile
import unittest
from pathlib import Path

from inspection.agents import inspect, retrieve
from inspection.images import decode_png, encode_gray, fixture
from inspection.store import Store


class InspectionTests(unittest.TestCase):
    def test_png_round_trip(self):
        rows = [[0, 42, 255], [10, 20, 30]]
        self.assertEqual(decode_png(encode_gray(rows)), rows)

    def test_bad_png(self):
        with self.assertRaises(ValueError):
            decode_png(b"not a png")
        data = bytearray(encode_gray([[1, 2]]))
        data[20] ^= 1
        with self.assertRaises(ValueError):
            decode_png(data)

    def test_defects_and_evidence(self):
        result = inspect(fixture())
        self.assertEqual({f["kind"] for f in result["report"]["findings"]}, {"crack", "spot"})
        self.assertEqual(len(result["trace"]), 3)
        self.assertTrue(result["report"]["review_required"])
        self.assertEqual({g["id"] for g in result["report"]["references"]}, {"G01", "G02"})

    def test_clean_fixture(self):
        result = inspect(fixture(False))
        self.assertEqual(result["report"]["findings"], [])
        self.assertEqual(retrieve([])[0]["id"], "G03")

    def test_review_persists_and_cannot_be_repeated(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "test.sqlite3")
            image = encode_gray(fixture())
            item = store.save(inspect(decode_png(image)), image)
            self.assertEqual(store.image(item["id"]), image)
            self.assertEqual(store.review(item["id"], "approved", "Checked")["decision"], "approved")
            with self.assertRaises(ValueError):
                store.review(item["id"], "rejected", "")
            self.assertEqual(store.list()[0]["note"], "Checked")


if __name__ == "__main__":
    unittest.main()
