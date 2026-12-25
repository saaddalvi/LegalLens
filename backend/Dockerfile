# LegalLens backend, for a Docker host such as Railway (it runs anywhere else Docker does).
#
# The build context is `backend/` with a built Corpus at `data/chroma/`. That is gitignored, so
# a host cannot build this from the repository: `scripts/deploy_image.py` builds it here and
# pushes the image.
# Secrets are never baked in: pass GOOGLE_API_KEY, VOYAGE_API_KEY and WEB_SEARCH_API_KEY at
# run time. No embedding model is installed: the embedder calls an API (ADR 0007).
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies come before the code so a code change reuses this layer. They are read from
# pyproject.toml so they are listed once.
COPY constraints.txt pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
    && pip install -c constraints.txt -r requirements.txt

# The app does not need root.
RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user/app

COPY --chown=user:user src ./src
COPY --chown=user:user fixtures ./fixtures
# Chroma writes next to the store even when only reading, so the user must own it.
COPY --chown=user:user data/chroma ./data/chroma

ENV PYTHONPATH=/home/user/app/src \
    CHROMA_PATH=/home/user/app/data/chroma \
    REQUIRE_CORPUS=1 \
    WARM_START=1

EXPOSE 7860
# --proxy-headers makes the client address the real one behind the host's proxy, which the
# rate limit counts by.
# The port is Railway's PORT, or 7860 where none is given.
CMD ["sh", "-c", "exec uvicorn legallens.main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips '*'"]
