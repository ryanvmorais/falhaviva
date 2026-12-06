"""
A coleta, do catálogo ao modelo.

Encadeia as etapas, sem cache e sem resultado parcial: a primeira falha derruba tudo. A rede, os
textos do projeto e o relógio entram por parâmetro.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from falhaviva.classificacao import Pendencias, classificar_itens, levantar_pendencias
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.explicacao import PendenciasDeTexto, explicar, levantar_pendencias_de_texto
from falhaviva.ghsa import ler_avisos
from falhaviva.kev import ler_catalogo
from falhaviva.modelo import Modelo, montar_modelo
from falhaviva.textos import Textos

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A cota do token do GitHub Actions é de 1.000 consultas por hora para o repositório inteiro, e o
# catálogo e as novas tentativas também gastam (spec 001, ADR-7).
_MAXIMO_DE_CVES = 900


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


class Fonte(Protocol):
    """De onde vêm as respostas; na coleta de verdade, o ``Cliente`` de ``rede``."""

    def baixar_catalogo(self) -> bytes:
        """
        Baixa o catálogo KEV.

        Returns:
            bytes: O JSON do catálogo, sem conferência.
        """

    def baixar_avisos(self, cve: str) -> bytes:
        """
        Baixa os avisos revisados do GHSA de uma CVE.

        Args:
            cve (str): A CVE, já conferida.

        Returns:
            bytes: O JSON da lista de avisos, sem conferência.
        """


@dataclass(frozen=True, slots=True)
class Coleta:
    """
    O resultado de uma coleta.

    Attributes:
        modelo (Modelo): O modelo, pronto para gravar.
        pendencias (Pendencias): O que o relatório aponta a quem mantém o mapa.
        pendencias_de_texto (PendenciasDeTexto): O que ele aponta a quem mantém os textos.
    """

    modelo: Modelo
    pendencias: Pendencias
    pendencias_de_texto: PendenciasDeTexto


# ---------------------------------------------------------------------------
# Coleta
# ---------------------------------------------------------------------------


def coletar(fonte: Fonte, textos: Textos, agora: Callable[[], datetime]) -> Coleta:
    """
    Coleta, confere, classifica e explica.

    Args:
        fonte (Fonte): De onde vêm as respostas.
        textos (Textos): Os textos do projeto, já conferidos.
        agora (Callable[[], datetime]): O momento atual, com fuso.

    Returns:
        Coleta: O modelo e as pendências.

    Raises:
        ErroDeColeta: Se uma etapa falhar ou se o período tiver mais CVEs do que a cota aguenta.
    """
    # Antes da primeira consulta: nada que mude nas fontes depois deste momento conta como visto.
    coletado_em = agora()
    catalogo = ler_catalogo(fonte.baixar_catalogo())

    quantidade = len(catalogo.itens)
    if quantidade > _MAXIMO_DE_CVES:
        raise ErroDeColeta(
            Etapa.AVISOS, f"o período tem {quantidade} CVEs, e o máximo é {_MAXIMO_DE_CVES}"
        )

    # Em sequência, uma consulta por CVE: o catálogo já recusou as repetidas.
    avisos = {
        item.cve: ler_avisos(fonte.baixar_avisos(item.cve), item.cve) for item in catalogo.itens
    }
    classificacoes = classificar_itens(catalogo, avisos)
    explicacoes = {
        item.cve: explicar(
            item,
            avisos[item.cve].pacotes,
            atinge=bool(classificacoes[item.cve].motivos),
            textos=textos,
        )
        for item in catalogo.itens
    }
    return Coleta(
        modelo=montar_modelo(
            catalogo, avisos, classificacoes, explicacoes, textos.verbetes, coletado_em
        ),
        pendencias=levantar_pendencias(catalogo, avisos, classificacoes),
        pendencias_de_texto=levantar_pendencias_de_texto(catalogo, classificacoes, textos),
    )
