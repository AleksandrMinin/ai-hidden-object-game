FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HF_HOME=/app/models/huggingface

WORKDIR /app
ARG SAM2_COMMIT=2b90b9f5ceec907a1c18123530e92e794ad901a4

RUN apt-get update \
  && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-ml.txt ./
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
  && pip install --no-cache-dir -r requirements-ml.txt \
  && SAM2_BUILD_CUDA=0 pip install --no-cache-dir --no-build-isolation \
    "sam-2 @ git+https://github.com/facebookresearch/sam2.git@${SAM2_COMMIT}"

COPY app ./app
COPY storage ./storage
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
