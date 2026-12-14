"""망겜 v3.0 Streamlit 화면과 세션 관리."""

from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st
import inventory as inv
from hotbar import hotbar, icon

from game_logic import (
    SKILLS, STAGES, advance, leave_reward, CHARACTERS, MONSTERS, OUTCOMES, apply_turn,
    finish_battle, record_result, start_battle,
)


st.set_page_config(page_title="망겜", layout="centered")
state = st.session_state
ROOT = Path(__file__).resolve().parent


def empty_results():
    return {"best": 0, "win": 0, "loss": 0, "forfeit": 0, "badges": set(), "wins": dict.fromkeys(CHARACTERS, 0)}


if "results" not in state or "wins" not in state.results:
    state.results = empty_results()
    state.battle = None
    state.confirm = None
    state.effect = None


def begin(character=None):
    state.battle = start_battle(character or state.character_choice)
    state.confirm = None
    state.effect = None


def select_again():
    state.battle = None
    state.confirm = None
    state.effect = None


def play(action):
    if state.confirm or state.battle is None:
        return
    event = apply_turn(state.battle, action)
    if event is not None:
        state.effect = event
        record_result(state.battle, state.results)


def set_confirmation(kind=None):
    state.confirm = kind


def confirm_action():
    if state.confirm == "reset":
        state.results = empty_results()
    elif state.confirm == "forfeit":
        battle = state.battle
        if finish_battle(battle, "forfeit"):
            battle["log"].append("플레이어가 전투를 포기했습니다.")
            record_result(battle, state.results)
    state.confirm = None


def show_confirmation():
    message = {
        "reset": "최고 점수와 누적 전적을 초기화할까요?",
        "forfeit": "현재 전투를 포기할까요?",
    }
    if state.confirm:
        st.warning(message[state.confirm])
        yes, no = st.columns(2)
        yes.button("확인", on_click=confirm_action)
        no.button("취소", on_click=set_confirmation)


def show_records():
    results = state.results
    st.write(
        f'최고 점수 **{results["best"]:,}** · '
        f'승리 **{results["win"]}** · 패배 **{results["loss"]}** · 포기 **{results["forfeit"]}**'
    )
    st.button("누적 기록 초기화", on_click=set_confirmation, args=("reset",),
              disabled=bool(state.confirm))


def show_start():
    st.write("마법의 숲을 되찾으려면 다섯 관문을 지나 마왕을 쓰러뜨리세요.")
    st.caption("기사 · 강한 방어력　 /　마법사 · 속성 공격　 /　엘프 · 치명타와 회피")
    st.radio("캐릭터 선택", tuple(CHARACTERS), format_func=CHARACTERS.get,
             key="character_choice", horizontal=True, disabled=bool(state.confirm))
    roster = "".join(
        f'<figure><div class="sprite">{sprite("characters", key, name)}</div>'
        f'<figcaption>{escape(name)}</figcaption></figure>'
        for key, name in CHARACTERS.items()
    )
    st.html(f'<div class="pixel-roster">{roster}</div>')
    st.write(" · ".join(SKILLS[state.character_choice]) + "　/　세 번째 스킬은 Lv.3에 해금")
    st.button("전투 시작", type="primary", on_click=begin, disabled=bool(state.confirm))


def image_url(folder, name):
    try:
        contents = (ROOT / "assets" / folder / f"{name}.png").read_bytes()
    except OSError:
        return ""
    if not contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    return "data:image/png;base64," + b64encode(contents).decode("ascii")


def sprite(folder, key, name):
    src = image_url(folder, key)
    if src:
        return f'<img src="{src}" alt="{escape(name)}">'
    return f'<span class="sprite-fallback">{escape(name)}</span>'



def meter(label, value, maximum, color="", before=None):
    if before is not None and before != value:
        return (f'<div class="timed-meter {color}">'
                f'{meter(label, before, maximum, color)}'
                f'{meter(label, value, maximum, color)}</div>')
    return (
        f'<div><div class="resource-label">{label} {value} / {maximum}</div>'
        f'<div class="resource-track"><span class="resource-fill {color}" '
        f'style="width:{100 * value / maximum}%"></span></div></div>'
    )


def popup(value, style=""):
    return f'<span class="battle-pop {style}" aria-hidden="true">{value}</span>'


