"""
Leitura do catálogo KEV, da CISA.

Recebe os bytes já baixados e devolve os itens do período coberto, com cada campo conferido. Dos
itens anteriores ao período só se guardam o fabricante e o produto, para conferir o mapa contra o
catálogo inteiro. O que está fora da forma esperada derruba a leitura.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import NamedTuple

from falhaviva.campos import Leitor, ler_json
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.identificador import eh_identificador_cve, eh_identificador_cwe

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A data inicial da cobertura não se move: um item que já teve página continua no modelo.
COBERTURA_DESDE = date(2025, 12, 1)

# Tetos em caracteres, com folga sobre o maior valor medido (spec 001, "Conferência de campos").
_MAXIMO_VERSAO = 30
_MAXIMO_DATA = 40
_MAXIMO_CVE = 30
_MAXIMO_FABRICANTE = 100
_MAXIMO_PRODUTO = 300
_MAXIMO_NOME = 300
_MAXIMO_DESCRICAO = 4_000
_MAXIMO_NOTAS = 8_000
_MAXIMO_RANSOMWARE = 30
_MAXIMO_CWE = 30
_MAXIMO_CWES = 50

# O fromisoformat aceita outras formas da ISO 8601 (20251201, 2025-W49-1), que o catálogo não usa.
_FORMA_DATA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

# Data e hora com fuso, com a fração de segundo do tamanho que vier (o catálogo usa 3 ou 4 dígitos).
_FORMA_MOMENTO = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})"
)

# Um link das notas: host com ponto, sem usuário, senha nem porta, e só os caracteres que a
# RFC 3986 permite num endereço. O ";" fica de fora porque separa os links.
_FORMA_LINK = re.compile(
    r"https://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?:[/?#][A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,=%]*)?"
)
_SEPARADOR_DE_LINKS = re.compile(r"[\s;]+")

# As diretivas federais (BOD 26-04) valem para órgãos dos EUA, e as notas repetem os links delas
# (spec 001, ADR-5).
_DIRETIVAS_FEDERAIS = "https://www.cisa.gov/news-events/directives/"

# O uso em ransomware, como o catálogo o escreve.
_RANSOMWARE = {"Known": True, "Unknown": False}


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


class Produto(NamedTuple):
    """
    Um produto do catálogo, com o texto da fonte.

    Attributes:
        fabricante (str): O fabricante ou projeto.
        produto (str): O nome do produto.
    """

    fabricante: str
    produto: str


@dataclass(frozen=True, slots=True)
class ItemKev:
    """
    Um item do catálogo dentro do período coberto.

    Attributes:
        cve (str): O identificador CVE.
        entrada (date): A data em que o item entrou no catálogo.
        fabricante (str): O fabricante ou projeto.
        produto (str): O nome do produto.
        nome (str): O nome da vulnerabilidade, em inglês.
        descricao (str): A descrição da vulnerabilidade, em inglês.
        cwes (tuple[str, ...]): Os identificadores CWE, na ordem da fonte.
        ransomware (bool): Se há uso conhecido em campanha de ransomware.
        links (tuple[str, ...]): Os endereços ``https`` das notas, na ordem da fonte e sem
            repetição.
    """

    cve: str
    entrada: date
    fabricante: str
    produto: str
    nome: str
    descricao: str
    cwes: tuple[str, ...]
    ransomware: bool
    links: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CatalogoKev:
    """
    O catálogo lido e conferido.

    Attributes:
        versao (str): A versão do catálogo, como a fonte a escreve.
        publicado_em (datetime): A data de publicação, em UTC.
        itens (tuple[ItemKev, ...]): Os itens do período coberto, na ordem da fonte.
        produtos (tuple[Produto, ...]): O produto de cada item do catálogo inteiro, na ordem da
            fonte.
    """

    versao: str
    publicado_em: datetime
    itens: tuple[ItemKev, ...]
    produtos: tuple[Produto, ...]


# ---------------------------------------------------------------------------
# Campos
# ---------------------------------------------------------------------------


def _ler_momento(leitor: Leitor, campo: str) -> datetime:
    """
    Lê uma data com hora e fuso.

    Args:
        leitor (Leitor): O leitor do objeto.
        campo (str): O nome do campo.

    Returns:
        datetime: O momento, em UTC.

    Raises:
        ErroDeColeta: Se o campo não for uma data com hora e fuso.
    """
    texto = leitor.texto(campo, _MAXIMO_DATA)
    if _FORMA_MOMENTO.fullmatch(texto):
        try:
            return datetime.fromisoformat(texto).astimezone(UTC)
        except ValueError, OverflowError:
            # A forma está certa e o valor não existe (mês 13), ou a conversão para UTC sai do
            # intervalo de anos do datetime.
            pass
    leitor.falhar(campo, "não é uma data com hora e fuso")


def _ler_entrada(leitor: Leitor) -> date:
    """
    Lê a data de entrada de um item.

    Args:
        leitor (Leitor): O leitor do item.

    Returns:
        date: A data.

    Raises:
        ErroDeColeta: Se o campo não for uma data no formato ``AAAA-MM-DD``.
    """
    campo = "dateAdded"
    texto = leitor.texto(campo, _MAXIMO_DATA)
    if _FORMA_DATA.fullmatch(texto):
        try:
            return date.fromisoformat(texto)
        except ValueError:
            # A forma está certa e o dia não existe (30 de fevereiro).
            pass
    leitor.falhar(campo, "não é uma data AAAA-MM-DD")


def _ler_cwes(leitor: Leitor) -> tuple[str, ...]:
    """
    Lê os CWEs de um item.

    Args:
        leitor (Leitor): O leitor do item.

    Returns:
        tuple[str, ...]: Os identificadores, na ordem da fonte.

    Raises:
        ErroDeColeta: Se o campo não for uma lista de identificadores CWE.
    """
    campo = "cwes"
    cwes = []
    for valor in leitor.lista(campo, _MAXIMO_CWES):
        cwe = leitor.conferir_texto(campo, valor, _MAXIMO_CWE)
        if not eh_identificador_cwe(cwe):
            leitor.falhar(campo, "tem um valor que não é um identificador CWE")
        cwes.append(cwe)
    return tuple(cwes)


def _ler_ransomware(leitor: Leitor) -> bool:
    """
    Lê se há uso conhecido em ransomware.

    Args:
        leitor (Leitor): O leitor do item.

    Returns:
        bool: ``True`` para ``Known`` e ``False`` para ``Unknown``.

    Raises:
        ErroDeColeta: Se o campo tiver outro valor.
    """
    campo = "knownRansomwareCampaignUse"
    texto = leitor.texto(campo, _MAXIMO_RANSOMWARE)
    if texto not in _RANSOMWARE:
        leitor.falhar(campo, "não é Known nem Unknown")
    return _RANSOMWARE[texto]


def eh_link(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um endereço que pode virar link.

    Args:
        texto (str): O texto a conferir.

    Returns:
        bool: ``True`` só para um endereço ``https`` com domínio, sem usuário, senha nem porta.
    """
    return _FORMA_LINK.fullmatch(texto) is not None


