# Pinned by digest so every rebuild uses the same base image.
FROM python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace/src

WORKDIR /workspace

# Offline checks need only the standard-library sources; AndroidWorld is
# deliberately absent (live runs use the pinned Linux environment).
COPY --chown=10001:10001 pyproject.toml README.md .env.example ./
COPY --chown=10001:10001 src/ ./src/
COPY --chown=10001:10001 scripts/ ./scripts/
COPY --chown=10001:10001 tests/ ./tests/

RUN mkdir -p /workspace/tests/.tmp && chown -R 10001:10001 /workspace
USER 10001:10001

CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
