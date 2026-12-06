"""
O que é lido por programas: o RSS de cada idioma, o mapa do site e o ``robots.txt``.

O mapa é feito das páginas montadas, e por isso não lista nenhuma que não exista.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time
from email.utils import format_datetime

from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.enderecos import (
    MAPA_DO_SITE,
    Pagina,
    caminho,
    caminho_da_falha,
    endereco,
)
from falhaviva.paginas.frases import nome_do_item, resumo_do_item
from falhaviva.paginas.idiomas import ETIQUETAS, Idioma
from falhaviva.paginas.marcacao import Marcado, html, xml
from falhaviva.paginas.moldura import Folha, Site

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# As falhas do RSS: cerca de quatro meses, no ritmo medido, e um arquivo que não cresce.
_MAXIMO_DE_ITENS = 50


# ---------------------------------------------------------------------------
# RSS
# ---------------------------------------------------------------------------


def _momento(data: date) -> str:
    """
    Escreve uma data como o RSS pede.

    Args:
        data (date): A data.

    Returns:
        str: A meia-noite dela em UTC, na forma da RFC 5322 (``"Fri, 27 Nov 2026 00:00:00 GMT"``).
    """
    return format_datetime(datetime.combine(data, time(), UTC), usegmt=True)


def _item(item: Item, idioma: Idioma) -> Marcado:
    """
    Monta uma falha do RSS.

    Args:
        item (Item): O item, que atinge quem programa.
        idioma (Idioma): O idioma do RSS.

    Returns:
        Marcado: O ``<item>``, com o endereço da página como identificador que não muda.

    Raises:
        ValueError: Se a CVE está fora da forma ou se um texto tem caractere recusado.
    """
    da_pagina = endereco(caminho_da_falha(item.cve, idioma))
    resumo, do_resumo = resumo_do_item(item, idioma)
    # Quem lê o RSS trata a descrição como HTML: ela é escapada para o HTML e de novo para o XML.
    return xml(
        t"<item><title>{nome_do_item(item)} ({item.cve})</title><link>{da_pagina}</link>"
        t'<guid isPermaLink="true">{da_pagina}</guid>'
        t"<pubDate>{_momento(item.entrada)}</pubDate>"
        t'<description xml:lang="{ETIQUETAS[do_resumo]}">{str(html(t"{resumo}"))}</description>'
        t"</item>"
    )


def montar_rss(modelo: Modelo, site: Site, idioma: Idioma) -> Marcado:
    """
    Monta o RSS de um idioma.

    Args:
        modelo (Modelo): O modelo.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma.

    Returns:
        Marcado: O documento, com as falhas mais recentes que atingem quem programa.

    Raises:
        KeyError: Se o idioma não é gerado.
        ValueError: Se uma CVE está fora da forma ou se um texto tem caractere recusado.
    """
    interface = site.interfaces[idioma]
    falhas = [item for item in modelo.itens if item.atinge][:_MAXIMO_DE_ITENS]
    itens = [_item(item, idioma) for item in falhas]
    return xml(
        t'<?xml version="1.0" encoding="utf-8"?>\n'
        t'<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        t"<title>{interface.texto('inicio.titulo')}</title>"
        t"<link>{endereco(caminho(Pagina.INICIAL, idioma))}</link>"
        t"<description>{interface.texto('inicio.descricao')}</description>"
        t"<language>{ETIQUETAS[idioma]}</language>"
        t'<atom:link href="{endereco(caminho(Pagina.RSS, idioma))}" rel="self" '
        t'type="application/rss+xml"/>{itens}</channel></rss>\n'
    )


# ---------------------------------------------------------------------------
# Buscadores
# ---------------------------------------------------------------------------


def montar_mapa(folhas: Iterable[Folha]) -> Marcado:
    """
    Monta o mapa do site.

    Args:
        folhas (Iterable[Folha]): Todas as páginas do site.

    Returns:
        Marcado: O documento, com o endereço de cada página que os buscadores podem guardar.
    """
    enderecos = [
        xml(t"<url><loc>{endereco(folha.caminhos[folha.idioma])}</loc></url>")
        for folha in folhas
        if folha.indexar
    ]
    return xml(
        t'<?xml version="1.0" encoding="utf-8"?>\n'
        t'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{enderecos}</urlset>\n'
    )


def montar_robots() -> str:
    """
    Monta o ``robots.txt``.

    Returns:
        str: O texto, que libera o site inteiro e diz onde está o mapa.
    """
    return f"User-agent: *\nAllow: /\n\nSitemap: {endereco(MAPA_DO_SITE)}\n"
