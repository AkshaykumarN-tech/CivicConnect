FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr tesseract-ocr-tam tesseract-ocr-hin tesseract-ocr-tel && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
COPY ml/requirements.txt ml/core.txt ml/
ARG ML=0
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$ML" = 1 ] || [ "$ML" = core ] || [ "$ML" = voice ]; then \
      pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch>=2.6,<3' && \
      pip install --no-cache-dir -r ml/core.txt ; fi
RUN if [ "$ML" = 1 ] || [ "$ML" = voice ]; then \
      apt-get update && apt-get install -y --no-install-recommends espeak-ng fonts-dejavu-core && rm -rf /var/lib/apt/lists/* ; fi
# Whisper declares Triton for all Linux x86_64 installs. Our CPU worker never
# uses its CUDA kernels. Keep this list aligned with the pinned Whisper release.
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$ML" = 1 ] || [ "$ML" = voice ]; then \
      export PIP_DEFAULT_TIMEOUT=180 PIP_RETRIES=8 && \
      python -m pip install more-itertools numba numpy tiktoken torch tqdm && \
      python -m pip install --no-deps openai-whisper==20250625 && \
      python -c "import whisper; assert 'base' in whisper.available_models()" ; fi
RUN if [ "$ML" = 1 ]; then pip install --timeout 180 --retries 8 --no-cache-dir -c ml/core.txt IndicTransToolkit ; fi
COPY backend backend
RUN useradd -m civic && mkdir /app/private /app/gemini && chown civic /app/private /app/gemini && chmod 700 /app/gemini
USER civic
ENTRYPOINT ["python","backend/manage.py"]
