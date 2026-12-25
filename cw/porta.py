"""Posse da porta no Windows: o Orbita nunca divide o 127.0.0.1 com outro programa.

O Windows deixa um programa ouvir em 127.0.0.1:P e outro em 0.0.0.0:P ao mesmo
tempo, e o 127.0.0.1 ganha: a janela do Orbita abria a pagina do outro. Aqui o
Orbita reserva os DOIS enderecos. Se o 127.0.0.1:P ja e' de outro programa, a
janela e as chamadas internas usam outra porta local (celular segue em P), sem
encerrar o programa alheio.
"""
import logging
import os
import socket

log = logging.getLogger("claude_web")
LOOPBACK = "127.0.0.1"


def _ouvindo(port: int) -> bool:
    try:
        with socket.create_connection((LOOPBACK, port), timeout=0.5):
            return True
    except OSError:
        return False


def _abrir(host: str, port: int, exclusivo: bool = False) -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if exclusivo:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind((host, port))
    except OSError:
        s.close()
        raise
    return s


def _reservar_loopback(port: int) -> socket.socket:
    try:
        return _abrir(LOOPBACK, port, exclusivo=True)
    except OSError:
        # sobra de conexoes da instancia anterior (ninguem ouvindo): bind simples
        return _abrir(LOOPBACK, port)


def reservar(port: int, tentativas: int = 50):
    """(sockets, porta_local). Fora do Windows devolve (None, port): o SO ja
    recusa o segundo bind e o uvicorn abre a porta sozinho."""
    if os.name != "nt":
        return None, port
    local = None
    if not _ouvindo(port):
        local, porta_local = _reservar_loopback(port), port
    else:
        for p in range(port + 1, port + 1 + tentativas):
            if _ouvindo(p):
                continue
            try:
                local, porta_local = _abrir(LOOPBACK, p, exclusivo=True), p
                break
            except OSError:
                continue
        if local is None:
            raise OSError(f"porta {port} ocupada em {LOOPBACK} e nenhuma porta local livre")
        log.warning("porta %s ja usada em %s por outro programa - janela usa a porta %s",
                    port, LOOPBACK, porta_local)
    try:
        rede = _abrir("0.0.0.0", port)
    except OSError:
        local.close()
        raise
    return [local, rede], porta_local
