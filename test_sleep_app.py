from collections import Counter
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from main import (
    DRAGON_HATCH_STYLES,
    draw_gacha,
    format_character_name,
    format_clock,
    format_minutes_to_text,
    get_egg_pattern,
    get_egg_hatch_minutes_remaining,
    get_egg_hatch_sleep_minutes,
    get_hatch_rarity,
    make_realistic_egg,
    get_elapsed_seconds,
    get_egg_inventory,
    grant_opening_bonus,
    incubate_eggs,
)


def test_dragon_names_show_their_elemental_appearance():
    assert format_character_name("フレアドラゴン") == "🔥 フレアドラゴン"
    assert format_character_name("アイスドラゴン") == "❄️ アイスドラゴン"
    assert format_character_name("サンダードラゴン") == "⚡ サンダードラゴン"
    assert format_character_name("ぽち") == "ぽち"
    assert {name: style[0] for name, style in DRAGON_HATCH_STYLES.items()} == {
        "フレアドラゴン": "🔥",
        "アイスドラゴン": "❄️",
        "サンダードラゴン": "⚡",
    }


@pytest.mark.parametrize(
    ("character", "expected_rarity"),
    [
        ("イヌ", "ノーマル"),
        ("ライオン", "レア"),
        ("フレアドラゴン", "スーパーレア"),
        ("🧚 ふわりん", "伝説"),
    ],
)
def test_hatched_character_uses_its_egg_rarity(character, expected_rarity):
    assert get_hatch_rarity(character) == expected_rarity


def test_egg_patterns_match_rarity():
    assert get_egg_pattern("egg")[2] == "・"
    assert get_egg_pattern("rare_egg")[2] == "≈"
    assert get_egg_pattern("super_rare_egg")[2] == "◆"
    assert get_egg_pattern("legendary_egg")[2] == "✦"
    assert get_egg_pattern("unknown") == get_egg_pattern("egg")


@pytest.mark.parametrize(
    ("progress", "remaining"),
    [(0, 1200), (1199, 1), (1200, 0), (1300, 0)],
)
def test_egg_hatch_minutes_remaining(progress, remaining):
    assert get_egg_hatch_minutes_remaining(progress) == remaining


