FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Instala o uv a partir da imagem oficial
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copia os manifestos primeiro para aproveitar o cache de camadas do Docker
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Copia o codigo-fonte, scripts SQL e dados brutos
COPY src/ ./src/
COPY app/ ./app/
COPY assets/ ./assets/
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY sql/ ./sql/
COPY data/raw/ ./data/raw/

CMD ["uv", "run", "--no-project", "python", "-m", "src.carregar"]
