"""
Testes do cliente das fontes e da visita ao site.

Isolamento: o abridor, os tratadores e o ``http.client`` são os de verdade; só a conexão é trocada
pelo servidor falso, e o relógio e a espera, pelo relógio falso.
"""

import ssl
import traceback
from collections.abc import Callable
from http.client import IncompleteRead, RemoteDisconnected
from socket import gaierror
from urllib.request import (
    HTTPDefaultErrorHandler,
    HTTPErrorProcessor,
    HTTPHandler,
    HTTPSHandler,
)

import pytest

from falhaviva.erros import ErroDeColeta
from falhaviva.rede import (
    Cliente,
    ErroDeVisita,
    Visita,
    Visitante,
    VisitaSemTLS,
    montar_abridor,
    montar_abridor_sem_tls,
    visitar_sem_tls,
)
from tests.servidor import Conexao, Passo, Relogio, Servidor, resposta

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Reconhecível e sem caractere que mude ao ser codificado: num vazamento, sai como está aqui.
_TOKEN = "TokenDeTeste0123456789"  # noqa: S105 - inventado

_CVE = "CVE-2026-10001"

# O teto de cada fonte e o da visita, em bytes.
_TETO_DO_CATALOGO = 10_000_000
_TETO_DOS_AVISOS = 2_000_000
_TETO_DA_VISITA = 2_000_000

# Quanto da resposta o http.client lê antes de o cliente decidir: uma leitura da conexão.
_UMA_LEITURA = 131_072


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


@pytest.fixture
def relogio() -> Relogio:
    """
    Monta o relógio do cliente.

    Returns:
        Relogio: O relógio falso.
    """
    return Relogio()


@pytest.fixture
def cliente(servidor: Servidor, relogio: Relogio) -> Cliente:
    """
    Monta o cliente, que fala com o servidor falso.

    Args:
        servidor (Servidor): O servidor, pedido aqui para estar no lugar antes do cliente.
        relogio (Relogio): O relógio e a espera do cliente.

    Returns:
        Cliente: O cliente, com o token de teste.
    """
    return Cliente(_TOKEN, relogio=relogio, esperar=relogio.esperar)


@pytest.fixture
def visitante(servidor: Servidor, relogio: Relogio) -> Visitante:
    """
    Monta o visitante, que fala com o servidor falso.

    Args:
        servidor (Servidor): O servidor, pedido aqui para estar no lugar antes do visitante.
        relogio (Relogio): O relógio do prazo.

    Returns:
        Visitante: O visitante.
    """
    return Visitante(relogio=relogio)


def _falha(cliente: Cliente) -> str:
    """
    Consulta os avisos e devolve a mensagem da falha.

    Args:
        cliente (Cliente): O cliente.

    Returns:
        str: A mensagem inteira, com a etapa.
    """
    with pytest.raises(ErroDeColeta) as falha:
        cliente.baixar_avisos(_CVE)
    return str(falha.value)


# ---------------------------------------------------------------------------
# Abridor
# ---------------------------------------------------------------------------


def test_o_abridor_so_tem_o_https_e_os_erros() -> None:
    tratadores = montar_abridor().handlers  # type: ignore[attr-defined]  # fora do typeshed
    assert {type(tratador) for tratador in tratadores} == {
        HTTPSHandler,
        HTTPErrorProcessor,
        HTTPDefaultErrorHandler,
    }


def test_o_abridor_confere_o_certificado_e_o_nome() -> None:
    (https,) = [
        tratador
        for tratador in montar_abridor().handlers  # type: ignore[attr-defined]  # fora do typeshed
        if isinstance(tratador, HTTPSHandler)
    ]
    contexto: ssl.SSLContext = https._context  # type: ignore[attr-defined]  # fora do typeshed
    assert contexto.verify_mode is ssl.CERT_REQUIRED
    assert contexto.check_hostname is True


def test_o_abridor_so_abre_o_https() -> None:
    """O tratador de HTTPS não traz nenhum outro protocolo junto."""
    protocolos = montar_abridor().handle_open  # type: ignore[attr-defined]  # fora do typeshed
    assert set(protocolos) == {"https"}


def test_o_abridor_sem_tls_so_tem_o_http_e_os_erros() -> None:
    abridor = montar_abridor_sem_tls()
    tratadores = abridor.handlers  # type: ignore[attr-defined]  # fora do typeshed
    assert {type(tratador) for tratador in tratadores} == {
        HTTPHandler,
        HTTPErrorProcessor,
        HTTPDefaultErrorHandler,
    }
    protocolos = abridor.handle_open  # type: ignore[attr-defined]  # fora do typeshed
    assert set(protocolos) == {"http"}


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------


def test_o_pedido_do_catalogo(cliente: Cliente, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(b"catalogo"))
    assert cliente.baixar_catalogo() == b"catalogo"
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.porta, pedido.limite) == ("api.github.com", 443, 10.0)
    assert pedido.linha == (
        "GET /repos/cisagov/kev-data/contents/known_exploited_vulnerabilities.json?ref=develop"
        " HTTP/1.1"
    )
    assert pedido.cabecalhos == {
        "host": "api.github.com",
        "authorization": f"Bearer {_TOKEN}",
        "accept": "application/vnd.github.raw+json",
        "x-github-api-version": "2026-03-10",
        "user-agent": "falhaviva",
        "accept-encoding": "identity",
        "connection": "close",
    }


