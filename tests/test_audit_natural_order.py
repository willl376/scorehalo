"""Audit corrections: alto-clef range, natural measure order, honest empty wording.

Each of these was found by reviewing the audit output against real pages: the C
clef borrowed the treble range and flagged correct alto writing, measure labels
sorted as text so measure 10 came before measure 2, and a page with no meter and
no notes printed "content is None quarters per measure".
"""
import tempfile
import unittest
from pathlib import Path

from scorehalo import audit


def _page(clef_sign, clef_line, pitches, divisions=1,
          time="<time><beats>4</beats><beat-type>4</beat-type></time>"):
    notes = "".join(
        "<note>"
        f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
        "<duration>1</duration><voice>1</voice><staff>1</staff>"
        "</note>"
        for step, octave in pitches
    )
    return (
        '<?xml version="1.0"?>'
        '<score-partwise version="4.0">'
        '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
        '<part id="P1"><measure>'
        f"<attributes><divisions>{divisions}</divisions>"
        f"<clef><sign>{clef_sign}</sign><line>{clef_line}</line></clef>{time}</attributes>"
        f"{notes}"
        "</measure></part></score-partwise>"
    )


def _audit(xml):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.musicxml"
        path.write_text(xml, encoding="utf-8")
        return audit.audit_file(path)


def _note(step, octave):
    return (
        "<note>"
        f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
        "<duration>4</duration><voice>1</voice><staff>1</staff>"
        "</note>"
    )


def _colliding_page(bars=11):
    """One bar per label, each holding two notes at the same onset in one voice."""
    body = "".join(
        f'<measure number="{bar}">'
        + _note("C", 4)
        + "<backup><duration>4</duration></backup>"
        + _note("E", 4)
        + "</measure>"
        for bar in range(1, bars + 1)
    )
    return (
        '<?xml version="1.0"?>'
        '<score-partwise version="4.0">'
        '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
        '<part id="P1"><measure number="0"><attributes><divisions>1</divisions>'
        "<clef><sign>G</sign><line>2</line></clef>"
        "<time><beats>4</beats><beat-type>4</beat-type></time></attributes>"
        "</measure>" + body + "</part></score-partwise>"
    )


class AltoClefRangeTests(unittest.TestCase):
    def test_correct_alto_writing_is_not_an_outlier(self):
        # The five alto lines are F3 A3 C4 E4 G4.
        report = _audit(_page("C", 3, [("F", 3), ("A", 3), ("C", 4), ("E", 4), ("G", 4)] * 4))
        checks = {flag["check"] for flag in report["flags"]}
        self.assertNotIn("outlier_pitch", checks)
        self.assertNotIn("clef_content", checks)

    def test_alto_range_covers_every_staff_line(self):
        low, high = audit._clef_bounds("C")
        self.assertEqual((low, high), (24, 32))  # F3 .. G4

    def test_treble_and_bass_ranges_are_unchanged(self):
        self.assertEqual(audit._clef_bounds("G"), (30, 38))  # E4 .. F5
        self.assertEqual(audit._clef_bounds("F"), (18, 26))  # G2 .. A3

    def test_alto_page_still_flags_a_treble_sized_staff(self):
        # Notes an octave above alto writing must still be called out.
        report = _audit(_page("C", 3, [("F", 5), ("A", 5), ("C", 6), ("E", 6), ("G", 6)] * 4))
        checks = {flag["check"] for flag in report["flags"]}
        self.assertIn("outlier_pitch", checks)


class NaturalMeasureOrderTests(unittest.TestCase):
    def test_labels_sort_numerically(self):
        labels = ["1", "10", "11", "2", "3"]
        self.assertEqual(
            sorted(labels, key=audit._natural_key),
            ["1", "2", "3", "10", "11"],
        )

    def test_mixed_labels_keep_a_stable_natural_order(self):
        labels = ["1a", "2", "1", "10", "2b"]
        self.assertEqual(
            sorted(labels, key=audit._natural_key),
            ["1", "1a", "2", "2b", "10"],
        )

    def test_collision_flags_are_emitted_in_natural_measure_order(self):
        # voice_collision is raised inside the sorted per-measure loop; a text
        # sort put measure 10 and 11 ahead of measure 2.
        report = _audit(_colliding_page())
        order = [
            flag["where"].rsplit("measure ", 1)[1]
            for flag in report["flags"]
            if flag["check"] == "voice_collision"
        ]
        self.assertEqual(order, [str(bar) for bar in range(1, 12)])


class EmptyMeterWordingTests(unittest.TestCase):
    def test_page_without_meter_or_notes_does_not_say_none(self):
        xml = (
            '<?xml version="1.0"?>'
            '<score-partwise version="4.0">'
            '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
            '<part id="P1"><measure><attributes><divisions>1</divisions></attributes>'
            "</measure></part></score-partwise>"
        )
        report = _audit(xml)
        detail = next(f["detail"] for f in report["flags"] if f["check"] == "missing_meter")
        self.assertNotIn("None", detail)
        self.assertIn("no notated duration", detail)

    def test_page_with_meter_and_no_notes_keeps_the_meter_message(self):
        xml = _page("G", 2, [])
        report = _audit(xml)
        checks = {flag["check"] for flag in report["flags"]}
        self.assertNotIn("missing_meter", checks)


if __name__ == "__main__":
    unittest.main()
