"""Validate the real game's log after an opt-in, keyboard-driven smoke round."""
from pathlib import Path
import re
import sys

log = Path(sys.argv[1]).read_text(errors="replace")
errors = re.findall(r"^.*(?:149Mania test timeout|Error playing command|Lua error|Script Error|"
                    r"Error loading|Error running|WARNING: /Themes/default/149/|"
                    r"WARNING: /NoteSkins/dance/ddrobots/|Font definition .*_ddr ).*$",
                    log, re.MULTILINE | re.IGNORECASE)
assert not errors, errors[:3]
assert "149Mania input: focused AppKit keyboard" in log
screens = re.findall(r"149Mania test action=\d+ screen=(\w+)", log)
assert screens[0] == screens[-1] == "ScreenTitleMenu"
assert "Loading screen: \"ScreenExit\"" in log
assert "Screen149Menu" not in log
# Loading a skin at startup only discovers it. Check StepMania actually
# selected it for every round, including the restart and Keyboard Mode.
rounds = log.split('Loading screen: "ScreenGameplay"')[1:]
assert len(rounds) == 5
for section in rounds:
    assert "NoteField::CacheNoteSkin: cache ddrobots" in section.split("Loading screen:")[0]
# Verify the test events were accepted through NSApplication, not injected
# into StepMania's mapped event list. Check the native title and wheel paths.
assert log.count("149Mania AppKit key down") == len(screens)
assert log.count('PushScreen: "ScreenSelectMusic"') == 4
assert screens.count("ScreenSelectMusic") == 9
assert re.findall(r"149Mania mode=(\w+)", log) == ["robot","robot","robot","keyboard"]
pause = re.findall(r"149Mania pause=(\d) time=([\d.]+)", log)
assert len(pause) == 2 and pause[0][0] == "1" and pause[1] == ("0", pause[0][1]), pause
# The first round is restarted after LEFT. Its replacement is cancelled.
parts = log.split("149Mania round start")
assert len(parts) == 5, len(parts)
assert "total=1/1" in parts[1] and "149Mania judged" not in parts[2]
assert "149Mania release" not in parts[2]
keyboard = parts[4].split("149Mania mode=keyboard")[1]
assert "149Mania release" not in keyboard and "149Mania judged" not in keyboard

def check(section, name, expected, commands):
    releases = re.findall(r"release row=(\d+) now=([\d.]+) due=([\d.]+) mask=(\d+) rejected=(\d+)", section)
    judgments = re.findall(r"judged row=(\d+) required=(\d+) hits=(\d+) total=(\d+)/(\d+) assigned=(\d+)", section)
    assert len(releases) == len(judgments) == len(expected), (name,releases,judgments)
    assert len({r[0] for r in releases}) == len(releases)
    leads = []
    for release, judgment, hit_mask in zip(releases, judgments, expected):
        row, now, due, mask, rejected = release
        leads.append(float(due)-float(now))
        assert rejected == "0" and (row,mask) == judgment[:2]
        assert int(judgment[2]) == hit_mask, (name,row,judgment,hit_mask)
    assert 2.85 <= min(leads) and max(leads) <= 3.0002, leads
    hits = sum(bin(m).count("1") for m in expected)
    assert list(map(int,judgments[-1][3:])) == [hits,commands,commands]
    print(f"{name}  {len(expected)} groups, {commands} commands, {hits} hits, "
          f"{commands-hits} misses, {min(leads):.3f}–{max(leads):.3f} s lead")

check(parts[3], "Practice", [1,1,0,0,0,0], 6)
# DOWN only on the first pair. LEFT + RIGHT and all subsequent pairs complete.
check(parts[4], "Duet", [1,0,0,0,2,2,8,1,9,0,2,8,10,1,4,1,5,8,2,8,10], 26)
results = [tuple(map(int, values)) for values in re.findall(
    r"149Mania result score=(\d+) combo=(\d+) w1=(\d+) misses=(\d+)", log)]
assert len(results) == 3 and all(s>0 and combo>0 for s,combo,_,_ in results), results
assert results[0][1:] == (2,2,4) and results[2][1] == 1 and results[2][3] == 5, results
assert results[1][1:] == (14,16,5), results
print("Native results (score, max combo, W1, misses)",results)
print("Gameplay checks passed")
