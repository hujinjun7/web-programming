import io
import os
import threading
import wave
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from flask import Flask, jsonify, render_template, request, send_file

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
model_lock = threading.Lock()
voice = None


@app.get("/")
def index():
    return render_template("index.html", tts=os.environ.get("ENABLE_TTS") == "1")


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="파일은 5MB 이하로 올려 주세요."), 413


def jpeg_or_png(data):
    return data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))


@app.post("/api/process")
def process():
    started = perf_counter()
    upload = request.files.get("image")
    operation = request.form.get("operation")
    kernel = request.form.get("kernel", 9, type=int)
    if upload is None or operation not in {"gray", "blur", "edge"}:
        return jsonify(error="사진과 처리 방법을 선택해 주세요."), 400
    if operation == "blur" and (kernel not in range(3, 32, 2)):
        return jsonify(error="흐림 강도는 3~31 사이의 홀수입니다."), 400
    data = upload.read()
    if not jpeg_or_png(data):
        return jsonify(error="JPEG 또는 PNG 사진만 사용할 수 있습니다."), 400
    try:
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        image = None
    if image is None:
        return jsonify(error="이미지를 읽을 수 없습니다."), 400
    height, width = image.shape[:2]
    scale = min(1, 1600 / max(height, width))
    if scale < 1:
        image = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                           interpolation=cv2.INTER_AREA)

    computed = perf_counter()
    if operation == "blur":
        result = cv2.GaussianBlur(image, (kernel, kernel), 0)
    else:
        result = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        if operation == "edge":
            result = cv2.Canny(result, 80, 160)
    compute_ms = (perf_counter() - computed) * 1000
    ok, encoded = cv2.imencode(".png", result)
    if not ok:
        return jsonify(error="결과를 저장할 수 없습니다."), 500
    response = send_file(io.BytesIO(encoded.tobytes()), mimetype="image/png")
    response.headers.update({
        "Cache-Control": "no-store",
        "X-Compute-Ms": f"{compute_ms:.2f}",
        "X-Processing-Ms": f"{(perf_counter() - started) * 1000:.2f}",
        "X-Image-Size": f"{result.shape[1]}x{result.shape[0]}",
    })
    return response


@app.post("/api/tts")
def synthesize():
    global voice
    if os.environ.get("ENABLE_TTS") != "1":
        return jsonify(error="음성 합성은 로컬 실습에서 실행합니다."), 503
    payload = request.get_json(silent=True)
    text = payload.get("text", "") if isinstance(payload, dict) else ""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 300:
        return jsonify(error="영어 문장을 1~300자로 입력해 주세요."), 400
    model = Path(os.environ.get("PIPER_MODEL", "models/en_US-lessac-low.onnx"))
    if not model.is_file() or not model.with_suffix(".onnx.json").is_file():
        return jsonify(error="Piper 모델과 설정 파일을 확인해 주세요."), 503
    started = perf_counter()
    output = io.BytesIO()
    try:
        from piper import PiperVoice
        with model_lock:
            if voice is None:
                voice = PiperVoice.load(str(model))
            with wave.open(output, "wb") as wav:
                voice.synthesize_wav(text.strip(), wav)
    except (ImportError, OSError, ValueError, RuntimeError):
        app.logger.exception("Piper voice generation failed")
        return jsonify(error="음성 합성 환경을 확인해 주세요."), 503
    output.seek(0)
    response = send_file(output, mimetype="audio/wav", download_name="guide.wav")
    response.headers["X-Synthesis-Ms"] = f"{(perf_counter() - started) * 1000:.2f}"
    response.headers["Cache-Control"] = "no-store"
    return response
