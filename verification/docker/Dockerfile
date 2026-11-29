FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m pip install --no-cache-dir pytest==9.1.1 urllib3==2.5.0 certifi==2025.1.31 idna==3.10 charset-normalizer==3.4.2
USER 65534:65534
WORKDIR /workspace
