"""
Testes da conferência do site montado.

Um site mínimo, escrito à mão nos dois idiomas, passa inteiro, e é o controle de todos: cada teste
de recusa troca um trecho de uma página dele e confere a mensagem toda. Ao lado de cada regra estão
as formas vizinhas que ela aceita. Isolamento: nada é gravado nem usa a rede.
"""

import gzip
import random
import re
from collections.abc import Mapping
from types import MappingProxyType

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas import conferencia as modulo
from falhaviva.paginas.conferencia import Conferencia, conferir, eh_pagina
from falhaviva.paginas.idiomas import ETIQUETAS, Idioma
from falhaviva.paginas.politica import diretivas

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_DOMINIO = "https://falhaviva.ryanmorais.com.br"
_ESTATICOS = "/estaticos/abc"
_FOLHA = f"{_ESTATICOS}/estilo.css"
_FONTE = f"{_ESTATICOS}/fontes/uma.woff2"
_PAINEL = f"{_ESTATICOS}/painel.js"
_ESCOLHA = f"{_ESTATICOS}/escolha.js"

# A mesma página em cada idioma, com o título dela.
_PAGINAS = (
    ({Idioma.PT: "/", Idioma.EN: "/en/"}, {Idioma.PT: "Início", Idioma.EN: "Home"}),
    ({Idioma.PT: "/falhas/", Idioma.EN: "/en/flaws/"}, {Idioma.PT: "Lista", Idioma.EN: "List"}),
    (
        {
            Idioma.PT: "/falhas/CVE-2026-10001/",
            Idioma.EN: "/en/flaws/CVE-2026-10001/",
        },
        # O mesmo título nos dois idiomas, que é aceito.
        {Idioma.PT: "CVE-2026-10001", Idioma.EN: "CVE-2026-10001"},
    ),
)
_ERROS = {Idioma.PT: "/404.html", Idioma.EN: "/en/404.html"}

# A imagem que aparece quando alguém compartilha o endereço de uma página.
_IMAGEM = f"{_ESTATICOS}/previa.png"
_PREVIA = f'<meta property="og:image" content="{_DOMINIO}{_IMAGEM}">'

# A página em que as trocas são feitas.
_LISTA = "/falhas/"

_LIMITE = 200 * 1024
_LIMITE_DA_FALHA = 150 * 1024


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _pagina(idioma: Idioma, titulo: str, marcas: str) -> bytes:
    """
    Escreve uma página.

    Args:
        idioma (Idioma): O idioma.
        titulo (str): O título.
        marcas (str): As marcas de busca.

    Returns:
        bytes: A página.
    """
    return (
        f'<!doctype html><html lang="{ETIQUETAS[idioma]}"><head><meta charset="utf-8">'
        f'<title>{titulo}</title><meta name="description" content="Descrição">'
        f'<meta name="referrer" content="no-referrer">{marcas}'
        f'<link rel="icon" href="{_ESTATICOS}/icone.svg">'
        '<link rel="alternate" type="application/rss+xml" href="/rss.xml">'
        f'<link rel="preload" href="{_FONTE}" as="font" crossorigin>'
        f'<link rel="stylesheet" href="{_FOLHA}"></head>'
        '<body><section><h2 id="aviso">Aviso</h2></section>'
        '<header><a href="/">Início</a>'
        '<a href="https://example.com/" target="_blank" rel="noopener">Fora</a></header>'
        '<main><h1 id="topo">Título</h1><h2>Seção</h2><h3>Parte</h3><h2>Outra</h2>'
        "<p>Texto</p></main><footer><p>Fim</p></footer></body></html>"
    ).encode()


def _marcas(caminhos: Mapping[Idioma, str], idioma: Idioma) -> str:
    """
    Escreve o endereço canônico, as alternativas e a imagem da prévia de uma página.

    Args:
        caminhos (Mapping[Idioma, str]): O caminho dela em cada idioma.
        idioma (Idioma): O idioma.

    Returns:
        str: As marcas.
    """
    alternativas = "".join(
        f'<link rel="alternate" hreflang="{ETIQUETAS[outro]}" href="{_DOMINIO}{do_outro}">'
        for outro, do_outro in caminhos.items()
    )
    padrao = f'<link rel="alternate" hreflang="x-default" href="{_DOMINIO}{caminhos[Idioma.PT]}">'
    canonico = f'<link rel="canonical" href="{_DOMINIO}{caminhos[idioma]}">'
    return f"{canonico}{alternativas}{padrao}{_PREVIA}"


def _montar() -> dict[str, bytes]:
    """
    Monta o site que passa na conferência.

    Returns:
        dict[str, bytes]: O conteúdo de cada arquivo, por caminho.
    """
    site: dict[str, bytes] = {}
    for idioma in Idioma:
        for caminhos, titulos in _PAGINAS:
            marcas = _marcas(caminhos, idioma)
            site[caminhos[idioma]] = _pagina(idioma, titulos[idioma], marcas)
        site[_ERROS[idioma]] = _pagina(idioma, "404", '<meta name="robots" content="noindex">')
    mapa = "".join(
        f"<url><loc>{_DOMINIO}{do_site}</loc></url>"
        for caminhos, _ in _PAGINAS
        for do_site in caminhos.values()
    )
    return site | {
        "/sitemap.xml": f"<urlset>{mapa}</urlset>".encode(),
        "/rss.xml": b"<rss/>",
        _FOLHA: b'@font-face { src: url("fontes/uma.woff2") format("woff2"); }',
        f"{_ESTATICOS}/icone.svg": b"<svg/>",
        _IMAGEM: b"png",
        f"{_ESTATICOS}/painel.js": b"",
        _FONTE: b"fonte",
    }


