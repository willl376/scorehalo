"""An empty bar must be reported even when the document is namespaced.

``_empty_measures`` scanned with ``root.iter("part")``. A namespaced MusicXML
document (``<part xmlns=...>`` is legal and common) never matches a literal tag,
so the scan silently returned nothing and a dropped bar produced no
``empty_measure`` flag. The labels also need the same position fallback as
``parse_document`` so an unnumbered empty bar still has an identity.
"""
import tempfile
import unittest
from pathlib import Path

from scorehalo.audit import _empty_measures, audit_file


def _note(step, octave):
    return (
        "<note>"
        f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
        "<duration>4</duration><voice>1</voice><staff>1</staff>"
        "</note>"
    )


def _score(measures, namespaced=False):
    namespace = ' xmlns="http://www.musicxml.org/ns/musicxml"' if namespaced else ""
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
    return (
        '<?xml version="1.0"?>'
        f"<score-partwise{namespace} version=\"4.0\">"
        '<part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list>'
        f'<part id="P1">{"".join(rendered)}</part></score-partwise>'
    )


def _write(xml, tmp):
    path = Path(tmp) / "probe.musicxml"
    path.write_text(xml, encoding="utf-8")
    return path


def _with_empty_bar(number="2", namespaced=False):
    label = f' number="{number}"' if number is not None else ""
    return _score(
        [f'<measure number="1">{_note("C", 5)}</measure>', f"<measure{label}></measure>"],
        namespaced=namespaced,
    )


class EmptyMeasureScanTests(unittest.TestCase):
    def test_plain_document_reports_the_empty_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(_with_empty_bar(), tmp)
            self.assertEqual(_empty_measures(path), [(0, "2")])

    def test_namespaced_document_reports_the_empty_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(_with_empty_bar(namespaced=True), tmp)
            self.assertEqual(_empty_measures(path), [(0, "2")])

    def test_namespaced_document_raises_the_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(_with_empty_bar(namespaced=True), tmp)
            checks = {flag["check"] for flag in audit_file(path)["flags"]}
            self.assertIn("empty_measure", checks)

    def test_unnumbered_empty_bar_falls_back_to_its_position(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(_with_empty_bar(number=None), tmp)
            self.assertEqual(_empty_measures(path), [(0, "2")])

    def test_bar_with_a_note_is_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(_score([f'<measure number="1">{_note("C", 5)}</measure>']), tmp)
            self.assertEqual(_empty_measures(path), [])


if __name__ == "__main__":
    unittest.main()
