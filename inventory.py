"""캠프 거래, 장비와 일회성 보상."""
import random

GEAR = {
    "강철 무기": ("무기", "atk", 5, 100),
    "영웅의 무기": ("무기", "atk", 10, 220),
    "전설의 무기": ("무기", "atk", 18, 350),
    "강화 방어구": ("방어구", "def", 3, 120),
    "영웅의 방어구": ("방어구", "def", 7, 250),
    "마력의 반지": ("장신구", "max_mp", 20, 150),
    "생명의 목걸이": ("장신구", "max_hp", 30, 150),
    "행운의 반지": ("장신구", "crit", 10, 180),
}
POTS = {"체력 물약": (40, 0, 5, 30), "마나 물약": (0, 40, 5, 30),
        "엘릭서": (60, 60, 2, 90)}
PRICES = {k: v[-1] for k, v in {**GEAR, **POTS}.items()} | {"휴식": 60}
EVENTS = {
    "보물상자": "이끼 밑에 금화가 반짝인다. 50~100 G 획득",
    "치유의 샘": "달빛이 고인 샘이다. HP와 MP 30% 회복",
    "수상한 상인": "40 G에 미보유 장비 한 점을 무작위로 받는다.",
    "저주받은 상자": "60% 확률로 120 G 획득. 실패하면 최대 HP의 20% 피해",
    "잃어버린 배낭": "먼지 쌓인 가방에서 무작위 물약 하나를 꺼낸다.",
    "고요한 길": "잠시 바람 소리만 들린다.",
}


def stats(b):
    values = b["base"].copy()
    for item in b["slots"].values():
        _, key, bonus, _ = GEAR[item]
        values[key] += bonus
    return values


def restore(b, hp, mp):
    cap = stats(b)
    dh = min(hp, cap["max_hp"] - b["hp"])
    dm = min(mp, cap["max_mp"] - b["mp"])
    b["hp"] += dh
    b["mp"] += dm
    return dh, dm


def equip(b, item):
    if b["scene"] == "shop" and item in b["bag"]:
        b["slots"][GEAR[item][0]] = item
        restore(b, 0, 0)  # 낮아진 최대치만 적용
        b["notice"] = item + " 장착"


def grant(b, item):
    if item in POTS:
        if b["pots"][item] >= POTS[item][2]:
            return item + " · 보유 한도 초과"
        b["pots"][item] += 1
    else:
        if item in b["bag"]:
            return item + " · 이미 보유 중"
        b["bag"].append(item)
        slot = GEAR[item][0]
        if slot not in b["slots"]:
            b["slots"][slot] = item
        if item == "전설의 무기":
            b["badges"].add("전설 장비 획득")
    return item + " 획득"


def blocked(b, item):
    if b["scene"] != "shop" or item not in PRICES:
        return "구매 불가"
    if item in b["bag"]:
        return "보유 중"
    if item in POTS and b["pots"][item] >= POTS[item][2]:
        return "가득 참"
    if item == "휴식" and (b["rested"] or not usable(b, "엘릭서")):
        return "휴식 완료" if b["rested"] else "회복 불필요"
    return "골드 부족" if b["gold"] < PRICES[item] else ""


def buy(b, item):
    if blocked(b, item):
        return
    before = b["gold"]
    b["gold"] -= PRICES[item]
    if item == "휴식":
        restore(b, 999, 999)
        b["rested"] = True
        result = "휴식 완료"
    else:
        result = grant(b, item)
    b["notice"] = f"{result} · {before} → {b['gold']} G"


def usable(b, item):
    cap = stats(b)
    return any(gain and b[k] < cap["max_" + k]
               for k, gain in zip(("hp", "mp"), POTS[item]))


def drink(b, item):
    if (b["scene"] in ("shop", "fight") and item in POTS
            and b["pots"][item] and usable(b, item)):
        b["pots"][item] -= 1
        hp, mp = restore(b, *POTS[item][:2])
        b["notice"] = f"{item} · HP +{hp} MP +{mp}"
        return hp + mp


def drop(b, rng):
    roll = rng.randrange(100)
    if roll < (50 if b["stage"] < 3 else 45):
        return grant(b, rng.choice(tuple(POTS)[:2]))
    if roll < (70 if b["stage"] < 3 else 65):
        return grant(b, rng.choice(["강철 무기", "강화 방어구", *list(GEAR)[5:]]))
    if roll < (80 if b["stage"] < 3 else 75):
        return grant(b, rng.choice(["영웅의 무기", "영웅의 방어구"]))
    return grant(b, "전설의 무기") if roll < 80 else "추가 전리품 없음"


def resolve(b, accept=True, rng=random):
    if b["scene"] != "event":
        return
    e = b["event"]
    b["scene"] = "shop"
    b["notice"] = "길을 계속 걸었다."
    if not accept:
        return
    cap = stats(b)
    if e == "치유의 샘":
        h, m = restore(b, cap["max_hp"] * 3 // 10, cap["max_mp"] * 3 // 10)
        b["notice"] = f"샘물 · HP +{h} MP +{m}"
    elif e == "수상한 상인":
        pool = [i for i in GEAR if i not in b["bag"]]
        if pool and b["gold"] >= 40:
            b["gold"] -= 40
            b["notice"] = grant(b, rng.choice(pool)) + " · −40 G"
        else:
            b["notice"] = "거래할 수 없습니다."
    elif e == "잃어버린 배낭":
        b["notice"] = grant(b, rng.choice(tuple(POTS)))
    elif e in ("보물상자", "저주받은 상자"):
        if e == "저주받은 상자" and rng.random() >= .6:
            loss = min(b["hp"] - 1, cap["max_hp"] // 5)
            b["hp"] -= loss
            b["notice"] = f"저주 · HP −{loss}"
        else:
            gold = 120 if e == "저주받은 상자" else rng.randint(50, 100)
            b["gold"] += gold
            b["notice"] = f"금화 +{gold} G"