def _trocar(site: dict[str, bytes], onde: str, antes: str, depois: str) -> dict[str, bytes]:
    """
    Troca um trecho de um arquivo do site.

    Args:
        site (dict[str, bytes]): O site.
        onde (str): O caminho do arquivo.
        antes (str): O trecho, que tem de estar nele uma vez só.
        depois (str): O que entra no lugar.

    Returns:
        dict[str, bytes]: O site com a troca.
    """
    texto = site[onde].decode()
    assert texto.count(antes) == 1
    return site | {onde: texto.replace(antes, depois).encode()}


def _com(trecho: str) -> dict[str, bytes]:
    """
    Monta o site com um trecho a mais no conteúdo da lista.

    Args:
        trecho (str): O trecho.

    Returns:
        dict[str, bytes]: O site.
    """
    return _trocar(_montar(), _LISTA, "<p>Texto</p>", f"<p>Texto</p>{trecho}")


def _mensagem(site: Mapping[str, bytes]) -> str:
    """
    Confere um site que tem de ser recusado.

    Args:
        site (Mapping[str, bytes]): O site.

    Returns:
        str: A mensagem, sem a etapa.
    """
    with pytest.raises(ErroDeColeta) as erro:
        conferir(site)
    assert erro.value.etapa is Etapa.CONFERENCIA
    return erro.value.mensagem


def _so_em_portugues() -> dict[str, bytes]:
    """
    Monta o site só em português, sem nenhuma menção ao inglês.

    Returns:
        dict[str, bytes]: O site.
    """
    site = {onde: corpo for onde, corpo in _montar().items() if not onde.startswith("/en/")}
    for caminhos, _ in _PAGINAS:
        onde = caminhos[Idioma.PT]
        marcas = _marcas(caminhos, Idioma.PT)
        canonico = f'<link rel="canonical" href="{_DOMINIO}{onde}">'
        site = _trocar(site, onde, marcas, f"{canonico}{_PREVIA}")
        do_ingles = f"<url><loc>{_DOMINIO}{caminhos[Idioma.EN]}</loc></url>"
        site = _trocar(site, "/sitemap.xml", do_ingles, "")
    return site


# ---------------------------------------------------------------------------
# O site que passa
# ---------------------------------------------------------------------------


def test_o_site_que_passa_e_lido_inteiro() -> None:
    conferido = conferir(_montar())
    assert dict(conferido.paginas) == {Idioma.PT: 4, Idioma.EN: 4}


def test_o_site_de_um_idioma_passa() -> None:
    assert dict(conferir(_so_em_portugues()).paginas) == {Idioma.PT: 4}


def test_o_site_sem_pagina_e_recusado() -> None:
    sem_paginas = {onde: corpo for onde, corpo in _montar().items() if not eh_pagina(onde)}
    assert "/rss.xml" in sem_paginas
    assert _mensagem(sem_paginas) == "o site não tem nenhuma página"


@pytest.mark.parametrize(
    ("do_site", "esperado"),
    [
        ("/", True),
        ("/falhas/CVE-2026-10001/", True),
        ("/404.html", True),
        ("/rss.xml", False),
        ("/robots.txt", False),
        (_FOLHA, False),
    ],
)
def test_so_as_paginas_sao_lidas(do_site: str, esperado: bool) -> None:
    assert eh_pagina(do_site) is esperado


@pytest.mark.parametrize("onde", [do_site for do_site in _montar() if eh_pagina(do_site)])
def test_toda_pagina_e_conferida(onde: str) -> None:
    site = _trocar(_montar(), onde, "<p>Texto</p>", "<p onclick>Texto</p>")
    assert _mensagem(site) == f"{onde}: tem onclick em <p>, que a política não permite"


# ---------------------------------------------------------------------------
# Nada inline e nada de fora
# ---------------------------------------------------------------------------


def test_o_script_escrito_na_pagina_e_recusado() -> None:
    inteiro = f'<script src="{_ESTATICOS}/painel.js"></script>'
    # O texto depois dele não é o conteúdo dele.
    conferir(_com(f"{inteiro}Texto"))
    com_codigo = inteiro.replace("></script>", ">1</script>")
    esperada = f"{_LISTA}: tem script escrito na página"
    assert _mensagem(_com(com_codigo)) == esperada


@pytest.mark.parametrize(
    "marca", ["style", "base", "form", "iframe", "object", "embed", "set", "animate"]
)
def test_a_marca_que_a_politica_nao_permite_e_recusada(marca: str) -> None:
    assert (
        _mensagem(_com(f"<{marca}></{marca}>"))
        == f"{_LISTA}: tem <{marca}>, que a política não permite"
    )


@pytest.mark.parametrize("marca", ["set", "Set", "animate", "ANIMATE"])
def test_a_animacao_que_troca_o_destino_de_um_link_e_recusada(marca: str) -> None:
    # O destino animado não aparece no `href`, que é o que a conferência dos links lê.
    link = '<svg><a href="/">x</a></svg>'
    conferir(_com(link))
    animado = link.replace(">x", f'><{marca} attributeName="href" to="/rss.xml"/>x')
    assert (
        _mensagem(_com(animado)) == f"{_LISTA}: tem <{marca.lower()}>, que a política não permite"
    )


