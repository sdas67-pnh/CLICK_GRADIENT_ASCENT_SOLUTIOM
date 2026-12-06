FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*

# pallets/click at the pinned base commit (8.5.1); all existing tests pass here.
RUN git clone https://github.com/pallets/click.git /app \
    && git -C /app checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git -C /app config user.email "task@example.invalid" \
    && git -C /app config user.name "task"

WORKDIR /app

RUN pip install --no-cache-dir -e . pytest==8.4.1

ENV PYTHONHASHSEED=0 \
    PYTHONDONTWRITEBYTECODE=1
