"""
Testes da barreira do ``conftest.py``: cada saída barrada falha o teste que a usa.

Isolamento: os endereços são da própria máquina ou reservados para documentação, e a espera é de
zero segundo. Sem a barreira, cada chamada termina sozinha, na hora e sem sair da máquina.
"""

import socket
import time
import urllib.request

import pytest

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Porta 9 (discard) da própria máquina: sem a barreira, a conexão é recusada na hora.
_LOCAL = ("127.0.0.1", 9)

_FALHA_DE_REDE = "o teste tentou usar a rede"


# ---------------------------------------------------------------------------
# Rede
# ---------------------------------------------------------------------------


def test_barra_o_connect() -> None:
    with (
        socket.socket() as conexao,
        pytest.raises(pytest.fail.Exception, match=f"^{_FALHA_DE_REDE}$"),
    ):
        conexao.connect(_LOCAL)


def test_barra_o_connect_ex() -> None:
    with (
        socket.socket() as conexao,
        pytest.raises(pytest.fail.Exception, match=f"^{_FALHA_DE_REDE}$"),
    ):
        conexao.connect_ex(_LOCAL)


def test_barra_o_create_connection() -> None:
    with pytest.raises(pytest.fail.Exception, match=f"^{_FALHA_DE_REDE}$") as falha:
        socket.create_connection(_LOCAL)
    # A chamada parou na entrada, e não no getaddrinfo que ela faria em seguida.
    assert [quadro.name for quadro in falha.traceback][1] == "_barrar_rede"


def test_barra_a_resolucao_de_nome() -> None:
    with pytest.raises(pytest.fail.Exception, match=f"^{_FALHA_DE_REDE}$"):
        socket.getaddrinfo("127.0.0.1", 9)


def test_o_urllib_nao_engole_a_barreira() -> None:
    """O urllib troca OSError por URLError; a falha da barreira precisa chegar inteira."""
    abridor = urllib.request.OpenerDirector()
    abridor.add_handler(urllib.request.HTTPSHandler())
    with pytest.raises(pytest.fail.Exception, match=f"^{_FALHA_DE_REDE}$"):
        abridor.open("https://127.0.0.1:9/")


# ---------------------------------------------------------------------------
# Espera
# ---------------------------------------------------------------------------


def test_barra_a_espera() -> None:
    with pytest.raises(pytest.fail.Exception, match=r"^o teste tentou esperar de verdade$"):
        time.sleep(0)
