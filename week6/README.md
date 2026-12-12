# 6주차 · 게스트 안내 실험실

스터디 공간을 처음 방문하는 사람에게 보여 줄 사진과 영어 안내 음성을 처리합니다.

[강의 안내](https://cg.catholic.ac.kr/~mgchoi/WP/weeks/week06/)

## 사진 처리

Python 3.12 환경에서 week6 폴더로 이동합니다.

    python -m pip install -r requirements.txt
    python -m flask --app app run

브라우저에서 http://127.0.0.1:5000/ 을 엽니다. JPEG 또는 PNG를 올려 흑백, 가우시안 흐림, 윤곽선을 비교합니다. 일반 form으로 결과 PNG를 열거나 fetch로 현재 화면에서 원본과 결과를 비교할 수 있습니다. 서버가 이미지 변환과 인코딩을 수행하고 계산 시간, 서버 처리 시간, 결과 크기를 응답 헤더로 보냅니다. 브라우저는 요청부터 결과 수신까지 걸린 시간도 표시합니다. 긴 변이 1600px을 넘으면 먼저 축소합니다.

같은 이미지를 커널 3, 15, 31로 반복해 보고, 계산 시간과 왕복 시간을 따로 기록합니다. 큰 이미지에서도 다시 실행해 디코딩·전송의 영향을 관찰합니다.

로컬 Flask 테스트 클라이언트에서 1700×24 시험 이미지는 1600×23으로 축소되었습니다. 한 차례 측정에서 커널 3, 15, 31의 계산 시간은 각각 0.06, 0.74, 1.22ms였습니다. 서버 처리 시간은 각각 0.90, 1.51, 2.11ms였습니다. 실험용 입력을 사용한 단일 측정이며 브라우저 왕복 시간은 포함하지 않았습니다.

## Piper 음성

    python -m pip install -r requirements-tts.txt
    $env:ENABLE_TTS = "1"
    python -m flask --app app run

Piper의 en_US-lessac-low.onnx와 en_US-lessac-low.onnx.json을 models 폴더에 둡니다. 경로를 변경할 때는 PIPER_MODEL로 지정합니다. 영어 문장을 입력하거나 안내 예시를 선택하면 WAV가 생성됩니다. 결과에 파형, 생성 시간, 길이와 크기가 표시되며 듣거나 내려받을 수 있습니다. 처음 요청에는 모델 로딩 시간이 포함됩니다.

[Piper 영어 모델 파일](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/low)

로컬 Piper에서 첫 번째 안내 문장으로 2.93초, 91.5KiB WAV를 생성했습니다. 첫 생성에는 약 2502ms가 걸렸습니다.

## Render

[배포된 사진 처리 실험실](https://hujinjun7-wp-week6.onrender.com/)

공개 서비스에 960×600 샘플을 올려 흑백, 흐림, 윤곽선의 결과와 PNG 다운로드 링크를 확인했습니다.

| 처리 | 계산 시간 | 서버 처리 시간 | 브라우저 왕복 |
| --- | ---: | ---: | ---: |
| 흑백 | 1.57 ms | 12.46 ms | 413.8 ms |
| 흐림, 커널 9 | 1.51 ms | 23.28 ms | 638.8 ms |
| 윤곽선 | 1.45 ms | 21.39 ms | 186.1 ms |

각 값은 배포된 서비스에서 한 번 실행한 브라우저 측정 기록입니다.

- Root Directory는 week6입니다.
- Build Command는 pip install -r requirements.txt 입니다.
- Start Command는 gunicorn app:app --bind 0.0.0.0:$PORT --timeout 120 입니다.
- Health Check Path는 /health 입니다.
- Render에서는 이미지 처리를 실행합니다. Piper는 로컬에서 실행합니다.

## AI 활용

Codex로 Flask 경로와 파형 표시, 이미지 처리 화면과 문서를 작성했습니다.
