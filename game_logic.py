"""망겜의 전투 규칙. Streamlit 없이 실행하거나 테스트할 수 있다."""

import random


CHARACTERS = {"knight": "기사", "mage": "마법사", "elf": "엘프"}
MONSTERS = {"slime": "슬라임", "dragon": "드래곤", "goblin": "고블린"}
ACTIONS = {
    "basic": "기본 공격",
    "fire": "화염 공격",
    "ice": "얼음 공격",
    "health": "체력 물약",
    "mana": "마나 물약",
}
OUTCOMES = {"win": "승리", "loss": "패배", "forfeit": "포기"}


def start_battle(character, rng=random):
    return {
        "character": character,
        "monster": rng.choice(tuple(MONSTERS)),
        "hp": 100,
        "mp": 100,
        "monster_hp": 100,
        "health_potions": 3,
        "mana_potions": 2,
        "turn": 0,
        "burn": 0,
        "frozen": False,
        "outcome": None,
        "score": None,
        "grade": None,
        "log": [],
    }


def action_block(battle, action):
    if battle["outcome"]:
        return "전투가 종료되었습니다."
    if action not in ACTIONS:
        return "선택할 수 없는 행동입니다."
    if action in ("fire", "ice") and battle["mp"] < 20:
        return "마나가 20 이상 필요합니다."
    if action in ("health", "mana"):
        if battle[f"{action}_potions"] == 0:
            return "남은 물약이 없습니다."
        resource = "hp" if action == "health" else "mp"
        if battle[resource] == 100:
            return "이미 최대치입니다."
    return ""


def score_battle(battle, outcome):
    if outcome != "win":
        return 0, "F"
    score = max(0, 1000 + battle["hp"] * 5 + battle["mp"] * 2
                + (battle["health_potions"] + battle["mana_potions"]) * 50
                - battle["turn"] * 20)
    for minimum, grade in ((1500, "S"), (1300, "A"), (1100, "B")):
        if score >= minimum:
            return score, grade
    return score, "C"


def finish_battle(battle, outcome):
    if battle["outcome"]:
        return False
    battle["outcome"] = outcome
    battle["score"], battle["grade"] = score_battle(battle, outcome)
    return True


def record_result(battle, results):
    outcome = battle["outcome"]
    if outcome and not battle.get("recorded"):
        results[outcome] += 1
        results["best"] = max(results["best"], battle["score"])
        battle["recorded"] = True


def apply_turn(battle, action, rng=random):
    """유효한 행동을 적용하고 해당 턴의 표시 정보를 반환한다."""
    if action_block(battle, action):
        return None

    battle["turn"] += 1
    battle["frozen"] = False
    event = {"action": action, "direct": 0, "burn": 0, "counter": 0, "healed": 0}
    messages = [ACTIONS[action]]
    if action in ("health", "mana"):
        resource = "hp" if action == "health" else "mp"
        recovered = min(30, 100 - battle[resource])
        battle[resource] += recovered
        battle[f"{action}_potions"] -= 1
        event["healed"] = recovered
        messages.append(f"{resource.upper()} {recovered} 회복")
    else:
        damage = 10
        if action != "basic":
            battle["mp"] -= 20
            messages.append("MP 20 소비")
            damage = rng.randint(15, 25)
        event["direct"] = damage
        battle["monster_hp"] = max(0, battle["monster_hp"] - damage)
        messages.append(f"직접 피해 {damage}")

    if battle["monster_hp"] > 0 and battle["burn"]:
        event["burn"] = 5
        battle["monster_hp"] = max(0, battle["monster_hp"] - 5)
        battle["burn"] -= 1
        messages.append("화상 피해 5")

    if battle["monster_hp"] == 0:
        finish_battle(battle, "win")
        messages.append("승리 · 반격 없음")
    else:
        if action == "fire":
            if rng.random() < 0.30:
                battle["burn"] = 2
                messages.append("화상 성공 · 잔여 2턴")
            else:
                messages.append("화상 실패")
        if action == "ice":
            battle["frozen"] = rng.random() < 0.50
            messages.append("빙결 성공" if battle["frozen"] else "빙결 실패")
        if battle["frozen"]:
            messages.append("몬스터 반격 차단")
        else:
            damage = rng.randint(10, 20)
            event["counter"] = damage
            battle["hp"] = max(0, battle["hp"] - damage)
            messages.append(f"몬스터 반격 {damage}")
            if battle["hp"] == 0:
                finish_battle(battle, "loss")
                messages.append("패배")

    battle["log"].append(f'{battle["turn"]}턴 · ' + " · ".join(messages))
    return event
