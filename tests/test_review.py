"""What the first story pass got wrong: discarded fixes, half reports, unanswered findings, chapters out of play order."""
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import batches  # noqa: E402
import review  # noqa: E402

REPORT = """#### Critical
None.
#### Important
{important}#### Minor
{minor}### Assessment
issue - because
## END - 2 entries
"""


def entry(eid, en, leader):
    return {"id": eid, "en": en, "leader": leader, "jp": "そうだな", "speaker": "ミュラ", "box": "talk"}


def test_a_repeated_line_keeps_its_own_english(tmp_path):
    rows = [{"id": "s15_0001", "en": ""}, {"id": "s15_0002", "en": ""}, {"id": "s15_0003", "en": ""}]
    entries = [entry("s15_0001", "Yeah.", "s15_0001"), entry("s15_0002", "They really are.", "s15_0001"), entry("s15_0003", "", "s15_0001")]
    path = tmp_path / "scene.json"
    batches.write_doc(path, (rows, entries))
    assert [r["en"] for r in json.loads(path.read_text(encoding="utf-8"))] == ["Yeah.", "They really are.", "Yeah."]


def test_merge_fails_when_a_line_is_not_saved(monkeypatch, tmp_path):
    entries = [entry("s15_0001", "Yeah.", "s15_0001")]
    monkeypatch.setattr(batches, "docs", lambda: [(tmp_path / "scene.json", [], entries)])
    monkeypatch.setattr(batches, "write_doc", lambda path, doc: None)
    monkeypatch.setattr(batches, "index", lambda: {"s15_0001": entry("s15_0001", "Yeah.", "s15_0001")})
    with pytest.raises(SystemExit, match="NOT SAVED"):
        batches.merge({"s15_0001": "They really are."}, True)


def test_play_order_covers_every_line_and_marks_alternatives():
    chapters = batches.story(batches.ROOT / "docs/story/order.tsv")
    seen = [e["id"] for _, events in chapters for *_, part in events for e in part]
    scenes = [i for i in batches.index() if i.startswith("s")]
    assert len(seen) == len(set(seen)) and set(seen) == set(scenes)
    place = {i: n for n, i in enumerate(seen)}
    assert place["s47_0000"] < place["s23_0000"] and place["s69_0000"] < place["s59_0000"] < place["s69_0016"]
    alternatives = {}
    for _, events in chapters:
        for span, branch, event, _ in events:
            if branch.startswith("alt "):
                assert batches.marker(span, branch, event).startswith("## ALTERNATIVE")
                alternatives.setdefault(branch[4:].partition("/")[0], []).append(span)
    assert alternatives and all(len(spans) > 1 for spans in alternatives.values())


def test_half_a_report_is_refused():
    whole = REPORT.format(important="", minor="")
    assert review.incomplete(whole, 2) is None
    assert "entries" in review.incomplete(whole, 3)
    assert "entries" in review.incomplete(whole.split("## END")[0], 2)
    assert review.incomplete(whole.split("#### Minor")[0], 2)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """One recorded review of two lines: an Important on the first, a Minor on the second."""
    script = {"s15_0001": {"en": "Fixed."}, "s15_0002": {"en": "Fine."}}
    monkeypatch.setattr(review, "REVIEWS", tmp_path)
    for name in ("RECORD", "ISSUES", "POLISH"):
        monkeypatch.setattr(review, name, tmp_path / name)
    monkeypatch.setattr(review.batches, "index", lambda: script)
    monkeypatch.setattr(review.batches, "existing", lambda: [Path("b001.tsv")])
    body = REPORT.format(important="- s15_0001 || jp || wrong || Fixed.\n", minor="- s15_0002 || jp || stiff || Finer.\n")
    review.report("b001").write_text(body, encoding="utf-8")
    review.POLISH.write_text("- [ ] s15_0002 (b001) - stiff -> Finer.\n", encoding="utf-8")
    read = ">> s15_0001 | Myra | jp\n   Broken.\n>> s15_0002 | Myra | jp\n   Fine.\n## END - 2 entries\n"
    (tmp_path / "b001.txt").write_text(read, encoding="utf-8")
    review.save(review.RECORD, review.RECORD_HEAD, [["b001", "codex", "0", "1", "1", "1", review.sha(read), review.sha(body)]])
    review.save(review.ISSUES, review.ISSUES_HEAD, [["b001", "Important", "s15_0001", "changed", batches.digest("Broken."), "as suggested"]])
    return script


def test_check_passes_when_all_is_resolved(desk):
    assert review.problems() == ([], 1)


def test_check_fails_when_a_fix_did_not_reach_the_script(desk):
    desk["s15_0001"]["en"] = "Broken."
    assert "still says 'Broken.'" in review.problems()[0][0]


def test_check_fails_when_the_recorded_english_is_not_what_the_review_read(desk):
    review.save(review.ISSUES, review.ISSUES_HEAD, [["b001", "Important", "s15_0001", "changed", batches.digest("Fixed later."), "own wording"]])
    assert "other flagged English" in review.problems()[0][0]
    desk["s15_0001"]["en"] = "Broken."
    assert review.problems()[0]


def test_check_fails_when_the_reviewed_text_is_not_the_recorded_one(desk, tmp_path):
    (tmp_path / "b001.txt").write_text(">> s15_0001 | Myra | jp\n   Fixed.\n", encoding="utf-8")
    assert "b001: the text it read is not the one recorded" in review.problems()[0]
    (tmp_path / "b001.txt").unlink()
    assert "b001: the text it read is missing" in review.problems()[0]


