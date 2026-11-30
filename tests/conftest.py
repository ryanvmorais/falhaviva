"""
Barreira da suíte: nenhum teste fala com a rede nem espera de verdade.

Vale para todo teste, sem precisar pedir. Um teste que precise de rede ou de espera recebe um falso
por parâmetro.
"""

import socket
import time
from typing import NoReturn

import pytest

# ---------------------------------------------------------------------------
# Barreira
# ---------------------------------------------------------------------------


def _barrar_rede(*_: object, **__: object) -> NoReturn:
    """
    Falha o teste que tenta abrir uma conexão ou resolver um nome.

    Args:
        *_ (object): Os argumentos da chamada, sem uso.
        **__ (object): Os argumentos nomeados da chamada, sem uso.
    """
    pytest.fail("o teste tentou usar a rede")


def _barrar_espera(*_: object, **__: object) -> NoReturn:
    """
    Falha o teste que tenta esperar de verdade.

    Args:
        *_ (object): Os argumentos da chamada, sem uso.
        **__ (object): Os argumentos nomeados da chamada, sem uso.
    """
    pytest.fail("o teste tentou esperar de verdade")


@pytest.fixture(autouse=True)
def barreira(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Troca as saídas para a rede e a espera por funções que falham o teste.

    O ``pytest.fail`` levanta uma exceção que não herda de ``Exception``: um ``except Exception`` ou
    ``except OSError`` do código testado não a engole.

    Args:
        monkeypatch (pytest.MonkeyPatch): Desfaz as trocas no fim do teste.
    """
    monkeypatch.setattr(socket.socket, "connect", _barrar_rede)
    monkeypatch.setattr(socket.socket, "connect_ex", _barrar_rede)
    monkeypatch.setattr(socket, "create_connection", _barrar_rede)
    monkeypatch.setattr(socket, "getaddrinfo", _barrar_rede)
    monkeypatch.setattr(time, "sleep", _barrar_espera)
