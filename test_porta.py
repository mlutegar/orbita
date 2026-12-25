import os
import socket

import pytest

from cw import lifecycle, porta

pytestmark = pytest.mark.skipif(os.name != "nt", reason="conflito especifico do Windows")


def _livre():
    s = socket.socket(); s.bind(("0.0.0.0", 0)); p = s.getsockname()[1]; s.close()
    return p


def _fechar(socks):
    for s in socks:
        s.close()


def test_porta_livre_reserva_loopback_e_rede():
    p = _livre()
    socks, local = porta.reservar(p)
    try:
        for s in socks:
            s.listen()
        assert local == p
        assert [s.getsockname()[0] for s in socks] == ["127.0.0.1", "0.0.0.0"]
        intruso = socket.socket()
        intruso.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        with pytest.raises(OSError):          # ninguem toma o 127.0.0.1 depois
            intruso.bind(("127.0.0.1", p))
        intruso.close()
    finally:
        _fechar(socks)


def test_loopback_de_outro_programa_muda_so_a_porta_local():
    p = _livre()
    outro = socket.socket(); outro.bind(("127.0.0.1", p)); outro.listen()
    try:
        socks, local = porta.reservar(p)
        try:
            assert local != p
            assert socks[0].getsockname() == ("127.0.0.1", local)
            assert socks[1].getsockname() == ("0.0.0.0", p)
            assert outro.fileno() != -1       # o outro programa segue no ar
        finally:
            _fechar(socks)
    finally:
        outro.close()


def test_trava_guarda_porta_local_para_a_porta_publica(tmp_path):
    lifecycle.write_lock(str(tmp_path), 8766, public=8765)
    assert lifecycle.locked_port(str(tmp_path), 8765) == 8766
    assert lifecycle.locked_port(str(tmp_path), 9000) == 9000   # outra instancia (--port)
    lifecycle.release_lock()
    assert lifecycle.locked_port(str(tmp_path), 8765) == 8765
