"""재현 가능한 5스테이지 플레이 시뮬레이션."""
import random
from statistics import mean
import game_logic as game
import inventory as inv


def choose(b):
    first, second, ult = game.SKILLS[b["character"]]
    options = [ult]
    if b["character"] == "mage":
        if b["weak"] == "빙결" or (b["stage"] == 5 and not b["frozen"]):
            options.append(second)
    if b["character"] == "elf" and not b["poison"] and not b["immune"]:
        options.append(second)
    if b["monster_hp"] <= inv.stats(b)["atk"] * .85 - b["armor"]:
        return "기본 공격"
    if not b["intent"][1]:
        if b["mp"] < 35 and b["pots"]["마나 물약"]:
            return "마나 물약"
        return "기본 공격"
    return next(a for a in [*options, first, "기본 공격"] if not game.action_block(b, a))


def run(c, seed):
    rng = random.Random(seed)
    b = game.start_battle(c)
    while not b["outcome"]:
        if b["scene"] == "fight":
            game.apply_turn(b, choose(b), rng)
        else:
            game.leave_reward(b)
            inv.resolve(b, b["event"] != "저주받은 상자", rng)
            if b["stage"] == 1:
                inv.buy(b, "강철 무기")
            if b["stage"] in (2, 4) or b["hp"] < inv.stats(b)["max_hp"] * .65:
                inv.buy(b, "휴식")
            if b["stage"] >= 3:
                inv.buy(b, "전설의 무기")
            for item in ("전설의 무기", "영웅의 무기", "강철 무기"):
                if item in b["bag"]:
                    inv.equip(b, item)
                    break
            if b["stage"] == 4:
                inv.buy(b, "영웅의 방어구")
                inv.equip(b, "영웅의 방어구")
            for p in list(inv.POTS)[:2]:
                while inv.stats(b)["max_" + ("hp" if p == "체력 물약" else "mp")] - b["hp" if p == "체력 물약" else "mp"] >= 30 and inv.drink(b, p):
                    pass
            game.advance(b)
    return b


if __name__ == "__main__":
    for c in game.CHARACTERS:
        runs = [run(c, i) for i in range(1000)]
        wins = [b for b in runs if b["outcome"] == "win"]
        print(c, len(wins), mean(b["turn"] for b in runs),
              max((b["score"] for b in wins), default=0))
