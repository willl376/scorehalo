"""A clef change mid-part must be honoured note by note.

``parse_document`` keeps the first clef it sees for the part summary, so a part
that starts in treble and changes to bass was judged against the treble range for
its whole length. Correct bass writing then looked like ``clef_content``: "clef
is G but the notes sit at median staff position ...". ``clef_events`` records the
onset where each declaration takes effect, and the audit uses the clef in force
for every note instead of the first one.
"""
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from scorehalo.audit import audit_file
from scorehalo.score import parse_document


def _note(step, octave, duration=1):
    return (
        "<note>"
        f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
        f"<duration>{duration}</duration><voice>1</voice><staff>1</staff>"
        "</note>"
    )


def _score(first_clef, first_notes, second_clef, second_notes):
    return (
        '<?xml version="1.0"?>'
        '<score-partwise version="4.0">'
        '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
        '<part id="P1">'
        '<measure number="1"><attributes><divisions>1</divisions>'
        f"<clef><sign>{first_clef[0]}</sign><line>{first_clef[1]}</line></clef>"
        "<time><beats>4</beats><beat-type>4</beat-type></time></attributes>"
        + "".join(_note(*pitch) for pitch in first_notes)
        + "</measure>"
        '<measure number="2"><attributes><divisions>1</divisions>'
        f"<clef><sign>{second_clef[0]}</sign><line>{second_clef[1]}</line></clef>"
        "</attributes>"
        + "".join(_note(*pitch) for pitch in second_notes)
        + "</measure>"
        "</part></score-partwise>"
    )


def _parse(xml):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.musicxml"
        path.write_text(xml, encoding="utf-8")
        return path, parse_document(path), audit_file(path)


TREBLE_BAR = [("C", 5), ("E", 5), ("G", 5), ("C", 6)]
BASS_BAR = [("C", 3), ("E", 3), ("G", 3), ("C", 2)]


class ClefEventTests(unittest.TestCase):
    def test_every_declaration_is_recorded_with_its_onset(self):
        _, doc, _ = _parse(_score(("G", 2), TREBLE_BAR, ("F", 4), BASS_BAR))
        self.assertEqual(
            doc["clef_events"][(0, "1")],
            [(Fraction(0), "G"), (Fraction(4), "F")],
        )

    def test_part_summary_still_reports_the_opening_clef(self):
        _, doc, _ = _parse(_score(("G", 2), TREBLE_BAR, ("F", 4), BASS_BAR))
        self.assertEqual(doc["clefs"][(0, "1")], "G")

    def test_correct_writing_across_a_clef_change_is_not_flagged(self):
        _, _, report = _parse(_score(("G", 2), TREBLE_BAR, ("F", 4), BASS_BAR))
        checks = {flag["check"] for flag in report["flags"]}
        self.assertNotIn("clef_content", checks)
        self.assertNotIn("outlier_pitch", checks)

    def test_a_wrong_clef_after_the_change_is_still_flagged(self):
        # The second bar declares bass but writes treble, an octave too high.
        _, _, report = _parse(_score(("G", 2), TREBLE_BAR, ("F", 4), TREBLE_BAR))
        outlier = next(
            flag for flag in report["flags"] if flag["check"] == "outlier_pitch"
        )
        self.assertIn("outside a F staff", outlier["detail"])
        self.assertIn("from measure 2", outlier["where"])

    def test_single_clef_document_keeps_the_old_flag_shape(self):
        xml = (
            '<?xml version="1.0"?>'
            '<score-partwise version="4.0">'
            '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
            '<part id="P1"><measure number="1"><attributes><divisions>1</divisions>'
            "<clef><sign>C</sign><line>3</line></clef>"
            "<time><beats>4</beats><beat-type>4</beat-type></time></attributes>"
            + "".join(_note(*pitch) for pitch in [("F", 5), ("A", 5), ("C", 6), ("E", 6)])
            + "</measure></part></score-partwise>"
        )
        _, _, report = _parse(xml)
        outlier = next(
            flag for flag in report["flags"] if flag["check"] == "outlier_pitch"
        )
        self.assertEqual(outlier["where"], "part 0 staff 1 voice 1")


if __name__ == "__main__":
    unittest.main()
