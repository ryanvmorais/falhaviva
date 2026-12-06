"""
Testes do RSS, do mapa do site e do ``robots.txt``.

Os documentos são lidos por um leitor de XML, e o texto hostil é comparado com o que o leitor
devolve: só assim se vê o que chega a quem assina o RSS. Isolamento: modelos montados à mão e os
textos versionados da interface.
"""

from xml.etree import ElementTree

import pytest

from falhaviva.modelo import Modelo
from falhaviva.paginas.erro import montar_erro
from falhaviva.paginas.falha import montar_falha
from falhaviva.paginas.feed import montar_mapa, montar_robots, montar_rss
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial
from falhaviva.paginas.marcacao import Marcado
from falhaviva.paginas.moldura import Folha, Site
from tests.construtores import item_do_modelo, item_que_nao_atinge
from tests.paginas import SITE, SO_PORTUGUES, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_ATOM = "{http://www.w3.org/2005/Atom}"
_MAPA = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _ler_xml(documento: Marcado) -> ElementTree.Element:
    """
    Lê um documento como quem o recebe: dos bytes, com a codificação que ele diz ter.

    Args:
        documento (Marcado): O documento.

    Returns:
        ElementTree.Element: A raiz.
    """
    # O documento é do projeto, e não de uma fonte.
    return ElementTree.fromstring(str(documento).encode())  # noqa: S314


def _itens(*itens: object, idioma: Idioma = Idioma.PT) -> list[ElementTree.Element]:
    """
    Lê as falhas do RSS de um modelo.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.

    Returns:
        list[ElementTree.Element]: Os ``<item>``, na ordem.
    """
    return _ler_xml(montar_rss(montar_modelo(*itens), SITE, idioma)).findall("channel/item")


def _campos(elemento: ElementTree.Element) -> list[tuple[str, str | None]]:
    """
    Lê os elementos de dentro de um elemento.

    Args:
        elemento (ElementTree.Element): O elemento.

    Returns:
        list[tuple[str, str | None]]: O nome e o texto de cada um.
    """
    return [(filho.tag, filho.text) for filho in elemento]


def _folhas(modelo: Modelo, site: Site) -> list[Folha]:
    """
    Monta uma página de cada espécie, em cada idioma do site.

    Args:
        modelo (Modelo): O modelo, com um item que atinge quem programa.
        site (Site): O site.

    Returns:
        list[Folha]: As páginas.
    """
    return [
        folha
        for idioma in site.interfaces
        for folha in (
            montar_inicial(modelo, site, idioma),
            montar_erro(modelo, site, idioma),
            montar_falha(modelo.itens[0], modelo, site, idioma),
        )
    ]


# ---------------------------------------------------------------------------
# RSS
# ---------------------------------------------------------------------------


def test_o_documento_comeca_pela_declaracao_de_xml() -> None:
    linhas = str(montar_rss(montar_modelo(), SITE, Idioma.PT)).split("\n")
    assert linhas[0] == '<?xml version="1.0" encoding="utf-8"?>'
    assert linhas[1].startswith('<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">')
    assert linhas[2:] == [""]


@pytest.mark.parametrize(
    ("idioma", "titulo", "descricao", "inicial", "etiqueta", "rss"),
    [
        (
            Idioma.PT,
            "FalhaViva: painel de vulnerabilidades (CVEs) exploradas",
            "Painel das vulnerabilidades (CVEs) que já estão sendo exploradas e atingem quem "
            "programa: o que entrou na semana e o que fazer em cada uma.",
            "https://falhaviva.ryanmorais.com.br/",
            "pt-BR",
            "https://falhaviva.ryanmorais.com.br/rss.xml",
        ),
        (
            Idioma.EN,
            "FalhaViva: exploited vulnerabilities (CVEs) dashboard",
            "Dashboard of the vulnerabilities (CVEs) already being exploited that affect "
            "developers: what came in this week and what to do about each one.",
            "https://falhaviva.ryanmorais.com.br/en/",
            "en",
            "https://falhaviva.ryanmorais.com.br/en/rss.xml",
        ),
    ],
)
def test_o_canal_de_cada_idioma(
    idioma: Idioma, titulo: str, descricao: str, inicial: str, etiqueta: str, rss: str
) -> None:
    raiz = _ler_xml(montar_rss(montar_modelo(item_que_nao_atinge()), SITE, idioma))
    [canal] = raiz
    assert (raiz.tag, raiz.attrib, canal.tag) == ("rss", {"version": "2.0"}, "channel")
    assert _campos(canal) == [
        ("title", titulo),
        ("link", inicial),
        ("description", descricao),
        ("language", etiqueta),
        (f"{_ATOM}link", None),
    ]
    assert canal[-1].attrib == {"href": rss, "rel": "self", "type": "application/rss+xml"}


def test_uma_falha_em_portugues() -> None:
    [item] = _itens(item_do_modelo())
    endereco = "https://falhaviva.ryanmorais.com.br/falhas/CVE-2026-10001/"
    assert _campos(item) == [
        ("title", "Exemplo Servidor (CVE-2026-10001)"),
        ("link", endereco),
        ("guid", endereco),
        ("pubDate", "Fri, 27 Nov 2026 00:00:00 GMT"),
        ("description", "O servidor de exemplo tem uma falha."),
    ]
    assert item[2].attrib == {"isPermaLink": "true"}
    assert item[4].attrib == {_LANG: "pt-BR"}


