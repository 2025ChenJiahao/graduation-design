# Syntax uses ordinary Dockerfile commands; build context is allowlisted.
FROM node:24-bookworm-slim AS web-build
WORKDIR /build
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/index.html web/tsconfig.json web/vite.config.ts ./
COPY web/src ./src
COPY web/public ./public
RUN npm run build

FROM python:3.12-slim-trixie AS app
ARG WITH_YOLO=0
ARG WITH_BLENDER=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1 \
    ARTERYLAB_MODE=production ARTERYLAB_RUNTIME=/var/lib/arterylab \
    ARTERYLAB_WEIGHTS=/models ARTERYLAB_SEED_DEMO=0 \
    ARTERYLAB_ENABLE_CUSTOM_PROVIDER=0 YOLO_OFFLINE=true \
    YOLO_CONFIG_DIR=/var/lib/arterylab/ultralytics HOME=/var/lib/arterylab TMPDIR=/var/lib/arterylab/tmp \
    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 \
    CUDA_VISIBLE_DEVICES=""
WORKDIR /app
RUN set -eux; apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates libgomp1; \
    if [ "$WITH_YOLO" = 1 ]; then apt-get install -y --no-install-recommends libgl1 libglib2.0-0t64; fi; \
    if [ "$WITH_BLENDER" = 1 ]; then apt-get install -y --no-install-recommends blender; fi; \
    rm -rf /var/lib/apt/lists/*
COPY deploy/requirements-runtime.txt /tmp/requirements-runtime.txt
RUN pip install --no-cache-dir -r /tmp/requirements-runtime.txt && \
    if [ "$WITH_YOLO" = 1 ]; then \
      pip install --no-cache-dir -c /tmp/requirements-runtime.txt \
        'https://download-r2.pytorch.org/whl/cpu/torch-2.16.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl#sha256=3fbb45061f100b1ecc181ae0f4cae84f485569b51b59d069dff1127e2afb199e' \
        'https://download-r2.pytorch.org/whl/cpu/torchvision-0.29.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl#sha256=ef220d4b21878c58947851beb7337382897159105f012f0c9c07bf7e84174d7e' \
        ultralytics==8.4.266 && \
      python -c "import torch; assert torch.version.cuda is None, 'Expected CPU-only wheels'"; \
    fi && pip check
RUN groupadd -g 10001 arterylab && useradd -u 10001 -g 10001 -M -s /usr/sbin/nologin arterylab && \
    install -d -o 10001 -g 10001 -m 0700 /var/lib/arterylab && install -d -m 0755 /models
COPY backend/*.py ./backend/
COPY imaging/*.py ./imaging/
COPY research/__init__.py research/inference.py ./research/
COPY art/case_model.py ./art/case_model.py
COPY --from=web-build /build/dist ./web/dist
COPY deploy/entrypoint.sh /app/entrypoint.sh
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod 0755 /app/entrypoint.sh
USER 10001:10001
EXPOSE 8765
ENTRYPOINT ["/app/entrypoint.sh"]
