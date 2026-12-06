"""
Testes dos endereços do site, das páginas e de fora.

Os endereços são estáveis, e por isso cada um está escrito aqui por extenso. Isolamento: funções
puras; nenhum endereço é consultado.
"""

import pytest

from falhaviva.paginas.calendario import Mes
from falhaviva.paginas.enderecos import (
    AVISOS_DO_GITHUB,
    CABECALHOS,
    CATALOGO_KEV,
    CODIGO,
    EXCLUSOES,
    MAPA_DO_SITE,
    NEWSLETTER,
    POLITICA_DE_PRIVACIDADE,
    POLITICA_DE_SEGURANCA,
    RELATO_PRIVADO,
    ROBOTS,
    SECURITY_TXT,
    SITE,
    TERMOS_DA_CVE,
    Pagina,
    ancora_do_mes,
    ancora_do_verbete,
    caminho,
    caminho_da_falha,
    caminho_do_verbete,
    dominio,
    endereco,
    registro_no_nvd,
)
from falhaviva.paginas.idiomas import Idioma

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_CVE = "CVE-2026-40217"

# O que não pode entrar num endereço no lugar de uma CVE.
_CVES_RECUSADAS = ["", "cve-2026-40217", "CVE-2026-40217/", "../CVE-2026-40217", "CVE-2026-1 2"]


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pagina", "pt", "en"),
    [
        (Pagina.INICIAL, "/", "/en/"),
        (Pagina.LISTA, "/falhas/", "/en/flaws/"),
        (Pagina.GLOSSARIO, "/glossario/", "/en/glossary/"),
        (Pagina.RSS, "/rss.xml", "/en/rss.xml"),
        (Pagina.ERRO, "/404.html", "/en/404.html"),
    ],
)
def test_o_caminho_de_cada_pagina(pagina: Pagina, pt: str, en: str) -> None:
    assert caminho(pagina, Idioma.PT) == pt
    assert caminho(pagina, Idioma.EN) == en


def test_nenhum_caminho_se_repete() -> None:
    caminhos = [caminho(pagina, idioma) for pagina in Pagina for idioma in Idioma]
    assert len(caminhos) == 10
    assert len(set(caminhos)) == 10


def test_os_caminhos_que_nao_tem_idioma() -> None:
    assert (MAPA_DO_SITE, ROBOTS) == ("/sitemap.xml", "/robots.txt")
    assert SECURITY_TXT == "/.well-known/security.txt"
    assert (CABECALHOS, EXCLUSOES) == ("/_headers", "/.assetsignore")


def test_o_caminho_da_falha() -> None:
    """Controle positivo das CVEs recusadas."""
    assert caminho_da_falha(_CVE, Idioma.PT) == "/falhas/CVE-2026-40217/"
    assert caminho_da_falha(_CVE, Idioma.EN) == "/en/flaws/CVE-2026-40217/"


@pytest.mark.parametrize("cve", _CVES_RECUSADAS)
def test_recusa_o_caminho_do_que_nao_e_uma_cve(cve: str) -> None:
    with pytest.raises(ValueError, match=r"^o endereço precisa de um identificador CVE$"):
        caminho_da_falha(cve, Idioma.PT)


# ---------------------------------------------------------------------------
# Âncoras
# ---------------------------------------------------------------------------


def test_a_ancora_e_o_caminho_do_verbete() -> None:
    """Controle positivo dos códigos recusados."""
    assert ancora_do_verbete("sem-senha") == "sem-senha"
    assert caminho_do_verbete("sem-senha", Idioma.PT) == "/glossario/#sem-senha"
    assert caminho_do_verbete("sem-senha", Idioma.EN) == "/en/glossary/#sem-senha"


@pytest.mark.parametrize("codigo", ["", "Sem-senha", "sem senha", 'a"b', "a#b", "a-"])
def test_recusa_a_ancora_do_que_nao_e_um_codigo(codigo: str) -> None:
    with pytest.raises(ValueError, match=r"^a âncora precisa de um código de verbete$"):
        ancora_do_verbete(codigo)
    with pytest.raises(ValueError, match=r"^a âncora precisa de um código de verbete$"):
        caminho_do_verbete(codigo, Idioma.PT)


@pytest.mark.parametrize(
    ("mes", "ancora"), [(Mes(2026, 11), "m2026-11"), (Mes(2026, 3), "m2026-03")]
)
def test_a_ancora_do_mes(mes: Mes, ancora: str) -> None:
    assert ancora_do_mes(mes) == ancora


# ---------------------------------------------------------------------------
# Endereços inteiros
# ---------------------------------------------------------------------------


def test_o_endereco_inteiro() -> None:
    """Controle positivo dos caminhos recusados."""
    assert SITE == "https://falhaviva.ryanmorais.com.br"
    assert endereco("/") == "https://falhaviva.ryanmorais.com.br/"
    assert endereco("/en/rss.xml") == "https://falhaviva.ryanmorais.com.br/en/rss.xml"


@pytest.mark.parametrize("do_site", ["", "en/", "//example.com/", ".example.com/"])
def test_recusa_o_que_nao_e_um_caminho(do_site: str) -> None:
    with pytest.raises(ValueError, match=r"^o caminho começa por uma barra só$"):
        endereco(do_site)


def test_o_registro_no_nvd() -> None:
    """Controle positivo das CVEs recusadas."""
    assert registro_no_nvd(_CVE) == "https://nvd.nist.gov/vuln/detail/CVE-2026-40217"


@pytest.mark.parametrize("cve", _CVES_RECUSADAS)
def test_recusa_o_registro_do_que_nao_e_uma_cve(cve: str) -> None:
    with pytest.raises(ValueError, match=r"^o endereço precisa de um identificador CVE$"):
        registro_no_nvd(cve)


@pytest.mark.parametrize(
    ("de_fora", "esperado"),
    [
        ("https://example.com", "example.com"),
        ("https://Docs.Example.com/a?b=https://outro.example#c", "docs.example.com"),
    ],
)
def test_o_dominio_de_um_endereco(de_fora: str, esperado: str) -> None:
    assert dominio(de_fora) == esperado


@pytest.mark.parametrize("de_fora", ["", "/falhas/", "https:///a"])
def test_recusa_o_endereco_sem_dominio(de_fora: str) -> None:
    with pytest.raises(ValueError, match=r"^o endereço não tem domínio$"):
        dominio(de_fora)


def test_os_enderecos_de_fora() -> None:
    assert CATALOGO_KEV == "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
    assert AVISOS_DO_GITHUB == "https://github.com/advisories"
    assert TERMOS_DA_CVE == "https://www.cve.org/Legal/TermsOfUse"
    assert CODIGO == "https://github.com/ryanvmorais/falhaviva"
    assert RELATO_PRIVADO == "https://github.com/ryanvmorais/falhaviva/security/advisories/new"
    assert POLITICA_DE_SEGURANCA == "https://github.com/ryanvmorais/falhaviva/blob/main/SECURITY.md"
    assert NEWSLETTER == "https://ryanmorais.com.br/newsletter/"
    assert POLITICA_DE_PRIVACIDADE == {
        Idioma.PT: "https://ryanmorais.com.br/politica-de-privacidade/",
        Idioma.EN: "https://ryanmorais.com.br/en/privacy-policy/",
    }
