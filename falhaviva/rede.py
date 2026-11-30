"""
Cliente HTTPS das duas fontes, que falam pela API do GitHub.

O endereço é fixo, o redirecionamento é falha, e a resposta tem teto de bytes e prazo. Uma falha
passageira é tentada de novo, com espera; qualquer outra derruba a coleta. O token não aparece em
nenhuma mensagem, e nenhuma exceção da rede segue encadeada, porque ela pode repetir o que o
servidor mandou.
"""

import re
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from email.message import Message
from http import HTTPMethod, HTTPStatus
from http.client import HTTPException, HTTPResponse, IncompleteRead
from typing import cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import (
    HTTPDefaultErrorHandler,
    HTTPErrorProcessor,
    HTTPSHandler,
    OpenerDirector,
    Request,
)

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.ghsa import AVISOS_POR_PAGINA
from falhaviva.identificador import eh_identificador_cve

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_VERSAO_DA_API = "2026-03-10"

# O espelho oficial do catálogo KEV (spec 001, ADR-1).
_CAMINHO_DO_CATALOGO = (
    "/repos/cisagov/kev-data/contents/known_exploited_vulnerabilities.json?ref=develop"
)

# O conteúdo do arquivo, sem o envelope em base64; e o JSON da API.
_ACEITA_ARQUIVO = "application/vnd.github.raw+json"
_ACEITA_JSON = "application/vnd.github+json"

# Tetos em bytes, com folga sobre o maior valor medido (1,9 MB do catálogo e 24 KB dos avisos).
_TETO_DO_CATALOGO = 10_000_000
_TETO_DOS_AVISOS = 2_000_000
_BLOCO = 65_536

# Segundos. O prazo é da resposta inteira, conferido a cada bloco; o outro limita cada operação da
# conexão, que o prazo sozinho não interrompe.
_PRAZO = 30.0
_LIMITE_DA_OPERACAO = 10.0

# Segundos antes da segunda, da terceira e da quarta tentativas, que é a última.
_ESPERAS = (2.0, 4.0, 8.0)

# Segundos: a maior espera que se aceita da fonte, e a de um 429 que não diz quanto esperar.
_ESPERA_MAXIMA = 60
_FORMA_ESPERA = re.compile(r"[0-9]{1,5}")

# ASCII imprimível sem espaço. O http.client recusa um cabeçalho fora da forma com um erro que
# repete o valor; um token assim é recusado antes de o cabeçalho ser montado.
_FORMA_TOKEN = re.compile(r"[!-~]+")

# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Falha:
    """
    Uma tentativa que não deu certo.

    Attributes:
        mensagem (str): O que aconteceu, sem nada que o servidor tenha escrito.
        repete (bool): Se adianta tentar de novo.
        espera (float | None): Os segundos a esperar antes, ou ``None`` para a espera crescente.
    """

    mensagem: str
    repete: bool = False
    espera: float | None = None


_INTERROMPIDA = _Falha("a conexão foi interrompida", repete=True)
_ESGOTADA = _Falha("o tempo esgotou", repete=True)

# ---------------------------------------------------------------------------
# Abridor
# ---------------------------------------------------------------------------


def montar_abridor() -> OpenerDirector:
    """
    Monta um abridor que só fala HTTPS e só conhece os tratadores de erro.

    O que não é posto nele não existe: sem tratador de redirecionamento, um 3xx é erro; sem os de
    ``http``, ``file`` e proxy, não há outra saída.

    Returns:
        OpenerDirector: O abridor, que confere o certificado.
    """
    abridor = OpenerDirector()
    abridor.add_handler(HTTPSHandler(context=ssl.create_default_context()))
    abridor.add_handler(HTTPErrorProcessor())
    abridor.add_handler(HTTPDefaultErrorHandler())
    return abridor


# ---------------------------------------------------------------------------
# Julgamento da falha
# ---------------------------------------------------------------------------


