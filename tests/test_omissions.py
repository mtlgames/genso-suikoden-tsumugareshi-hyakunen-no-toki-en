"""The phase 7 gate refuses a build that leaves out a translated scene, a redrawn texture, a subtitled movie, one cue
of a movie, or one turn of a shared cue."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import archive  # noqa: E402
import audit  # noqa: E402
import extract  # noqa: E402
import pmf  # noqa: E402
import subtitles  # noqa: E402
import textgate  # noqa: E402

SCENE, TEXTURES, MOVIE = 28, 6, 3057  # the three the phase 7 review left out
SHORT = 3054  # the movie with the fewest cues to encode


def test_an_entry_the_writer_leaves_out_is_missed():
    banks = extract.extract()
    wanted = audit.required(banks)
    assert {SCENE, TEXTURES, MOVIE, 5} <= wanted
    for index in (SCENE, TEXTURES, MOVIE):
        entries = dict.fromkeys(wanted - {index})
        assert audit.required_problems(entries, banks) == [f"data.dat entry {index}: the build does not make it"]


def test_an_original_entry_in_the_built_image_fails():
    banks = extract.extract()
    for index in (SCENE, TEXTURES, MOVIE):
        original = archive.unpacked(index)
        assert audit.content(index, original, original) == [f"data.dat entry {index}: still the original"]
    changed = bytearray(archive.unpacked(TEXTURES))  # changed somewhere, its texture not redrawn
    changed[-1] ^= 1
    assert any("does not show its redraw" in p for p in audit.content(TEXTURES, archive.unpacked(TEXTURES), bytes(changed)))
    scenes = {int(name[6:]): archive.unpacked(int(name[6:])) for name in banks if name.startswith("scene_")}
    assert any("Japanese" in p for p in textgate.scene_problems(scenes, banks))
    del scenes[SCENE]
    assert textgate.scene_problems(scenes, banks) == [f"no message pool to scan for scenes [{SCENE}]"]


def test_an_original_movie_and_a_movie_missing_one_cue_fail():
    original, rows = archive.stored(MOVIE), subtitles.cues()[MOVIE]
    assert len(subtitles.missing(MOVIE, original)) == len(rows)

    movie, original = subtitles.built(SHORT, say=lambda *_: None), archive.stored(SHORT)
    assert subtitles.missing(SHORT, movie) == []
    first, last, _ = subtitles.shown(subtitles.cues()[SHORT])[-1]  # its groups of pictures show no other cue
    broken, frame = bytearray(movie), 0
    for a, b, count in pmf.gops(pmf.packs(original)):  # put the last cue's pictures back
        if first < frame + count and last > frame:
            span = slice(pmf.HDR + a * pmf.PACK, pmf.HDR + b * pmf.PACK)
            broken[span] = original[span]
        frame += count
    found = subtitles.missing(SHORT, bytes(broken))
    assert len(found) == 1 and "does not show" in found[0]


def test_a_dropped_turn_of_a_shared_cue_fails():
    cues, voices = subtitles.cues(), subtitles.speech()
    assert subtitles.coverage(cues, voices) == []
    rows = cues[MOVIE]
    n = next(i for i, row in enumerate(rows) if row[0] == 56.40)
    start, end, _, jp, _ = rows[n]
    cues[MOVIE] = rows[:n] + [(start, end, "Rochelle?", jp, "Aaron-sama, look!")] + rows[n + 1:]
    assert any("name lines" in p for p in subtitles.coverage(cues, voices))


def test_an_emptied_turn_that_keeps_its_place_fails():
    voices = subtitles.speech()
    for movie, rows in subtitles.cues().items():
        for n, (start, end, who, jp, en) in enumerate(rows):
            shared = en.startswith("- ") and "|- " in en
            jps, ens = (jp.split("／"), en.split("|")) if shared else ([jp], [en])
            for turn in range(len(ens)):
                no_jp = "／".join("" if i == turn else t for i, t in enumerate(jps))
                no_en = "|".join(("- " if shared else "") if i == turn else t for i, t in enumerate(ens))
                for text, reason in (((no_jp, en), "is not the voice"), ((jp, no_en), "no English for the turn")):
                    broken = rows[:n] + [(start, end, who, *text)] + rows[n + 1:]
                    found = subtitles.coverage({movie: broken}, {movie: voices[movie]})
                    assert len(found) == 1 and reason in found[0], (movie, start, text, found)