def show_arena(b, event):
    s = inv.stats(b)
    character = b["character"]
    monster = b["monster"]
    name = MONSTERS[monster]
    phase = f' · P{b["phase"]}' if monster == "lord" else ""
    background = image_url("backgrounds", b["bg"]) or image_url("backgrounds", "forest")
    intent, scale = b["intent"]
    forecast = f"다음 행동　{intent}"
    if scale:
        low, high = [max(1, int(b["attack"] * scale * x - s["def"])) for x in (.9, 1.1)]
        forecast += f"　{low}~{high} 피해"
    if b["scene"] != "fight":
        forecast = "전투 종료"
    statuses = [f'{b["weak"]} 약점' if b["weak"] else "약점 없음"]
    if b["immune"]:
        statuses.append(b["immune"] + " 면역")
    for key, label in (("burn", "화상"), ("poison", "중독")):
        if b[key]:
            statuses.append(f"{label} {b[key]}턴")
    if b["frozen"]:
        statuses.append("빙결 성공 · 다음 빙결 면역")
    player_effect = monster_effect = shake = player_pop = monster_pop = ""
    before_hp = before_enemy = None
    cue = ""
    if event:
        before_enemy = event["before_enemy"]
        player_effect = {"파이어볼": "fire", "아이스볼트": "ice", "메테오": "fire",
                         "방어": "brace", "방패 방어": "brace"}.get(
            event["action"], "swing" if character == "knight" else "shoot")
        if event["healed"]:
            player_effect = "restore"
            player_pop += popup(f'+{event["healed"]}', "recovery")
        if event["reply"]:
            monster_effect = "counterattack"
            cue = f'{name} · {event["reply"]}'
        elif event["guarded"]:
            monster_effect = "brace"
            cue = f"{name} · 방어 태세"
        elif b["frozen"]:
            cue = "빙결 · 반격 차단"
        if event["dodged"]:
            player_effect += " evade"
            player_pop += popup("회피", "evaded")
        if event["counter"]:
            before_hp = event["before_reply"]
            player_effect += " hit"
            player_pop += popup(f'−{event["counter"]}', "incoming")
            shake = "shake"
        if event["direct"] or event["dot"]:
            monster_effect += " hit"
            shake += " impact"
        if event["direct"]:
            monster_pop += popup(("치명! " if event["crit"] else "") + f'−{event["direct"]}')
        if event["dot"]:
            monster_pop += popup(f'−{event["dot"]}', "burning")
        if b["frozen"]:
            monster_pop += popup("빙결", "frozen")
    if cue:
        forecast = f'<span>{cue}</span><span>{forecast}</span>'
    st.html(f'<style>.st-key-field {{background-image:url("{background}")}}</style>')
    with st.container(key="field"):
        st.html(
            '<div class="battle-resources">'
            f'<div class="battle-panel"><strong>{CHARACTERS[character]} · Lv.{b["level"]}</strong>'
            f'{meter("HP", b["hp"], s["max_hp"], before=before_hp)}{meter("MP", b["mp"], s["max_mp"], "mana")}</div>'
            f'<div class="battle-panel"><strong>{name}{phase}</strong>'
            f'{meter("HP", b["monster_hp"], b["maximum"], "monster-hp", before_enemy)}'
            f'<small>{" · ".join(statuses)}</small></div></div>'
            f'<div class="forecast">{forecast}</div>'
            f'<div class="forest-arena {shake}" data-turn="{b["turn"]}" data-parity="{b["turn"] % 2}">'
            f'<div class="battle-actor {player_effect}">{sprite("characters", character, CHARACTERS[character])}{player_pop}</div>'
            f'<div class="battle-actor phase{b["phase"]} {monster_effect}">{sprite("monsters", monster, name)}{monster_pop}</div>'
            '</div>'
        )
        if b["scene"] == "fight":
            hotbar(b, play, state.confirm)


def gear_name(b, item):
    weapon = {"knight": "검", "elf": "활", "mage": "지팡이"}[b["character"]]
    return item.replace("무기", weapon)


