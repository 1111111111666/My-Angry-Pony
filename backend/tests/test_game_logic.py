from __future__ import annotations

from backend.app import game_logic
from backend.app.level_data import LEVELS


def test_score_and_victory_bonus():
    level = LEVELS[0]
    state = game_logic.new_state(level)

    first = game_logic.apply_shot(state, level, "rainbow", 53, 68)
    assert first["killed"] == 2
    assert first["scoreDelta"] == 200
    assert first["won"] is False

    winning = game_logic.apply_shot(state, level, "twilight", 39, 100)
    assert winning["killed"] == 1
    assert winning["scoreDelta"] == 100
    assert winning["won"] is True
    assert state["shotsLeft"] == 2
    # 200 + 100 for kills, then 50 for each of the two unused shots.
    assert state["score"] == 400
    assert state["completed"] is True

    # A combo doubles the kill score and level 3 has a 1.5 multiplier.
    combo_level = LEVELS[2]
    combo_state = game_logic.new_state(combo_level)
    combo_state["lying"] = [{"x": 916.1651863853941, "y": 419.7836730030323}]
    combo_shot = game_logic.apply_shot(
        combo_state,
        combo_level,
        "twilight",
        39,
        100,
    )
    assert combo_shot["combo"] is True
    assert combo_shot["killed"] > 0
    expected = round(100 * combo_shot["killed"] * 2 * combo_level["levelMul"])
    assert combo_shot["scoreDelta"] == expected