def _julgar_resposta(status: int, cabecalhos: Message) -> _Falha:
    """
    Decide o que fazer com uma resposta que não é 200.

    Args:
        status (int): O código da resposta.
        cabecalhos (Message): Os cabeçalhos da resposta.

    Returns:
        _Falha: A falha, e se adianta tentar de novo.
    """
    mensagem = f"a resposta foi {status}"
    if 500 <= status <= 599:
        return _Falha(mensagem, repete=True)
    if status not in {HTTPStatus.FORBIDDEN, HTTPStatus.TOO_MANY_REQUESTS}:
        return _Falha(mensagem)

    pedida = cabecalhos.get("Retry-After")
    if pedida is not None:
        if _FORMA_ESPERA.fullmatch(pedida) and int(pedida) <= _ESPERA_MAXIMA:
            return _Falha(mensagem, repete=True, espera=float(pedida))
        # Uma data, que o cabeçalho também permite, cai aqui: a API do GitHub manda segundos.
        return _Falha(f"{mensagem}, com uma espera que não é de até {_ESPERA_MAXIMA} segundos")
    if cabecalhos.get("X-RateLimit-Remaining") == "0":
        return _Falha(f"{mensagem}, com a cota da API esgotada")
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        return _Falha(mensagem, repete=True, espera=float(_ESPERA_MAXIMA))
    return _Falha(mensagem)


def _julgar_conexao(erro: OSError) -> _Falha:
    """
    Decide o que fazer com uma conexão que não se completou.

    Args:
        erro (OSError): O erro, que o ``urllib`` embrulha quando vem antes da resposta.

    Returns:
        _Falha: A falha, e se adianta tentar de novo.
    """
    causa = erro.reason if isinstance(erro, URLError) else erro
    if isinstance(causa, TimeoutError):
        return _ESGOTADA
    if isinstance(causa, ssl.SSLCertVerificationError):
        return _Falha("o certificado do servidor não passou na conferência")
    return _INTERROMPIDA


# ---------------------------------------------------------------------------
# Cliente
# ---------------------------------------------------------------------------


