# ── Stage 1: build do frontend React/Vite ─────────────────────────────────
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
# outDir no vite.config.js aponta para ../static (relativo ao frontend/)
# dentro do container isso resolve para /app/static
RUN npm run build

# ── Stage 2: runtime Python ────────────────────────────────────────────────
FROM python:3.12-slim
WORKDIR /app

# Node.js 20 + Claude CLI (necessário para `claude /login` e sessões)
RUN apt-get update && apt-get install -y curl ca-certificates --no-install-recommends \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs --no-install-recommends \
    && npm install -g @anthropic-ai/claude-code \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código-fonte do backend
COPY . .

# Frontend buildado (sobrescreve qualquer static/ que veio no COPY anterior)
COPY --from=frontend-builder /app/static ./static

ENV PYTHONUNBUFFERED=1
EXPOSE 8765

CMD ["python", "claude_web.py"]