def test_uma_falha_em_ingles() -> None:
    [item] = _itens(item_do_modelo(), idioma=Idioma.EN)
    endereco = "https://falhaviva.ryanmorais.com.br/en/flaws/CVE-2026-10001/"
    assert [item[1].text, item[2].text] == [endereco, endereco]
    assert item[4].text == "Exemplo Servidor contains a vulnerability."
    assert item[4].attrib == {_LANG: "en"}


def test_a_falha_sem_resumo_traz_a_descricao_marcada_como_ingles() -> None:
    [item] = _itens(item_do_modelo(resumo={}))
    assert item[4].text == "Exemplo Servidor contains a vulnerability."
    assert item[4].attrib == {_LANG: "en"}


@pytest.mark.parametrize(
    ("entrada", "momento"),
    [
        ("2025-12-01", "Mon, 01 Dec 2025 00:00:00 GMT"),
        ("2026-02-28", "Sat, 28 Feb 2026 00:00:00 GMT"),
        ("2026-05-10", "Sun, 10 May 2026 00:00:00 GMT"),
    ],
)
def test_a_data_e_a_meia_noite_em_utc_com_os_nomes_em_ingles(entrada: str, momento: str) -> None:
    [item] = _itens(item_do_modelo(entrada=entrada))
    assert item[3].text == momento


def test_so_entram_as_que_atingem_quem_programa_na_ordem_do_modelo() -> None:
    itens = _itens(
        item_do_modelo(cve="CVE-2026-20002"),
        item_que_nao_atinge(cve="CVE-2026-30001"),
        item_do_modelo(cve="CVE-2026-20001", entrada="2026-11-26"),
    )
    assert [item[0].text for item in itens] == [
        "Exemplo Servidor (CVE-2026-20002)",
        "Exemplo Servidor (CVE-2026-20001)",
    ]


@pytest.mark.parametrize(("quantas", "no_rss"), [(49, 49), (50, 50), (51, 50)])
def test_o_limite_sao_as_50_primeiras_que_atingem(quantas: int, no_rss: int) -> None:
    """Os que não atingem vêm antes e não ocupam lugar."""
    itens = _itens(
        *(item_que_nao_atinge(cve=f"CVE-2026-{30000 + n}") for n in range(3)),
        *(item_do_modelo(cve=f"CVE-2026-{20000 + n}") for n in range(quantas)),
    )
    assert [item[0].text for item in itens] == [
        f"Exemplo Servidor (CVE-2026-{20000 + n})" for n in range(no_rss)
    ]


def test_o_texto_hostil_chega_como_texto() -> None:
    """O título é texto; a descrição é lida como HTML, e o que ela mostra é o texto da fonte."""
    hostil = '<script>alert("x")</script> & ]]>'
    [item] = _itens(item_do_modelo(produto=hostil, descricao=hostil, resumo={}))
    assert item[0].text == f"Exemplo {hostil} (CVE-2026-10001)"
    assert item[4].text == "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; ]]&gt;"
    # Controle: um texto sem nada disso chega igual aos dois.
    [comum] = _itens(item_do_modelo(produto="comum", descricao="comum", resumo={}))
    assert (comum[0].text, comum[4].text) == ("Exemplo comum (CVE-2026-10001)", "comum")


def test_recusa_o_idioma_que_nao_e_gerado() -> None:
    with pytest.raises(KeyError):
        montar_rss(montar_modelo(), SO_PORTUGUES, Idioma.EN)
    # Controle: o mesmo site, no idioma que ele tem.
    assert "<rss " in str(montar_rss(montar_modelo(), SO_PORTUGUES, Idioma.PT))


# ---------------------------------------------------------------------------
# Mapa do site
# ---------------------------------------------------------------------------


def test_o_mapa_lista_as_paginas_de_cada_idioma_menos_a_de_erro() -> None:
    folhas = _folhas(montar_modelo(), SITE)
    # Controle: as de erro estão entre as páginas dadas.
    assert [folha.caminhos[folha.idioma] for folha in folhas if not folha.indexar] == [
        "/404.html",
        "/en/404.html",
    ]
    raiz = _ler_xml(montar_mapa(folhas))
    assert raiz.tag == f"{_MAPA}urlset"
    assert [[(loc.tag, loc.text) for loc in url] for url in raiz] == [
        [(f"{_MAPA}loc", f"https://falhaviva.ryanmorais.com.br{caminho}")]
        for caminho in (
            "/",
            "/falhas/CVE-2026-10001/",
            "/en/",
            "/en/flaws/CVE-2026-10001/",
        )
    ]
    assert {url.tag for url in raiz} == {f"{_MAPA}url"}


def test_o_mapa_comeca_pela_declaracao_de_xml() -> None:
    linhas = str(montar_mapa([])).split("\n")
    assert linhas == [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>',
        "",
    ]


# ---------------------------------------------------------------------------
# Robots
# ---------------------------------------------------------------------------


def test_o_robots_libera_tudo_e_diz_onde_esta_o_mapa() -> None:
    assert montar_robots() == (
        "User-agent: *\n"
        "Allow: /\n"
        "\n"
        "Sitemap: https://falhaviva.ryanmorais.com.br/sitemap.xml\n"
    )