def summary(b):
    s = inv.stats(b)
    st.write(f'HP {b["hp"]}/{s["max_hp"]}　 MP {b["mp"]}/{s["max_mp"]}　 '
             f'공격 {s["atk"]}　 방어 {s["def"]}　 치명 {s["crit"]}%　 회피 {s["dodge"]}%')
    st.caption("장착　" + " · ".join(gear_name(b, b["slots"].get(k, k + " 없음"))
                                  for k in ("무기", "방어구", "장신구")))


def camp_status(b):
    s = inv.stats(b)
    hero = CHARACTERS[b["character"]]
    equipped = "".join(
        f'<div><span>{slot}</span><b>{gear_name(b, b["slots"].get(slot, "비어 있음"))}</b></div>'
        for slot in ("무기", "방어구", "장신구")
    )
    st.html(
        f'<div class="camp-title"><strong>여행자의 야영지</strong>'
        f'<span>{b["stage"]} / 5　{b["place"]} 통과</span><b>◆ {b["gold"]:,} G</b></div>'
        f'<div class="camp-status"><div class="portrait">{sprite("characters", b["character"], hero)}</div>'
        f'<div class="vitals"><strong>{hero}　Lv.{b["level"]}</strong>　{b["exp"]} EXP'
        f'{meter("HP", b["hp"], s["max_hp"])}{meter("MP", b["mp"], s["max_mp"], "mana")}</div>'
        f'<div class="loadout">{equipped}</div>'
        f'<div class="attributes">공격 {s["atk"]}　 방어 {s["def"]}　 치명 {s["crit"]}%　 회피 {s["dodge"]}%</div></div>'
    )


def supplies(b):
    st.html('<div class="camp-label">회복 · 소모품 <small>사용 시 턴 소모 없음</small></div>')
    rules = []
    for i, (item, (hp, mp, cap, price)) in enumerate(inv.POTS.items()):
        count = b["pots"][item]
        effect = " · ".join(f"{key} +{amount}" for key, amount in (("HP", hp), ("MP", mp)) if amount)
        use, buy = st.columns([1.8, 1], gap="small")
        reason = inv.blocked(b, item)
        rules.append(f'.st-key-drink{i} button::before {{background-image:url("{icon(item)}")}}')
        use.button(f"{item} 사용　{count}/{cap}  \n{effect}", key=f"drink{i}", width="stretch",
                   on_click=inv.drink, args=(b, item), disabled=not count or not inv.usable(b, item))
        buy.button(f"{price} G 구매" if count < cap else "가득 참", key=item, width="stretch",
                   on_click=inv.buy, args=(b, item), disabled=bool(reason), help=reason or None)
    st.html("<style>" + "".join(rules) + "</style>")
    reason = inv.blocked(b, "휴식")
    label = "휴식 완료" if b["rested"] else f'휴식　·　HP / MP 전부 회복　{inv.PRICES["휴식"]} G'
    st.button(label, key="휴식", width="stretch", on_click=inv.buy, args=(b, "휴식"),
              disabled=bool(reason), help=reason or "야영지마다 1회")


def equipment(b):
    st.html('<div class="camp-label">장비 · 교체 <small>빈 슬롯은 구매 시 자동 장착</small></div>')
    attributes = {"max_hp": "최대 HP", "max_mp": "최대 MP", "atk": "공격", "def": "방어", "crit": "치명"}
    for index, (item, (slot, stat, value, price)) in enumerate(inv.GEAR.items()):
        if index % 2 == 0:
            row = st.columns(2, gap="small")
        owned = item in b["bag"]
        worn = b["slots"].get(slot) == item
        effect = f'{attributes[stat]} +{value}' + ("%p" if stat == "crit" else "")
        action = "◆ 장착 중" if worn else "교체" if owned else f"{price} G 구매"
        reason = "" if owned else inv.blocked(b, item)
        label = f"{gear_name(b, item)}  \n{effect} · {action}"
        row[index % 2].button(label, key=item, width="stretch", disabled=worn or bool(reason),
                              on_click=inv.equip if owned else inv.buy, args=(b, item),
                              help=reason or None, type="primary" if worn else "secondary")


