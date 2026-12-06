"""
As saídas para a rede: o cliente das duas fontes e o visitante do próprio site.

O cliente fala com a API do GitHub e é o único que leva o token. Uma falha passageira é tentada de
novo, com espera; qualquer outra derruba a coleta. O visitante fala com o site publicado, sem token,
e devolve a resposta como ela veio.

Em toda saída o endereço é fixo, nenhum redirecionamento é seguido, e o corpo tem teto de bytes e
prazo. O token não aparece em nenhuma mensagem, e nenhuma exceção da rede segue encadeada, porque
ela pode repetir o que o servidor mandou.
"""

import re
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from email.message import Message
from http import HTTPMethod, HTTPStatus
from http.client import HTTPException, HTTPResponse, IncompleteRead
from types import MappingProxyType
from typing import cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import (
    HTTPDefaultErrorHandler,
    HTTPErrorProcessor,
    HTTPHandler,
    HTTPSHandler,
    OpenerDirector,
    Request,
)

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.ghsa import AVISOS_POR_PAGINA
from falhaviva.identificador import eh_identificador_cve
from falhaviva.paginas.enderecos import SITE, dominio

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

# Tetos em bytes, com folga sobre o maior valor medido (1,9 MB do catálogo, 24 KB dos avisos e
# 106 KB da página mais pesada).
_TETO_DO_CATALOGO = 10_000_000
_TETO_DOS_AVISOS = 2_000_000
_TETO_DA_VISITA = 2_000_000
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

# Um caminho do site: só os caracteres que os dele usam, sem consulta, âncora nem barra dupla.
_FORMA_CAMINHO = re.compile(r"/|(?:/[A-Za-z0-9._-]+)+/?")

_AGENTE = "falhaviva"

# O único endereço das visitas. Elas não levam nada além de quem pede.
_DOMINIO = dominio(SITE)
_CABECALHOS_DA_VISITA: Mapping[str, str] = MappingProxyType({"User-Agent": _AGENTE})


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


@dataclass(frozen=True, slots=True)
class Visita:
    """
    O que o site respondeu a um pedido, qualquer que seja o código.

    Attributes:
        status (int): O código da resposta.
        cabecalhos (Mapping[str, str]): O valor de cada cabeçalho, com o nome em minúsculas.
        corpo (bytes): O corpo, sem conferência.
    """

    status: int
    cabecalhos: Mapping[str, str]
    corpo: bytes


@dataclass(frozen=True, slots=True)
class VisitaSemTLS:
    """
    O que o site respondeu a um pedido por HTTP.

    Attributes:
        status (int): O código da resposta.
        destino (str | None): O ``Location``, sem conferência, ou ``None`` se não veio.
    """

    status: int
    destino: str | None


class ErroDeVisita(Exception):
    """O site não deu uma resposta inteira. A mensagem não repete nada que ele tenha escrito."""


_INTERROMPIDA = _Falha("a conexão foi interrompida", repete=True)
_ESGOTADA = _Falha("o tempo esgotou", repete=True)


# ---------------------------------------------------------------------------
# Abridor
# ---------------------------------------------------------------------------


def _montar(saida: HTTPSHandler | HTTPHandler) -> OpenerDirector:
    """
    Monta um abridor com um protocolo só e os tratadores de erro.

    O que não é posto nele não existe: sem tratador de redirecionamento, um 3xx é erro; sem os de
    ``file`` e proxy, não há outra saída.

    Args:
        saida (HTTPSHandler | HTTPHandler): O tratador do protocolo.

    Returns:
        OpenerDirector: O abridor.
    """
    abridor = OpenerDirector()
    abridor.add_handler(saida)
    abridor.add_handler(HTTPErrorProcessor())
    abridor.add_handler(HTTPDefaultErrorHandler())
    return abridor


def montar_abridor() -> OpenerDirector:
    """
    Monta um abridor que só fala HTTPS.

    Returns:
        OpenerDirector: O abridor, que confere o certificado.
    """
    return _montar(HTTPSHandler(context=ssl.create_default_context()))


def montar_abridor_sem_tls() -> OpenerDirector:
    """
    Monta um abridor que só fala HTTP, para ver se o site redireciona.

    Returns:
        OpenerDirector: O abridor, que não abre nenhum endereço em HTTPS.
    """
    return _montar(HTTPHandler())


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
# Pedido e leitura
# ---------------------------------------------------------------------------


def _pedir[T](
    abridor: OpenerDirector, pedido: Request, tratar: Callable[[HTTPResponse], T]
) -> T | _Falha:
    """
    Faz um pedido, uma vez.

    A falha é devolvida, e não levantada: quem a levanta está fora do ``except`` da rede, e a
    exceção original não fica no encadeamento.

    Args:
        abridor (OpenerDirector): O abridor.
        pedido (Request): O pedido.
        tratar (Callable[[HTTPResponse], T]): Lê a resposta, com qualquer código.

    Returns:
        T | _Falha: O que o tratamento devolveu, ou a falha da rede.
    """
    try:
        try:
            # O abridor aceita vários protocolos, e o tipo dele não diz que os daqui devolvem isto.
            resposta = cast(HTTPResponse, abridor.open(pedido, timeout=_LIMITE_DA_OPERACAO))
        except HTTPError as erro:
            # O erro fecha a resposta ao ser descartado: ela é lida antes.
            with erro:
                return tratar(cast(HTTPResponse, erro.fp))
        with resposta:
            return tratar(resposta)
    except IncompleteRead:
        return _INTERROMPIDA
    except OSError as erro:
        return _julgar_conexao(erro)
    except HTTPException:
        return _Falha("a resposta não segue o HTTP")


