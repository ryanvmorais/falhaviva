"""
Comparação das páginas de falha do site gerado com as que estão no ar.

Um endereço que alguém pode ter guardado não some por engano: se muitos deixariam de existir, a
publicação para. O que está no ar vem do mapa do próprio site, e a falta dele nunca é lida como um
site vazio. Um endereço só é usado, e só aparece numa mensagem, depois de conferido por inteiro.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.identificador import eh_identificador_cve
from falhaviva.paginas.enderecos import MAPA_DO_SITE, Pagina, caminho, caminho_da_falha, endereco
from falhaviva.paginas.idiomas import Idioma
from falhaviva.rede import ErroDeVisita, Visita

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Páginas, e não CVEs: assim também pega um idioma inteiro que deixe de ser gerado. A fonte
# raramente retira um item, e uma regra nova do mapa pode tirar alguns de uma vez (spec 004, RF-05).
_MAXIMO_QUE_SOME = 5

# ASCII visível, sem o "<": nenhum endereço do mapa precisa de mais, e a classe não passa do fim.
_FORMA_LOC = re.compile(rb"<loc>([!-;=-~]+)</loc>")

# Um mapa cortado no meio pareceria um site menor.
_FIM_DO_MAPA = b"</urlset>"


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Comparacao:
    """
    O que a comparação encontrou, dentro do limite.

    Attributes:
        no_ar (int): Quantas páginas de falha estão no ar.
        sumiram (tuple[str, ...]): O caminho das que não existem no site gerado, na ordem do mapa.
    """

    no_ar: int
    sumiram: tuple[str, ...]


# ---------------------------------------------------------------------------
# Mapa do site
# ---------------------------------------------------------------------------


def _ler_endereco(lido: str) -> str | None:
    """
    Reconhece o endereço da página de uma falha.

    Args:
        lido (str): O endereço, como está no mapa.

    Returns:
        str | None: O caminho, ou ``None`` se o endereço não for, por inteiro, o de uma falha.
    """
    for idioma in Idioma:
        cve = lido.removeprefix(endereco(caminho(Pagina.LISTA, idioma))).removesuffix("/")
        if eh_identificador_cve(cve):
            da_falha = caminho_da_falha(cve, idioma)
            # A volta recusa o que chegou à CVE sem o começo ou sem a barra do fim.
            if lido == endereco(da_falha):
                return da_falha
    return None


def ler_mapa(corpo: bytes, qual: str, etapa: Etapa = Etapa.COMPARACAO) -> tuple[str, ...]:
    """
    Lê as páginas de falha de um mapa do site. Qualquer outro endereço é ignorado.

    Args:
        corpo (bytes): O mapa, sem conferência.
        qual (str): De que mapa se trata, para a mensagem.
        etapa (Etapa, optional): A etapa que a falha aponta. Padrão: a comparação.

    Returns:
        tuple[str, ...]: O caminho de cada uma, sem repetição e na ordem do mapa.

    Raises:
        ErroDeColeta: Se o mapa não estiver inteiro ou não tiver nenhuma página de falha.
    """
    if not corpo.rstrip().endswith(_FIM_DO_MAPA):
        raise ErroDeColeta(etapa, f"o mapa {qual} não está inteiro")
    lidos = (_ler_endereco(lido.decode("ascii")) for lido in _FORMA_LOC.findall(corpo))
    caminhos = tuple(dict.fromkeys(lido for lido in lidos if lido is not None))
    if not caminhos:
        raise ErroDeColeta(etapa, f"o mapa {qual} não tem nenhuma página de falha")
    return caminhos


def _baixar_mapa(visitar: Callable[[str], Visita]) -> bytes:
    """
    Baixa o mapa do site no ar, uma vez.

    Args:
        visitar (Callable[[str], Visita]): Pede um caminho ao site no ar.

    Returns:
        bytes: O mapa, sem conferência.

    Raises:
        ErroDeColeta: Se o site não responder inteiro e com 200.
    """
    try:
        visita = visitar(MAPA_DO_SITE)
    except ErroDeVisita as erro:
        raise ErroDeColeta(Etapa.COMPARACAO, f"o mapa no ar não pode ser lido: {erro}") from None
    if visita.status != HTTPStatus.OK:
        raise ErroDeColeta(
            Etapa.COMPARACAO, f"o mapa no ar não pode ser lido: a resposta foi {visita.status}"
        )
    return visita.corpo


# ---------------------------------------------------------------------------
# Comparação
# ---------------------------------------------------------------------------


def comparar(site: Path, visitar: Callable[[str], Visita]) -> Comparacao:
    """
    Compara as páginas de falha que estão no ar com as do site gerado.

    Args:
        site (Path): A pasta do site gerado.
        visitar (Callable[[str], Visita]): Pede um caminho ao site no ar.

    Returns:
        Comparacao: O que deixa de existir, dentro do limite.

    Raises:
        ErroDeColeta: Se um dos mapas não puder ser lido, ou se páginas demais deixariam de existir.
    """
    try:
        corpo = (site / MAPA_DO_SITE.removeprefix("/")).read_bytes()
    except OSError as erro:
        raise ErroDeColeta(
            Etapa.COMPARACAO, f"o mapa gerado não pode ser lido: {erro.strerror}"
        ) from None
    gerado = set(ler_mapa(corpo, "gerado"))
    no_ar = ler_mapa(_baixar_mapa(visitar), "no ar")

    sumiram = tuple(da_falha for da_falha in no_ar if da_falha not in gerado)
    if len(sumiram) > _MAXIMO_QUE_SOME:
        raise ErroDeColeta(
            Etapa.COMPARACAO,
            f"{len(sumiram)} páginas de falha deixariam de existir, e o limite é "
            f"{_MAXIMO_QUE_SOME}:" + "".join(f"\n- {da_falha}" for da_falha in sumiram),
        )
    return Comparacao(len(no_ar), sumiram)
