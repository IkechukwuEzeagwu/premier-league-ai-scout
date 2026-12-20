import pandas as pd

from ai_scout.audit import SLOT_POSITIONS, _flag, best_lineup
from ai_scout.crosswalk import _club_match
from ai_scout.loaders import EA_PROMO_OFFSET, parse_fc_iq_roles, parse_positions, role_key
from ai_scout.names import norm_name


def test_norm_name():
    assert norm_name("Benjamin Šeško") == "benjamin sesko"
    assert norm_name("Nicolas-Gerrit Kühn") == "nicolas gerrit kuhn"
    assert norm_name("N'Golo Kanté") == "ngolo kante"


def test_parse_fc_iq_roles_keeps_best_rating_and_all_positions():
    roles = parse_fc_iq_roles("CAM Playmaker ++: 84.8; CM Playmaker +: 86.1; CM Box-to-Box: 80")
    assert roles["playmaker"]["rating"] == 86.1
    assert roles["playmaker"]["level"] == "+"
    assert roles["playmaker"]["positions"] == ["CAM", "CM"]
    assert roles["box_to_box"]["rating"] == 80.0
    assert parse_fc_iq_roles(None) == {}


def test_role_key():
    assert role_key("Deep-Lying Playmaker") == "deep_lying_playmaker"


def test_goalkeeper_positions_are_gk_only():
    assert parse_positions("GK, CM") == ["GK"]
    assert parse_positions("RM, RW, ST") == ["RM", "RW", "ST"]
    assert parse_positions("") == []


def test_promo_card_ids_share_base_id():
    base = 239085
    assert (base + 3 * EA_PROMO_OFFSET) % EA_PROMO_OFFSET == base


def test_club_match_handles_fc27_short_names():
    assert _club_match("Man Utd", "Manchester Utd")
    assert _club_match("Spurs", "Tottenham Hotspur")
    assert _club_match("PSG", "Brighton / Paris Saint-Germain")
    assert not _club_match("Burnley", "West Ham United")


def test_slot_positions_respect_sides():
    assert "LB" not in SLOT_POSITIONS["RB"]
    assert "RW" not in SLOT_POSITIONS["LW"]


def test_flags():
    assert _flag(2.5, 4.0) == "red"
    assert _flag(3.5, 3.5) == "amber"
    assert _flag(4.0, 2.5) == "amber"
    assert _flag(4.5, 3.0) == "green"
    assert _flag(4.5, 3.0, starter_low_sample=True) == "amber"


def test_best_lineup_uses_each_player_once():
    def t(rows):
        return pd.DataFrame(rows, columns=["player", "eaId", "score", "stars", "gap_eu_top5", "low_sample"])
    slots = {
        "RW": t([["A", 1, 90.0, 4.5, 2.0, False], ["B", 2, 70.0, 3.5, 20.0, False]]),
        "LW": t([["A", 1, 95.0, 5.0, 0.0, False], ["C", 3, 60.0, 3.0, 30.0, False]]),
    }
    lu = best_lineup(slots).set_index("slot")
    assert lu.loc["LW", "starter"] == "A"
    assert lu.loc["RW", "starter"] == "B"
    assert lu.loc["RW", "depth"] == "A"          # nobody outside the XI is eligible, so fall back
