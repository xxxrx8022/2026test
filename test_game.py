import unittest
from copy import deepcopy
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from game_logic import (
    CHARACTERS, MONSTERS, apply_turn, finish_battle, record_result, score_battle,
    start_battle,
)


class Dice:
    def __init__(self, integers=(), chances=(), monster="slime"):
        self.integers = iter(integers)
        self.chances = iter(chances)
        self.monster = monster

    def choice(self, options):
        assert self.monster in options
        return self.monster

    def randint(self, low, high):
        value = next(self.integers)
        assert low <= value <= high
        return value

    def random(self):
        return next(self.chances)


class CombatTests(unittest.TestCase):
    def setUp(self):
        self.battle = start_battle("knight", Dice())

    def test_characters_and_monsters_share_initial_stats(self):
        for character in CHARACTERS:
            for monster in MONSTERS:
                battle = start_battle(character, Dice(monster=monster))
                self.assertEqual((battle.pop("character"), battle.pop("monster")),
                                 (character, monster))
                expected = {k: v for k, v in self.battle.items()
                            if k not in ("character", "monster")}
                self.assertEqual(battle, expected)

    def test_burn_refresh_and_freeze(self):
        battle = self.battle
        first = apply_turn(battle, "fire", Dice([15, 10], [0.29]))
        self.assertEqual((first["burn"], battle["burn"], battle["mp"]), (0, 2, 80))
        refresh = apply_turn(battle, "fire", Dice([15, 20], [0]))
        self.assertEqual((refresh["burn"], battle["burn"]), (5, 2))
        frozen = apply_turn(battle, "ice", Dice([25], [0.49]))
        self.assertEqual((frozen["burn"], frozen["counter"], battle["burn"]), (5, 0, 1))
        self.assertTrue(battle["frozen"])
        potion = apply_turn(battle, "health", Dice([10]))
        self.assertEqual((potion["burn"], potion["healed"], potion["counter"]), (5, 30, 10))
        self.assertFalse(battle["frozen"])
        self.assertEqual((battle["burn"], battle["health_potions"], battle["turn"]), (0, 2, 4))

    def test_status_thresholds_and_resource_limits(self):
        battle = self.battle
        apply_turn(battle, "fire", Dice([25, 20], [0.30]))
        self.assertEqual(battle["burn"], 0)
        apply_turn(battle, "ice", Dice([15, 10], [0.50]))
        self.assertFalse(battle["frozen"])
        self.assertEqual(battle["hp"], 70)
        battle["hp"] = 99
        self.assertEqual(apply_turn(battle, "health", Dice([10]))["healed"], 1)
        battle["mp"] = 95
        self.assertEqual(apply_turn(battle, "mana", Dice([10]))["healed"], 5)
        self.assertEqual((battle["mp"], battle["mana_potions"]), (100, 1))

    def test_invalid_actions_consume_nothing(self):
        battle = self.battle
        for updates, action in (({}, "health"), ({}, "mana"), ({"mp": 19}, "fire"),
                                ({"mp": 0}, "ice"), ({"hp": 60, "health_potions": 0}, "health"),
                                ({"mana_potions": 0}, "mana")):
            battle.update(updates)
            before = deepcopy(battle)
            self.assertIsNone(apply_turn(battle, action, Dice()))
            self.assertEqual(battle, before)

    def test_direct_and_burn_wins_skip_counter(self):
        battle = self.battle
        battle.update(monster_hp=4, burn=1)
        self.assertEqual(apply_turn(battle, "basic", Dice())["direct"], 10)
        self.assertEqual((battle["outcome"], battle["monster_hp"], battle["turn"]), ("win", 0, 1))
        self.assertIsNone(apply_turn(battle, "basic", Dice()))
        battle = start_battle("elf", Dice())
        battle.update(monster_hp=5, burn=1, mp=20)
        event = apply_turn(battle, "mana", Dice())
        self.assertEqual((event["burn"], event["counter"], battle["outcome"]), (5, 0, "win"))

    def test_loss_and_results_are_recorded_once(self):
        battle = self.battle
        battle["hp"] = 1
        apply_turn(battle, "basic", Dice([20]))
        self.assertEqual((battle["hp"], battle["score"], battle["grade"]), (0, 0, "F"))
        self.assertFalse(finish_battle(battle, "forfeit"))
        records = {"best": 0, "win": 0, "loss": 0, "forfeit": 0}
        record_result(battle, records)
        record_result(battle, records)
        self.assertEqual(records["loss"], 1)

    def test_scores_and_boundaries(self):
        self.battle.update(hp=65, mp=20, health_potions=2, mana_potions=2, turn=7)
        self.assertEqual(score_battle(self.battle, "win"), (1425, "A"))
        self.assertEqual(score_battle(self.battle, "forfeit"), (0, "F"))
        self.battle.update(hp=0, health_potions=0, mana_potions=0, turn=0)
        for mp, hp, expected in ((0, 100, (1500, "S")), (2, 99, (1499, "A")),
                                 (0, 60, (1300, "A")), (2, 59, (1299, "B")),
                                 (0, 20, (1100, "B")), (2, 19, (1099, "C"))):
            self.battle.update(mp=mp, hp=hp)
            self.assertEqual(score_battle(self.battle, "win"), expected)
        self.battle["turn"] = 100
        self.assertEqual(score_battle(self.battle, "win"), (0, "C"))


class StreamlitTests(unittest.TestCase):
    def test_session_flow(self):
        app = AppTest.from_file("app.py").run()

        def click(label):
            next(widget for widget in app.button if widget.label == label).click().run()
            self.assertFalse(app.exception)

        app.radio[0].set_value("elf").run()
        with patch("game_logic.random.choice", side_effect=["dragon", "goblin"]) as draw:
            click("전투 시작")
            self.assertEqual(app.session_state.battle["monster"], "dragon")
            self.assertTrue(app.button(key="health").disabled)
            click("기본 공격")
            self.assertEqual(app.session_state.battle["monster_hp"], 90)
            app.run()
            self.assertEqual(app.session_state.battle["turn"], 1)
            click("포기")
            click("취소")
            self.assertEqual(app.session_state.battle["turn"], 1)
            click("포기")
            click("확인")
            app.run()
            self.assertEqual(app.session_state.results["forfeit"], 1)
            click("빠른 재도전")
            self.assertEqual(app.session_state.battle["character"], "elf")
            self.assertEqual(app.session_state.battle["monster"], "goblin")
            self.assertEqual(app.session_state.battle["hp"], 100)
            self.assertEqual(draw.call_count, 2)
        click("누적 기록 초기화")
        click("취소")
        self.assertEqual(app.session_state.results["forfeit"], 1)
        click("누적 기록 초기화")
        click("확인")
        self.assertEqual(app.session_state.results["forfeit"], 0)
        self.assertEqual(app.session_state.battle["turn"], 0)
        click("포기")
        click("확인")
        click("캐릭터 다시 선택")
        self.assertIsNone(app.session_state.battle)
        self.assertEqual(app.session_state.results["forfeit"], 1)
