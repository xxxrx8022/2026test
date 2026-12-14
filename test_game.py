"""v3 전투 규칙과 실제 Streamlit 버튼 회귀 검사."""
import random
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

import balance
import game_logic as g
import inventory as inv


class Rules(unittest.TestCase):
    def test_counter_timing_data(self):
        rng = Mock()
        rng.uniform.return_value = 1
        rng.random.return_value = .9
        b = g.start_battle("knight")
        hit = g.apply_turn(b, "기본 공격", rng)
        self.assertEqual((hit["before_enemy"], hit["before_reply"]), (160, 150))
        self.assertEqual((hit["reply"], hit["counter"], b["hp"]), ("일반 공격", 3, 147))
        self.assertEqual(g.apply_turn(b, "방어", rng)["counter"], 1)
        rng.random.return_value = 0
        dodge = g.apply_turn(b, "기본 공격", rng)
        self.assertTrue(dodge["reply"] and dodge["dodged"])
        self.assertEqual(dodge["counter"], 0)
        b.update(stage=2, scene="shop")
        g.advance(b)
        g.apply_turn(b, "기본 공격", rng)
        guard = g.apply_turn(b, "기본 공격", rng)
        self.assertTrue(guard["guarded"])
        self.assertFalse(guard["reply"])
        self.assertEqual(g.apply_turn(b, "방어", rng)["reply"], "강력한 검격")

    def test_invalid(self):
        for c in g.CHARACTERS:
            b = g.start_battle(c)
            b["mp"] = 0
            before = deepcopy(b)
            for action in (*g.SKILLS[c], "체력 물약", "엘릭서", "없음"):
                self.assertIsNone(g.apply_turn(b, action, object()))
            self.assertEqual(before, b)

    def test_phase(self):
        b = g.start_battle("knight")
        b.update(stage=4, scene="shop")
        g.advance(b)
        rng = Mock()
        rng.uniform.return_value = 1
        rng.random.return_value = .99
        for phase, limit, damage in [(2, 560, 11), (3, 240, 14)]:
            b["monster_hp"] = limit + 12
            e = g.apply_turn(b, "기본 공격", rng)
            self.assertEqual((e["counter"], b["phase"], b["cycle"]), (damage, phase, 0))
            self.assertTrue(e["transform"])
        g.apply_turn(b, "방어", rng)
        self.assertEqual(b["intent"], ("멸망의 밤", 2.8))

    def test_status(self):
        rng = Mock()
        rng.uniform.return_value = 1
        rng.random.return_value = 0
        b = g.start_battle("mage")
        e = g.apply_turn(b, "파이어볼", rng)
        self.assertEqual((e["direct"], e["dot"], b["burn"]), (59, 0, 3))
        frozen = g.apply_turn(b, "아이스볼트", rng)
        self.assertEqual(frozen["dot"], 8)
        self.assertFalse(frozen["reply"])
        self.assertTrue(b["frozen"])
        g.apply_turn(b, "아이스볼트", rng)
        self.assertFalse(b["frozen"])
        b.update(monster_hp=1, burn=1)
        killed = g.apply_turn(b, "방어", random.Random(4))
        self.assertFalse(killed["reply"])
        self.assertEqual(killed["counter"], 0)
        self.assertEqual((b["scene"], b["exp"]), ("reward", 100))
        self.assertIsNone(g.apply_turn(b, "방어"))

    def test_poison_and_ultimate(self):
        b = g.start_battle("elf")
        b.update(stage=2, scene="shop", level=3)
        g.advance(b)
        g.apply_turn(b, "독화살")
        self.assertEqual(b["poison"], 0)
        self.assertTrue(g.apply_turn(b, "정밀 사격")["crit"])
        self.assertTrue(g.action_block(b, "정밀 사격"))
        self.assertEqual(b["intent"][1], 2)

    def test_shop(self):
        b = g.start_battle("mage")
        inv.buy(b, "마나 물약")
        self.assertEqual(b["gold"], 50)
        b.update(scene="shop", gold=500)
        for item in ("생명의 목걸이", "생명의 목걸이", "마력의 반지"):
            inv.buy(b, item)
        self.assertEqual(b["gold"], 200)
        b["hp"] = 120
        inv.equip(b, "마력의 반지")
        inv.equip(b, "생명의 목걸이")
        self.assertEqual(b["hp"], 90)
        for _ in range(4):
            inv.buy(b, "체력 물약")
        self.assertEqual((b["pots"]["체력 물약"], b["gold"]), (5, 140))

    def test_event_and_drop(self):
        b = g.start_battle("elf")
        for name in inv.EVENTS:
            b.update(scene="event", event=name, hp=1, gold=50)
            inv.resolve(b, True, random.Random(2))
            after = deepcopy(b)
            inv.resolve(b)
            self.assertEqual(after, b)
            self.assertGreaterEqual(b["hp"], 1)
        rng = Mock()
        rng.choice.side_effect = lambda items: items[0]
        for n, item in [(0, "체력"), (50, "강철"), (70, "영웅"), (79, "전설"), (80, "없음")]:
            rng.randrange.return_value = n
            b["stage"] = 3
            self.assertIn(item, inv.drop(b, rng))

    def test_grades_and_loss(self):
        b = g.start_battle("mage")
        b.update(hp=0, mp=0)
        for score, grade in [(5999, "C"), (6000, "B"), (7000, "A"), (8000, "S")]:
            b["gold"] = score - 3000
            self.assertEqual(g.score_battle(b, "win"), (score, grade))
        b.update(hp=1, gold=0)
        g.apply_turn(b, "기본 공격", random.Random(5))
        self.assertEqual(b["grade"], "F")
        self.assertFalse(g.finish_battle(b, "win"))
        self.assertIsNone(g.apply_turn(b, "방어"))

    def test_full_runs(self):
        for c in g.CHARACTERS:
            runs = [balance.run(c, seed) for seed in range(10)]
            self.assertTrue(any(b["cleared"] == 5 and b["level"] == 5 for b in runs))
            for b in runs:
                self.assertTrue(0 <= b["mp"] <= inv.stats(b)["max_mp"])


