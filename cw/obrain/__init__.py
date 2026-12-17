"""Órbita Brain (P10.1): conversa master por projeto + base de conhecimento externa (ex.: Adapt Brain).

Módulos puros (sem dependência de claude_web.py): kb, store, context, prompts_ids, git, engine, service.
Conversas ficam no SQLite local (DATA_DIR/orbita_brain); conhecimento sincronizado fica na base externa (Git).
"""
