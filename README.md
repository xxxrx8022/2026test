# 망겜 v2.0

마법의 숲에서 기사, 마법사, 엘프 중 하나를 골라 몬스터와 싸우는 Streamlit 턴제 RPG입니다.

## Windows CMD에서 실행

```cmd
cd /d C:\bbomi\01python\game1
Scripts\activate.bat
python -m streamlit run app.py
```

Streamlit이 설치되어 있지 않은 환경에서는 활성화 후 `python -m pip install -r requirements.txt`를 실행합니다. 종료하려면 CMD에서 `Ctrl+C`를 누릅니다.

## 플레이

- 기본 공격은 MP를 사용하지 않습니다. 화염과 얼음 공격은 MP 20을 사용하며 각각 화상과 빙결을 일으킬 수 있습니다.
- 체력 물약 3개와 마나 물약 2개로 해당 자원을 최대 30 회복할 수 있습니다. 물약을 쓰면 한 턴이 진행됩니다.
- 빠른 재도전은 현재 캐릭터로 새 전투를 시작합니다. 최고 점수와 전적은 현재 브라우저 세션에 저장됩니다.

## 테스트

```cmd
python -m unittest -v test_game
```

`game_logic.py`는 전투와 점수 계산, `app.py`는 세션과 화면을 관리합니다. `style.css`와 `assets/`의 오리지널 생성 이미지는 시각 효과를 제공합니다. `app.py.bak`는 구현 전 웹앱 백업입니다.

기존 콘솔 파일 `game.py`는 원본 상태로 보존되어 있습니다. 원본 끝의 문법 오류 때문에 현재 콘솔 버전을 별도로 실행하면 실패합니다.