@pytest.mark.parametrize(
    ("egg_key", "required_minutes"),
    [
        ("egg", 20 * 60),
        ("rare_egg", 40 * 60),
        ("super_rare_egg", 60 * 60),
        ("legendary_egg", 80 * 60),
    ],
)
def test_higher_rarity_eggs_require_more_sleep(egg_key, required_minutes):
    assert get_egg_hatch_sleep_minutes(egg_key) == required_minutes
    assert get_egg_hatch_minutes_remaining(required_minutes - 1, egg_key) == 1

    state = {
        "users": {
            "alice": {
                "inventory": {egg_key: 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": egg_key,
                "selected_egg_index": 1,
            }
        }
    }
    with patch("main.random.choice", side_effect=lambda candidates: candidates[0]):
        assert incubate_eggs(state, "alice", required_minutes - 1) == []
        hatched = incubate_eggs(state, "alice", 1)

    assert len(hatched) == 1
    assert state["users"]["alice"]["inventory"][egg_key] == 0


def test_realistic_egg_badge_has_requested_size():
    egg = make_realistic_egg("legendary_egg", 58)

    assert egg.width == 58
    assert egg.height == 58


def test_format_clock():
    assert format_clock(3661) == "01:01:01"
    assert format_clock(0) == "00:00:00"


def test_format_minutes_to_text():
    assert format_minutes_to_text(65) == "1時間5分"
    assert format_minutes_to_text(30) == "30分"
    assert format_minutes_to_text(120) == "2時間"


def test_get_elapsed_seconds():
    started = datetime.now(timezone.utc).isoformat()
    assert get_elapsed_seconds(started) >= 0


def test_grant_opening_bonus_once_per_day():
    state = {"users": {}}

    first = grant_opening_bonus(state, "guest")
    second = grant_opening_bonus(state, "guest")

    assert first["reward_received"] is True
    assert first["amount"] == 10
    assert state["users"]["guest"]["reward_points"] == 10
    assert second["reward_received"] is False
    assert second["amount"] == 0
    assert state["users"]["guest"]["reward_points"] == 10


def test_get_egg_inventory_returns_all_rarity_counts():
    state = {
        "users": {
            "alice": {
                "inventory": {
                    "egg": 2,
                    "rare_egg": 1,
                    "super_rare_egg": 0,
                    "legendary_egg": 3,
                }
            }
        }
    }

    assert get_egg_inventory(state, "alice") == {
        "egg": 2,
        "rare_egg": 1,
        "super_rare_egg": 0,
        "legendary_egg": 3,
    }
    assert get_egg_inventory(state, "nobody") == {
        "egg": 0,
        "rare_egg": 0,
        "super_rare_egg": 0,
        "legendary_egg": 0,
    }


def test_draw_gacha_gives_egg_and_deducts_points():
    state = {"users": {"alice": {"reward_points": 200, "inventory": {"egg": 0}}}}

    with patch("main.random.choice", return_value="卵"):
        result = draw_gacha(state, "alice")

    assert result["success"] is True
    assert result["item"] == "卵"
    assert result["amount"] == 1
    assert state["users"]["alice"]["reward_points"] == 100
    assert state["users"]["alice"]["inventory"]["egg"] == 1


@pytest.mark.parametrize(
    ("item", "inventory_key"),
    [
        ("レア卵", "rare_egg"),
        ("スーパーレア卵", "super_rare_egg"),
        ("伝説卵", "legendary_egg"),
    ],
)
def test_draw_gacha_preserves_egg_rarity(item, inventory_key):
    state = {"users": {"alice": {"reward_points": 100, "inventory": {}}}}

    with patch("main.random.choice", return_value=item):
        result = draw_gacha(state, "alice")

    assert result["success"] is True
    assert state["users"]["alice"]["inventory"][inventory_key] == 1


def test_draw_gacha_uses_requested_rarity_probabilities():
    state = {"users": {"alice": {"reward_points": 100, "inventory": {}}}}
    rewards_seen = []

    def choose_first(rewards):
        rewards_seen.extend(rewards)
        return rewards[0]

    with patch("main.random.choice", side_effect=choose_first):
        draw_gacha(state, "alice")

    assert len(rewards_seen) == 100
    assert Counter(rewards_seen) == {
        "卵": 80,
        "レア卵": 15,
        "スーパーレア卵": 4,
        "伝説卵": 1,
    }


def test_sleep_time_hatches_egg_after_twenty_hours():
    state = {
        "users": {
            "alice": {
                "inventory": {"egg": 1},
                "characters": [],
                "egg_sleep_minutes": 1199,
                "selected_egg": "egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", return_value="ぽち"):
        hatched = incubate_eggs(state, "alice", 0)
        assert hatched == []
        assert state["users"]["alice"]["inventory"]["egg"] == 1
        assert state["users"]["alice"]["egg_sleep_minutes"] == 1199

        hatched = incubate_eggs(state, "alice", 1)

    assert hatched == ["ぽち"]
    assert state["users"]["alice"]["inventory"]["egg"] == 0
    assert state["users"]["alice"]["egg_sleep_minutes"] == 0
    assert "ぽち" in state["users"]["alice"]["characters"]


def test_sleep_time_hatches_multiple_eggs_one_at_a_time():
    state = {
        "users": {
            "alice": {
                "inventory": {"egg": 2},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "egg",
                "selected_egg_index": 2,
            }
        }
    }

    with patch("main.random.choice", return_value="イヌ"):
        first_hatch = incubate_eggs(state, "alice", 80 * 60)
        assert first_hatch == ["イヌ"]
        assert state["users"]["alice"]["inventory"]["egg"] == 1
        assert len(state["users"]["alice"]["characters"]) == 1
        assert state["users"]["alice"]["egg_sleep_minutes"] == 60 * 60

        second_hatch = incubate_eggs(state, "alice", 0)
        assert second_hatch == []
        assert state["users"]["alice"]["inventory"]["egg"] == 1

        state["users"]["alice"]["selected_egg"] = "egg"
        state["users"]["alice"]["selected_egg_index"] = 1
        second_hatch = incubate_eggs(state, "alice", 0)

    assert second_hatch == ["イヌ"]
    assert state["users"]["alice"]["inventory"]["egg"] == 0
    assert len(state["users"]["alice"]["characters"]) == 2
    assert state["users"]["alice"]["egg_sleep_minutes"] == 0


def test_sleep_time_hatches_the_selected_egg_rarity():
    state = {
        "users": {
            "alice": {
                "inventory": {"egg": 2, "rare_egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "rare_egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", return_value="ライオン"):
        hatched = incubate_eggs(state, "alice", 40 * 60)

    assert hatched == ["ライオン"]
    assert state["users"]["alice"]["inventory"]["egg"] == 2
    assert state["users"]["alice"]["inventory"]["rare_egg"] == 0
    assert state["users"]["alice"]["selected_egg"] is None
    assert state["users"]["alice"]["selected_egg_index"] is None


def test_sleep_time_does_not_hatch_without_selecting_one_egg():
    state = {
        "users": {
            "alice": {
                "inventory": {"egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
            }
        }
    }

    with patch("main.random.choice", return_value="イヌ"):
        hatched = incubate_eggs(state, "alice", 40 * 60)

    assert hatched == []
    assert state["users"]["alice"]["inventory"]["egg"] == 1
    assert state["users"]["alice"]["egg_sleep_minutes"] == 0


@pytest.mark.parametrize("egg_key", ["rare_egg"])
def test_sleep_time_hatches_rare_egg_after_forty_hours(egg_key):
    state = {
        "users": {
            "alice": {
                "inventory": {egg_key: 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": egg_key,
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", return_value="ドラゴン"):
        hatched = incubate_eggs(state, "alice", 40 * 60)

    assert hatched == ["ドラゴン"]
    assert state["users"]["alice"]["inventory"][egg_key] == 0
    assert state["users"]["alice"]["egg_sleep_minutes"] == 0


@pytest.mark.parametrize(
    ("dragon_index", "expected_dragon"),
    [
        (0, "フレアドラゴン"),
        (1, "アイスドラゴン"),
        (2, "サンダードラゴン"),
    ],
)
def test_super_rare_egg_hatches_one_of_three_dragons(dragon_index, expected_dragon):
    state = {
        "users": {
            "alice": {
                "inventory": {"super_rare_egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "super_rare_egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", side_effect=lambda candidates: candidates[dragon_index]) as choose:
        hatched = incubate_eggs(state, "alice", 60 * 60)

    assert hatched == [expected_dragon]
    assert choose.call_args.args[0] == ("フレアドラゴン", "アイスドラゴン", "サンダードラゴン")
    assert state["users"]["alice"]["inventory"]["super_rare_egg"] == 0


def test_legendary_egg_hatches_a_cute_fairy():
    state = {
        "users": {
            "alice": {
                "inventory": {"legendary_egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "legendary_egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", side_effect=lambda candidates: candidates[0]):
        hatched = incubate_eggs(state, "alice", 80 * 60)

    assert hatched == ["🧚 ふわりん"]
    assert state["users"]["alice"]["inventory"]["legendary_egg"] == 0
    assert "🧚 ふわりん" in state["users"]["alice"]["characters"]


def test_rare_egg_hatches_one_of_the_forest_animals():
    state = {
        "users": {
            "alice": {
                "inventory": {"rare_egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "rare_egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", side_effect=lambda candidates: candidates[0]):
        hatched = incubate_eggs(state, "alice", 40 * 60)

    assert hatched == ["ライオン"]
    assert state["users"]["alice"]["inventory"]["rare_egg"] == 0
    assert "ライオン" in state["users"]["alice"]["characters"]


def test_normal_egg_hatches_one_of_the_requested_animals():
    state = {
        "users": {
            "alice": {
                "inventory": {"egg": 1},
                "characters": [],
                "egg_sleep_minutes": 0,
                "selected_egg": "egg",
                "selected_egg_index": 1,
            }
        }
    }

    with patch("main.random.choice", side_effect=lambda candidates: candidates[0]):
        hatched = incubate_eggs(state, "alice", 20 * 60)

    assert hatched == ["イヌ"]
    assert state["users"]["alice"]["inventory"]["egg"] == 0
    assert "イヌ" in state["users"]["alice"]["characters"]