@pytest.mark.parametrize(
    ("marca", "atributo"),
    [
        ("p", "style"),
        ("p", "onclick"),
        ("p", "ONCLICK"),
        ("p", "srcdoc"),
        ("meta", "http-equiv"),
        ("a", "ping"),
        ("a", "referrerpolicy"),
        ("p", "href"),
        ("use", "href"),
        ("use", "xlink:href"),
        ("video", "src"),
        ("img", "srcset"),
        ("link", "imagesrcset"),
        ("p", "data"),
        ("video", "poster"),
        ("td", "background"),
        ("p", "action"),
        ("button", "formaction"),
        ("html", "manifest"),
    ],
)
def test_o_atributo_que_a_politica_nao_permite_e_recusado(marca: str, atributo: str) -> None:
    assert (
        _mensagem(_com(f'<{marca} {atributo}="/rss.xml"></{marca}>'))
        == f"{_LISTA}: tem {atributo.lower()} em <{marca}>, que a política não permite"
    )


# Dentro de um SVG, o navegador lê como marcação o que o leitor lê como texto; no <noscript>, o
# navegador lê como texto o que o leitor lê como marcação.
@pytest.mark.parametrize(
    "marca", ["textarea", "xmp", "noembed", "noframes", "plaintext", "noscript", "TextArea"]
)
@pytest.mark.parametrize("onde", ["{}", "<svg>{}</svg>", "<math>{}</math>"])
def test_a_marca_lida_de_outro_jeito_e_recusada(marca: str, onde: str) -> None:
    trecho = onde.format(f"<{marca}><p onclick>x</p></{marca}>")
    assert (
        _mensagem(_com(trecho))
        == f"{_LISTA}: tem <{marca.lower()}>, que o leitor não lê como o navegador"
    )


@pytest.mark.parametrize(
    "onde",
    [
        "<title>x</title>",
        "<svg><title>x</title></svg>",
        "<SVG><TITLE>x</TITLE></SVG>",
        "<svg><title/></svg>",
        "<math><title>x</title></math>",
    ],
)
def test_o_titulo_fora_do_head_e_recusado(onde: str) -> None:
    assert _mensagem(_com(onde)) == f"{_LISTA}: tem <title> fora do <head>"


def test_o_head_fecha_na_primeira_marca_que_nao_e_dele() -> None:
    # Sem o </head>, o navegador o fecha no <svg> e põe o <title> no corpo, dentro do SVG.
    site = _trocar(_montar(), _LISTA, "<title>Lista</title>", "<svg><title>Lista</title></svg>")
    assert _mensagem(site) == f"{_LISTA}: tem <title> fora do <head>"
    # O controle: as marcas do <head> não o fecham.
    meta = '<meta name="x" content="y"><title>Lista</title>'
    conferir(_trocar(_montar(), _LISTA, "<title>Lista</title>", meta))


@pytest.mark.parametrize("marca", ["html", "head", "body"])
def test_a_marca_que_so_pode_aparecer_uma_vez_e_recusada_na_segunda(marca: str) -> None:
    # Um <head> no corpo deixaria o leitor achar que o <title> seguinte está no <head>.
    trecho = f"<{marca}><svg><title>x</title></svg>"
    assert _mensagem(_com(trecho)) == f"{_LISTA}: tem mais de um <{marca}>"


@pytest.mark.parametrize("onde", ["{}", "<svg>{}</svg>", "<math>{}</math>"])
@pytest.mark.parametrize("fechado", [True, False])
def test_a_secao_cdata_e_recusada(onde: str, fechado: bool) -> None:
    # Fora de um SVG, o navegador a encerra no primeiro `>`, e o leitor, só no `]]>`.
    trecho = onde.format("<![CDATA[ > <p onclick>x</p>" + (" ]]>" if fechado else ""))
    assert (
        _mensagem(_com(trecho))
        == f"{_LISTA}: tem uma seção <![CDATA[, que o leitor não lê como o navegador"
    )


def test_a_outra_declaracao_e_lida_como_o_navegador_le() -> None:
    # O leitor e o navegador a encerram no primeiro `>`: o que vem depois é conferido.
    assert _mensagem(_com("<![if x]><p onclick>x</p>")) == (
        f"{_LISTA}: tem onclick em <p>, que a política não permite"
    )


@pytest.mark.parametrize("atributo", ["class", "data-style", "data-href", "data-onde", "hidden"])
def test_o_atributo_comum_e_aceito(atributo: str) -> None:
    conferir(_com(f'<p {atributo}="/rss.xml"></p>'))


def test_o_atributo_repetido_e_recusado() -> None:
    conferir(_com('<a href="/">Aqui</a>'))
    assert (
        _mensagem(_com('<a href="/" href="/">Aqui</a>'))
        == f"{_LISTA}: tem um atributo repetido em <a>"
    )


def test_a_mensagem_nao_leva_comando_ao_log() -> None:
    assert (
        _mensagem(_com("<p-\x1b##[x on\x1b##[y></p>"))
        == f"{_LISTA}: tem on????y em <p-????x>, que a política não permite"
    )
    assert (
        _mensagem(_com("<p-\x1b##[x a a></p>"))
        == f"{_LISTA}: tem um atributo repetido em <p-????x>"
    )


# Cada recurso, com a marca que o leva e a diretiva que vale para ele.
_RECURSOS = {
    "script-src": ("script", '<script src="{}"></script>'),
    "img-src": ("img", '<img src="{}">'),
    "style-src": ("link", '<link rel="stylesheet" href="{}">'),
    "font-src": ("link", '<link rel="preload" as="font" href="{}">'),
}


