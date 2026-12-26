"""
O site publicado como deve estar, para os testes da conferência e do comando dela.

O que se espera de cada endereço está escrito aqui, e não é pedido ao código: só o conteúdo vem da
pasta gerada, e a impressão dos estáticos, do pacote.
"""

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from falhaviva.paginas.estaticos import carregar_estaticos
from falhaviva.rede import Visita

# ---------------------------------------------------------------------------
# Cabeçalhos
# ---------------------------------------------------------------------------

# A política, escrita inteira: pedi-la ao código daria razão a um erro dele.
_SEM_MEDICAO = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
    "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
_COM_MEDICAO = (
    "default-src 'none'; script-src 'self' https://www.googletagmanager.com; style-src 'self'; "
    "font-src 'self'; "
    "img-src 'self' https://*.google-analytics.com https://*.googletagmanager.com; "
    "connect-src https://*.google-analytics.com https://*.googletagmanager.com "
    "https://*.analytics.google.com; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)

# Os de toda resposta, com o nome como a mensagem o diz.
GERAIS: Mapping[str, str] = MappingProxyType(
    {
        "Content-Security-Policy": _SEM_MEDICAO,
        "Strict-Transport-Security": "max-age=31536000",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=(), bluetooth=(), "
            "serial=(), accelerometer=(), gyroscope=(), magnetometer=()"
        ),
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
)

# O cache das páginas, que é o padrão da hospedagem, e o dos estáticos.
REVALIDA = "public, max-age=0, must-revalidate"
_CACHE_LONGO = "public, max-age=31536000, immutable"


# ---------------------------------------------------------------------------
# Endereços
# ---------------------------------------------------------------------------


# Na ordem em que são conferidos.
_NOMES_DOS_ESTATICOS = (
    *("estilo.css", "preparo.js", "escolha.js", "painel.js", "consentimento.js", "medicao.js"),
    *("menu.js", "icone.svg", "previa-pt.png", "previa-en.png", "fontes/archivo.woff2"),
    *("fontes/spline-sans-mono.woff2", "fontes/OFL.txt"),
)
_IMPRESSAO = carregar_estaticos().impressao
ESTATICOS = tuple(f"/estaticos/{_IMPRESSAO}/{nome}" for nome in _NOMES_DOS_ESTATICOS)

# A falha mais recente do site de exemplo.
MAIS_RECENTE = "CVE-2026-10001"

# As páginas conferidas em cada idioma, e o que não pode existir no ar.
PAGINAS_PT = ("/", "/falhas/", "/glossario/", f"/falhas/{MAIS_RECENTE}/")
PAGINAS_EN = ("/en/", "/en/flaws/", "/en/glossary/", f"/en/flaws/{MAIS_RECENTE}/")
INEXISTENTE_PT = "/endereco-que-nao-existe/"
INEXISTENTE_EN = "/en/endereco-que-nao-existe/"
INTERNOS = ("/_headers", "/.assetsignore", "/.falhaviva")


# ---------------------------------------------------------------------------
# Respostas
# ---------------------------------------------------------------------------


def _ler(site: Path, caminho: str) -> bytes:
    """
    Lê o arquivo de um endereço.

    Args:
        site (Path): A pasta do site gerado.
        caminho (str): O endereço, a partir da raiz.

    Returns:
        bytes: O conteúdo.
    """
    nome = f"{caminho}index.html" if caminho.endswith("/") else caminho
    return (site / nome.removeprefix("/")).read_bytes()


def respostas(site: Path, *, ingles: bool = False, medicao: bool = False) -> dict[str, Visita]:
    """
    Dá a resposta certa de cada endereço, na ordem em que a conferência os pede.

    Cada uma só tem os cabeçalhos que são conferidos: um a mais esconderia uma conferência errada.

    Args:
        site (Path): A pasta do site gerado.
        ingles (bool, optional): Se o inglês foi gerado. Padrão: não.
        medicao (bool, optional): Se as páginas têm medição. Padrão: não.

    Returns:
        dict[str, Visita]: A resposta, pelo endereço.
    """
    gerais = {nome.lower(): valor for nome, valor in GERAIS.items()}
    if medicao:
        gerais["content-security-policy"] = _COM_MEDICAO
    revalida = {"cache-control": REVALIDA}
    certas: dict[str, Visita] = {}

    idiomas = [(PAGINAS_PT, "/rss.xml"), (PAGINAS_EN, "/en/rss.xml")][: 2 if ingles else 1]
    for paginas, rss in idiomas:
        for pagina in paginas:
            certas[pagina] = Visita(200, gerais | revalida, _ler(site, pagina))
        certas[rss] = Visita(200, revalida, _ler(site, rss))
    for arquivo in ("/sitemap.xml", "/.well-known/security.txt"):
        certas[arquivo] = Visita(200, revalida, _ler(site, arquivo))
    certas["/robots.txt"] = Visita(200, {}, _ler(site, "/robots.txt"))
    for estatico in ESTATICOS:
        cache = {"cache-control": _CACHE_LONGO}
        certas[estatico] = Visita(200, gerais | cache, _ler(site, estatico))
    certas[INEXISTENTE_PT] = Visita(404, gerais, _ler(site, "/404.html"))
    if ingles:
        certas[INEXISTENTE_EN] = Visita(404, gerais, _ler(site, "/en/404.html"))
    certas["/falhas"] = Visita(307, {"location": "/falhas/"}, b"")
    if ingles:
        certas["/en/flaws"] = Visita(307, {"location": "/en/flaws/"}, b"")
    for interno in INTERNOS:
        certas[interno] = Visita(404, {}, b"")
    return certas
