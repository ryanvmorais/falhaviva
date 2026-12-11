"""
Endereços do site, de cada página por idioma e de fora.

Os endereços das páginas são estáveis: mudar um quebra as ligações que já existem. O que vem do
modelo e entra num endereço passa antes pela conferência de forma fechada.
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from urllib.parse import urlsplit

from falhaviva.identificador import eh_identificador_cve
from falhaviva.paginas.calendario import Mes
from falhaviva.paginas.idiomas import Idioma
from falhaviva.textos import eh_codigo_de_verbete

# ---------------------------------------------------------------------------
# De fora
# ---------------------------------------------------------------------------

CATALOGO_KEV = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
AVISOS_DO_GITHUB = "https://github.com/advisories"
TERMOS_DA_CVE = "https://www.cve.org/Legal/TermsOfUse"
CODIGO = "https://github.com/ryanvmorais/falhaviva"

# Por onde relatar uma falha do próprio projeto.
RELATO_PRIVADO = f"{CODIGO}/security/advisories/new"
POLITICA_DE_SEGURANCA = f"{CODIGO}/blob/main/SECURITY.md"

# As páginas do site do domínio-pai. A newsletter só existe em português.
NEWSLETTER = "https://ryanmorais.com.br/newsletter/"
POLITICA_DE_PRIVACIDADE: Mapping[Idioma, str] = MappingProxyType(
    {
        Idioma.PT: "https://ryanmorais.com.br/politica-de-privacidade/",
        Idioma.EN: "https://ryanmorais.com.br/en/privacy-policy/",
    }
)

# As outras ferramentas do rodapé. O Tokenômetro só existe em português; as outras têm a página em
# inglês em /en/.
TOKENOMETRO = "https://tokenometro.ryanmorais.com.br/"
VIGIAS: tuple[tuple[str, Mapping[Idioma, str]], ...] = tuple(
    (
        nome,
        MappingProxyType(
            {
                Idioma.PT: f"https://{nome.lower()}.ryanmorais.com.br/",
                Idioma.EN: f"https://{nome.lower()}.ryanmorais.com.br/en/",
            }
        ),
    )
    for nome in ("WebVigil", "MailVigil", "TLSVigil")
)

# O registro de uma CVE no NVD; o identificador conferido entra no fim.
_REGISTRO_NO_NVD = "https://nvd.nist.gov/vuln/detail/"

# O domínio do NVD, que o catálogo põe nas notas de todo item e que não é o aviso do fabricante.
DOMINIO_DO_NVD = "nvd.nist.gov"


# ---------------------------------------------------------------------------
# Do site
# ---------------------------------------------------------------------------


SITE = "https://falhaviva.ryanmorais.com.br"

MAPA_DO_SITE = "/sitemap.xml"
ROBOTS = "/robots.txt"
SECURITY_TXT = "/.well-known/security.txt"

# O que a hospedagem lê da pasta, e não serve.
CABECALHOS = "/_headers"
EXCLUSOES = "/.assetsignore"


class Pagina(StrEnum):
    """
    Uma página que existe uma vez por idioma.

    Attributes:
        INICIAL (str): A inicial.
        LISTA (str): A lista completa. A página de cada falha fica dentro dela.
        GLOSSARIO (str): O glossário.
        RSS (str): O RSS.
        ERRO (str): A página de erro.
    """

    INICIAL = "inicial"
    LISTA = "lista"
    GLOSSARIO = "glossario"
    RSS = "rss"
    ERRO = "erro"


_CAMINHOS: Mapping[Idioma, Mapping[Pagina, str]] = MappingProxyType(
    {
        Idioma.PT: MappingProxyType(
            {
                Pagina.INICIAL: "/",
                Pagina.LISTA: "/falhas/",
                Pagina.GLOSSARIO: "/glossario/",
                Pagina.RSS: "/rss.xml",
                Pagina.ERRO: "/404.html",
            }
        ),
        Idioma.EN: MappingProxyType(
            {
                Pagina.INICIAL: "/en/",
                Pagina.LISTA: "/en/flaws/",
                Pagina.GLOSSARIO: "/en/glossary/",
                Pagina.RSS: "/en/rss.xml",
                Pagina.ERRO: "/en/404.html",
            }
        ),
    }
)


# ---------------------------------------------------------------------------
# Conferência
# ---------------------------------------------------------------------------


def _conferir_cve(cve: str) -> str:
    """
    Confere uma CVE que vai entrar num endereço.

    Args:
        cve (str): O identificador.

    Returns:
        str: O mesmo identificador.

    Raises:
        ValueError: Se não for um identificador CVE.
    """
    if not eh_identificador_cve(cve):
        raise ValueError("o endereço precisa de um identificador CVE")
    return cve


# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------


def caminho(pagina: Pagina, idioma: Idioma) -> str:
    """
    Dá o caminho de uma página.

    Args:
        pagina (Pagina): A página.
        idioma (Idioma): O idioma dela.

    Returns:
        str: O caminho, a partir da raiz do site.
    """
    return _CAMINHOS[idioma][pagina]


def caminho_da_falha(cve: str, idioma: Idioma) -> str:
    """
    Dá o caminho da página de uma falha.

    Args:
        cve (str): O identificador.
        idioma (Idioma): O idioma da página.

    Returns:
        str: O caminho, a partir da raiz do site.

    Raises:
        ValueError: Se não for um identificador CVE.
    """
    return f"{caminho(Pagina.LISTA, idioma)}{_conferir_cve(cve)}/"


def ancora_do_verbete(codigo: str) -> str:
    """
    Dá a âncora de um verbete, no glossário.

    Args:
        codigo (str): O código do verbete.

    Returns:
        str: A âncora, sem o ``#``: o próprio código.

    Raises:
        ValueError: Se não for um código de verbete.
    """
    if not eh_codigo_de_verbete(codigo):
        raise ValueError("a âncora precisa de um código de verbete")
    return codigo


def caminho_do_verbete(codigo: str, idioma: Idioma) -> str:
    """
    Dá o caminho de um verbete.

    Args:
        codigo (str): O código do verbete.
        idioma (Idioma): O idioma da página.

    Returns:
        str: O caminho do glossário, com a âncora.

    Raises:
        ValueError: Se não for um código de verbete.
    """
    return f"{caminho(Pagina.GLOSSARIO, idioma)}#{ancora_do_verbete(codigo)}"


def ancora_do_mes(mes: Mes) -> str:
    """
    Dá a âncora de um mês, na lista completa.

    Args:
        mes (Mes): O mês.

    Returns:
        str: A âncora, sem o ``#`` (``"m2026-11"``).
    """
    return f"m{mes.ano:04}-{mes.numero:02}"


# ---------------------------------------------------------------------------
# Endereços inteiros
# ---------------------------------------------------------------------------


def endereco(do_site: str) -> str:
    """
    Dá o endereço inteiro de um caminho do site.

    Args:
        do_site (str): O caminho, a partir da raiz do site.

    Returns:
        str: O endereço, com o domínio.

    Raises:
        ValueError: Se não for um caminho a partir da raiz.
    """
    # Com "//", o navegador leria o começo do caminho como outro domínio.
    if not do_site.startswith("/") or do_site.startswith("//"):
        raise ValueError("o caminho começa por uma barra só")
    return f"{SITE}{do_site}"


def registro_no_nvd(cve: str) -> str:
    """
    Dá o endereço do registro de uma CVE no NVD.

    Args:
        cve (str): O identificador.

    Returns:
        str: O endereço.

    Raises:
        ValueError: Se não for um identificador CVE.
    """
    return f"{_REGISTRO_NO_NVD}{_conferir_cve(cve)}"


def dominio(endereco_de_fora: str) -> str:
    """
    Dá o domínio de um endereço, para o texto da ligação.

    Args:
        endereco_de_fora (str): O endereço, já conferido.

    Returns:
        str: O domínio, em minúsculas.

    Raises:
        ValueError: Se o endereço não tiver domínio.
    """
    nome = urlsplit(endereco_de_fora).hostname
    if not nome:
        raise ValueError("o endereço não tem domínio")
    return nome