def _ler_corpo(
    resposta: HTTPResponse, teto: int, limite: float, relogio: Callable[[], float]
) -> bytes | _Falha:
    """
    Lê o corpo em blocos, até o teto e o prazo.

    Args:
        resposta (HTTPResponse): A resposta, com o corpo por ler.
        teto (int): O tamanho máximo, em bytes.
        limite (float): O instante em que o prazo acaba.
        relogio (Callable[[], float]): O relógio do prazo.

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
        if relogio() > limite:
            return _ESGOTADA
        lidos += len(bloco)
        if lidos > teto:
            return excesso
        blocos.append(bloco)
    # O read1 termina em silêncio quando a conexão cai antes do tamanho declarado.
    if declarado is not None and lidos < declarado:
        return _INTERROMPIDA
    return b"".join(blocos)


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
                "User-Agent": _AGENTE,
            },
            method=HTTPMethod.GET,
        )
        limite = self._relogio() + _PRAZO

        def tratar(resposta: HTTPResponse) -> bytes | _Falha:
            """Lê o corpo de um 200 e julga qualquer outra resposta."""
            if resposta.status != HTTPStatus.OK:
                return _julgar_resposta(resposta.status, resposta.headers)
            return _ler_corpo(resposta, teto, limite, self._relogio)

        return _pedir(self._abridor, pedido, tratar)


# ---------------------------------------------------------------------------
# Visita ao site
# ---------------------------------------------------------------------------


def _conferir_caminho(caminho: str) -> str:
    """
    Confere um caminho que vai entrar num pedido.

    Args:
        caminho (str): O caminho.

    Returns:
        str: O mesmo caminho.

    Raises:
        ValueError: Se não tiver a forma de um caminho do site.
    """
    if not _FORMA_CAMINHO.fullmatch(caminho):
        raise ValueError("a visita pede um caminho do site")
    return caminho


def _juntar_cabecalhos(recebidos: Message) -> Mapping[str, str]:
    """
    Junta os cabeçalhos por nome.

    Um cabeçalho repetido vale por todos os valores dele, com vírgula: ficar só com um esconderia
    uma segunda política.

    Args:
        recebidos (Message): Os cabeçalhos da resposta.

    Returns:
        Mapping[str, str]: O valor de cada um, com o nome em minúsculas.
    """
    juntos: dict[str, str] = {}
    for nome, valor in recebidos.items():
        chave = nome.lower()
        juntos[chave] = f"{juntos[chave]}, {valor}" if chave in juntos else valor
    return MappingProxyType(juntos)


class Visitante:
    """
    Pede ao site publicado um endereço por vez, sem token e sem tentar de novo.

    Quem visita decide se adianta repetir: um site que acabou de ir ao ar pode ainda não responder.
    """

    __slots__ = ("_abridor", "_relogio")

    def __init__(self, *, relogio: Callable[[], float]) -> None:
        """
        Monta o abridor.

        Args:
            relogio (Callable[[], float]): Os segundos de um relógio que não volta.
        """
        self._relogio = relogio
        self._abridor = montar_abridor()

    def visitar(self, caminho: str) -> Visita:
        """
        Pede um caminho ao site.

        Args:
            caminho (str): O caminho, a partir da raiz do site.

        Returns:
            Visita: A resposta, com qualquer código; um redirecionamento não é seguido.

        Raises:
            ValueError: Se o caminho não tiver a forma de um do site.
            ErroDeVisita: Se a resposta não vier inteira, dentro do teto e do prazo.
        """
        pedido = Request(
            f"https://{_DOMINIO}{_conferir_caminho(caminho)}",
            headers=_CABECALHOS_DA_VISITA,
            method=HTTPMethod.GET,
        )
        limite = self._relogio() + _PRAZO

        def tratar(resposta: HTTPResponse) -> Visita | _Falha:
            """Lê a resposta inteira, com qualquer código."""
            corpo = _ler_corpo(resposta, _TETO_DA_VISITA, limite, self._relogio)
            if isinstance(corpo, _Falha):
                return corpo
            return Visita(resposta.status, _juntar_cabecalhos(resposta.headers), corpo)

        desfecho = _pedir(self._abridor, pedido, tratar)
        if isinstance(desfecho, _Falha):
            raise ErroDeVisita(desfecho.mensagem)
        return desfecho


def visitar_sem_tls(caminho: str) -> VisitaSemTLS:
    """
    Pede um caminho ao site por HTTP, só para ver para onde ele manda. O corpo não é lido.

    Args:
        caminho (str): O caminho, a partir da raiz do site.

    Returns:
        VisitaSemTLS: O código e o destino da resposta, que não é seguido.

    Raises:
        ValueError: Se o caminho não tiver a forma de um do site.
        ErroDeVisita: Se a resposta não vier.
    """
    pedido = Request(
        f"http://{_DOMINIO}{_conferir_caminho(caminho)}",
        headers=_CABECALHOS_DA_VISITA,
        method=HTTPMethod.GET,
    )
    desfecho = _pedir(
        montar_abridor_sem_tls(),
        pedido,
        lambda resposta: VisitaSemTLS(resposta.status, resposta.headers.get("Location")),
    )
    if isinstance(desfecho, _Falha):
        raise ErroDeVisita(desfecho.mensagem)
    return desfecho