def _tirar_links(notas: str) -> tuple[str, ...]:
    """
    Tira das notas os endereços que vão ao modelo.

    As notas são texto livre com links separados por ``;``. O que não é um endereço ``https`` na
    forma aceita fica de fora, sem erro.

    Args:
        notas (str): As notas do item, já conferidas.

    Returns:
        tuple[str, ...]: Os endereços, na ordem da fonte e sem repetição.
    """
    trechos = _SEPARADOR_DE_LINKS.split(notas)
    return tuple(
        dict.fromkeys(
            trecho
            for trecho in trechos
            if eh_link(trecho) and not trecho.casefold().startswith(_DIRETIVAS_FEDERAIS)
        )
    )


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------


def _ler_item(leitor: Leitor, cve: str, entrada: date, produto: Produto) -> ItemKev:
    """
    Lê os campos de um item do período coberto.

    Args:
        leitor (Leitor): O leitor do item.
        cve (str): O identificador já conferido.
        entrada (date): A data de entrada já conferida.
        produto (Produto): O fabricante e o produto já conferidos.

    Returns:
        ItemKev: O item.

    Raises:
        ErroDeColeta: Se um campo não passar na conferência.
    """
    return ItemKev(
        cve=cve,
        entrada=entrada,
        fabricante=produto.fabricante,
        produto=produto.produto,
        nome=leitor.texto("vulnerabilityName", _MAXIMO_NOME),
        descricao=leitor.texto("shortDescription", _MAXIMO_DESCRICAO),
        cwes=_ler_cwes(leitor),
        ransomware=_ler_ransomware(leitor),
        links=_tirar_links(leitor.texto_ou_vazio("notes", _MAXIMO_NOTAS)),
    )


def ler_catalogo(corpo: bytes, desde: date = COBERTURA_DESDE) -> CatalogoKev:
    """
    Lê e confere o catálogo.

    Args:
        corpo (bytes): O JSON do catálogo, como chegou.
        desde (date, optional): A data inicial da cobertura, inclusive. Padrão:
            ``COBERTURA_DESDE``.

    Returns:
        CatalogoKev: O catálogo, com os itens do período.

    Raises:
        ErroDeColeta: Se o catálogo ou um item não passar na conferência.
    """
    etapa = Etapa.CATALOGO

    # 1. O catálogo como um todo
    raiz = Leitor.de_objeto(ler_json(corpo, etapa), etapa, "raiz")
    versao = raiz.texto("catalogVersion", _MAXIMO_VERSAO)
    publicado_em = _ler_momento(raiz, "dateReleased")
    vulnerabilidades = raiz.lista("vulnerabilities")
    if not vulnerabilidades:
        raiz.falhar("vulnerabilities", "está vazio")
    if raiz.inteiro("count") != len(vulnerabilidades):
        raiz.falhar("count", "difere do número de itens")

    # 2. Cada item; os campos além da identificação, só nos do período
    itens: list[ItemKev] = []
    produtos: list[Produto] = []
    vistas: set[str] = set()
    for posicao, valor in enumerate(vulnerabilidades, start=1):
        onde = f"item {posicao}"
        por_posicao = Leitor.de_objeto(valor, etapa, onde)
        cve = por_posicao.texto("cveID", _MAXIMO_CVE)
        if not eh_identificador_cve(cve):
            por_posicao.falhar("cveID", "não é um identificador CVE")
        if cve in vistas:
            raise ErroDeColeta(etapa, f"{onde}: {cve} está repetida")
        vistas.add(cve)
        entrada = _ler_entrada(por_posicao)

        # Daqui em diante a CVE está conferida e pode ir na mensagem.
        leitor = Leitor(por_posicao.valores, etapa, cve)
        produto = Produto(
            leitor.texto("vendorProject", _MAXIMO_FABRICANTE),
            leitor.texto("product", _MAXIMO_PRODUTO),
        )
        produtos.append(produto)
        if entrada >= desde:
            itens.append(_ler_item(leitor, cve, entrada, produto))

    return CatalogoKev(versao, publicado_em, tuple(itens), tuple(produtos))