def test_o_pedido_dos_avisos(cliente: Cliente, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(b"avisos"))
    assert cliente.baixar_avisos(_CVE) == b"avisos"
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.porta, pedido.limite) == ("api.github.com", 443, 10.0)
    assert pedido.linha == (
        "GET /advisories?cve_id=CVE-2026-10001&type=reviewed&per_page=100 HTTP/1.1"
    )
    assert pedido.cabecalhos == {
        "host": "api.github.com",
        "authorization": f"Bearer {_TOKEN}",
        "accept": "application/vnd.github+json",
        "x-github-api-version": "2026-03-10",
        "user-agent": "falhaviva",
        "accept-encoding": "identity",
        "connection": "close",
    }


@pytest.mark.parametrize("cve", ["", "CVE-2026-1", f"{_CVE}&type=unreviewed", f"{_CVE}\n"])
def test_a_cve_fora_da_forma_nao_vira_pedido(
    cve: str, cliente: Cliente, servidor: Servidor
) -> None:
    with pytest.raises(ValueError, match=r"^a consulta pede um identificador CVE$"):
        cliente.baixar_avisos(cve)
    assert servidor.pedidos == []


def test_o_proxy_do_ambiente_e_ignorado(
    servidor: Servidor, relogio: Relogio, monkeypatch: pytest.MonkeyPatch
) -> None:
    for variavel in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(variavel, "http://proxy.example:3128")
    servidor.roteirizar(resposta())
    Cliente(_TOKEN, relogio=relogio, esperar=relogio.esperar).baixar_avisos(_CVE)
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.linha.split()[0]) == ("api.github.com", "GET")


