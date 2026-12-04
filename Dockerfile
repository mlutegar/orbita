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

# P60 · Ferramentas de desenvolvimento NA IMAGEM (o usuário do container não é
# root e não há sudo: o que faltar tem de entrar aqui, no build).
# git, ssh, gh (repositorio oficial cli.github.com), curl, wget, unzip, jq,
# ripgrep, build-essential, python3-venv.
# Node 24 (LTS; o 20 saiu de suporte em 04/2026) + Claude CLI (`claude /login`, sessões).
ARG NODE_MAJOR=24
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg git openssh-client wget unzip jq ripgrep \
        build-essential python3-venv \
    && mkdir -p -m 755 /etc/apt/keyrings \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
        -o /etc/apt/keyrings/githubcli-archive-keyring.gpg \
    && chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
        > /etc/apt/sources.list.d/github-cli.list \
    && curl -fsSL https://deb.nodesource.com/setup_${NODE_MAJOR}.x | bash - \
    && apt-get update \
    && apt-get install -y --no-install-recommends gh nodejs \
    && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} \
    && apt-get clean && rm -rf /var/lib/apt/lists/* /root/.npm /tmp/*

# known_hosts do github.com (global, não depende do volume do ~/.ssh). As chaves
# vêm do ssh-keyscan e só são aceitas se baterem com as impressões digitais
# publicadas pelo GitHub (docs.github.com > "GitHub's SSH key fingerprints");
# se não baterem, o build falha.
RUN ssh-keyscan -t ed25519,rsa,ecdsa github.com > /tmp/gh_hosts 2>/dev/null \
    && ssh-keygen -lf /tmp/gh_hosts | awk '{print $2}' | sort > /tmp/got \
    && printf '%s\n' \
        'SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU' \
        'SHA256:p2QAMXNIC1TJYWeIOttrVc98/R1BUFWu3/LiyKgUfQM' \
        'SHA256:uNiVztksCsDhcc0u9e8BujQXVUpKZIDTMczCvj3tD2s' | sort > /tmp/want \
    && diff /tmp/got /tmp/want \
    && install -m 644 /tmp/gh_hosts /etc/ssh/ssh_known_hosts \
    && rm -f /tmp/gh_hosts /tmp/got /tmp/want

# Dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Usuário não-root (uid 1000). /root/plataforma é o caminho dos projetos usado
# nas sessões do kvm2: precisa existir no MESMO caminho absoluto para o resume
# das sessões funcionar; /root fica atravessável (711) para o usuário não-root.
# P60: ~/.ssh, ~/.config/gh e ~/.config/git existem aqui (dono orbita) e são
# montados como volumes pelo docker-compose.yml.
# P62: /home/orbita/projetos é o volume onde "Nova pasta" e "Clonar do Git" criam
# projetos. O resto de /home/orbita é da imagem e some a cada rebuild.
RUN useradd -m -u 1000 -s /bin/bash orbita \
    && mkdir -p /app/data /home/orbita/.claude /root/plataforma \
        /home/orbita/.ssh /home/orbita/.config/gh /home/orbita/.config/git /home/orbita/.codex /home/orbita/projetos \
    && chmod 700 /home/orbita/.ssh \
    && chmod 711 /root \
    && chown -R orbita:orbita /app /home/orbita /root/plataforma

# Código-fonte do backend
COPY --chown=orbita:orbita . .

# Frontend buildado (sobrescreve qualquer static/ que veio no COPY anterior)
COPY --from=frontend-builder --chown=orbita:orbita /app/static ./static

# GIT_CONFIG_GLOBAL: o "~/.gitconfig" global fica em ~/.config/git/config (volume).
# ORBITA_TOOLS_HINT: liga a instrução "ferramenta faltando = entra na imagem (P60)".
ENV PYTHONUNBUFFERED=1 \
    HOME=/home/orbita \
    CLAUDE_CONFIG_DIR=/home/orbita/.claude \
    GIT_CONFIG_GLOBAL=/home/orbita/.config/git/config \
    ORBITA_TOOLS_HINT=1
USER orbita
EXPOSE 8765

CMD ["python", "claude_web.py"]