@pytest.mark.parametrize("diretiva", list(_RECURSOS))
@pytest.mark.parametrize(
    "destino",
    [
        "https://www.googletagmanager.com/gtag/js",
        f"{_DOMINIO}{_FOLHA}",
        "//example.com/a",
        "estilo.css",
        "data:,",
        "",
    ],
)
def test_o_recurso_de_fora_e_recusado(diretiva: str, destino: str) -> None:
    marca, forma = _RECURSOS[diretiva]
    assert (
        _mensagem(_com(forma.format(destino)))
        == f"{_LISTA}: tem um recurso em <{marca}>, que a política não permite"
    )


@pytest.mark.parametrize("diretiva", list(_RECURSOS))
def test_o_recurso_do_site_e_aceito_so_se_existe(diretiva: str) -> None:
    _, forma = _RECURSOS[diretiva]
    conferir(_com(forma.format(_FONTE)))
    esperada = f"{_LISTA}: carrega um arquivo que não existe"
    assert _mensagem(_com(forma.format(f"{_ESTATICOS}/outro"))) == esperada


@pytest.mark.parametrize("trocada", ["", _PREVIA * 2])
def test_cada_pagina_tem_uma_imagem_na_previa(trocada: str) -> None:
    site = _trocar(_montar(), _LISTA, _PREVIA, trocada)
    assert _mensagem(site) == f"{_LISTA}: não tem o número certo de imagens na prévia"


def test_a_pagina_de_erro_nao_tem_imagem_na_previa() -> None:
    onde = _ERROS[Idioma.PT]
    site = _trocar(_montar(), onde, "</head>", f"{_PREVIA}</head>")
    assert _mensagem(site) == f"{onde}: não tem o número certo de imagens na prévia"


@pytest.mark.parametrize(
    "imagem",
    [
        _IMAGEM,
        f"https://example.com{_IMAGEM}",
        f"http://falhaviva.ryanmorais.com.br{_IMAGEM}",
        f"{_DOMINIO}.example.com{_IMAGEM}",
        f"{_DOMINIO}{_ESTATICOS}/outra.png",
    ],
)
def test_a_imagem_da_previa_e_um_arquivo_do_site(imagem: str) -> None:
    site = _trocar(_montar(), _LISTA, f"{_DOMINIO}{_IMAGEM}", imagem)
    assert _mensagem(site) == f"{_LISTA}: a imagem da prévia não é um arquivo do site"


def _sem_recursos() -> dict[str, bytes]:
    """
    Monta o site sem nenhum recurso nas páginas.

    Returns:
        dict[str, bytes]: O site.
    """
    recurso = re.compile(rb'<link rel="(?:icon|preload|stylesheet)"[^>]*>')
    return {
        onde: recurso.sub(b"", corpo) if eh_pagina(onde) else corpo
        for onde, corpo in _montar().items()
    }


@pytest.mark.parametrize(
    ("diretiva", "marca", "forma"),
    [
        *((diretiva, *recurso) for diretiva, recurso in _RECURSOS.items()),
        ("img-src", "link", '<link rel="icon" href="{}">'),
    ],
)
def test_o_recurso_segue_a_diretiva_dele(
    diretiva: str, marca: str, forma: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = _trocar(_sem_recursos(), _LISTA, "<p>Texto</p>", forma.format(_FONTE))
    # Com as outras diretivas fechadas, passa; com a dele, não.
    inteira = diretivas(medicao=False)
    fechada = dict.fromkeys(inteira, ("'none'",))
    politica: dict[str, tuple[str, ...]] = fechada | {diretiva: inteira[diretiva]}
    monkeypatch.setattr(modulo, "diretivas", lambda medicao: politica)
    conferir(site)
    politica[diretiva] = ("'none'",)
    assert _mensagem(site) == f"{_LISTA}: tem um recurso em <{marca}>, que a política não permite"


@pytest.mark.parametrize(
    "link",
    [
        '<link rel="prefetch" href="/">',
        '<link rel="preload" as="image" href="/rss.xml">',
        '<link rel="preload" href="/rss.xml">',
        '<link rel="stylesheet preload" href="/rss.xml">',
        '<link rel="dns-prefetch" href="https://example.com">',
        '<link href="/rss.xml">',
    ],
)
def test_a_relacao_desconhecida_e_recusada(link: str) -> None:
    assert _mensagem(_com(link)) == f"{_LISTA}: tem uma <link> de relação desconhecida"


# ---------------------------------------------------------------------------
# Folhas de estilo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "regra",
    [
        "url(fontes/uma.woff2)",
        "url('fontes/uma.woff2')",
        'URL( "fontes/uma.woff2" )',
        "url(./fontes/../fontes/uma.woff2)",
        f"url({_FONTE})",
    ],
)
def test_a_folha_carrega_um_arquivo_do_site(regra: str) -> None:
    conferir(_montar() | {_FOLHA: f"p {{ background: {regra}; }}".encode()})


@pytest.mark.parametrize(
    "regra",
    [
        "url(fontes/outra.woff2)",
        "url(uma.woff2)",
        "url(https://example.com/uma.woff2)",
        "url('//example.com/uma.woff2')",
        'URL("data:font/woff2,")',
        "url( 'https://example.com/uma.woff2' )",
        "url()",
    ],
)
def test_a_folha_que_carrega_outra_coisa_e_recusada(regra: str) -> None:
    site = _montar() | {_FOLHA: f"p {{ background: {regra}; }}".encode()}
    assert _mensagem(site) == f"{_FOLHA}: carrega o que não é um arquivo do site"


