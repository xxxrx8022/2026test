"""망겜 v2.0 Streamlit 화면과 세션 관리."""

from base64 import b64encode
from html import escape
from pathlib import Path

import streamlit as st

from game_logic import (
    ACTIONS, CHARACTERS, MONSTERS, OUTCOMES, action_block, apply_turn,
    finish_battle, record_result, start_battle,
)


st.set_page_config(page_title="망겜", layout="centered")
state = st.session_state
ROOT = Path(__file__).resolve().parent


def empty_results():
    return {"best": 0, "win": 0, "loss": 0, "forfeit": 0}


if "results" not in state:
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
    st.write("캐릭터를 선택하고 마법의 숲에서 몬스터 한 마리와 싸우세요.")
    st.caption("플레이어가 선공합니다. 특수 공격에는 MP 20이 필요하며, 물약도 한 턴을 사용합니다.")
    st.radio("캐릭터 선택", tuple(CHARACTERS), format_func=CHARACTERS.get,
             key="character_choice", horizontal=True, disabled=bool(state.confirm))
    roster = "".join(
        f'<figure><div class="sprite">{sprite("characters", key, name)}</div>'
        f'<figcaption>{escape(name)}</figcaption></figure>'
        for key, name in CHARACTERS.items()
    )
    st.html(f'<div class="pixel-roster">{roster}</div>')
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


def meter(label, value, color=""):
    return (
        f'<div class="resource-label">{label} {value} / 100</div>'
        f'<div class="resource-track" aria-hidden="true">'
        f'<span class="resource-fill {color}" style="width:{value}%"></span></div>'
    )


def popup(value, style=""):
    return f'<span class="battle-pop {style}" aria-hidden="true">{value}</span>'


def show_arena(battle, event):
    character = battle["character"]
    monster = battle["monster"]
    player_name = CHARACTERS[character]
    monster_name = MONSTERS[monster]
    forest = image_url("backgrounds", "forest")
    background = f' style="background-image:url({forest})"' if forest else ""
    player_effect = monster_effect = shake = player_pop = monster_pop = ""
    if event:
        player_effect = {
            "basic": "swing", "fire": "fire", "ice": "ice",
            "health": "restore", "mana": "restore",
        }[event["action"]]
        if event["healed"]:
            player_pop += popup(f'+{event["healed"]}', "recovery")
        if event["counter"]:
            player_effect += " hit"
            player_pop += popup(f'−{event["counter"]}')
        if event["direct"] or event["burn"]:
            monster_effect = "hit"
        if event["direct"]:
            monster_pop += popup(f'−{event["direct"]}')
        if event["burn"]:
            monster_pop += popup(f'−{event["burn"]}', "burning")
        if battle["frozen"]:
            monster_pop += popup("빙결", "frozen")
        if monster_effect or event["counter"]:
            shake = "shake"
    statuses = []
    if battle["burn"]:
        statuses.append(f'화상 {battle["burn"]}턴')
    if battle["frozen"]:
        statuses.append("빙결 · 이번 반격 차단")
    status = " · ".join(statuses) or "상태 이상 없음"
    st.html(
        f'<div class="forest-arena {shake}" data-turn="{battle["turn"]}"{background}>'
        f'<div class="battle-actor {player_effect}">{sprite("characters", character, player_name)}{player_pop}</div>'
        f'<div class="battle-actor {monster_effect}">{sprite("monsters", monster, monster_name)}{monster_pop}</div>'
        '</div>'
        '<div class="battle-resources">'
        f'<div class="battle-panel"><strong>{escape(player_name)}</strong>'
        f'{meter("HP", battle["hp"])}{meter("MP", battle["mp"], "mana")}</div>'
        f'<div class="battle-panel"><strong>{escape(monster_name)}</strong>'
        f'{meter("HP", battle["monster_hp"], "monster-hp")}<small>{escape(status)}</small></div>'
        '</div>'
    )


def show_actions(battle):
    labels = {
        "basic": "기본 공격",
        "fire": "화염 공격 (MP 20)",
        "ice": "얼음 공격 (MP 20)",
        "health": f'체력 물약 ({battle["health_potions"]}개)',
        "mana": f'마나 물약 ({battle["mana_potions"]}개)',
    }
    for actions in (("basic", "fire", "ice"), ("health", "mana")):
        for column, action in zip(st.columns(len(actions)), actions):
            blocked = action_block(battle, action)
            column.button(labels[action], key=action, on_click=play, args=(action,),
                          disabled=bool(blocked or state.confirm), help=blocked or None,
                          width="stretch")
    st.button("포기", on_click=set_confirmation, args=("forfeit",),
              disabled=bool(state.confirm or battle["outcome"]))


def show_result(battle):
    st.subheader(OUTCOMES[battle["outcome"]])
    st.metric("점수 · 등급", f'{battle["score"]:,}점 · {battle["grade"]}')
    st.write(f'남은 HP **{battle["hp"]}** · 남은 MP **{battle["mp"]}**')
    st.write(f'체력 물약 **{battle["health_potions"]}개** · 마나 물약 **{battle["mana_potions"]}개**')
    st.write(f'소요 턴 **{battle["turn"]}**')
    retry, choose = st.columns(2)
    retry.button("빠른 재도전", type="primary", on_click=begin,
                 args=(battle["character"],), disabled=bool(state.confirm))
    choose.button("캐릭터 다시 선택", on_click=select_again, disabled=bool(state.confirm))


try:
    stylesheet = (ROOT / "style.css").read_text(encoding="utf-8-sig")
except (OSError, UnicodeError):
    stylesheet = ""
if stylesheet:
    st.html(f"<style>{stylesheet}</style>")

st.title("망겜")
show_records()
show_confirmation()
battle = state.battle
event = state.effect
state.effect = None

if battle is None:
    show_start()
else:
    st.write(f'완료한 턴 **{battle["turn"]}**')
    show_arena(battle, event)
    if battle["outcome"]:
        show_result(battle)
    else:
        show_actions(battle)
    with st.expander("전투 기록", expanded=True):
        if battle["log"]:
            for entry in battle["log"]:
                st.write(entry)
        else:
            st.caption("아직 기록된 행동이 없습니다.")

