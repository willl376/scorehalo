"""Unmatched-note pairing must follow time, not list position.

``compare_streams`` aligns on pitch first and pairs the leftovers afterwards.
The leftover pairing used to be a positional ``zip``, so a note missing at beat
20 and a note invented at beat 60 became a single "pitch wrong" result. These
tests pin the honest behaviour: nearby notes pair as substitutions, distant ones
stay a miss plus an invention, and the note totals never change.
"""
import unittest
from fractions import Fraction

from scorehalo.score import (
    LOOSE_ONSET_WINDOW,
    PITCHED,
    REST,
    _pair_loose,
    compare_streams,
)

KEY = (0, "1", "1")


def note(onset, step="C", octave=4, dur=1, kind=PITCHED):
    pitch = (step, 0, str(octave)) if kind == PITCHED else None
    return (Fraction(onset), kind, pitch, Fraction(dur))


def compare(truth_notes, pred_notes):
    _, totals = compare_streams({KEY: truth_notes}, {KEY: pred_notes})
    return totals


class PairingTests(unittest.TestCase):
    def test_window_is_two_quarter_notes(self):
        self.assertEqual(LOOSE_ONSET_WINDOW, 2)

    def test_same_place_substitution_is_a_pitch_error(self):
        totals = compare([note(4, "C")], [note(4, "E")])
        self.assertEqual(totals["pitch_wrong"], 1)
        self.assertEqual(totals["missed"], 0)
        self.assertEqual(totals["spurious"], 0)

    def test_substitution_with_a_different_duration_is_both_wrong(self):
        totals = compare([note(4, "C", dur=1)], [note(4, "E", dur=2)])
        self.assertEqual(totals["both_wrong"], 1)
        self.assertEqual(totals["missed"], 0)
        self.assertEqual(totals["spurious"], 0)

    def test_nearby_substitution_still_pairs(self):
        totals = compare([note(10, "D")], [note(11, "F")])
        self.assertEqual(totals["pitch_wrong"], 1)
        self.assertEqual(totals["missed"], 0)
        self.assertEqual(totals["spurious"], 0)

    def test_distant_miss_and_invention_are_not_dressed_up_as_a_substitution(self):
        totals = compare([note(20, "D")], [note(60, "E")])
        self.assertEqual(totals["pitch_wrong"], 0)
        self.assertEqual(totals["missed"], 1)
        self.assertEqual(totals["spurious"], 1)

    def test_just_outside_the_window_does_not_pair(self):
        totals = compare([note(10, "D")], [note(10 + 3, "F")])
        self.assertEqual(totals["pitch_wrong"], 0)
        self.assertEqual(totals["missed"], 1)
        self.assertEqual(totals["spurious"], 1)

    def test_extra_inventions_are_all_counted(self):
        totals = compare([note(4, "C")], [note(4, "E"), note(5, "F"), note(90, "G")])
        self.assertEqual(totals["pitch_wrong"], 1)
        self.assertEqual(totals["spurious"], 2)
        self.assertEqual(totals["missed"], 0)

    def test_extra_misses_are_all_counted(self):
        totals = compare([note(4, "C"), note(5, "D"), note(90, "G")], [note(4, "E")])
        self.assertEqual(totals["pitch_wrong"], 1)
        self.assertEqual(totals["missed"], 2)
        self.assertEqual(totals["spurious"], 0)

    def test_a_pair_is_used_only_once(self):
        # One invented note cannot absorb two missed notes.
        totals = compare([note(4, "D"), note(5, "E")], [note(4, "F")])
        self.assertEqual(totals["pitch_wrong"], 1)
        self.assertEqual(totals["missed"], 1)
        self.assertEqual(totals["spurious"], 0)

    def test_note_totals_are_not_affected_by_pairing(self):
        totals = compare([note(20, "D")], [note(60, "E")])
        self.assertEqual(totals["truth_notes"], 1)
        self.assertEqual(totals["pred_notes"], 1)

    def test_rests_are_ignored_by_leftover_pairing(self):
        totals = compare(
            [note(0, kind=REST), note(20, "D")],
            [note(0, kind=REST), note(60, "E")],
        )
        self.assertEqual(totals["missed"], 1)
        self.assertEqual(totals["spurious"], 1)
        self.assertEqual(totals["exact"], 0)

    def test_empty_streams(self):
        totals = compare([], [])
        self.assertEqual(sum(totals.values()), 0)

    def test_every_note_is_accounted_for_exactly_once(self):
        truth = [note(0, "C"), note(1, "D"), note(100, "E"), note(101, "F")]
        pred = [note(0, "C"), note(1, "G"), note(100, "A"), note(150, "B")]
        totals = compare(truth, pred)
        truth_accounted = (
            totals["exact"]
            + totals["duration_wrong"]
            + totals["pitch_wrong"]
            + totals["both_wrong"]
            + totals["missed"]
        )
        pred_accounted = (
            totals["exact"]
            + totals["duration_wrong"]
            + totals["pitch_wrong"]
            + totals["both_wrong"]
            + totals["spurious"]
        )
        self.assertEqual(truth_accounted, totals["truth_notes"])
        self.assertEqual(pred_accounted, totals["pred_notes"])


class PairLooseDirectTests(unittest.TestCase):
    def stats(self):
        return {"pitch_wrong": 0, "both_wrong": 0, "missed": 0, "spurious": 0}

    def test_unsorted_pred_is_still_paired_in_time_order(self):
        stats = self.stats()
        _pair_loose(stats, [note(10, "D")], [note(30, "A"), note(11, "F")])
        # Only the note 1 quarter away may pair; the far one is an invention.
        self.assertEqual(stats["pitch_wrong"], 1)
        self.assertEqual(stats["spurious"], 1)
        self.assertEqual(stats["missed"], 0)


if __name__ == "__main__":
    unittest.main()
