FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    SUNFIELD_BASE_URL="https://sunfield.dev"

WORKDIR /app

COPY sdk/python /app/sdk/python
COPY mcp /app/mcp

RUN uv venv /opt/venv \
    && VIRTUAL_ENV=/opt/venv uv pip install --no-cache /app/sdk/python /app/mcp \
    && useradd --create-home --shell /usr/sbin/nologin sunfield \
    && chown -R sunfield:sunfield /app /opt/venv

ENV PATH="/opt/venv/bin:$PATH"
USER sunfield

ENTRYPOINT ["sunfield-mcp"]
