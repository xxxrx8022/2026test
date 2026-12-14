"""망겜의 전투 규칙. Streamlit 없이 실행하거나 테스트할 수 있다."""
import random

from inventory import EVENTS, POTS, drink, drop, restore, stats, usable

CHARACTERS = {"knight": "기사", "mage": "마법사", "elf": "엘프"}
BASE = {"knight": (150, 60, 18, 5, 10, 5), "mage": (90, 150, 12, 1, 10, 5),
        "elf": (110, 100, 16, 2, 25, 15)}
SKILLS = {"knight": ("강타", "방패 방어", "최후의 일격"),
          "mage": ("파이어볼", "아이스볼트", "메테오"),
          "elf": ("연속 사격", "독화살", "정밀 사격")}
# MP, 피해 배율(%), 설명
ACTIONS = {
    "기본 공격": (0, 100, "마법사 MP +8 · 엘프 MP +6"), "방어": (0, 0, "피해 60% 감소 · MP +15"),
    "강타": (15, 190, ""), "방패 방어": (10, 0, "피해 85% 감소 · MP +30"),
    "최후의 일격": (30, 350, ""), "파이어볼": (20, 220, "화염 · 화상 50%"),
    "아이스볼트": (20, 180, "빙결 40%"), "메테오": (45, 450, "화염"),
    "연속 사격": (15, 90, "2회 타격"), "독화살": (20, 130, "중독 100%"),
    "정밀 사격": (35, 250, "확정 치명타"),
}
OUTCOMES = {"win": "승리", "loss": "패배", "forfeit": "포기"}
MONSTERS = {"slime": "슬라임", "goblin": "고블린 전사", "skeleton": "해골 기사",
            "dragon": "화염 드래곤", "lord": "타락한 마왕"}
# 장소, 배경, 적, HP, 공격, 방어, 약점, 면역
STAGES = [
    ("초보자의 숲", "forest", "slime", 160, 8, 0, "화염", ""),
    ("고블린의 야영지", "camp", "goblin", 300, 8, 2, "빙결", ""),
    ("잊혀진 지하감옥", "dungeon", "skeleton", 440, 11, 5, "화염", "중독"),
    ("용의 둥지", "nest", "dragon", 600, 14, 4, "빙결", "화상"),
    ("마왕의 성", "castle", "lord", 800, 16, 6, "", ""),
]


def start_battle(character):
    base = dict(zip(("max_hp", "max_mp", "atk", "def", "crit", "dodge"), BASE[character]))
    b = dict(character=character, base=base, hp=base["max_hp"], mp=base["max_mp"],
             gold=50, pots=dict(zip(POTS, (3, 2, 0))), slots={}, bag=[], badges=set(),
             stage=0, scene="shop", turn=0, level=1, exp=0, outcome=None,
             score=None, grade=None, log=[], cleared=0)
    advance(b)
    return b


def advance(b):
    if b["scene"] != "shop" or b["stage"] >= 5:
        return
    place, bg, enemy, hp, atk, defense, weak, immune = STAGES[b["stage"]]
    b.update(stage=b["stage"] + 1, scene="fight", place=place, bg=bg, monster=enemy,
             monster_hp=hp, maximum=hp, attack=atk, armor=defense, weak=weak,
             immune=immune, local=0, phase=1, cycle=0, burn=0, poison=0, frozen=False,
             ultimate=False, hurt=False, drank=False, notice="", rested=False)
    b["intent"] = intent(b)


def intent(b):
    stage, n, phase = b["stage"], b["cycle"] + 1, b["phase"]
    if stage == 3 and n % 3 == 2:
        return "방어 태세 · 피해 절반", 0
    if stage in (2, 3, 4) and n % 3 == 0:
        return {2: "강공격", 3: "강력한 검격", 4: "화염 브레스"}[stage], 2
    if stage == 5:
        if phase == 1 and n % 2 == 0:
            return "암흑 마법", 1.5
        if phase == 2:
            return ("암흑 폭발", 2.4) if n % 3 == 0 else ("광폭화", 1.2)
        if phase == 3:
            return ("멸망의 밤", 2.8) if n % 2 == 0 else ("광폭화", 1.4)
    return "일반 공격", 1


def action_block(b, a):
    if b["scene"] != "fight":
        return "전투가 종료되었습니다."
    if a in POTS:
        if not b["pots"][a]:
            return "남은 물약이 없습니다."
        return "" if usable(b, a) else "이미 최대치입니다."
    skills = SKILLS[b["character"]]
    if a not in ("기본 공격", "방어", *skills):
        return "선택할 수 없는 행동입니다."
    if a == skills[-1]:
        if b["level"] < 3:
            return "Lv.3 해금"
        if b["ultimate"]:
            return "이번 전투 사용 완료"
    return "마나 부족" if b["mp"] < ACTIONS[a][0] else ""


def score_battle(b, outcome):
    score = max(0, b["cleared"] * 1000 + 3000 * (outcome == "win")
                + b["hp"] * 5 + b["mp"] * 2 + b["gold"] - b["turn"] * 20)
    grade = "F"
    if outcome == "win":
        grade = next(g for t, g in [(8000, "S"), (7000, "A"), (6000, "B"), (0, "C")] if score >= t)
    return score, grade


def finish_battle(b, outcome):
    if b["outcome"]:
        return False
    b.update(outcome=outcome, scene="end")
    b["score"], b["grade"] = score_battle(b, outcome)
    if outcome == "win":
        b["badges"].add(CHARACTERS[b["character"]] + " 클리어")
        if not b["drank"]:
            b["badges"].add("물약 없이 마왕 처치")
        if b["grade"] == "S":
            b["badges"].add("S등급 달성")
    return True


