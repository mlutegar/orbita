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

# Versão do Claude CLI fixada (a mesma que rodava no kvm2 em produção).
# Para atualizar: docker compose build --build-arg CLAUDE_CODE_VERSION=<versão> ou "latest".
ARG CLAUDE_CODE_VERSION=2.1.270

# Node.js 20 + Claude CLI (necessário para `claude /login` e sessões)
RUN apt-get update && apt-get install -y curl ca-certificates --no-install-recommends \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs --no-install-recommends \
    && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Usuário não-root (uid 1000). /root/plataforma é o caminho dos projetos usado
# nas sessões do kvm2: precisa existir no MESMO caminho absoluto para o resume
# das sessões funcionar; /root fica atravessável (711) para o usuário não-root.
RUN useradd -m -u 1000 -s /bin/bash orbita \
    && mkdir -p /app/data /home/orbita/.claude /root/plataforma \
    && chmod 711 /root \
    && chown -R orbita:orbita /app /home/orbita /root/plataforma

# Código-fonte do backend
COPY --chown=orbita:orbita . .

# Frontend buildado (sobrescreve qualquer static/ que veio no COPY anterior)
COPY --from=frontend-builder --chown=orbita:orbita /app/static ./static

ENV PYTHONUNBUFFERED=1 \
    HOME=/home/orbita \
    CLAUDE_CONFIG_DIR=/home/orbita/.claude
USER orbita
EXPOSE 8765

CMD ["python", "claude_web.py"]