class Cliente:
    """
    Baixa o catálogo KEV e os avisos do GHSA, uma consulta por vez.

    Não é uma dataclass, de propósito: o ``repr`` gerado mostraria o token.
    """

    __slots__ = ("_abridor", "_esperar", "_relogio", "_token")

    def __init__(
        self, token: str, *, relogio: Callable[[], float], esperar: Callable[[float], object]
    ) -> None:
        """
        Confere o token e monta o abridor.

        Args:
            token (str): O token de leitura do GitHub.
            relogio (Callable[[], float]): Os segundos de um relógio que não volta.
            esperar (Callable[[float], object]): Espera os segundos pedidos.

        Raises:
            ErroDeColeta: Se o token não couber num cabeçalho.
        """
        if not _FORMA_TOKEN.fullmatch(token):
            raise ErroDeColeta(
                Etapa.PREPARO, "o token está vazio ou tem espaço ou caractere fora do ASCII"
            )
        self._token = token
        self._relogio = relogio
        self._esperar = esperar
        self._abridor = montar_abridor()

    def baixar_catalogo(self) -> bytes:
        """
        Baixa o catálogo KEV.

        Returns:
            bytes: O JSON do catálogo, sem conferência.

        Raises:
            ErroDeColeta: Se a fonte não responder como se espera.
        """
        desfecho = self._insistir(_CAMINHO_DO_CATALOGO, _ACEITA_ARQUIVO, _TETO_DO_CATALOGO)
        if isinstance(desfecho, _Falha):
            raise ErroDeColeta(Etapa.CATALOGO, desfecho.mensagem)
        return desfecho

    def baixar_avisos(self, cve: str) -> bytes:
        """
        Baixa os avisos revisados do GHSA de uma CVE.

        Args:
            cve (str): A CVE.

        Returns:
            bytes: O JSON da lista de avisos, sem conferência.

        Raises:
            ValueError: Se a CVE não tiver a forma de um identificador; ela entra no endereço.
            ErroDeColeta: Se a fonte não responder como se espera.
        """
        if not eh_identificador_cve(cve):
            raise ValueError("a consulta pede um identificador CVE")
        parametros = {"cve_id": cve, "type": "reviewed", "per_page": AVISOS_POR_PAGINA}
        desfecho = self._insistir(
            f"/advisories?{urlencode(parametros)}", _ACEITA_JSON, _TETO_DOS_AVISOS
        )
        if isinstance(desfecho, _Falha):
            raise ErroDeColeta(Etapa.AVISOS, f"{cve}: {desfecho.mensagem}")
        return desfecho

    def _insistir(self, caminho: str, aceita: str, teto: int) -> bytes | _Falha:
        """
        Faz um pedido e tenta de novo enquanto adianta.

        A falha é devolvida, e não levantada: quem a levanta está fora do ``except`` da rede, e a
        exceção original não fica no encadeamento.

        Args:
            caminho (str): O caminho e a consulta do endereço.
            aceita (str): O valor do cabeçalho ``Accept``.
            teto (int): O tamanho máximo da resposta, em bytes.

        Returns:
            bytes | _Falha: O corpo da resposta ou a última falha.
        """
        for crescente in _ESPERAS:
            desfecho = self._tentar(caminho, aceita, teto)
            if not isinstance(desfecho, _Falha) or not desfecho.repete:
                return desfecho
            self._esperar(crescente if desfecho.espera is None else desfecho.espera)
        desfecho = self._tentar(caminho, aceita, teto)
        if isinstance(desfecho, _Falha) and desfecho.repete:
            return _Falha(f"{desfecho.mensagem} na última das {len(_ESPERAS) + 1} tentativas")
        return desfecho

    def _tentar(self, caminho: str, aceita: str, teto: int) -> bytes | _Falha:
        """
        Faz um pedido, uma vez.

        Args:
            caminho (str): O caminho e a consulta do endereço.
            aceita (str): O valor do cabeçalho ``Accept``.
            teto (int): O tamanho máximo da resposta, em bytes.

        Returns:
            bytes | _Falha: O corpo da resposta ou a falha.
        """
        # O único endereço com que a coleta fala, e o único que recebe o token.
        pedido = Request(
            f"https://api.github.com{caminho}",
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": aceita,
                "X-GitHub-Api-Version": _VERSAO_DA_API,
                "User-Agent": "falhaviva",
            },
            method=HTTPMethod.GET,
        )
        limite = self._relogio() + _PRAZO
        try:
            # O abridor aceita vários protocolos, e o tipo dele não diz que o de HTTPS devolve isto.
            resposta = cast(HTTPResponse, self._abridor.open(pedido, timeout=_LIMITE_DA_OPERACAO))
            with resposta:
                if resposta.status != HTTPStatus.OK:
                    return _julgar_resposta(resposta.status, resposta.headers)
                return self._ler(resposta, teto, limite)
        except HTTPError as erro:
            with erro:
                return _julgar_resposta(erro.code, erro.headers)
        except IncompleteRead:
            return _INTERROMPIDA
        except OSError as erro:
            return _julgar_conexao(erro)
        except HTTPException:
            return _Falha("a resposta não segue o HTTP")

    def _ler(self, resposta: HTTPResponse, teto: int, limite: float) -> bytes | _Falha:
        """
        Lê o corpo em blocos, até o teto e o prazo.

        Args:
            resposta (HTTPResponse): A resposta, com o corpo por ler.
            teto (int): O tamanho máximo, em bytes.
            limite (float): O instante em que o prazo acaba.

        Returns:
            bytes | _Falha: O corpo ou a falha.
        """
        excesso = _Falha(f"a resposta passa de {teto} bytes")
        declarado = resposta.length
        if declarado is not None and declarado > teto:
            return excesso

        blocos: list[bytes] = []
        lidos = 0
        # O read1 devolve o que uma leitura da conexão trouxe. O read esperaria o bloco encher, e
        # uma resposta a conta-gotas passaria do prazo sem que ele fosse conferido.
        while bloco := resposta.read1(min(_BLOCO, teto + 1 - lidos)):
            if self._relogio() > limite:
                return _ESGOTADA
            lidos += len(bloco)
            if lidos > teto:
                return excesso
            blocos.append(bloco)
        # O read1 termina em silêncio quando a conexão cai antes do tamanho declarado.
        if declarado is not None and lidos < declarado:
            return _INTERROMPIDA
        return b"".join(blocos)