def record_result(b, results):
    outcome = b["outcome"]
    if outcome and not b.get("recorded"):
        results[outcome] += 1
        results["best"] = max(results["best"], b["score"])
        results["badges"].update(b["badges"])
        if outcome == "win":
            results["wins"][b["character"]] += 1
        b["recorded"] = True


def victory(b, rng):
    b["cleared"] = b["stage"]
    b["badges"].add("첫 승리")
    if not b["hurt"]:
        b["badges"].add("무피해 승리")
    if b["stage"] == 5:
        finish_battle(b, "win")
        return
    b["exp"] += 100
    b["level"] = 1 + b["exp"] // 100
    for key, bonus in (("max_hp", 15), ("max_mp", 10), ("atk", 3)):
        b["base"][key] += bonus
    restore(b, 15, 10)
    gold = (1 + b["stage"]) * 50
    b["gold"] += gold
    b.update(scene="reward", notice=f"+100 EXP · +{gold} G · " + drop(b, rng))
    b["event"] = (rng.choices(tuple(EVENTS), (25, 20, 15, 15, 15, 10))[0]
                  if b["stage"] <= 3 else None)


def leave_reward(b):
    if b["scene"] == "reward":
        b.update(scene="event" if b["event"] else "shop", notice="")


def strike(b, a, s, event, log, rng):
    cost, power, _ = ACTIONS[a]
    b["mp"] -= cost
    if a == SKILLS[b["character"]][-1]:
        b["ultimate"] = True
    if a == "기본 공격":
        restore(b, 0, {"knight": 0, "mage": 8, "elf": 6}[b["character"]])
    if not power:
        restore(b, 0, 30 if cost else 15)
        return
    element = {"파이어볼": "화염", "메테오": "화염", "아이스볼트": "빙결"}.get(a)
    weak = element == b["weak"]
    if weak:
        log.append("약점")
    for _ in range(2 if a == "연속 사격" else 1):
        crit = a == "정밀 사격" or rng.random() < s["crit"] / 100
        raw = s["atk"] * power / 100 * 1.5 ** (crit + weak) * rng.uniform(.9, 1.1)
        damage = max(1, int((raw - b["armor"]) * (1 if b["intent"][1] else .5)))
        event["direct"] += damage
        event["crit"] |= crit
        log.append(("치명타 " if crit else "피해 ") + str(damage))
    b["monster_hp"] = max(0, b["monster_hp"] - event["direct"])


def statuses(b, a, event, log, rng):
    immune_ice = b["frozen"]
    b["frozen"] = False
    for key, label, damage in (("burn", "화상", 8), ("poison", "중독", 15)):
        if b[key] and b["monster_hp"]:
            b[key] -= 1
            b["monster_hp"] = max(0, b["monster_hp"] - damage)
            event["dot"] += damage
            log.append(f"{label} {damage}")
    if not b["monster_hp"]:
        return
    if a == "독화살" and b["immune"] != "중독":
        b["poison"] = 3
        log.append("중독")
    if a == "파이어볼" and b["immune"] != "화상" and rng.random() < .5:
        b["burn"] = 3
        log.append("화상")
    if a == "아이스볼트" and not immune_ice and rng.random() < .4:
        b["frozen"] = True
        log.append("빙결 · 반격 차단")


def counter(b, a, s, event, log, rng):
    name, scale = b["intent"]
    enemy = MONSTERS[b["monster"]]
    if scale and not b["frozen"]:
        event["reply"] = name
        if rng.random() < s["dodge"] / 100:
            event["dodged"] = True
            log.append(f"{enemy}의 {name} 회피")
        else:
            guard = {"방어": .4, "방패 방어": .15}.get(a, 1)
            raw = b["attack"] * scale * rng.uniform(.9, 1.1) - s["def"]
            damage = max(1, int(raw * guard))
            event["counter"] = damage
            b["hurt"] = True
            b["hp"] = max(0, b["hp"] - damage)
            log.append(f"{enemy}의 {name} · 내 HP −{damage}")
    elif not scale and not b["frozen"]:
        event["guarded"] = True
        log.append(f"{enemy} 방어 태세 · 반격 없음")
    if not b["hp"]:
        finish_battle(b, "loss")
        return
    b["cycle"] += 1
    if b["stage"] == 5:
        ratio = b["monster_hp"] * 100
        phase = 1 + (ratio <= b["maximum"] * 70) + (ratio <= b["maximum"] * 30)
        if phase != b["phase"]:
            b.update(phase=phase, cycle=0)
            event["transform"] = True
            log.append(f"마왕 각성 P{phase}")
    b["intent"] = intent(b)


def apply_turn(b, a, rng=random):
    if action_block(b, a):
        return None
    b["turn"] += 1
    b["local"] += 1
    event = dict(action=a, direct=0, dot=0, healed=0, counter=0, crit=False, transform=False,
                 reply="", dodged=False, guarded=False, before_enemy=b["monster_hp"])
    log = [a]
    s = stats(b)
    if a in POTS:
        event["healed"] = drink(b, a)
        b["drank"] = True
        log = [b["notice"]]
    else:
        strike(b, a, s, event, log, rng)
    event["before_reply"] = b["hp"]
    statuses(b, a, event, log, rng)
    if not b["monster_hp"]:
        victory(b, rng)
        log.append("승리")
    else:
        counter(b, a, s, event, log, rng)
    b["log"].append(f'{b["turn"]}턴 · ' + " · ".join(log))
    return event