class UI(unittest.TestCase):
    def start(self, c):
        t = AppTest.from_file("app.py", default_timeout=10).run()
        t.radio[0].set_value(c).run()
        t.button[0].click().run()
        self.assertFalse(t.exception)
        return t

    def test_hotbar(self):
        for c in g.CHARACTERS:
            t = self.start(c)
            self.assertTrue(t.button(key="slot4").disabled)
            self.assertTrue(t.button(key="slot7").disabled)
            for index in range(8):
                b = t.session_state.battle
                b.update(hp=45, mp=50, level=3, monster_hp=160)
                b["pots"]["엘릭서"] = 1
                t.run()
                expected = deepcopy(b)
                a = ("기본 공격", "방어", *g.SKILLS[c], *inv.POTS)[index]
                g.apply_turn(expected, a, random.Random(55))
                button = t.button(key=f"slot{index}")
                self.assertIn(a, button.label)
                self.assertFalse(button.disabled)
                with patch.object(g.apply_turn, "__defaults__", (random.Random(55),)):
                    button.click().run()
                self.assertFalse(t.exception)
                self.assertEqual(t.session_state.battle, expected)
                t.run()
                self.assertEqual(t.session_state.battle, expected)

    def test_camp(self):
        t = self.start("knight")
        b = t.session_state.battle
        b.update(scene="shop", gold=400, hp=60, mp=10)
        inv.grant(b, "강철 무기")
        t.run()
        self.assertFalse(t.tabs)
        self.assertTrue(t.button(key="강철 무기").disabled)
        t.button(key="drink0").click().run()
        self.assertEqual((b["hp"], b["pots"]["체력 물약"]), (100, 2))
        t.button(key="체력 물약").click().run()
        self.assertEqual((b["gold"], b["pots"]["체력 물약"]), (370, 3))
        t.button(key="영웅의 무기").click().run()
        self.assertIn("교체", t.button(key="영웅의 무기").label)
        t.button(key="영웅의 무기").click().run()
        self.assertEqual(b["slots"]["무기"], "영웅의 무기")
        self.assertTrue(t.button(key="영웅의 무기").disabled)
        t.button(key="휴식").click().run()
        self.assertTrue(t.button(key="휴식").disabled)
        t.button(key="depart").click().run()
        self.assertFalse(t.exception)
        self.assertEqual((b["stage"], b["hp"], b["mp"], b["gold"], b["turn"]), (2, 150, 60, 90, 0))
        self.assertEqual(inv.stats(b)["atk"], 28)

    def test_campaign_clicks(self):
        for c in g.CHARACTERS:
            rng = random.Random(0)
            t = self.start(c)

            def click(label):
                w = next(w for w in t.button if (w.key == label or w.label.startswith(label)))
                self.assertFalse(w.disabled, label)
                w.click().run()
                self.assertFalse(t.exception)

            with patch.object(g.apply_turn, "__defaults__", (rng,)), patch.object(inv.resolve, "__defaults__", (True, rng)):
                for stage in range(1, 6):
                    self.assertEqual(t.session_state.battle["stage"], stage)
                    for _ in range(60):
                        b = t.session_state.battle
                        if b["scene"] != "fight":
                            break
                        index = ("기본 공격", "방어", *g.SKILLS[c], *inv.POTS).index(balance.choose(b))
                        click(f"slot{index}")
                    if stage == 5:
                        break
                    click("계속")
                    if stage < 4:
                        click("지나가기" if t.session_state.battle["event"] == "저주받은 상자" else "진행")
                    b = t.session_state.battle
                    if stage == 1 and "강철 무기" not in b["bag"]:
                        click("강철 무기")
                    if stage in (2, 4) or b["hp"] < inv.stats(b)["max_hp"] * .65:
                        if not inv.blocked(b, "휴식"):
                            click("휴식")
                    if stage >= 3 and not inv.blocked(b, "전설의 무기"):
                        click("전설의 무기")
                    for item in ("전설의 무기", "영웅의 무기", "강철 무기"):
                        if item in b["bag"]:
                            if item not in b["slots"].values():
                                click(item)
                            break
                    if stage == 4 and not inv.blocked(b, "영웅의 방어구"):
                        click("영웅의 방어구")
                        if "영웅의 방어구" not in b["slots"].values():
                            click("영웅의 방어구")
                    for key, item in zip(("hp", "mp"), inv.POTS):
                        while inv.stats(b)["max_" + key] - b[key] >= 30 and b["pots"][item]:
                            click(item + " 사용")
                    click("다음 전투")
                self.assertEqual(t.session_state.battle["outcome"], "win", c)
                self.assertEqual(t.session_state.results["wins"][c], 1)


    def test_forfeit(self):
        t = self.start("mage")
        for label in ("포기", "확인", "빠른 재도전"):
            next(w for w in t.button if w.label == label).click().run()
        self.assertEqual(t.session_state.results["forfeit"], 1)
        self.assertEqual(t.session_state.battle["turn"], 0)


if __name__ == "__main__":
    unittest.main()
