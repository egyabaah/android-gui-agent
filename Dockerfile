# Pinned by digest so every rebuild uses the same base image.
FROM python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace/src

WORKDIR /workspace

# The Anthropic SDK, hash-pinned from uv.lock (regenerate: see requirements/docker.txt).
# AndroidWorld is deliberately absent: live runs use the pinned Linux environment.
COPY requirements/docker.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY --chown=10001:10001 pyproject.toml README.md .env.example ./
COPY --chown=10001:10001 src/ ./src/
# .dockerignore admits only scripts/episode_pages.py: its tests (tests/test_episode_pages.py) run here.
COPY --chown=10001:10001 scripts/ ./scripts/
COPY --chown=10001:10001 tests/ ./tests/

RUN mkdir -p /workspace/tests/.tmp && chown -R 10001:10001 /workspace
USER 10001:10001

CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