def shop(b):
    with st.container(key="camp"):
        message = gear_name(b, b["notice"]) if b["notice"] else "장비를 점검하고 다음 전투를 준비하세요."
        st.html(f'<div class="camp-note" role="status">{escape(message)}</div>')
        left, right = st.columns([.9, 1.1], gap="small")
        with left.container(key="supplies"):
            supplies(b)
        with right.container(key="equipment"):
            equipment(b)
        place, _, enemy, _, _, _, weak, immune = STAGES[b["stage"]]
        traits = [MONSTERS[enemy], f"{weak} 약점" if weak else "약점 없음"]
        if immune:
            traits.append(f"{immune} 면역")
        with st.container(key="departure"):
            preview, go = st.columns([1.5, 1], vertical_alignment="center")
            preview.html(
                f'<div class="destination">{sprite("monsters", enemy, MONSTERS[enemy])}'
                f'<div><strong>{b["stage"] + 1} / 5　{place}</strong><br>{" · ".join(traits)}</div></div>'
            )
            go.button("다음 전투　›　" + place, type="primary", key="depart",
                      width="stretch", on_click=advance, args=(b,))


def show_result(b):
    st.subheader({"win": "VICTORY · 숲에 새벽이 돌아왔다", "loss": "패배 · 숲에 다시 어둠이 내렸다",
                  "forfeit": "포기 · 모험을 마쳤습니다"}[b["outcome"]])
    st.metric("점수 · 등급", f'{b["score"]:,}점 · {b["grade"]}')
    summary(b)
    st.write("업적　" + (" · ".join(sorted(b["badges"])) or "없음"))
    retry, choose = st.columns(2)
    retry.button("빠른 재도전", type="primary", on_click=begin, args=(b["character"],))
    choose.button("캐릭터 다시 선택", on_click=select_again)


st.html("<style>" + (ROOT / "style.css").read_text(encoding="utf-8-sig") + "</style>")
battle = state.battle
event = state.effect
state.effect = None
show_confirmation()
if battle is None:
    st.title("망겜　Ⅲ")
    show_start()
else:
    b = battle
    scene = b["scene"]
    if scene in ("event", "shop"):
        camp_status(b)
    else:
        st.html(f'<div class="stage">◆　{b["stage"]} / 5　{b["place"]}　 ·　{b["turn"]}턴　 ·　'
                f'{b["gold"]} G　 ·　{b["exp"]} EXP</div>')
    if scene in ("fight", "reward", "end"):
        show_arena(b, event)
    if scene == "fight":
        if b["local"]:
            st.write(b["log"][-1])
        else:
            st.write(["마왕의 저주에 물든 슬라임이 길을 막는다.", "야영지의 북소리가 세 번 울리기 전에 대비하자.",
                      "방어 태세가 풀리면 검격이 날아온다.", "불길을 뚫고 성문까지 가야 한다.",
                      "왕좌의 주인이 모습을 드러냈다. 체력 70%, 30%에서 각성한다."][b["stage"]-1])
        with st.expander("능력치 · 장비"):
            summary(b)
        st.button("포기", on_click=set_confirmation, args=("forfeit",), disabled=bool(state.confirm))
    elif scene == "reward":
        st.subheader(f'승리　◆　LEVEL UP　Lv.{b["level"]}')
        unlock = "　◆ 필살기 해금" if b["level"] == 3 else ""
        st.html(
            '<div class="victory-rewards" role="status">'
            f'<div><strong>보상</strong>{escape(b["notice"])}</div>'
            f'<div><strong>성장</strong>HP +15 · MP +10 · 공격 +3{unlock}</div></div>'
        )
        st.button("계속　›　여행자의 야영지", type="primary", on_click=leave_reward, args=(b,))
    elif scene == "event":
        st.subheader(b["event"])
        st.write(inv.EVENTS[b["event"]])
        st.button("진행　›　정비하기", type="primary", on_click=inv.resolve, args=(b,))
        if b["event"] in ("수상한 상인", "저주받은 상자"):
            st.button("지나가기", on_click=inv.resolve, args=(b, False))
    elif scene == "shop":
        shop(b)
    else:
        show_result(b)
    with st.expander("전투 기록"):
        st.text("\n".join(reversed(b["log"])) or "아직 기록된 행동이 없습니다.")

with st.expander("세션 전적 · 업적"):
    show_records()
    st.write(" · ".join(f"{CHARACTERS[k]} {n}승" for k, n in state.results["wins"].items()))
    st.write(" · ".join(sorted(state.results["badges"])) or "완료한 모험의 업적이 표시됩니다.")
