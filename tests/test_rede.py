"""
Testes do cliente HTTPS.

Isolamento: o abridor, os tratadores e o ``http.client`` são os de verdade; só a conexão é trocada
pelo servidor falso, e o relógio e a espera, pelo relógio falso.
"""

import ssl
import traceback
from collections.abc import Callable
from http.client import IncompleteRead, RemoteDisconnected
from socket import gaierror
from urllib.request import HTTPDefaultErrorHandler, HTTPErrorProcessor, HTTPSHandler

import pytest

from falhaviva.erros import ErroDeColeta
from falhaviva.rede import Cliente, montar_abridor
from tests.servidor import Conexao, Passo, Relogio, Servidor, resposta

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Reconhecível e sem caractere que mude ao ser codificado: num vazamento, sai como está aqui.
_TOKEN = "TokenDeTeste0123456789"  # noqa: S105 - inventado

_CVE = "CVE-2026-10001"

# O teto de cada fonte, em bytes.
_TETO_DO_CATALOGO = 10_000_000
_TETO_DOS_AVISOS = 2_000_000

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


def _conta_gotas(relogio: Relogio, segundos: float) -> list[Passo]:
    """
    Monta uma resposta de três bytes, um por leitura, com o tempo passando antes de cada um.

    Args:
        relogio (Relogio): O relógio que anda.
        segundos (float): Quanto ele anda antes de cada byte.

    Returns:
        list[Passo]: Os passos da conexão.
    """
    passos: list[Passo] = [resposta(b"", declarado=3)]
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