@pytest.mark.parametrize("regra", ['url("uma\'")', "url(uma", "URL(uma'x)"])
def test_o_endereco_que_a_leitura_nao_entende_e_recusado(regra: str) -> None:
    site = _montar() | {_FOLHA: f"p {{ background: {regra}; }}".encode()}
    assert _mensagem(site) == f"{_FOLHA}: tem um endereço fora da forma"


@pytest.mark.parametrize("regra", ['@import "outra.css";', '@IMPORT "outra.css";'])
def test_a_folha_que_importa_outra_e_recusada(regra: str) -> None:
    site = _montar() | {_FOLHA: regra.encode()}
    assert _mensagem(site) == f"{_FOLHA}: importa outra folha"


# ---------------------------------------------------------------------------
# Ligações
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "destino",
    [
        "/",
        "/rss.xml",
        "/en/flaws/",
        "#topo",
        "/falhas/#topo",
        "/en/404.html#aviso",
    ],
)
def test_a_ligacao_que_existe_e_aceita(destino: str) -> None:
    conferir(_com(f'<a href="{destino}">Aqui</a>'))


@pytest.mark.parametrize("rel", ["noopener", "noopener noreferrer"])
def test_a_ligacao_para_outro_site_abre_outra_aba(rel: str) -> None:
    conferir(_com(f'<a href="https://example.com/#qualquer" target="_blank" rel="{rel}">Fora</a>'))


@pytest.mark.parametrize(
    "atributos",
    [
        "",
        'target="_blank"',
        'rel="noopener"',
        'target="_blank" rel="noreferrer"',
        'target="_self" rel="noopener"',
        'target="outra" rel="noopener"',
    ],
)
def test_a_ligacao_para_outro_site_sem_outra_aba_e_recusada(atributos: str) -> None:
    """Sem o ``noopener``, a página aberta teria acesso à janela de origem."""
    assert (
        _mensagem(_com(f'<a href="https://example.com/" {atributos}>Fora</a>'))
        == f"{_LISTA}: tem uma ligação para outro site que não abre outra aba com noopener"
    )


@pytest.mark.parametrize("destino", ["/", "#topo"])
def test_a_ligacao_do_proprio_site_nao_abre_outra_aba(destino: str) -> None:
    assert (
        _mensagem(_com(f'<a href="{destino}" target="_blank" rel="noopener">Aqui</a>'))
        == f"{_LISTA}: tem target numa ligação do próprio site"
    )


def test_a_ancora_sem_caminho_e_da_propria_pagina() -> None:
    conferir(_com('<p id="daqui"><a href="#daqui">Aqui</a></p>'))
    na_outra = _trocar(_montar(), "/", "<p>Texto</p>", '<p id="daqui">Texto</p>')
    com_ligacao = _com('<a href="#daqui">Aqui</a>')[_LISTA]
    assert (
        _mensagem(na_outra | {_LISTA: com_ligacao})
        == f"{_LISTA}: tem uma ligação para uma âncora que não existe"
    )


def test_a_marca_de_ligacao_sem_endereco_e_aceita() -> None:
    conferir(_com("<a>Aqui</a>"))


@pytest.mark.parametrize(
    "destino",
    [
        "/nada/",
        "/falhas",
        "/falhas/?a=1",
        "falhas/",
        "/nada/#topo",
        "//example.com/",
        "http://example.com/",
        "javascript:void(0)",
        "mailto:alguem@example.com",
    ],
)
def test_a_ligacao_que_nao_existe_e_recusada(destino: str) -> None:
    site = _com(f'<a href="{destino}">Aqui</a>')
    assert _mensagem(site) == f"{_LISTA}: tem uma ligação que não existe"


@pytest.mark.parametrize("destino", ["#nada", "#", "/#nada", "/rss.xml#topo"])
def test_a_ancora_que_nao_existe_e_recusada(destino: str) -> None:
    site = _com(f'<a href="{destino}">Aqui</a>')
    assert _mensagem(site) == f"{_LISTA}: tem uma ligação para uma âncora que não existe"


def test_o_rss_da_cabeca_tem_de_existir() -> None:
    site = _montar()
    del site["/rss.xml"]
    assert _mensagem(site) == "/: tem uma ligação que não existe"


# ---------------------------------------------------------------------------
# Estrutura
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("antes", "depois"),
    [("<main>", "<div>"), ("<main>", "<main></main><main>")],
    ids=["nenhum", "dois"],
)
def test_ha_um_main_so(antes: str, depois: str) -> None:
    site = _trocar(_montar(), _LISTA, antes, depois)
    assert _mensagem(site) == f"{_LISTA}: não tem um <main> só"


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        ('<h1 id="topo">Título</h1>', ""),
        ("<h2>Outra</h2>", "<h1>Outra</h1>"),
        ("<p>Fim</p>", "<h1>Fim</h1>"),
    ],
    ids=["nenhum", "dois", "outro fora do main"],
)
def test_ha_um_h1_so(antes: str, depois: str) -> None:
    site = _trocar(_montar(), _LISTA, antes, depois)
    assert _mensagem(site) == f"{_LISTA}: não tem um <h1> só"


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        ("<h2>Seção</h2>", ""),
        ("<h3>Parte</h3>", "<h4>Parte</h4>"),
        ("<h2>Outra</h2>", "<h2>Outra</h2><h4>Parte</h4>"),
        ('<h2 id="aviso">Aviso</h2>', '<h3 id="aviso">Aviso</h3>'),
        ("<p>Fim</p>", "<h4>Fim</h4>"),
        ("<h2>Outra</h2>", "<h4>Outra</h4><h6>Fim</h6>"),
        ("<h2>Outra</h2>", "<h5>Outra</h5>"),
        ('<h1 id="topo">Título</h1>', '<h2>Antes</h2><h1 id="topo">Título</h1>'),
    ],
    ids=[
        "sem o h2",
        "h4 no lugar",
        "h4 depois",
        "no banner",
        "no rodapé",
        "h6",
        "h5",
        "h2 antes do h1",
    ],
)
def test_o_titulo_que_pula_nivel_e_recusado(antes: str, depois: str) -> None:
    site = _trocar(_montar(), _LISTA, antes, depois)
    assert _mensagem(site) == f"{_LISTA}: tem um título que pula nível"


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        ("<h2>Outra</h2>", "<h4>Outra</h4><h5>Parte</h5><h6>Fim</h6><h2>Outra</h2>"),
        ("<p>Fim</p>", "<h3>Fim</h3>"),
        ("<h3>Parte</h3>", "<hr><header></header>"),
    ],
    ids=["até o h6", "no rodapé", "marcas que só começam por h"],
)
def test_o_titulo_que_desce_um_nivel_e_aceito(antes: str, depois: str) -> None:
    conferir(_trocar(_montar(), _LISTA, antes, depois))


