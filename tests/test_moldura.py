"""
Testes da moldura: cabeça, cabeçalho, aviso, rodapé e banner.

Cada ausência ("sem medição não há banner") tem ao lado a página em que a mesma coisa existe.
Isolamento: os textos e os arquivos versionados; nada é gravado nem usa a rede.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from falhaviva.paginas.enderecos import Pagina
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.marcacao import html
from falhaviva.paginas.moldura import Folha, Site, emoldurar
from tests.paginas import SITE, SO_PORTUGUES, Elemento, conferir_nova_aba, ler

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_MEDICAO = "G-A1B2C3D4E5"

# O site dos dois idiomas, com medição.
_COM_MEDICAO = replace(SITE, medicao=_MEDICAO)

_FOLHA = Folha(
    idioma=Idioma.PT,
    titulo="Lista completa",
    descricao="Todas as falhas.",
    caminhos={Idioma.PT: "/falhas/", Idioma.EN: "/en/flaws/"},
    conteudo=html(t"<main><h1>Conteúdo</h1></main>"),
)
_EM_INGLES = replace(_FOLHA, idioma=Idioma.EN, titulo="Full list", descricao="All flaws.")

# O começo da cabeça, até as marcas de busca, e o resto dela.
_COMECO = (
    '<head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>Lista completa</title>"
    '<meta name="description" content="Todas as falhas.">'
    '<meta name="referrer" content="no-referrer">'
)
# O nome de cada tecnologia, na ordem do registro.
_NOMES = [
    ("php", "PHP e CMS"),
    ("python", "Python e IA"),
    ("js", "JavaScript"),
    ("java", "Java"),
    ("dotnet", ".NET"),
    ("ci", "Repositórios e CI"),
    ("linux", "Linux"),
    ("dados", "Bancos de dados"),
    ("outras", "Outras linguagens"),
]
_NA_MARCA = ", ".join(f"&quot;{codigo}&quot;: &quot;{nome}&quot;" for codigo, nome in _NOMES)

_FIM = (
    '<link rel="icon" type="image/svg+xml" href="/estaticos/abc/icone.svg">'
    '<link rel="alternate" type="application/rss+xml" title="FalhaViva" href="/rss.xml">'
    '<link rel="preload" href="/estaticos/abc/fontes/archivo.woff2" as="font" '
    'type="font/woff2" crossorigin>'
    '<link rel="preload" href="/estaticos/abc/fontes/spline-sans-mono.woff2" as="font" '
    'type="font/woff2" crossorigin>'
    f'<script src="/estaticos/abc/preparo.js" data-nomes="{{{_NA_MARCA}}}" '
    'data-coleta="2026-11-30T09:08:07.654Z"></script>'
    '<link rel="stylesheet" href="/estaticos/abc/estilo.css">'
    '<script type="module" src="/estaticos/abc/menu.js"></script></head>'
)
_PAINEL = '<script type="module" src="/estaticos/abc/painel.js" blocking="render"></script>'
_DA_MEDICAO = '<script type="module" src="/estaticos/abc/medicao.js"></script>'
_CANONICO = '<link rel="canonical" href="https://falhaviva.ryanmorais.com.br/falhas/">'
_ALTERNATIVAS = (
    '<link rel="alternate" hreflang="pt-BR" '
    'href="https://falhaviva.ryanmorais.com.br/falhas/">'
    '<link rel="alternate" hreflang="en" '
    'href="https://falhaviva.ryanmorais.com.br/en/flaws/">'
    '<link rel="alternate" hreflang="x-default" '
    'href="https://falhaviva.ryanmorais.com.br/falhas/">'
)

_PREVIA = (
    '<meta property="og:type" content="website">'
    '<meta property="og:site_name" content="FalhaViva">'
    '<meta property="og:locale" content="pt_BR">'
    '<meta property="og:url" content="https://falhaviva.ryanmorais.com.br/falhas/">'
    '<meta property="og:title" content="Lista completa">'
    '<meta property="og:description" content="Todas as falhas.">'
    '<meta property="og:image" '
    'content="https://falhaviva.ryanmorais.com.br/estaticos/abc/previa-pt.png">'
    '<meta property="og:image:width" content="1280">'
    '<meta property="og:image:height" content="640">'
    '<meta property="og:image:alt" content="FalhaViva: as vulnerabilidades (CVEs) já exploradas '
    "que atingem quem programa. Ao lado, o quadro em que se marca o que você usa, com PHP e CMS e "
    'Java marcados.">'
    '<meta name="twitter:card" content="summary_large_image">'
)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _ler(site: Site, folha: Folha = _FOLHA) -> list[Elemento]:
    """
    Monta uma página e lê os elementos dela.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha, optional): A página. Padrão: a lista completa, em português.

    Returns:
        list[Elemento]: Os elementos, na ordem.
    """
    return ler(emoldurar(site, folha))


def _ligacoes(site: Site, folha: Folha, em: str) -> list[tuple[str, str | None]]:
    """
    Lê as ligações de um trecho.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.
        em (str): A marca que envolve o trecho.

    Returns:
        list[tuple[str, str | None]]: O texto e o endereço de cada uma, na ordem.
    """
    return [
        (e.texto, e.atributos["href"])
        for e in _ler(site, folha)
        if e.marca == "a" and em in e.dentro_de
    ]


def _dentro(site: Site, folha: Folha, classe: str) -> list[Elemento]:
    """
    Lê os elementos que estão dentro de outro, achado pela classe.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.
        classe (str): A classe do elemento de fora.

    Returns:
        list[Elemento]: Os de dentro, na ordem.
    """
    return [
        e
        for e in _ler(site, folha)
        if any(fora.atributos.get("class") == classe for fora in e.em_volta)
    ]


def _cabeca(site: Site, folha: Folha = _FOLHA) -> str:
    """
    Monta uma página e separa a cabeça.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha, optional): A página. Padrão: a lista completa, em português.

    Returns:
        str: O ``<head>``.
    """
    pagina = str(emoldurar(site, folha))
    return pagina[pagina.index("<head>") : pagina.index("<body>")]


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def test_a_ordem_da_pagina() -> None:
    no_corpo = [e.marca for e in _ler(_COM_MEDICAO) if e.dentro_de == ("html", "body")]
    assert no_corpo == ["section", "header", "div", "main", "footer"]
    assert str(emoldurar(SITE, _FOLHA)).startswith("<!doctype html><html lang=")


def test_o_idioma_da_pagina() -> None:
    assert _ler(SITE)[0].atributos == {"lang": "pt-BR"}
    assert _ler(SITE, _EM_INGLES)[0].atributos == {"lang": "en"}


def test_o_conteudo_entra_como_esta() -> None:
    assert "</p></div><main><h1>Conteúdo</h1></main><footer" in str(emoldurar(SITE, _FOLHA))


def test_o_titulo_e_a_descricao_sao_escapados() -> None:
    folha = replace(_FOLHA, titulo="<b>T</b>", descricao='"><script>')
    cabeca = _cabeca(SITE, folha)
    assert "<title>&lt;b&gt;T&lt;/b&gt;</title>" in cabeca
    assert 'content="&quot;&gt;&lt;script&gt;"' in cabeca


def test_recusa_a_pagina_de_um_idioma_que_nao_e_gerado() -> None:
    with pytest.raises(KeyError):
        emoldurar(SO_PORTUGUES, _EM_INGLES)
    # Controle: com o inglês, a mesma página é montada.
    assert str(emoldurar(SITE, _EM_INGLES)).endswith("</html>")


def test_recusa_a_pagina_sem_o_caminho_de_um_idioma_gerado() -> None:
    folha = replace(_FOLHA, caminhos={Idioma.PT: "/falhas/"})
    with pytest.raises(KeyError):
        emoldurar(SITE, folha)
    # Controle: só com o português, o caminho dele basta.
    assert str(emoldurar(SO_PORTUGUES, folha)).endswith("</html>")


@pytest.mark.parametrize(
    ("site", "modulos"),
    [(SITE, ["menu", "painel"]), (_COM_MEDICAO, ["menu", "painel", "medicao"])],
    ids=["sem-medicao", "com-medicao"],
)
@pytest.mark.parametrize("folha", [_FOLHA, _EM_INGLES], ids=["pt", "en"])
def test_nada_inline_e_nada_de_fora(site: Site, modulos: list[str], folha: Folha) -> None:
    elementos = _ler(site, replace(folha, com_painel=True))
    # Controle: a varredura passou pela página inteira.
    assert len(elementos) > 50
    atributos = {nome for e in elementos for nome in e.atributos}
    assert [nome for nome in atributos if nome == "style" or nome.startswith("on")] == []
    assert [e for e in elementos if e.marca == "style"] == []
    scripts = [(e.atributos.get("src"), e.texto) for e in elementos if e.marca == "script"]
    assert scripts == [(f"/estaticos/abc/{nome}.js", "") for nome in ("preparo", *modulos)]
    carregados = [
        e.atributos["href"]
        for e in elementos
        if e.marca == "link" and e.atributos["rel"] in {"stylesheet", "preload", "icon"}
    ]
    assert carregados
    assert all(str(c).startswith("/estaticos/abc/") for c in carregados)


@pytest.mark.parametrize(
    ("folha", "aviso"), [(_FOLHA, "abre em nova aba"), (_EM_INGLES, "opens in a new tab")]
)
def test_as_ligacoes_para_outro_site_abrem_outra_aba(folha: Folha, aviso: str) -> None:
    """A pessoa não sai do FalhaViva, e o leitor de tela diz que a aba muda."""
    elementos = _ler(_COM_MEDICAO, folha)
    # Controle: a moldura tem ligações para o próprio site e para outros.
    assert len([e for e in elementos if e.marca == "a"]) == 25
    assert conferir_nova_aba(elementos, aviso) == 12


# ---------------------------------------------------------------------------
# Cabeça
# ---------------------------------------------------------------------------


def test_a_cabeca_com_os_dois_idiomas() -> None:
    assert _cabeca(SITE) == f"{_COMECO}{_CANONICO}{_ALTERNATIVAS}{_PREVIA}{_FIM}"


def test_a_cabeca_com_um_idioma_so() -> None:
    assert _cabeca(SO_PORTUGUES) == f"{_COMECO}{_CANONICO}{_PREVIA}{_FIM}"


def test_a_cabeca_da_pagina_que_nao_e_indexada() -> None:
    cabeca = _cabeca(SITE, replace(_FOLHA, indexar=False))
    assert cabeca == f'{_COMECO}<meta name="robots" content="noindex">{_FIM}'


def test_a_cabeca_em_ingles() -> None:
    cabeca = _cabeca(SITE, _EM_INGLES)
    assert '<link rel="canonical" href="https://falhaviva.ryanmorais.com.br/en/flaws/">' in cabeca
    # As alternativas são as mesmas nas duas páginas: é o que as faz voltar uma à outra.
    assert _ALTERNATIVAS in cabeca
    assert 'title="FalhaViva" href="/en/rss.xml">' in cabeca


def test_a_previa_em_ingles() -> None:
    previa = {
        e.atributos["property"]: e.atributos["content"]
        for e in _ler(SITE, _EM_INGLES)
        if "property" in e.atributos
    }
    site = "https://falhaviva.ryanmorais.com.br"
    assert previa["og:locale"] == "en_US"
    assert previa["og:url"] == f"{site}/en/flaws/"
    assert (previa["og:title"], previa["og:description"]) == ("Full list", "All flaws.")
    assert previa["og:image"] == f"{site}/estaticos/abc/previa-en.png"
    assert (previa["og:image:alt"] or "").startswith("FalhaViva: the vulnerabilities (CVEs)")


def test_o_painel_vem_depois_da_folha_de_estilo_e_so_nas_paginas_que_o_usam() -> None:
    sem, com = _cabeca(SITE), _cabeca(SITE, replace(_FOLHA, com_painel=True))
    assert com == sem.replace("</head>", f"{_PAINEL}</head>")
    assert _PAINEL not in sem


@pytest.mark.parametrize("folha", [_FOLHA, _EM_INGLES], ids=["pt", "en"])
def test_o_script_da_medicao_esta_em_toda_pagina_com_medicao(folha: Folha) -> None:
    """Ele não segura a primeira pintura, e vem depois do painel, que a segura."""
    for pagina in (folha, replace(folha, com_painel=True)):
        sem, com = _cabeca(SITE, pagina), _cabeca(_COM_MEDICAO, pagina)
        assert com == sem.replace("</head>", f"{_DA_MEDICAO}</head>")
        assert "medicao" not in sem


def test_o_nome_de_cada_tecnologia_esta_no_idioma_da_pagina() -> None:
    em_ingles = replace(_EM_INGLES, com_painel=True)
    [preparo, *_] = [e for e in _ler(SITE, em_ingles) if e.marca == "script"]
    nomes = json.loads(preparo.atributos["data-nomes"] or "")
    assert list(nomes) == [codigo for codigo, _ in _NOMES]
    assert (nomes["php"], nomes["outras"]) == ("PHP and CMS", "Other languages")


# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------


_MENU_EM_PORTUGUES = [
    ("Semana", "/"),
    ("Todas", "/falhas/"),
    ("Glossário", "/glossario/"),
    ("RSS", "/rss.xml"),
]
_MENU_EM_INGLES = [
    ("Week", "/en/"),
    ("All", "/en/flaws/"),
    ("Glossary", "/en/glossary/"),
    ("RSS", "/en/rss.xml"),
]


@pytest.mark.parametrize(
    ("folha", "inicial", "menu"),
    [(_FOLHA, "/", _MENU_EM_PORTUGUES), (_EM_INGLES, "/en/", _MENU_EM_INGLES)],
    ids=["pt", "en"],
)
def test_o_menu_e_o_mesmo_em_linha_e_no_painel(
    folha: Folha, inicial: str, menu: list[tuple[str, str]]
) -> None:
    assert _ligacoes(SITE, folha, "header")[0] == ("FalhaViva", inicial)
    for classe in ("menu", "menu-painel"):
        ligacoes = [
            (e.texto, e.atributos["href"]) for e in _dentro(SITE, folha, classe) if e.marca == "a"
        ]
        assert ligacoes == menu


def test_o_menu_do_celular_abre_sem_script() -> None:
    [detalhes] = [e for e in _ler(SITE) if e.marca == "details"]
    assert detalhes.atributos == {"data-menu": None}
    # Fechado ao chegar: aberto, cobriria a página antes do primeiro toque.
    assert "open" not in detalhes.atributos
    [resumo] = [e for e in _ler(SITE) if e.marca == "summary"]
    assert resumo.atributos == {"class": "menu-botao"}
    assert "details" in resumo.dentro_de


@pytest.mark.parametrize(("folha", "nome"), [(_FOLHA, "Menu"), (_EM_INGLES, "Menu")])
def test_o_icone_do_menu_tem_nome_so_para_o_leitor(folha: Folha, nome: str) -> None:
    no_icone = _dentro(SITE, folha, "menu-botao")
    assert [(e.marca, e.atributos.get("class"), e.texto) for e in no_icone if e.texto] == [
        ("span", "so-para-leitor", nome)
    ]
    assert [e.atributos["aria-hidden"] for e in no_icone if e.marca == "svg"] == ["true"]


@pytest.mark.parametrize(
    ("folha", "atual", "outro", "endereco"),
    [
        (_FOLHA, ("PT", "Português", "pt-BR"), ("EN", "English", "en"), "/en/flaws/"),
        (_EM_INGLES, ("EN", "English", "en"), ("PT", "Português", "pt-BR"), "/falhas/"),
    ],
    ids=["pt", "en"],
)
def test_o_seletor_marca_o_idioma_da_pagina_e_leva_ao_outro(
    folha: Folha, atual: tuple[str, str, str], outro: tuple[str, str, str], endereco: str
) -> None:
    idiomas = [e for e in _dentro(SITE, folha, "seletor") if e.atributos.get("class") == "idioma"]
    # A ordem é a mesma nas duas páginas: o português, depois o inglês.
    assert [e.texto for e in idiomas] == ["PTPortuguês", "ENEnglish"]
    [aberto] = [e for e in idiomas if e.marca == "span"]
    assert aberto.atributos == {"class": "idioma", "lang": atual[2], "aria-current": "page"}
    assert aberto.texto == atual[0] + atual[1]
    [ligacao] = [e for e in idiomas if e.marca == "a"]
    assert ligacao.atributos == {
        "class": "idioma",
        "href": endereco,
        "lang": outro[2],
        "hreflang": outro[2],
    }
    # A sigla é o que se vê; o leitor de tela lê o nome.
    partes = [(e.atributos, e.texto) for e in _dentro(SITE, folha, "seletor") if e.marca == "span"]
    assert ({"aria-hidden": "true"}, outro[0]) in partes
    assert ({"class": "so-para-leitor"}, outro[1]) in partes


def test_com_um_idioma_so_o_cabecalho_nao_leva_ao_outro() -> None:
    textos = [texto for texto, _ in _ligacoes(SO_PORTUGUES, _FOLHA, "header")]
    assert textos == ["FalhaViva", *[texto for texto, _ in _MENU_EM_PORTUGUES] * 2]
    assert _dentro(SO_PORTUGUES, _FOLHA, "seletor") == []
    # Controle: com os dois idiomas, o seletor está lá.
    assert _dentro(SITE, _FOLHA, "seletor") != []


@pytest.mark.parametrize(
    ("folha", "etiqueta"), [(_FOLHA, "en"), (_EM_INGLES, "pt-BR")], ids=["pt", "en"]
)
def test_a_ligacao_para_o_outro_idioma_diz_o_idioma(folha: Folha, etiqueta: str) -> None:
    do_outro = [e for e in _ler(SITE, folha) if e.marca == "a" and "lang" in e.atributos]
    assert [(e.atributos["lang"], e.atributos["hreflang"]) for e in do_outro] == [
        (etiqueta, etiqueta)
    ]


@pytest.mark.parametrize(
    ("item", "atuais"),
    [
        (Pagina.LISTA, ["Todas"]),
        (Pagina.GLOSSARIO, ["Glossário"]),
        (Pagina.ERRO, []),
        (None, []),
    ],
    ids=["lista", "glossario", "erro", "nenhum"],
)
@pytest.mark.parametrize("classe", ["menu", "menu-painel"])
def test_o_item_do_menu_da_propria_pagina(
    item: Pagina | None, atuais: list[str], classe: str
) -> None:
    elementos = _dentro(SITE, replace(_FOLHA, item_do_menu=item), classe)
    marcados = [e.texto for e in elementos if e.atributos.get("aria-current") == "page"]
    assert marcados == atuais
    nao = [e.texto for e in elementos if e.atributos.get("aria-current") == "false"]
    assert sorted([*marcados, *nao]) == ["Glossário", "Todas"]


# ---------------------------------------------------------------------------
# Aviso de dado parado
# ---------------------------------------------------------------------------


def test_a_faixa_do_aviso() -> None:
    """O papel diz que é um aviso, e o ``data-nosnippet`` o tira do resumo dos buscadores."""
    [faixa] = [e for e in _ler(SITE) if e.dentro_de == ("html", "body") and e.marca == "div"]
    assert faixa.atributos == {"class": "dado-parado", "role": "status", "data-nosnippet": None}


@pytest.mark.parametrize(
    ("folha", "negrito", "resto", "ligacao"),
    [
        (
            _FOLHA,
            "Sem atualização desde 30 de novembro de 2026.",
            "A coleta automática não está funcionando, e falhas mais novas podem não aparecer "
            "aqui. Consulte também o catálogo KEV\xa0(abre em nova aba), da CISA.",
            "catálogo KEV\xa0(abre em nova aba)",
        ),
        (
            _EM_INGLES,
            "Not updated since November 30, 2026.",
            "The automatic collection is not running, and newer flaws may be missing here. Check "
            "the CISA KEV catalog\xa0(opens in a new tab) as well.",
            "CISA KEV catalog\xa0(opens in a new tab)",
        ),
    ],
    ids=["pt", "en"],
)
def test_o_texto_do_aviso(folha: Folha, negrito: str, resto: str, ligacao: str) -> None:
    no_aviso = [e for e in _ler(SITE, folha) if e.dentro_de[:3] == ("html", "body", "div")]
    assert [(e.marca, e.texto) for e in no_aviso] == [
        ("p", f"{negrito} {resto}"),
        ("strong", negrito),
        ("a", ligacao),
        ("span", ligacao[ligacao.index("\xa0(") :]),
    ]
    kev = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
    assert no_aviso[-2].atributos == {"href": kev, "target": "_blank", "rel": "noopener"}


def test_a_data_do_aviso_e_a_da_coleta_em_utc() -> None:
    """A versão dos dados, no rodapé, é outra: a da publicação do catálogo."""
    site = replace(SITE, coletado_em=datetime(2026, 12, 1, 0, 30, tzinfo=UTC))
    pagina = str(emoldurar(site, _FOLHA))
    assert 'data-coleta="2026-12-01T00:30:00.000Z"' in pagina
    assert "<strong>Sem atualização desde 1º de dezembro de 2026.</strong>" in pagina
    assert "<dd>27 de novembro de 2026</dd>" in pagina
    assert "<dd>1º de dezembro de 2026</dd>" in pagina


# ---------------------------------------------------------------------------
# Rodapé
# ---------------------------------------------------------------------------


def test_o_rodape_em_portugues() -> None:
    assert _ligacoes(SITE, _FOLHA, "footer") == [
        (
            "Catálogo KEV, da CISA\xa0(abre em nova aba)",
            "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
        ),
        ("GitHub Advisory Database\xa0(abre em nova aba)", "https://github.com/advisories"),
        ("Semana", "/"),
        ("Glossário", "/glossario/"),
        ("Código no GitHub\xa0(abre em nova aba)", "https://github.com/ryanvmorais/falhaviva"),
        ("RSS", "/rss.xml"),
        ("Newsletter\xa0(abre em nova aba)", "https://ryanmorais.com.br/newsletter/"),
        ("Tokenômetro\xa0(abre em nova aba)", "https://tokenometro.ryanmorais.com.br/"),
        ("WebVigil\xa0(abre em nova aba)", "https://webvigil.ryanmorais.com.br/"),
        ("MailVigil\xa0(abre em nova aba)", "https://mailvigil.ryanmorais.com.br/"),
        ("TLSVigil\xa0(abre em nova aba)", "https://tlsvigil.ryanmorais.com.br/"),
        ("Termos de Uso\xa0(abre em nova aba)", "https://www.cve.org/Legal/TermsOfUse"),
        (
            "Política de Privacidade\xa0(abre em nova aba)",
            "https://ryanmorais.com.br/politica-de-privacidade/",
        ),
    ]


def test_o_rodape_em_ingles() -> None:
    assert _ligacoes(SITE, _EM_INGLES, "footer") == [
        (
            "KEV catalog, by CISA\xa0(opens in a new tab)",
            "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
        ),
        ("GitHub Advisory Database\xa0(opens in a new tab)", "https://github.com/advisories"),
        ("Week", "/en/"),
        ("Glossary", "/en/glossary/"),
        ("Code on GitHub\xa0(opens in a new tab)", "https://github.com/ryanvmorais/falhaviva"),
        ("RSS", "/en/rss.xml"),
        (
            "Newsletter (Portuguese)\xa0(opens in a new tab)",
            "https://ryanmorais.com.br/newsletter/",
        ),
        (
            "Tokenômetro (Portuguese)\xa0(opens in a new tab)",
            "https://tokenometro.ryanmorais.com.br/",
        ),
        ("WebVigil\xa0(opens in a new tab)", "https://webvigil.ryanmorais.com.br/en/"),
        ("MailVigil\xa0(opens in a new tab)", "https://mailvigil.ryanmorais.com.br/en/"),
        ("TLSVigil\xa0(opens in a new tab)", "https://tlsvigil.ryanmorais.com.br/en/"),
        ("Terms of Use\xa0(opens in a new tab)", "https://www.cve.org/Legal/TermsOfUse"),
        ("Privacy Policy\xa0(opens in a new tab)", "https://ryanmorais.com.br/en/privacy-policy/"),
    ]


def test_a_ficha_das_fontes() -> None:
    ficha = [e.texto for e in _ler(SITE) if e.marca in {"dt", "dd"}]
    assert ficha == [
        "Falhas exploradas",
        "Catálogo KEV, da CISA\xa0(abre em nova aba) (CC0)",
        "Pacotes atingidos",
        "GitHub Advisory Database\xa0(abre em nova aba) (CC BY 4.0)",
        "Versão dos dados",
        "27 de novembro de 2026",
        "Última conferência",
        "30 de novembro de 2026",
    ]
    em_ingles = [e.texto for e in _ler(SITE, _EM_INGLES) if e.marca in {"dt", "dd"}]
    assert em_ingles[4:8] == [
        "Data version",
        "November 27, 2026",
        "Last checked",
        "November 30, 2026",
    ]


def test_os_textos_do_rodape() -> None:
    paragrafos = [e.texto for e in _ler(SITE) if e.marca == "p" and "footer" in e.dentro_de]
    assert paragrafos == [
        "FalhaViva",
        "O FalhaViva reúne as falhas de segurança (CVEs) que já estão sendo exploradas, separa as "
        "que atingem quem programa e explica cada uma delas em português e em inglês. Usa apenas "
        "dados públicos e não escaneia sistemas de ninguém.",
        "CVE é marca da MITRE (Termos de Uso\xa0(abre em nova aba)). O FalhaViva não tem vínculo "
        "com a CISA, o GitHub ou a MITRE.",
        "FalhaViva · Apache-2.0",
    ]


@pytest.mark.parametrize(
    ("folha", "titulos"),
    [
        (_FOLHA, ["O projeto", "Acompanhe", "Outras ferramentas"]),
        (_EM_INGLES, ["The project", "Follow", "Other tools"]),
    ],
    ids=["pt", "en"],
)
def test_os_grupos_do_rodape_tem_titulo(folha: Folha, titulos: list[str]) -> None:
    elementos = _ler(SITE, folha)
    assert [e.texto for e in elementos if e.marca == "h2" and "footer" in e.dentro_de] == titulos
    # Cada título abre um grupo, e cada grupo é uma lista.
    grupos = [e for e in elementos if e.atributos.get("class") == "grupo"]
    listas = [e for e in elementos if e.marca == "ul" and "footer" in e.dentro_de]
    assert len(grupos) == len(listas) == 3


@pytest.mark.parametrize("folha", [_FOLHA, _EM_INGLES], ids=["pt", "en"])
def test_as_paginas_so_em_portugues_dizem_o_idioma(folha: Folha) -> None:
    """A newsletter e o Tokenômetro só existem em português, nos dois idiomas do site."""
    marcados = [
        (e.texto.split("\xa0")[0], e.atributos["hreflang"])
        for e in _ler(SITE, folha)
        if e.marca == "a" and "hreflang" in e.atributos and "footer" in e.dentro_de
    ]
    assert [lingua for _, lingua in marcados] == ["pt-BR", "pt-BR"]
    # Controle: são as duas ligações certas, e os Vigil, que têm a página em inglês, não entram.
    assert [texto.split(" ")[0] for texto, _ in marcados] == ["Newsletter", "Tokenômetro"]


def test_com_um_idioma_so_a_pagina_nao_menciona_o_outro() -> None:
    sozinha = str(emoldurar(SO_PORTUGUES, _FOLHA)).lower()
    com_os_dois = str(emoldurar(SITE, _FOLHA)).lower()
    for vestigio in ("inglês", "english", "/en/", 'hreflang="en"'):
        assert vestigio not in sozinha
        # Controle: com os dois, cada um está lá.
        assert vestigio in com_os_dois


def test_os_menus_tem_nome() -> None:
    """O menu em linha e o do celular têm o mesmo nome: a folha de estilo mostra um só."""
    nomes = [e.atributos["aria-label"] for e in _ler(SITE) if e.marca == "nav"]
    assert nomes == ["Principal", "Idioma", "Principal", "Rodapé"]
    em_ingles = [e.atributos["aria-label"] for e in _ler(SITE, _EM_INGLES) if e.marca == "nav"]
    assert em_ingles == ["Main", "Language", "Main", "Footer"]


# ---------------------------------------------------------------------------
# Medição
# ---------------------------------------------------------------------------


def test_sem_medicao_nao_ha_banner_nem_gerenciar() -> None:
    sem = _ler(SITE)
    assert [e for e in sem if e.marca in {"section", "button"}] == []
    assert "G-" not in str(emoldurar(SITE, _FOLHA))
    # Controle: com medição, o banner e os quatro botões existem, e a política fica nos dois casos.
    com = _ler(_COM_MEDICAO)
    assert [e.marca for e in com if e.marca in {"section", "button"}] == [
        "section",
        "button",
        "button",
        "button",
        "button",
    ]
    politica = "Política de Privacidade\xa0(abre em nova aba)"
    assert [e.texto for e in sem if e.marca == "a"].count(politica) == 1
    assert [e.texto for e in com if e.marca == "a"].count(politica) == 2


def test_o_banner_comeca_escondido_e_traz_o_identificador() -> None:
    [banner] = [e for e in _ler(_COM_MEDICAO) if e.marca == "section"]
    assert banner.atributos == {
        "class": "banner",
        "aria-labelledby": "consentimento",
        "data-medicao": _MEDICAO,
        "hidden": None,
    }


def test_o_titulo_do_banner_pode_receber_o_foco() -> None:
    [titulo] = [e for e in _ler(_COM_MEDICAO) if e.marca == "h2" and "section" in e.dentro_de]
    assert titulo.atributos == {"id": "consentimento", "tabindex": "-1"}
    assert titulo.texto == "Privacidade & Cookies"


def test_os_textos_do_banner() -> None:
    [aviso] = [e.texto for e in _ler(_COM_MEDICAO) if e.marca == "p" and "section" in e.dentro_de]
    assert aviso == (
        "O FalhaViva usa cookies para entender quais conteúdos são mais acessados e melhorar o "
        "site. Eles só são ativados se você aceitar. Saiba mais na "
        "Política de Privacidade\xa0(abre em nova aba)."
    )
    assert _ligacoes(_COM_MEDICAO, _FOLHA, "section") == [
        (
            "Política de Privacidade\xa0(abre em nova aba)",
            "https://ryanmorais.com.br/politica-de-privacidade/",
        )
    ]
    assert _ligacoes(_COM_MEDICAO, _EM_INGLES, "section") == [
        ("Privacy Policy\xa0(opens in a new tab)", "https://ryanmorais.com.br/en/privacy-policy/")
    ]


def test_os_botoes_do_banner_e_o_do_rodape() -> None:
    botoes = [e for e in _ler(_COM_MEDICAO) if e.marca == "button"]
    assert [(e.texto, e.atributos) for e in botoes] == [
        ("Recusar", {"type": "button", "data-resposta": "recusar"}),
        ("Aceitar", {"type": "button", "data-resposta": "aceitar"}),
        # Fechar vale como recusa, e o nome acessível diz isso.
        (
            "",
            {
                "class": "fechar",
                "type": "button",
                "data-resposta": "recusar",
                "aria-label": "Fechar e recusar cookies",
            },
        ),
        (
            "Gerenciar Cookies",
            {"class": "alvo so-com-script", "type": "button", "data-abre-banner": None},
        ),
    ]


@pytest.mark.parametrize("medicao", ["", "G-", "g-A1B2C3D4E5", "G-A1B2C3D4E5 "])
def test_recusa_o_identificador_fora_da_forma(medicao: str) -> None:
    with pytest.raises(ValueError, match=r"^o identificador da medição está fora da forma$"):
        replace(SITE, medicao=medicao)
    # Controle: o da forma passa.
    assert replace(SITE, medicao=_MEDICAO).medicao == _MEDICAO


# ---------------------------------------------------------------------------
# Desenhos
# ---------------------------------------------------------------------------


def test_todo_desenho_fica_escondido_do_leitor_de_tela() -> None:
    desenhos = [e for e in _ler(_COM_MEDICAO) if e.marca == "svg"]
    assert [e.atributos["aria-hidden"] for e in desenhos] == ["true"] * 5