# ---------------------------------------------------------------------------
# Respostas que não adianta repetir
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status", [201, 204, 206, 301, 302, 303, 304, 307, 308, 400, 401, 403, 404, 422, 499, 600]
)
def test_a_resposta_que_nao_adianta_repetir(
    status: int, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    # O Location é de um endereço que o servidor falso atenderia, se fosse seguido.
    servidor.repetir(resposta(status=status, Location="https://api.github.com/outro"))
    assert _falha(cliente) == f"avisos do GHSA: {_CVE}: a resposta foi {status}"
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


@pytest.mark.parametrize("status", [400, 401, 404, 422])
def test_so_o_403_e_o_429_leem_a_espera_e_a_cota(
    status: int, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    """A espera pedida e a cota esgotada, que mudam o 403 e o 429, não mudam outra resposta."""
    servidor.repetir(resposta(status=status, Retry_After="1", X_RateLimit_Remaining="0"))
    assert _falha(cliente) == f"avisos do GHSA: {_CVE}: a resposta foi {status}"
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


def test_a_falha_do_catalogo_diz_a_etapa(cliente: Cliente, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(status=404))
    with pytest.raises(ErroDeColeta, match=r"^catálogo KEV: a resposta foi 404$"):
        cliente.baixar_catalogo()


@pytest.mark.parametrize("status", [403, 429])
def test_a_cota_esgotada_falha_na_hora(
    status: int, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(resposta(status=status, X_RateLimit_Remaining="0"))
    assert _falha(cliente) == (
        f"avisos do GHSA: {_CVE}: a resposta foi {status}, com a cota da API esgotada"
    )
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


@pytest.mark.parametrize("status", [403, 429])
@pytest.mark.parametrize(
    "pedida", ["61", "3600", "-1", "1.5", "1e1", "", "Mon, 30 Nov 2026 12:00:00 GMT", "9" * 5000]
)
def test_a_espera_pedida_longa_ou_ilegivel_falha_na_hora(
    pedida: str, status: int, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(resposta(status=status, Retry_After=pedida))
    assert _falha(cliente) == (
        f"avisos do GHSA: {_CVE}: a resposta foi {status}, "
        "com uma espera que não é de até 60 segundos"
    )
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


def test_o_certificado_recusado_falha_na_hora(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(ssl.SSLCertVerificationError(1, "certificado vencido"))
    assert _falha(cliente) == (
        f"avisos do GHSA: {_CVE}: o certificado do servidor não passou na conferência"
    )
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


@pytest.mark.parametrize(
    "bytes_recebidos",
    [
        pytest.param(b"isto nao e HTTP\r\n\r\n", id="linha"),
        pytest.param(b"HTTP/1.1 200 OK\r\nA: " + b"a" * 70_000 + b"\r\n\r\n", id="cabecalho-longo"),
        pytest.param(b"HTTP/1.1 200 OK\r\n" + b"A: a\r\n" * 101 + b"\r\n", id="muitos-cabecalhos"),
    ],
)
def test_a_resposta_fora_do_http_falha_na_hora(
    bytes_recebidos: bytes, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(bytes_recebidos)
    assert _falha(cliente) == f"avisos do GHSA: {_CVE}: a resposta não segue o HTTP"
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


# ---------------------------------------------------------------------------
# Novas tentativas
# ---------------------------------------------------------------------------


# Cada falha passageira de espera crescente, com a mensagem da última tentativa.
_PASSAGEIRAS = [
    pytest.param([resposta(status=500)], "a resposta foi 500", id="500"),
    pytest.param([resposta(status=503, Retry_After="1")], "a resposta foi 503", id="503"),
    pytest.param([resposta(status=599)], "a resposta foi 599", id="599"),
    pytest.param(TimeoutError("tempo"), "o tempo esgotou", id="tempo-na-conexao"),
    pytest.param([TimeoutError("tempo")], "o tempo esgotou", id="tempo-na-resposta"),
    pytest.param(
        [resposta(b"[", declarado=2), TimeoutError("tempo")],
        "o tempo esgotou",
        id="tempo-no-corpo",
    ),
    pytest.param(gaierror(11001, "nome"), "a conexão foi interrompida", id="nome"),
    pytest.param(ConnectionRefusedError("não"), "a conexão foi interrompida", id="recusada"),
    pytest.param(ssl.SSLEOFError(8, "fim"), "a conexão foi interrompida", id="tls"),
    pytest.param([], "a conexão foi interrompida", id="fechada-sem-resposta"),
    pytest.param(
        [RemoteDisconnected("fim")], "a conexão foi interrompida", id="cortada-na-resposta"
    ),
    pytest.param(
        [resposta(b"[", declarado=2), ConnectionResetError("corte")],
        "a conexão foi interrompida",
        id="cortada-no-corpo",
    ),
    pytest.param(
        [resposta(b"[", declarado=2)], "a conexão foi interrompida", id="menor-que-o-declarado"
    ),
    pytest.param(
        [b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n9\r\n[]"],
        "a conexão foi interrompida",
        id="pedaco-incompleto",
    ),
]


@pytest.mark.parametrize(("conexao", "mensagem"), _PASSAGEIRAS)
def test_a_falha_passageira_para_na_quarta_tentativa(
    conexao: Conexao, mensagem: str, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(conexao)
    assert _falha(cliente) == (f"avisos do GHSA: {_CVE}: {mensagem} na última das 4 tentativas")
    assert len(servidor.pedidos) == 4
    assert relogio.esperas == [2.0, 4.0, 8.0]


@pytest.mark.parametrize(("conexao", "mensagem"), _PASSAGEIRAS)
def test_a_falha_passageira_se_resolve_na_segunda_tentativa(
    conexao: Conexao, mensagem: str, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    del mensagem
    servidor.roteirizar(conexao, resposta(b"corpo"))
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert len(servidor.pedidos) == 2
    assert relogio.esperas == [2.0]


def test_a_quarta_tentativa_ainda_serve(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    ruim = resposta(status=502)
    servidor.roteirizar(ruim, ruim, ruim, resposta(b"corpo"))
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert relogio.esperas == [2.0, 4.0, 8.0]


def test_a_falha_definitiva_encerra_as_tentativas(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(resposta(status=502), resposta(status=404), resposta(b"corpo"))
    assert _falha(cliente) == f"avisos do GHSA: {_CVE}: a resposta foi 404"
    assert len(servidor.pedidos) == 2
    assert relogio.esperas == [2.0]


def test_a_falha_definitiva_na_quarta_tentativa(cliente: Cliente, servidor: Servidor) -> None:
    ruim = resposta(status=502)
    servidor.roteirizar(ruim, ruim, ruim, resposta(status=404))
    assert _falha(cliente) == f"avisos do GHSA: {_CVE}: a resposta foi 404"


@pytest.mark.parametrize("status", [403, 429])
@pytest.mark.parametrize(("pedida", "espera"), [("0", 0.0), ("1", 1.0), ("007", 7.0), ("60", 60.0)])
def test_a_espera_pedida_e_respeitada(
    pedida: str,
    espera: float,
    status: int,
    cliente: Cliente,
    servidor: Servidor,
    relogio: Relogio,
) -> None:
    # Com a cota zerada, para a espera pedida valer mais que ela.
    servidor.roteirizar(
        resposta(status=status, Retry_After=pedida, X_RateLimit_Remaining="0"), resposta(b"corpo")
    )
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert relogio.esperas == [espera]


@pytest.mark.parametrize(
    "recusa",
    [
        pytest.param(resposta(status=429, X_RateLimit_Remaining="1"), id="com-cota"),
        pytest.param(resposta(status=429), id="sem-dizer-a-cota"),
    ],
)
def test_o_429_sem_espera_pedida_espera_um_minuto(
    recusa: bytes, cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(recusa, resposta(b"corpo"))
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert relogio.esperas == [60.0]


def test_o_429_tambem_para_na_quarta_tentativa(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(resposta(status=429, Retry_After="5"))
    assert _falha(cliente) == (
        f"avisos do GHSA: {_CVE}: a resposta foi 429 na última das 4 tentativas"
    )
    assert relogio.esperas == [5.0, 5.0, 5.0]


# ---------------------------------------------------------------------------
# Teto
# ---------------------------------------------------------------------------


def _sem_tamanho(corpo: bytes) -> bytes:
    """
    Monta uma resposta que não declara o tamanho: ela acaba quando a conexão fecha.

    Args:
        corpo (bytes): O corpo.

    Returns:
        bytes: A resposta.
    """
    return b"HTTP/1.1 200 OK\r\n\r\n" + corpo


def _em_pedacos(corpo: bytes) -> bytes:
    """
    Monta uma resposta em pedaços, num só.

    Args:
        corpo (bytes): O corpo.

    Returns:
        bytes: A resposta.
    """
    cabecalho = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
    return cabecalho + f"{len(corpo):x}\r\n".encode() + corpo + b"\r\n0\r\n\r\n"


_FORMAS = [
    pytest.param(resposta, id="declarado"),
    pytest.param(_sem_tamanho, id="sem-tamanho"),
    pytest.param(_em_pedacos, id="em-pedacos"),
]


@pytest.mark.parametrize("forma", _FORMAS)
def test_os_avisos_no_teto_passam(
    forma: Callable[[bytes], bytes], cliente: Cliente, servidor: Servidor
) -> None:
    corpo = b"a" * _TETO_DOS_AVISOS
    servidor.roteirizar(forma(corpo))
    assert cliente.baixar_avisos(_CVE) == corpo


@pytest.mark.parametrize("forma", _FORMAS)
def test_os_avisos_acima_do_teto_sao_recusados(
    forma: Callable[[bytes], bytes], cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    # O excesso grande mostra que o resto não é lido; um byte já basta para recusar.
    for excesso in (1, _TETO_DOS_AVISOS):
        servidor.roteirizar(forma(b"a" * (_TETO_DOS_AVISOS + excesso)))
        assert _falha(cliente) == (
            f"avisos do GHSA: {_CVE}: a resposta passa de {_TETO_DOS_AVISOS} bytes"
        )
        assert sum(servidor.pedidos[-1].lidos) <= _TETO_DOS_AVISOS + _UMA_LEITURA
    assert len(servidor.pedidos) == 2
    assert relogio.esperas == []


def test_o_tamanho_declarado_acima_do_teto_dispensa_a_leitura(
    cliente: Cliente, servidor: Servidor
) -> None:
    servidor.roteirizar(
        [resposta(b"", declarado=_TETO_DOS_AVISOS + 1), b"a" * (_TETO_DOS_AVISOS + 1)]
    )
    assert _falha(cliente).endswith(f"a resposta passa de {_TETO_DOS_AVISOS} bytes")
    (pedido,) = servidor.pedidos
    # Só os cabeçalhos: o corpo, que estava pronto, ficou na conexão.
    assert pedido.lidos == [len(resposta(b"", declarado=_TETO_DOS_AVISOS + 1))]


def test_o_catalogo_no_teto_passa(cliente: Cliente, servidor: Servidor) -> None:
    corpo = b"a" * _TETO_DO_CATALOGO
    servidor.roteirizar(resposta(corpo))
    assert cliente.baixar_catalogo() == corpo


def test_o_catalogo_acima_do_teto_e_recusado(cliente: Cliente, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(b"a" * (_TETO_DO_CATALOGO + 1)))
    with pytest.raises(
        ErroDeColeta, match=rf"^catálogo KEV: a resposta passa de {_TETO_DO_CATALOGO} bytes$"
    ):
        cliente.baixar_catalogo()


# ---------------------------------------------------------------------------
# Prazo
# ---------------------------------------------------------------------------


def _conta_gotas(relogio: Relogio, segundos: float, status: int = 200) -> list[Passo]:
    """
    Monta uma resposta de três bytes, um por leitura, com o tempo passando antes de cada um.

    Args:
        relogio (Relogio): O relógio que anda.
        segundos (float): Quanto ele anda antes de cada byte.
        status (int, optional): O código da resposta. Padrão: 200.

    Returns:
        list[Passo]: Os passos da conexão.
    """
    passos: list[Passo] = [resposta(b"", status, declarado=3)]
    for _ in range(3):
        passos += [lambda: relogio.andar(segundos), b"a"]
    return passos


def test_a_resposta_que_termina_no_prazo_passa(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(_conta_gotas(relogio, 10.0))
    assert cliente.baixar_avisos(_CVE) == b"aaa"
    assert relogio.esperas == []


def test_a_resposta_que_passa_do_prazo_e_abandonada(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(_conta_gotas(relogio, 15.5), resposta(b"corpo"))
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert relogio.esperas == [2.0]
    # Os cabeçalhos e dois bytes: o terceiro não é pedido depois de o prazo acabar.
    assert servidor.pedidos[0].lidos[1:] == [1, 1]


def test_a_resposta_lenta_em_toda_tentativa_falha(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(*(_conta_gotas(relogio, 15.5) for _ in range(4)))
    assert _falha(cliente) == (
        f"avisos do GHSA: {_CVE}: o tempo esgotou na última das 4 tentativas"
    )


def test_o_prazo_conta_desde_o_pedido(
    cliente: Cliente, servidor: Servidor, relogio: Relogio
) -> None:
    """Os cabeçalhos que demoram gastam o prazo do corpo."""
    demora: list[Passo] = [lambda: relogio.andar(30.5), resposta(b"lenta")]
    servidor.roteirizar(demora, resposta(b"corpo"))
    assert cliente.baixar_avisos(_CVE) == b"corpo"
    assert relogio.esperas == [2.0]


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("", id="vazio"),
        pytest.param(f"{_TOKEN} ", id="espaco"),
        pytest.param(f"{_TOKEN}\n", id="linha"),
        pytest.param(f"{_TOKEN}\r\nX-Outro: 1", id="cabecalho"),
        pytest.param(f"{_TOKEN}\x7f", id="controle"),
        pytest.param(f"{_TOKEN}é", id="acento"),
    ],
)
def test_o_token_que_nao_cabe_num_cabecalho_e_recusado(
    token: str, servidor: Servidor, relogio: Relogio
) -> None:
    with pytest.raises(ErroDeColeta) as falha:
        Cliente(token, relogio=relogio, esperar=relogio.esperar)
    assert str(falha.value) == (
        "preparo: o token está vazio ou tem espaço ou caractere fora do ASCII"
    )
    assert servidor.pedidos == []


def test_o_token_com_todo_caractere_aceito_chega_inteiro(
    servidor: Servidor, relogio: Relogio
) -> None:
    token = "".join(chr(codigo) for codigo in range(0x21, 0x7F))
    servidor.roteirizar(resposta())
    Cliente(token, relogio=relogio, esperar=relogio.esperar).baixar_avisos(_CVE)
    assert servidor.pedidos[0].cabecalhos["authorization"] == f"Bearer {token}"


def test_o_token_nao_aparece_no_repr(cliente: Cliente) -> None:
    for texto in (repr(cliente), str(cliente), f"{cliente}"):
        assert "Cliente" in texto
        assert _TOKEN not in texto


# Um servidor que devolve o token em tudo o que pode: no motivo, nos cabeçalhos e no corpo. E uma
# conexão que falha com ele na mensagem.
_QUE_REPETEM_O_TOKEN = [
    pytest.param(
        [resposta(_TOKEN.encode(), status, motivo=_TOKEN, Location=_TOKEN, Retry_After=_TOKEN)],
        id=str(status),
    )
    for status in (204, 302, 401, 403, 404, 429, 500)
] + [
    pytest.param([f"{_TOKEN}\r\n\r\n".encode()], id="fora-do-http"),
    pytest.param([resposta(_TOKEN.encode(), declarado=99)], id="cortada"),
    pytest.param([resposta(_TOKEN.encode(), declarado=99_999_999)], id="grande"),
    pytest.param(TimeoutError(_TOKEN), id="tempo"),
    pytest.param([IncompleteRead(_TOKEN.encode())], id="incompleta"),
    pytest.param(ConnectionResetError(_TOKEN), id="corte"),
    pytest.param(ssl.SSLCertVerificationError(1, _TOKEN), id="certificado"),
]


@pytest.mark.parametrize("conexao", _QUE_REPETEM_O_TOKEN)
def test_o_token_nao_aparece_na_falha(
    conexao: Conexao, cliente: Cliente, servidor: Servidor
) -> None:
    servidor.repetir(conexao)
    with pytest.raises(ErroDeColeta) as falha:
        cliente.baixar_avisos(_CVE)
    erro = falha.value
    assert str(erro).startswith(f"avisos do GHSA: {_CVE}: ")
    for texto in (str(erro), repr(erro), erro.mensagem, "".join(traceback.format_exception(erro))):
        assert _TOKEN not in texto
    # Nem encadeada e escondida: quem grava a exceção inteira a veria.
    assert erro.__cause__ is None
    assert erro.__context__ is None
    # O controle: o token chegou ao servidor, quando a conexão se abriu.
    if not isinstance(conexao, Exception):
        assert servidor.pedidos[0].cabecalhos["authorization"] == f"Bearer {_TOKEN}"


# ---------------------------------------------------------------------------
# Visita: pedido
# ---------------------------------------------------------------------------


# O que a visita manda, e nada mais.
_CABECALHOS_DA_VISITA = {
    "host": "falhaviva.ryanmorais.com.br",
    "user-agent": "falhaviva",
    "accept-encoding": "identity",
    "connection": "close",
}

# As duas formas de visitar, para o que vale em ambas.
type _Visitar = Callable[[str], Visita | VisitaSemTLS]


@pytest.fixture(params=["com-tls", "sem-tls"])
def visitar(request: pytest.FixtureRequest, visitante: Visitante) -> _Visitar:
    """
    Dá cada forma de visitar o site.

    Args:
        request (pytest.FixtureRequest): Diz qual delas.
        visitante (Visitante): O visitante, com TLS.

    Returns:
        _Visitar: A visita, que recebe o caminho.
    """
    return visitante.visitar if request.param == "com-tls" else visitar_sem_tls


def test_o_pedido_da_visita(visitante: Visitante, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(b"pagina"))
    visitante.visitar("/falhas/")
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.porta, pedido.limite, pedido.tls) == (
        "falhaviva.ryanmorais.com.br",
        443,
        10.0,
        True,
    )
    assert pedido.linha == "GET /falhas/ HTTP/1.1"
    assert pedido.cabecalhos == _CABECALHOS_DA_VISITA


def test_o_pedido_da_visita_sem_tls(servidor: Servidor) -> None:
    servidor.roteirizar(resposta(status=301))
    visitar_sem_tls("/falhas/")
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.porta, pedido.limite, pedido.tls) == (
        "falhaviva.ryanmorais.com.br",
        80,
        10.0,
        False,
    )
    assert pedido.linha == "GET /falhas/ HTTP/1.1"
    assert pedido.cabecalhos == _CABECALHOS_DA_VISITA


def test_so_o_cliente_leva_o_token(
    cliente: Cliente, visitante: Visitante, servidor: Servidor
) -> None:
    """O cliente é o controle: no mesmo servidor, o pedido dele leva o token."""
    servidor.repetir(resposta())
    cliente.baixar_catalogo()
    visitante.visitar("/")
    visitar_sem_tls("/")
    assert ["authorization" in pedido.cabecalhos for pedido in servidor.pedidos] == [
        True,
        False,
        False,
    ]
    assert [_TOKEN.encode() in pedido.enviado for pedido in servidor.pedidos] == [
        True,
        False,
        False,
    ]


@pytest.mark.parametrize(
    "caminho",
    [
        "/",
        "/falhas/",
        "/falhas/CVE-2026-10001/",
        "/glossario",
        "/rss.xml",
        "/.well-known/security.txt",
        "/_headers",
        "/estaticos/0123456789abcdef/estilo.css",
    ],
)
def test_o_caminho_do_site_vai_inteiro(caminho: str, visitar: _Visitar, servidor: Servidor) -> None:
    servidor.roteirizar(resposta())
    visitar(caminho)
    assert servidor.pedidos[0].linha == f"GET {caminho} HTTP/1.1"


@pytest.mark.parametrize(
    "caminho",
    [
        pytest.param("", id="vazio"),
        pytest.param("falhas/", id="sem-barra"),
        pytest.param(".exemplo.com/", id="outro-dominio"),
        pytest.param("@exemplo.com/", id="usuario"),
        pytest.param(":8443/", id="porta"),
        pytest.param("//", id="barra-dupla"),
        pytest.param("//exemplo.com/", id="barra-dupla-e-dominio"),
        pytest.param("/falhas//", id="barra-dupla-no-fim"),
        pytest.param("/falhas//x", id="barra-dupla-no-meio"),
        pytest.param("/falhas/?a=1", id="consulta"),
        pytest.param("/falhas/#a", id="ancora"),
        pytest.param("/falhas/%2e", id="codificado"),
        pytest.param("/falhas/ ", id="espaco"),
        pytest.param("/falhas/\n", id="linha"),
        pytest.param("/falhas/\r\nX-Outro: 1", id="cabecalho"),
        pytest.param("/falhas/\x7f", id="controle"),
        pytest.param("/glossário/", id="acento"),
        pytest.param("/falhas\\", id="barra-invertida"),
    ],
)
def test_o_caminho_fora_da_forma_nao_vira_pedido(
    caminho: str, visitar: _Visitar, servidor: Servidor
) -> None:
    with pytest.raises(ValueError, match=r"^a visita pede um caminho do site$"):
        visitar(caminho)
    assert servidor.pedidos == []


def test_o_proxy_do_ambiente_e_ignorado_na_visita(
    visitar: _Visitar, servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> None:
    for variavel in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "ALL_PROXY"):
        monkeypatch.setenv(variavel, "http://proxy.example:3128")
    servidor.roteirizar(resposta())
    visitar("/")
    (pedido,) = servidor.pedidos
    assert (pedido.host, pedido.linha) == ("falhaviva.ryanmorais.com.br", "GET / HTTP/1.1")


# ---------------------------------------------------------------------------
# Visita: resposta
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [200, 201, 206, 301, 307, 308, 403, 404, 429, 500, 503])
def test_a_visita_devolve_a_resposta_com_qualquer_codigo(
    status: int, visitante: Visitante, servidor: Servidor, relogio: Relogio
) -> None:
    # O destino é um que o servidor falso atenderia, e a espera pedida, uma que o cliente aceitaria.
    destino = "https://falhaviva.ryanmorais.com.br/outro/"
    servidor.repetir(resposta(b"corpo", status, Location=destino, Retry_After="1"))
    assert visitante.visitar("/falhas") == Visita(
        status,
        {"content-length": "5", "location": destino, "retry-after": "1"},
        b"corpo",
    )
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


@pytest.mark.parametrize("status", [204, 304])
def test_a_visita_a_uma_resposta_que_nao_tem_corpo(
    status: int, visitante: Visitante, servidor: Servidor
) -> None:
    servidor.roteirizar(f"HTTP/1.1 {status} motivo\r\n\r\n".encode())
    assert visitante.visitar("/") == Visita(status, {}, b"")


@pytest.mark.parametrize("status", [200, 404])
def test_o_corpo_da_visita_chega_em_varias_leituras(
    status: int, visitante: Visitante, servidor: Servidor
) -> None:
    servidor.roteirizar([resposta(b"a", status, declarado=3), b"b", b"c"])
    visita = visitante.visitar("/")
    assert (visita.status, visita.corpo) == (status, b"abc")


def test_o_cabecalho_repetido_vale_por_todos(visitante: Visitante, servidor: Servidor) -> None:
    servidor.roteirizar(
        b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n"
        b"X-Um: a\r\nX-Dois: b\r\nx-um: c\r\nX-UM: d\r\n\r\n"
    )
    assert visitante.visitar("/").cabecalhos == {
        "content-length": "0",
        "x-um": "a, c, d",
        "x-dois": "b",
    }


def test_a_visita_sem_tls_da_o_codigo_e_o_destino(servidor: Servidor) -> None:
    destino = "https://falhaviva.ryanmorais.com.br/falhas/"
    servidor.roteirizar(resposta(status=301, Location=destino))
    assert visitar_sem_tls("/falhas/") == VisitaSemTLS(301, destino)
    assert len(servidor.pedidos) == 1


@pytest.mark.parametrize("status", [200, 308, 404])
def test_a_visita_sem_tls_que_nao_manda_para_lugar_nenhum(status: int, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(status=status))
    assert visitar_sem_tls("/") == VisitaSemTLS(status, None)


@pytest.mark.parametrize("status", [200, 301])
def test_a_visita_sem_tls_nao_le_o_corpo(status: int, servidor: Servidor) -> None:
    cabecalhos = resposta(b"", status, declarado=99_999_999)
    servidor.roteirizar([cabecalhos, b"a" * 99])
    assert visitar_sem_tls("/") == VisitaSemTLS(status, None)
    assert servidor.pedidos[0].lidos == [len(cabecalhos)]


# ---------------------------------------------------------------------------
# Visita: falha
# ---------------------------------------------------------------------------


# O que falha antes do corpo, com a mensagem, nas duas formas de visitar.
_SEM_RESPOSTA = [
    pytest.param(TimeoutError("tempo"), "o tempo esgotou", id="tempo-na-conexao"),
    pytest.param([TimeoutError("tempo")], "o tempo esgotou", id="tempo-na-resposta"),
    pytest.param(gaierror(11001, "nome"), "a conexão foi interrompida", id="nome"),
    pytest.param(ConnectionRefusedError("não"), "a conexão foi interrompida", id="recusada"),
    pytest.param([], "a conexão foi interrompida", id="fechada-sem-resposta"),
    pytest.param([b"isto nao e HTTP\r\n\r\n"], "a resposta não segue o HTTP", id="fora-do-http"),
]


@pytest.mark.parametrize(("conexao", "mensagem"), _SEM_RESPOSTA)
def test_a_visita_sem_resposta_falha_sem_tentar_de_novo(
    conexao: Conexao, mensagem: str, visitar: _Visitar, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.repetir(conexao)
    with pytest.raises(ErroDeVisita, match=rf"^{mensagem}$"):
        visitar("/")
    assert len(servidor.pedidos) == 1
    assert relogio.esperas == []


def test_o_certificado_recusado_na_visita(visitante: Visitante, servidor: Servidor) -> None:
    servidor.repetir(ssl.SSLCertVerificationError(1, "certificado vencido"))
    with pytest.raises(
        ErroDeVisita, match=r"^o certificado do servidor não passou na conferência$"
    ):
        visitante.visitar("/")
    assert len(servidor.pedidos) == 1


# O corpo que não chega inteiro: a resposta começa, com o código do caso, e o resto é este.
_CORPOS_CORTADOS = [
    pytest.param([], "a conexão foi interrompida", id="menor-que-o-declarado"),
    pytest.param([ConnectionResetError("corte")], "a conexão foi interrompida", id="cortado"),
    pytest.param([TimeoutError("tempo")], "o tempo esgotou", id="tempo"),
]


@pytest.mark.parametrize("status", [200, 404])
@pytest.mark.parametrize(("resto", "mensagem"), _CORPOS_CORTADOS)
def test_a_visita_com_o_corpo_cortado_falha(
    resto: list[Passo], mensagem: str, status: int, visitante: Visitante, servidor: Servidor
) -> None:
    servidor.repetir([resposta(b"a", status, declarado=2), *resto])
    with pytest.raises(ErroDeVisita, match=rf"^{mensagem}$"):
        visitante.visitar("/")
    assert len(servidor.pedidos) == 1


@pytest.mark.parametrize("status", [200, 404])
def test_a_visita_com_o_pedaco_incompleto_falha(
    status: int, visitante: Visitante, servidor: Servidor
) -> None:
    servidor.repetir(
        f"HTTP/1.1 {status} motivo\r\nTransfer-Encoding: chunked\r\n\r\n9\r\n[]".encode()
    )
    with pytest.raises(ErroDeVisita, match=r"^a conexão foi interrompida$"):
        visitante.visitar("/")


@pytest.mark.parametrize("status", [200, 404])
def test_a_visita_no_teto_passa(status: int, visitante: Visitante, servidor: Servidor) -> None:
    corpo = b"a" * _TETO_DA_VISITA
    servidor.roteirizar(resposta(corpo, status))
    assert visitante.visitar("/").corpo == corpo


@pytest.mark.parametrize("forma", _FORMAS)
def test_a_visita_acima_do_teto_e_recusada(
    forma: Callable[[bytes], bytes], visitante: Visitante, servidor: Servidor
) -> None:
    for excesso in (1, _TETO_DA_VISITA):
        servidor.roteirizar(forma(b"a" * (_TETO_DA_VISITA + excesso)))
        with pytest.raises(ErroDeVisita, match=rf"^a resposta passa de {_TETO_DA_VISITA} bytes$"):
            visitante.visitar("/")
        assert sum(servidor.pedidos[-1].lidos) <= _TETO_DA_VISITA + _UMA_LEITURA
    assert len(servidor.pedidos) == 2


def test_o_404_acima_do_teto_e_recusado(visitante: Visitante, servidor: Servidor) -> None:
    servidor.roteirizar(resposta(b"a" * (_TETO_DA_VISITA + 1), 404))
    with pytest.raises(ErroDeVisita, match=rf"^a resposta passa de {_TETO_DA_VISITA} bytes$"):
        visitante.visitar("/")


@pytest.mark.parametrize("status", [200, 404])
def test_a_visita_que_termina_no_prazo_passa(
    status: int, visitante: Visitante, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(_conta_gotas(relogio, 10.0, status))
    assert visitante.visitar("/").corpo == b"aaa"


@pytest.mark.parametrize("status", [200, 404])
def test_a_visita_que_passa_do_prazo_e_abandonada(
    status: int, visitante: Visitante, servidor: Servidor, relogio: Relogio
) -> None:
    servidor.roteirizar(_conta_gotas(relogio, 15.5, status))
    with pytest.raises(ErroDeVisita, match=r"^o tempo esgotou$"):
        visitante.visitar("/")
    # Os cabeçalhos e dois bytes: o terceiro não é pedido depois de o prazo acabar.
    assert servidor.pedidos[0].lidos[1:] == [1, 1]


def test_o_prazo_da_visita_conta_desde_o_pedido(
    visitante: Visitante, servidor: Servidor, relogio: Relogio
) -> None:
    """Os cabeçalhos que demoram gastam o prazo do corpo."""
    servidor.roteirizar([lambda: relogio.andar(30.5), resposta(b"lenta")])
    with pytest.raises(ErroDeVisita, match=r"^o tempo esgotou$"):
        visitante.visitar("/")


# Reconhecível e sem caractere que mude ao ser codificado.
_MARCA = "TextoDoServidor0123456789"

# O site, ou quem responde no lugar dele, com a marca em tudo o que a falha poderia repetir.
_QUE_REPETEM_A_MARCA = [
    pytest.param([f"{_MARCA}\r\n\r\n".encode()], id="fora-do-http"),
    pytest.param(TimeoutError(_MARCA), id="tempo"),
    pytest.param([IncompleteRead(_MARCA.encode())], id="incompleta"),
    pytest.param(ConnectionResetError(_MARCA), id="corte"),
    pytest.param(ssl.SSLCertVerificationError(1, _MARCA), id="certificado"),
]


def _sem_a_marca(erro: ErroDeVisita) -> None:
    """
    Confere que a falha não repete o que o servidor mandou, nem no encadeamento.

    Args:
        erro (ErroDeVisita): A falha.
    """
    assert str(erro)
    for texto in (str(erro), repr(erro), "".join(traceback.format_exception(erro))):
        assert _MARCA not in texto
    assert erro.__cause__ is None
    assert erro.__context__ is None


@pytest.mark.parametrize("conexao", _QUE_REPETEM_A_MARCA)
def test_a_falha_da_visita_nao_repete_o_servidor(
    conexao: Conexao, visitar: _Visitar, servidor: Servidor
) -> None:
    servidor.repetir(conexao)
    with pytest.raises(ErroDeVisita) as falha:
        visitar("/")
    _sem_a_marca(falha.value)


@pytest.mark.parametrize("status", [200, 404])
@pytest.mark.parametrize("declarado", [99, 99_999_999], ids=["cortada", "grande"])
def test_a_falha_do_corpo_da_visita_nao_repete_o_servidor(
    declarado: int, status: int, visitante: Visitante, servidor: Servidor
) -> None:
    servidor.repetir(
        resposta(_MARCA.encode(), status, motivo=_MARCA, declarado=declarado, Location=_MARCA)
    )
    with pytest.raises(ErroDeVisita) as falha:
        visitante.visitar("/")
    _sem_a_marca(falha.value)
