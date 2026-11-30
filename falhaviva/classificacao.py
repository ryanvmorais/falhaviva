"""
Classificação de cada item: se atinge quem programa, por qual motivo e em quais tecnologias.

O pacote revisado no GHSA decide sozinho a inclusão; o mapa de fabricantes inclui o que não tem
pacote e define a tecnologia quando os dois falam do mesmo item. O que nenhum dos dois decidiu vai
para o relatório da coleta.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from falhaviva.ghsa import AvisosDaCve, Pacote
from falhaviva.kev import CatalogoKev, ItemKev, Produto
from falhaviva.mapa import REGRAS, Regra, casa, escolher_regra
from falhaviva.tecnologias import ECOSSISTEMAS, Tecnologia

# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


class Motivo(StrEnum):
    """
    Por que um item atinge quem programa.

    Attributes:
        MAPA (str): Uma regra de inclusão do mapa decide o item.
        PACOTE (str): Há ao menos um pacote revisado no GHSA.
    """

    MAPA = "mapa"
    PACOTE = "pacote"


@dataclass(frozen=True, slots=True)
class Classificacao:
    """
    O que se decidiu de um item.

    Attributes:
        motivos (tuple[Motivo, ...]): Por que atinge quem programa, o mapa antes do pacote; vazio
            quando não atinge.
        tecnologias (tuple[Tecnologia, ...]): As tecnologias, na ordem de ``Tecnologia``; vazio
            quando não atinge.
        a_conferir (bool): Se nem um pacote nem uma regra decidiu o item.
    """

    motivos: tuple[Motivo, ...]
    tecnologias: tuple[Tecnologia, ...]
    a_conferir: bool


@dataclass(frozen=True, slots=True)
class Pendencias:
    """
    O que o relatório da coleta aponta a quem mantém o mapa.

    Attributes:
        a_conferir (tuple[ItemKev, ...]): Os itens que nada decidiu, na ordem da fonte.
        regras_sem_uso (tuple[Regra, ...]): As regras que não casam com nenhum produto do catálogo
            inteiro, na ordem do mapa.
        ecossistemas_desconhecidos (tuple[str, ...]): Os ecossistemas de fora de ``ECOSSISTEMAS``,
            em ordem alfabética.
    """

    a_conferir: tuple[ItemKev, ...]
    regras_sem_uso: tuple[Regra, ...]
    ecossistemas_desconhecidos: tuple[str, ...]


# ---------------------------------------------------------------------------
# Classificação
# ---------------------------------------------------------------------------


def classificar(
    produto: Produto, pacotes: Iterable[Pacote], regras: Iterable[Regra] = REGRAS
) -> Classificacao:
    """
    Classifica um item.

    Args:
        produto (Produto): O fabricante e o produto, com o texto da fonte.
        pacotes (Iterable[Pacote]): Os pacotes dos avisos revisados da CVE.
        regras (Iterable[Regra], optional): As regras do mapa. Padrão: ``REGRAS``.

    Returns:
        Classificacao: O que se decidiu do item.
    """
    regra = escolher_regra(produto, regras)
    da_regra = {regra.tecnologia} if regra and regra.tecnologia else set()
    dos_pacotes = {ECOSSISTEMAS.get(pacote.ecossistema, Tecnologia.OUTRAS) for pacote in pacotes}

    # A exclusão não entra na conta dos motivos: ela não esconde um pacote.
    motivos = []
    if da_regra:
        motivos.append(Motivo.MAPA)
    if dos_pacotes:
        motivos.append(Motivo.PACOTE)

    tecnologias = da_regra or dos_pacotes
    return Classificacao(
        motivos=tuple(motivos),
        tecnologias=tuple(tecnologia for tecnologia in Tecnologia if tecnologia in tecnologias),
        a_conferir=regra is None and not dos_pacotes,
    )


def classificar_itens(
    catalogo: CatalogoKev, avisos: Mapping[str, AvisosDaCve], regras: Iterable[Regra] = REGRAS
) -> dict[str, Classificacao]:
    """
    Classifica todos os itens do período.

    Args:
        catalogo (CatalogoKev): O catálogo lido.
        avisos (Mapping[str, AvisosDaCve]): O que o GHSA diz de cada CVE do período.
        regras (Iterable[Regra], optional): As regras do mapa. Padrão: ``REGRAS``.

    Returns:
        dict[str, Classificacao]: A classificação de cada CVE do período.

    Raises:
        KeyError: Se faltar a resposta do GHSA de uma CVE; sem ela, o item sairia como se não
            tivesse pacote.
    """
    return {
        item.cve: classificar(
            Produto(item.fabricante, item.produto), avisos[item.cve].pacotes, regras
        )
        for item in catalogo.itens
    }


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------


def levantar_pendencias(
    catalogo: CatalogoKev,
    avisos: Mapping[str, AvisosDaCve],
    classificacoes: Mapping[str, Classificacao],
    regras: Iterable[Regra] = REGRAS,
) -> Pendencias:
    """
    Reúne o que o relatório aponta. Nada daqui derruba a coleta.

    Args:
        catalogo (CatalogoKev): O catálogo lido.
        avisos (Mapping[str, AvisosDaCve]): O que o GHSA diz de cada CVE do período.
        classificacoes (Mapping[str, Classificacao]): A classificação de cada CVE do período.
        regras (Iterable[Regra], optional): As regras do mapa. Padrão: ``REGRAS``.

    Returns:
        Pendencias: Os itens a conferir, as regras sem uso e os ecossistemas desconhecidos.
    """
    # O catálogo repete os produtos, e cada regra é comparada com todos eles.
    produtos = set(catalogo.produtos)
    ecossistemas = {
        pacote.ecossistema for item in catalogo.itens for pacote in avisos[item.cve].pacotes
    }
    return Pendencias(
        a_conferir=tuple(item for item in catalogo.itens if classificacoes[item.cve].a_conferir),
        regras_sem_uso=tuple(
            regra for regra in regras if not any(casa(regra, produto) for produto in produtos)
        ),
        ecossistemas_desconhecidos=tuple(sorted(ecossistemas - ECOSSISTEMAS.keys())),
    )