def test_os_titulos_do_rodape_nao_continuam_os_do_main() -> None:
    # O conteúdo termina num h3, mas o h4 do rodapé vem depois do h2 do banner.
    site = _trocar(_montar(), _LISTA, "<h2>Outra</h2>", "<h3>Outra</h3>")
    conferir(site)
    site = _trocar(site, _LISTA, "<p>Fim</p>", "<h4>Fim</h4>")
    assert _mensagem(site) == f"{_LISTA}: tem um título que pula nível"


def test_o_id_repetido_e_recusado() -> None:
    conferir(_com('<p id="outro">Texto</p>'))
    assert _mensagem(_com('<p id="aviso">Texto</p>')) == f"{_LISTA}: tem um id repetido"


# ---------------------------------------------------------------------------
# Busca
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("titulo", ["", "<title></title>", "<title> \n</title>"])
def test_a_pagina_sem_titulo_e_recusada(titulo: str) -> None:
    site = _trocar(_montar(), _LISTA, "<title>Lista</title>", titulo)
    assert _mensagem(site) == f"{_LISTA}: não tem título"


@pytest.mark.parametrize("descricao", ["", '<meta name="description" content=" ">'])
def test_a_pagina_sem_descricao_e_recusada(descricao: str) -> None:
    antes = '<meta name="description" content="Descrição">'
    site = _trocar(_montar(), _LISTA, antes, descricao)
    assert _mensagem(site) == f"{_LISTA}: não tem descrição"


@pytest.mark.parametrize("remetente", ["", '<meta name="referrer" content="origin">'])
def test_a_pagina_que_envia_o_endereco_de_origem_e_recusada(remetente: str) -> None:
    antes = '<meta name="referrer" content="no-referrer">'
    site = _trocar(_montar(), _LISTA, antes, remetente)
    assert _mensagem(site) == f"{_LISTA}: envia o endereço de origem"


@pytest.mark.parametrize(
    "canonico",
    [
        "",
        '<link rel="canonical" href="/falhas/">',
        f'<link rel="canonical" href="{_DOMINIO}/">',
        f'<link rel="canonical" href="{_DOMINIO}/falhas/">' * 2,
    ],
    ids=["nenhum", "sem o domínio", "de outra", "dois"],
)
def test_o_endereco_canonico_e_o_da_pagina(canonico: str) -> None:
    antes = f'<link rel="canonical" href="{_DOMINIO}/falhas/">'
    site = _trocar(_montar(), _LISTA, antes, canonico)
    assert _mensagem(site) == f"{_LISTA}: o endereço canônico não é o dela"


def test_a_pagina_de_erro_nao_tem_endereco_canonico() -> None:
    noindex = '<meta name="robots" content="noindex">'
    canonico = f'<link rel="canonical" href="{_DOMINIO}/404.html">'
    site = _trocar(_montar(), "/404.html", noindex, noindex + canonico)
    assert _mensagem(site) == "/404.html: o endereço canônico não é o dela"


def test_so_a_pagina_de_erro_pede_para_nao_ser_indexada() -> None:
    noindex = '<meta name="robots" content="noindex">'
    mensagem = "só a página de erro pede para não ser indexada"
    for erro in _ERROS.values():
        assert _mensagem(_trocar(_montar(), erro, noindex, "")) == f"{erro}: {mensagem}"
    com_indice = noindex.replace("noindex", "index")
    assert _mensagem(_trocar(_montar(), "/404.html", noindex, com_indice)).endswith(mensagem)
    conferir(_com(com_indice))
    assert _mensagem(_com(noindex)) == f"{_LISTA}: {mensagem}"


def test_o_titulo_repetido_no_mesmo_idioma_e_recusado() -> None:
    site = _trocar(_montar(), _LISTA, "<title>Lista</title>", "<title>Início</title>")
    assert _mensagem(site) == f"{_LISTA}: tem o título de outra página do mesmo idioma"


# ---------------------------------------------------------------------------
# Idiomas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("etiqueta", ['lang="pt"', 'lang="fr"', 'lang=""', ""])
def test_a_pagina_que_nao_diz_o_idioma_e_recusada(etiqueta: str) -> None:
    site = _trocar(_montar(), _LISTA, '<html lang="pt-BR">', f"<html {etiqueta}>")
    assert _mensagem(site) == f"{_LISTA}: não diz o idioma"


