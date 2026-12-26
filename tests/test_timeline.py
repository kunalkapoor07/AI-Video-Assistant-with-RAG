import unittest

from core.timeline import Segment, offset_segments, render_transcript, search_excerpts
from core.demo import offline_report, demo_result


class TimelineTests(unittest.TestCase):
    def test_offset_preserves_actual_source_range(self):
        result = offset_segments(
            [{"start": 1.25, "end": 3.5, "text": "first"},
             {"start": 4, "end": 99, "text": "last"}],
            offset=17, duration=6,
        )
        self.assertEqual(result, [Segment(18.25, 20.5, "first"), Segment(21, 23, "last")])

    def test_invalid_and_empty_segments_excluded(self):
        self.assertEqual(offset_segments(
            [{"start": 0, "end": float("inf"), "text": "bad"},
             {"start": 1, "end": 2, "text": "  "},
             {"start": 7, "end": 8, "text": "outside"}],
            offset=0, duration=6,
        ), [])

    def test_timestamp_rendering(self):
        self.assertEqual(render_transcript([Segment(3601.5, 3603.1, "yes")]),
                         "[01:00:01–01:00:04] yes")

    def test_fixture_keyword_top_one_and_abstention(self):
        self.assertEqual(offline_report(), {"queries": 5, "top_one_hits": 5, "accuracy": 1})
        self.assertEqual(search_excerpts("zebra", [Segment(0, 1, "apple")]), [])

    def test_offline_demo_contains_source_ranges(self):
        demo = demo_result()
        self.assertTrue(demo["demo_mode"])
        self.assertIn("00:00:16–00:00:31", demo["rag_chain"].invoke("onboarding checklist"))
        self.assertIn("No matching", demo["rag_chain"].invoke("zebra"))


if __name__ == "__main__":
    unittest.main()
