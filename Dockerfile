FROM python:3.11.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

# The build context is allowlisted in .dockerignore. Offline checks need only
# these standard-library sources; AndroidWorld is deliberately absent.
COPY --chown=10001:10001 pyproject.toml project_io.py ./
COPY --chown=10001:10001 agent/ ./agent/
COPY --chown=10001:10001 tests/ ./tests/

RUN mkdir -p /workspace/tests/.tmp && chown -R 10001:10001 /workspace
USER 10001:10001

CMD ["python", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