def _alternativa(etiqueta: str, do_site: str) -> str:
    """
    Escreve uma alternativa de idioma.

    Args:
        etiqueta (str): A etiqueta.
        do_site (str): O caminho da outra página.

    Returns:
        str: A marca.
    """
    return f'<link rel="alternate" hreflang="{etiqueta}" href="{_DOMINIO}{do_site}">'


_EM_PT = _alternativa("pt-BR", "/falhas/")
_EM_EN = _alternativa("en", "/en/flaws/")
_PADRAO = _alternativa("x-default", "/falhas/")


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        (_EM_PT, ""),
        (_EM_EN, ""),
        (_PADRAO, ""),
        (_EM_EN, _EM_EN * 2),
        (_EM_EN, _EM_EN + _alternativa("fr", "/en/flaws/")),
    ],
    ids=["sem a própria", "sem a outra", "sem a padrão", "repetida", "a mais"],
)
def test_ha_uma_alternativa_por_idioma(antes: str, depois: str) -> None:
    site = _trocar(_montar(), _LISTA, antes, depois)
    assert _mensagem(site) == f"{_LISTA}: não tem uma alternativa por idioma"


def test_sem_outro_idioma_nao_ha_alternativa() -> None:
    canonico = f'<link rel="canonical" href="{_DOMINIO}/falhas/">'
    site = _trocar(_so_em_portugues(), _LISTA, canonico, canonico + _EM_PT)
    assert _mensagem(site) == f"{_LISTA}: não tem uma alternativa por idioma"


def test_a_pagina_de_erro_nao_tem_alternativa() -> None:
    noindex = '<meta name="robots" content="noindex">'
    site = _trocar(_montar(), "/404.html", noindex, noindex + _alternativa("pt-BR", "/404.html"))
    assert _mensagem(site) == "/404.html: não tem uma alternativa por idioma"


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        (_EM_EN, _alternativa("en", "/en/")),
        (_EM_EN, _alternativa("en", "/en/nada/")),
        (_EM_EN, '<link rel="alternate" hreflang="en" href="/en/flaws/">'),
        (_EM_PT, _alternativa("pt-BR", "/")),
        (_PADRAO, _alternativa("x-default", "/en/flaws/")),
        (_EM_PT + _EM_EN, _alternativa("pt-BR", "/en/flaws/") + _alternativa("en", "/falhas/")),
    ],
    ids=["outra página", "que não existe", "sem o domínio", "própria", "padrão", "trocadas"],
)
def test_a_alternativa_que_nao_volta_e_recusada(antes: str, depois: str) -> None:
    site = _trocar(_montar(), _LISTA, antes, depois)
    assert _mensagem(site) == f"{_LISTA}: tem uma alternativa de idioma que não volta"


def test_a_alternativa_igual_nas_duas_tem_de_dizer_o_endereco_de_cada_uma() -> None:
    # As duas listam o mesmo, mas a lista diz que a versão dela é a inicial, e vice-versa.
    site = _trocar(_montar(), _LISTA, _EM_PT, _alternativa("pt-BR", "/"))
    site = _trocar(site, _LISTA, _EM_EN, _alternativa("en", "/en/"))
    site = _trocar(site, _LISTA, _PADRAO, _alternativa("x-default", "/"))
    assert _mensagem(site) == f"{_LISTA}: tem uma alternativa de idioma que não volta"


def test_a_alternativa_padrao_e_a_do_portugues() -> None:
    # Nas duas páginas, para que elas concordem entre si.
    em_ingles = _alternativa("x-default", "/en/flaws/")
    site = _trocar(_montar(), _LISTA, _PADRAO, em_ingles)
    site = _trocar(site, "/en/flaws/", _PADRAO, em_ingles)
    assert _mensagem(site) == f"{_LISTA}: tem uma alternativa de idioma que não volta"


# ---------------------------------------------------------------------------
# Mapa do site
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        (f"<url><loc>{_DOMINIO}/falhas/</loc></url>", ""),
        ("</urlset>", f"<url><loc>{_DOMINIO}/nada/</loc></url></urlset>"),
        ("</urlset>", f"<url><loc>{_DOMINIO}/404.html</loc></url></urlset>"),
        ("</urlset>", f"<url><loc>{_DOMINIO}/falhas/</loc></url></urlset>"),
    ],
    ids=["falta uma", "que não existe", "a de erro", "repetida"],
)
def test_o_mapa_lista_as_paginas_uma_vez_cada(antes: str, depois: str) -> None:
    site = _trocar(_montar(), "/sitemap.xml", antes, depois)
    assert _mensagem(site) == "/sitemap.xml: não lista as páginas do site, uma vez cada"


def test_o_site_sem_mapa_e_recusado() -> None:
    site = _montar()
    del site["/sitemap.xml"]
    assert _mensagem(site) == "/sitemap.xml: não lista as páginas do site, uma vez cada"


# ---------------------------------------------------------------------------
# Scripts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        'import { a } from "./escolha.js";',
        'import {\n  a,\n  b,\n} from "./escolha.js";',
        'const a = 1;\nimport { b } from "./escolha.js";\nimport { c } from "./painel.js";\n',
        "// Importa e importar não são a palavra, e from sozinha não carrega nada.",
        "",
    ],
)
def test_o_modulo_vizinho_e_aceito(texto: str) -> None:
    conferir(_montar() | {_PAINEL: texto.encode(), _ESCOLHA: b""})