@pytest.mark.skipif(not (review.REVIEWS / "b003.txt").exists(), reason="review records not in work/review")
def test_every_rejected_line_fails_the_check_when_restored(monkeypatch):
    """The real records: put back what a review read for each changed finding (the first gate let five through)."""
    index = batches.index()
    rows = [r for r in review.table(review.ISSUES) if r[3] == "changed"]
    read = {}
    for label, _, eid, *_ in rows:
        read.setdefault(label, review.shown(review.REVIEWS / f"{label}.txt"))
    assert read["b003"]["e1978b0"] == "2nd Branch"
    monkeypatch.setattr(batches, "index", lambda: index)
    assert review.problems()[0] == []
    # a line can have been rejected twice, so one restored line per id and run
    todo = {(label, eid) for label, _, eid, *_ in rows}
    while todo:
        now = {eid: label for label, eid in sorted(todo)}
        restored = {eid: {**index[eid], "en": read[label][eid]} for eid, label in now.items()}
        monkeypatch.setattr(batches, "index", lambda: {**index, **restored})
        text = "\n".join(review.problems()[0])
        assert [eid for eid, label in now.items() if f"{label}: Important {eid} still says" not in text
                and f"{label}: Critical {eid} still says" not in text] == []
        todo -= {(label, eid) for eid, label in now.items()}


def fix_file(desk, tmp_path, monkeypatch, body):
    """Runs `apply b001` on the desk; the script takes the lines batches.py would write."""
    (tmp_path / "fix_b001.tsv").write_text(body, encoding="utf-8")

    class Done:
        returncode = 0

    def run(command, **_):
        for eid, en in review.applied("b001").items():
            desk[eid]["en"] = en
        return Done

    monkeypatch.setattr(review.subprocess, "run", run)
    return review.apply("b001")


def test_apply_skips_a_line_edited_since_the_review(desk, tmp_path, monkeypatch):
    desk["s15_0001"]["en"] = "Edited since."
    assert fix_file(desk, tmp_path, monkeypatch, "s15_0001\tFixed.\ns15_0002\tFiner.\n") == 1
    assert desk["s15_0001"]["en"] == "Edited since." and desk["s15_0002"]["en"] == "Finer."
    assert review.table(review.ISSUES)[0][3] == "skipped"
    assert "no review has read the new line" in review.problems()[0][0]
    text = ">> s15_0001 | Myra | jp\n   Edited since.\n## END - 1 entries\n"  # a later review reads it and finds nothing
    (tmp_path / "play_01_r1.txt").write_text(text, encoding="utf-8")
    review.report("play_01_r1").write_text(REPORT.format(important="", minor=""), encoding="utf-8")
    review.record("play_01_r1", ["0", "0", "0"], 0, review.sha(text))
    assert review.problems()[0] == []


def test_apply_can_run_twice(desk, tmp_path, monkeypatch):
    desk["s15_0001"]["en"] = "Broken."
    assert fix_file(desk, tmp_path, monkeypatch, "s15_0001\tFixde.\n") == 0
    assert fix_file(desk, tmp_path, monkeypatch, "s15_0001\tFixed.\n") == 0
    assert desk["s15_0001"]["en"] == "Fixed." and review.problems()[0] == []


def test_a_minor_is_closed_only_by_the_review_that_rewrote_its_line(desk, tmp_path, monkeypatch):
    review.POLISH.write_text("", encoding="utf-8")
    desk["s15_0001"]["en"] = "Broken."
    assert fix_file(desk, tmp_path, monkeypatch, "s15_0001\tFixed.\n") == 0
    assert review.POLISH.read_text(encoding="utf-8").startswith("- [ ] s15_0002 (b001)")
    review.POLISH.write_text("", encoding="utf-8")
    assert fix_file(desk, tmp_path, monkeypatch, "s15_0001\tFixed.\ns15_0002\tFinest.\n") == 0
    assert "- [x] s15_0002 (b001)" in review.POLISH.read_text(encoding="utf-8")
    assert review.problems()[0] == []


def test_check_fails_on_a_minor_credited_to_the_wrong_review(desk):
    review.POLISH.write_text("- [x] s15_0002 (b001) - stiff -> Finer. | waived: reworded by play_31_r1\n", encoding="utf-8")
    assert "play_31_r1 did not reword it" in review.problems()[0][0]


def test_check_fails_on_an_important_without_an_outcome(desk):
    review.save(review.ISSUES, review.ISSUES_HEAD, [])
    assert "has no outcome" in review.problems()[0][0]


def test_check_fails_on_a_lost_minor(desk):
    review.POLISH.write_text("", encoding="utf-8")
    assert "Minor s15_0002" in review.problems()[0][0]


def test_check_fails_when_counts_or_report_differ(desk):
    body = review.report("b001").read_text(encoding="utf-8").replace("- s15_0002 || jp || stiff || Finer.\n", "")
    review.report("b001").write_text(body, encoding="utf-8")
    text = "\n".join(review.problems()[0])
    assert "not the one recorded" in text and "the report has" in text


def test_a_verdict_needs_a_review_of_this_very_text(desk, tmp_path):
    chapter = tmp_path / "01_start.txt"
    chapter.write_text("today", encoding="utf-8")
    row = ["play_01_r1", "codex", "0", "0", "0", "0", review.sha("today"), "-"]
    review.save(review.RECORD, review.RECORD_HEAD, [row])
    assert review.passed("01", chapter)[0] == "ok"
    chapter.write_text("edited since", encoding="utf-8")
    assert review.passed("01", chapter) == (None, "changed since play_01_r1")
    chapter.write_text("today", encoding="utf-8")
    review.save(review.ISSUES, review.ISSUES_HEAD, [["play_01_r1", "Important", "s15_0001", "changed", "x", "as suggested"]])
    assert review.passed("01", chapter)[0] is None
