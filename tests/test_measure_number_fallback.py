"""Measures without a ``number`` attribute still need distinct identities.

``parse_document`` used to fall back to the running stream count, so the second
and third unnumbered measures both became "3". Audit then treated them as one
measure and invented collisions and bar-length errors.
"""
import tempfile
import unittest
from pathlib import Path

from scorehalo.audit import audit_file
from scorehalo.score import parse_document


def _measure(body, number=None):
    attribute = f' number="{number}"' if number is not None else ""
    return f"<measure{attribute}>{body}</measure>"


def _note(step, octave, voice=1, duration=4):
    return (
        "<note>"
        f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
        f"<duration>{duration}</duration><voice>{voice}</voice><staff>1</staff>"
        "</note>"
    )


def _score(measures, parts=1):
    body = []
    for part in range(parts):
        rendered = []
        for index, measure in enumerate(measures):
            attributes = ""
            if index == 0:
                attributes = (
                    "<attributes><divisions>1</divisions>"
                    "<clef><sign>G</sign><line>2</line></clef>"
                    "<time><beats>4</beats><beat-type>4</beat-type></time></attributes>"
                )
            rendered.append(measure.replace(">", ">" + attributes, 1))
        body.append(f'<part id="P{part + 1}">{"".join(rendered)}</part>')
    return (
        '<?xml version="1.0"?>'
        '<score-partwise version="4.0"><part-list>'
        + "".join(
            f'<score-part id="P{part + 1}"><part-name>P{part + 1}</part-name></score-part>'
            for part in range(parts)
        )
        + "</part-list>"
        + "".join(body)
        + "</score-partwise>"
    )


def _parse(xml):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.musicxml"
        path.write_text(xml, encoding="utf-8")
        return path, parse_document(path)


class MeasureNumberFallbackTests(unittest.TestCase):
    def labels(self, xml):
        _, doc = _parse(xml)
        stream = doc["streams"][(0, "1", "1")]
        return [event[0] for event in stream]

    def test_unnumbered_measures_use_their_position(self):
        xml = _score([
            _measure(_note("C", 5)),
            _measure(_note("D", 5)),
            _measure(_note("E", 5)),
        ])
        self.assertEqual(self.labels(xml), ["1", "2", "3"])

    def test_declared_numbers_are_kept(self):
        xml = _score([
            _measure(_note("C", 5), number="10"),
            _measure(_note("D", 5), number="11"),
            _measure(_note("E", 5), number="12"),
        ])
        self.assertEqual(self.labels(xml), ["10", "11", "12"])

    def test_mixed_numbers_only_fill_the_gaps(self):
        xml = _score([
            _measure(_note("C", 5), number="7"),
            _measure(_note("D", 5)),
            _measure(_note("E", 5)),
        ])
        self.assertEqual(self.labels(xml), ["7", "2", "3"])

    def test_each_part_counts_from_one(self):
        xml = _score([
            _measure(_note("C", 5) + _note("E", 3, voice=2)),
            _measure(_note("D", 5) + _note("F", 3, voice=2)),
        ], parts=2)
        _, doc = _parse(xml)
        for part in (0, 1):
            self.assertEqual(
                [event[0] for event in doc["streams"][(part, "1", "1")]],
                ["1", "2"],
            )

    def test_no_false_collision_or_bar_error_on_unnumbered_page(self):
        xml = _score([
            _measure(_note("C", 5) + _note("E", 3, voice=2)),
            _measure(_note("D", 5) + _note("F", 3, voice=2)),
            _measure(_note("E", 5) + _note("G", 3, voice=2)),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.musicxml"
            path.write_text(xml, encoding="utf-8")
            report = audit_file(path)
        checks = {flag["check"] for flag in report["flags"]}
        self.assertNotIn("voice_collision", checks)
        self.assertNotIn("broken_measure", checks)

    def test_declared_measure_count_is_reported_once_per_measure(self):
        xml = _score([
            _measure(_note("C", 5) + _note("E", 3, voice=2)),
            _measure(_note("D", 5) + _note("F", 3, voice=2)),
            _measure(_note("E", 5) + _note("G", 3, voice=2)),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.musicxml"
            path.write_text(xml, encoding="utf-8")
            report = audit_file(path)
        self.assertEqual(report["measures"], 3)


if __name__ == "__main__":
    unittest.main()