@pytest.mark.parametrize("onde", [_PAINEL, f"{_ESTATICOS}/solto.js"])
def test_o_modulo_que_nao_existe_e_recusado(onde: str) -> None:
    site = _montar() | {onde: b'import { a } from "./escolha.js";'}
    assert _mensagem(site) == f"{onde}: carrega um módulo que não existe"
    # Controle: com o módulo, o mesmo site passa.
    conferir(site | {_ESCOLHA: b""})


@pytest.mark.parametrize(
    "texto",
    [
        'import { a } from "https://example.com/escolha.js";',
        'import { a } from "//example.com/escolha.js";',
        'import { a } from "/escolha.js";',
        'import { a } from "../escolha.js";',
        'import { a } from "./pasta/escolha.js";',
        'import { a } from "escolha.js";',
        "import { a } from './escolha.js';",
        'import a from "./escolha.js";',
        'import * as a from "./escolha.js";',
        'import "./escolha.js";',
        'import"https://example.com/a.js";',
        'import("./escolha.js");',
        "import(`./escolha.js`);",
        'export { a } from "./escolha.js";',
        "export * from'./escolha.js';",
        "export * from`./escolha.js`;",
        ' import { a } from "./escolha.js";',
        'import { a } from "./escolha.js"; import("./escolha.js");',
        'import { a } from "./escolha.js";\nexport * from "./escolha.js";',
        'import { a } from "./escolha.json";',
        'import { a } from "./escolha_js";',
    ],
)
def test_o_modulo_em_outra_forma_e_recusado(texto: str) -> None:
    site = _montar() | {_PAINEL: texto.encode(), _ESCOLHA: b""}
    assert _mensagem(site) == f"{_PAINEL}: carrega um módulo fora da forma"


# ---------------------------------------------------------------------------
# Peso
# ---------------------------------------------------------------------------


def _comprimido(site: Mapping[str, bytes], *caminhos: str) -> int:
    """
    Soma o tamanho comprimido de alguns arquivos.

    Args:
        site (Mapping[str, bytes]): O site.
        *caminhos (str): Os caminhos.

    Returns:
        int: Os bytes.
    """
    return sum(len(gzip.compress(site[do_site])) for do_site in caminhos)


def test_o_peso_soma_o_que_a_pagina_carrega_uma_vez() -> None:
    # A fonte está na cabeça e na folha; o outro arquivo, só na folha; o script, em nenhuma página.
    site = _montar() | {
        _FOLHA: b'p { src: url("fontes/uma.woff2"); background: url("fundo.svg"); }',
        f"{_ESTATICOS}/fundo.svg": b"<svg>fundo</svg>",
        _PAINEL: random.Random(0).randbytes(9_000).hex().encode(),  # noqa: S311 - só peso
        # Letras iguais: comprimida, a fonte pesaria menos.
        _FONTE: b"a" * 5_000,
        # A mais pesada é a que tem o conteúdo a mais.
        _LISTA: _com(f"<p>{random.Random(0).randbytes(500).hex()}</p>")[_LISTA],  # noqa: S311
    }
    icone, fundo = f"{_ESTATICOS}/icone.svg", f"{_ESTATICOS}/fundo.svg"
    peso = _comprimido(site, _LISTA, _FOLHA, icone, fundo) + 5_000
    assert conferir(site) == Conferencia(
        MappingProxyType({Idioma.PT: 4, Idioma.EN: 4}), _LISTA, peso
    )


def test_o_peso_soma_os_modulos_de_um_script_uma_vez_cada() -> None:
    nucleo = f"{_ESTATICOS}/nucleo.js"
    modulos = {
        _PAINEL: b'import { a } from "./escolha.js";',
        _ESCOLHA: b'import { b } from "./nucleo.js";',
        # Volta ao primeiro: a soma tem de terminar.
        nucleo: b'import { c } from "./painel.js";',
        f"{_ESTATICOS}/solto.js": random.Random(0).randbytes(9_000).hex().encode(),  # noqa: S311
    }
    site = _com(f'<script type="module" src="{_PAINEL}"></script>') | modulos
    arquivos = (_LISTA, _FOLHA, f"{_ESTATICOS}/icone.svg", _PAINEL, _ESCOLHA, nucleo)
    conferido = conferir(site)
    assert conferido.mais_pesada == _LISTA
    assert conferido.peso == _comprimido(site, *arquivos) + len(site[_FONTE])


@pytest.mark.parametrize(
    ("onde", "limite"),
    [
        ("/", _LIMITE),
        (_LISTA, _LIMITE),
        ("/en/flaws/", _LIMITE),
        ("/404.html", _LIMITE),
        ("/falhas/CVE-2026-10001/", _LIMITE_DA_FALHA),
        ("/en/flaws/CVE-2026-10001/", _LIMITE_DA_FALHA),
    ],
)
def test_o_limite_de_cada_pagina(onde: str, limite: int) -> None:
    pesada = f"{_ESTATICOS}/pesada.woff2"
    marca = f'<link rel="preload" as="font" href="{pesada}">'
    site = _trocar(_montar(), onde, "<p>Texto</p>", f"<p>Texto</p>{marca}") | {pesada: b""}
    sem_ela = _comprimido(site, onde, _FOLHA, f"{_ESTATICOS}/icone.svg") + len(site[_FONTE])
    no_limite = conferir(site | {pesada: bytes(limite - sem_ela)})
    assert (no_limite.mais_pesada, no_limite.peso) == (onde, limite)
    assert (
        _mensagem(site | {pesada: bytes(limite - sem_ela + 1)})
        == f"{onde}: pesa {limite + 1} bytes, e o limite é {limite}"
    )
