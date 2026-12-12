# 7주차 · 스터디 자료 교환소

스터디에 도움이 될 공개 자료나 공부 팁을 한 줄로 추천하는 게시판입니다. 계정과 글은 SQLite에 저장합니다. 다른 계정으로 로그인해 글을 읽거나 신고하고, 본인이 쓴 글은 삭제할 수 있습니다.

[강의 안내](https://cg.catholic.ac.kr/~mgchoi/WP/weeks/week07/)

## 로컬 실행

Python 3.12 환경에서 week7 폴더로 이동합니다.

    python -m pip install -r requirements.txt
    python mini_storage.py
    python mini_storage.py
    python -m flask --app app init-db
    python -m flask --app app run

mini_storage.py를 두 번 실행하면 리스트는 매번 1개이고, JSON과 SQLite는 같은 폴더에서 실행한 횟수만큼 누적됩니다.

관리자를 만들려면 BOARD_ADMIN_USERNAME과 BOARD_ADMIN_PASSWORD를 환경 변수에 설정하고 아래 명령을 실행합니다. 관리자로 로그인하면 메뉴에 관리 화면이 표시됩니다.

    python -m flask --app app ensure-admin

관리자는 신고 상태를 필터링하거나 검색하고, 신고를 닫거나 원글을 숨길 수 있습니다. 계정을 차단하거나 해제할 수 있으며, 연습 계정·게시글·신고를 생성하고 정리할 수 있습니다.

## 확인 절차

1. 브라우저 세션 두 개에서 서로 다른 계정으로 로그인합니다.
2. A가 쓴 글을 B에서 확인하고 신고한 뒤, A에서 글을 삭제합니다.
3. 관리자로 로그인해 연습 신고를 만들어 검색과 숨기기를 확인합니다.
4. 일반 계정을 차단하고 로그인이 제한되는지 확인한 후 해제합니다.

로컬 Flask 테스트에서 두 계정이 같은 글을 보는지, 다른 계정의 글 삭제가 차단되는지, 중복 신고가 거부되는지 확인했습니다. 관리자 신고 검색·숨기기, 차단·해제, 연습 데이터 생성·정리도 확인했습니다.

## Render

- Root Directory는 week7입니다.
- Build Command는 pip install -r requirements.txt 입니다.
- Start Command는 아래와 같습니다.

      flask --app app init-db && flask --app app ensure-admin && gunicorn app:app --bind 0.0.0.0:$PORT

- APP_HTTPS는 1로 설정합니다. SECRET_KEY와 관리자 아이디 및 비밀번호는 Render 환경 변수에 입력합니다.
- Health Check Path는 /health 입니다. 재배포 후에도 데이터를 보관하는 환경에서는 BOARD_DB를 영구 디스크 내부 경로로 설정합니다.
- 제출란에 저장소 주소, 실제 Render 주소, 관리 화면 진입 방법, 제출용 관리자 계정을 적습니다.

## AI 활용

Codex로 SQLite 구조와 Flask 경로, 화면과 문서를 작성했습니다.
