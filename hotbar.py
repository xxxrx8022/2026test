"""픽셀 아이콘과 Streamlit 버튼을 같은 클릭 영역에 표시한다."""
from base64 import b64encode

import streamlit as st

from game_logic import ACTIONS, SKILLS, action_block
from inventory import POTS

# 16 × 16 픽셀 도형. 각 버튼의 실제 텍스트는 접근성 이름으로도 사용한다.
SWORD = "M3 10h2V8h2V6h2V4h2V2h4v4h-2v2h-2v2H9v2H7v2H5z"
SHIELD = "M1 4h3V3h3V2h2v1h3v1h3v6h-2v2h-2v2H9v1H7v-1H5v-2H3v-2H1z"
BOTTLE = "M5 3h6v2h-1v2h2v1h2v6h-2v1H4v-1H2V8h2V7h2V5H5z"
ARROW = "M8 1h7v7l-3-2-7 7H2v-2l8-7z"
CROSS = "M7 5h2v3h3v2H9v3H7v-3H4V8h3z"
ICONS = {
    "기본 공격": ("b5d8e7", SWORD, "M1 8h2l5 5v2H6l-2-2-2 2H1v-2l2-2z"),
    "방어": ("82adc7", SHIELD, "M7 4h2v9H7z"),
    "강타": ("f4ad50", "M4 4l3-3 8 8-3 3-3-3-6 6-2-2 6-6z", "M6 3l1-1 7 7-1 1z"),
    "방패 방어": ("477ce0", SHIELD, CROSS),
    "최후의 일격": ("ff8045", SWORD, "M1 1h3l11 11v3h-3L1 4z"),
    "파이어볼": ("ff5229", "M7 1l5 5v2l2-2v6l-3 3H5l-3-3V5l3 3z", "M8 6l3 6-2 2H6l-1-3z"),
    "아이스볼트": ("68dbff", "M8 0l6 8-6 8-6-8z", "M8 2v11L4 8z"),
    "메테오": ("ff6634", "M1 9l3-4 11-4-3 11-4 3H4l-3-3z", "M3 9h5v4H3zM9 5l4-2-2 4z"),
    "연속 사격": ("86e9ac", ARROW, "M9 9h6v6l-2-2-3 3H7l5-5z"),
    "독화살": ("a9ed43", ARROW, "M3 2l2 4H1zM11 9l3 5H8z"),
    "정밀 사격": ("fdab55", "M1 4h3V1h8v3h3v8h-3v3H4v-3H1z M4 4v8h8V4z", CROSS),
    "체력 물약": ("ed5064", BOTTLE, CROSS),
    "마나 물약": ("428cff", BOTTLE, "M8 6l3 5-3 3-3-3z"),
    "엘릭서": ("c175e6", BOTTLE, "M8 5l1 4 4 1-4 1-1 3-1-3-4-1 4-1z"),
}


def icon(action):
    color, shape, mark = ICONS[action]
    cork = '<path fill="#cf9559" d="M6 1h4v2H6z"/>' if action in POTS else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">'
           f'{cork}<path fill="#{color}" fill-rule="evenodd" d="{shape}"/>'
           f'<path fill="#fff1bd" d="{mark}"/></svg>')
    return "data:image/svg+xml;base64," + b64encode(svg.encode()).decode()


def hotbar(b, play, locked):
    actions = ("기본 공격", "방어", *SKILLS[b["character"]], *POTS)
    rules = []
    with st.container(key="hotbar"):
        for index, (column, action) in enumerate(zip(st.columns(8), actions)):
            reason = action_block(b, action)
            if action in POTS:
                hp, mp = POTS[action][:2]
                detail = f"HP +{hp} · MP +{mp}"
                badge = f'×{b["pots"][action]}'
            else:
                cost, power, description = ACTIONS[action]
                detail = (f"공격력 {power}% " if power else "") + description
                badge = f"MP {cost}" if cost else "무료"
                if index == 4:
                    detail += " · 전투당 1회"
                    if b["level"] < 3 or b["ultimate"]:
                        badge = "Lv.3" if b["level"] < 3 else "사용 완료"
            key = f"slot{index}"
            rules.append(f'.st-key-{key} button::before {{background-image:url("{icon(action)}")}}')
            column.button(f"{action}  \n{badge}", key=key, on_click=play,
                          args=(action,), disabled=bool(locked or reason), width="stretch",
                          help=" · ".join(filter(None, (action, detail, reason))))
    st.html("<style>" + "".join(rules) + "</style>")
