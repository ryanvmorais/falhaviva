"""
Testes da moldura: cabeça, cabeçalho, rodapé e banner.

Cada ausência ("sem medição não há banner") tem ao lado a página em que a mesma coisa existe.
Isolamento: os textos e os arquivos versionados; nada é gravado nem usa a rede.
"""

from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from html.parser import HTMLParser
from types import MappingProxyType
from typing import Final, override

import pytest

from falhaviva.paginas.enderecos import Pagina
from falhaviva.paginas.estaticos import Estaticos
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import carregar_interface
from falhaviva.paginas.marcacao import html
from falhaviva.paginas.moldura import Folha, Site, emoldurar

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_INTERFACES = carregar_interface()

_ARQUIVOS: Mapping[str, bytes] = MappingProxyType(
    {
        "estilo.css": b"",
        "icone.svg": b"",
        "fontes/archivo.woff2": b"",
        "fontes/spline-sans-mono.woff2": b"",
    }
)

_MEDICAO = "G-A1B2C3D4E5"

# Os dois idiomas, sem medição; e o mesmo site com um idioma só, e com medição.
_SITE = Site(_INTERFACES, date(2026, 11, 27), Estaticos(_ARQUIVOS, "abc"))
_SO_PORTUGUES = replace(_SITE, interfaces={Idioma.PT: _INTERFACES[Idioma.PT]})
_COM_MEDICAO = replace(_SITE, medicao=_MEDICAO)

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
_FIM = (
    '<link rel="icon" type="image/svg+xml" href="/estaticos/abc/icone.svg">'
    '<link rel="alternate" type="application/rss+xml" title="FalhaViva" href="/rss.xml">'
    '<link rel="preload" href="/estaticos/abc/fontes/archivo.woff2" as="font" '
    'type="font/woff2" crossorigin>'
    '<link rel="preload" href="/estaticos/abc/fontes/spline-sans-mono.woff2" as="font" '
    'type="font/woff2" crossorigin>'
    '<link rel="stylesheet" href="/estaticos/abc/estilo.css"></head>'
)
_CANONICO = '<link rel="canonical" href="https://falhaviva.ryanmorais.com.br/falhas/">'
_ALTERNATIVAS = (
    '<link rel="alternate" hreflang="pt-BR" '
    'href="https://falhaviva.ryanmorais.com.br/falhas/">'
    '<link rel="alternate" hreflang="en" '
    'href="https://falhaviva.ryanmorais.com.br/en/flaws/">'
    '<link rel="alternate" hreflang="x-default" '
    'href="https://falhaviva.ryanmorais.com.br/falhas/">'
)

# Os elementos sem marca de fechamento que a moldura usa.
_SEM_FECHAMENTO: Final = frozenset({"meta", "link", "path"})

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


class _Elemento:
    """
    Um elemento lido de uma página.

    Attributes:
        marca (str): O nome da marca.
        atributos (dict[str, str | None]): Os atributos.
        dentro_de (tuple[str, ...]): As marcas em volta, da de fora à de dentro.
        texto (str): O texto dele e do que está dentro.
    """

    def __init__(
        self, marca: str, atributos: dict[str, str | None], dentro_de: tuple[str, ...]
    ) -> None:
        """
        Guarda a abertura da marca.

        Args:
            marca (str): O nome da marca.
            atributos (dict[str, str | None]): Os atributos.
            dentro_de (tuple[str, ...]): As marcas em volta.
        """
        self.marca = marca
        self.atributos = atributos
        self.dentro_de = dentro_de
        self.texto = ""


class _Leitor(HTMLParser):
    """
    Lê os elementos de uma página e recusa marca que não fecha.

    Attributes:
        elementos (list[_Elemento]): Os elementos, na ordem.
    """

    def __init__(self) -> None:
        """Começa sem nenhum elemento."""
        super().__init__()
        self.elementos: list[_Elemento] = []
        self._abertos: list[_Elemento] = []

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        em_volta = tuple(aberto.marca for aberto in self._abertos)
        elemento = _Elemento(tag, dict(attrs), em_volta)
        self.elementos.append(elemento)
        if tag not in _SEM_FECHAMENTO:
            self._abertos.append(elemento)

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag not in _SEM_FECHAMENTO:
            assert self._abertos.pop().marca == tag

    @override
    def handle_data(self, data: str) -> None:
        for aberto in self._abertos:
            aberto.texto += data


def _ler(site: Site, folha: Folha = _FOLHA) -> list[_Elemento]:
    """
    Monta uma página e lê os elementos dela.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha, optional): A página. Padrão: a lista completa, em português.

    Returns:
        list[_Elemento]: Os elementos, na ordem.
    """
    leitor = _Leitor()
    leitor.feed(str(emoldurar(site, folha)))
    leitor.close()
    assert leitor._abertos == []
    return leitor.elementos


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
    assert no_corpo == ["section", "header", "main", "footer"]
    assert str(emoldurar(_SITE, _FOLHA)).startswith("<!doctype html><html lang=")


def test_o_idioma_da_pagina() -> None:
    assert _ler(_SITE)[0].atributos == {"lang": "pt-BR"}
    assert _ler(_SITE, _EM_INGLES)[0].atributos == {"lang": "en"}


def test_o_conteudo_entra_como_esta() -> None:
    assert "</header><main><h1>Conteúdo</h1></main><footer" in str(emoldurar(_SITE, _FOLHA))


def test_o_titulo_e_a_descricao_sao_escapados() -> None:
    folha = replace(_FOLHA, titulo="<b>T</b>", descricao='"><script>')
    cabeca = _cabeca(_SITE, folha)
    assert "<title>&lt;b&gt;T&lt;/b&gt;</title>" in cabeca
    assert 'content="&quot;&gt;&lt;script&gt;"' in cabeca


def test_recusa_a_pagina_de_um_idioma_que_nao_e_gerado() -> None:
    with pytest.raises(KeyError):
        emoldurar(_SO_PORTUGUES, _EM_INGLES)
    # Controle: com o inglês, a mesma página é montada.
    assert str(emoldurar(_SITE, _EM_INGLES)).endswith("</html>")


def test_recusa_a_pagina_sem_o_caminho_de_um_idioma_gerado() -> None:
    folha = replace(_FOLHA, caminhos={Idioma.PT: "/falhas/"})
    with pytest.raises(KeyError):
        emoldurar(_SITE, folha)
    # Controle: só com o português, o caminho dele basta.
    assert str(emoldurar(_SO_PORTUGUES, folha)).endswith("</html>")


@pytest.mark.parametrize("site", [_SITE, _COM_MEDICAO], ids=["sem-medicao", "com-medicao"])
@pytest.mark.parametrize("folha", [_FOLHA, _EM_INGLES], ids=["pt", "en"])
def test_nada_inline_e_nada_de_fora(site: Site, folha: Folha) -> None:
    elementos = _ler(site, folha)
    # Controle: a varredura passou pela página inteira.
    assert len(elementos) > 50
    atributos = {nome for e in elementos for nome in e.atributos}
    assert [nome for nome in atributos if nome == "style" or nome.startswith("on")] == []
    assert [e for e in elementos if e.marca in {"script", "style"}] == []
    carregados = [
        e.atributos["href"]
        for e in elementos
        if e.marca == "link" and e.atributos["rel"] in {"stylesheet", "preload", "icon"}
    ]
    assert carregados
    assert all(str(c).startswith("/estaticos/abc/") for c in carregados)


def test_nenhuma_ligacao_abre_outra_janela() -> None:
    ligacoes = [e for e in _ler(_COM_MEDICAO) if e.marca == "a"]
    assert len(ligacoes) == 16
    assert [e for e in ligacoes if "target" in e.atributos] == []


# ---------------------------------------------------------------------------
# Cabeça
# ---------------------------------------------------------------------------


def test_a_cabeca_com_os_dois_idiomas() -> None:
    assert _cabeca(_SITE) == f"{_COMECO}{_CANONICO}{_ALTERNATIVAS}{_FIM}"


def test_a_cabeca_com_um_idioma_so() -> None:
    assert _cabeca(_SO_PORTUGUES) == f"{_COMECO}{_CANONICO}{_FIM}"


def test_a_cabeca_da_pagina_que_nao_e_indexada() -> None:
    cabeca = _cabeca(_SITE, replace(_FOLHA, indexar=False))
    assert cabeca == f'{_COMECO}<meta name="robots" content="noindex">{_FIM}'


def test_a_cabeca_em_ingles() -> None:
    cabeca = _cabeca(_SITE, _EM_INGLES)
    assert '<link rel="canonical" href="https://falhaviva.ryanmorais.com.br/en/flaws/">' in cabeca
    # As alternativas são as mesmas nas duas páginas: é o que as faz voltar uma à outra.
    assert _ALTERNATIVAS in cabeca
    assert 'title="FalhaViva" href="/en/rss.xml">' in cabeca


# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------


def test_o_cabecalho_em_portugues() -> None:
    assert _ligacoes(_SITE, _FOLHA, "header") == [
        ("FalhaViva", "/"),
        ("Semana", "/"),
        ("Todas", "/falhas/"),
        ("Glossário", "/glossario/"),
        ("RSS", "/rss.xml"),
        ("English", "/en/flaws/"),
    ]


def test_o_cabecalho_em_ingles() -> None:
    assert _ligacoes(_SITE, _EM_INGLES, "header") == [
        ("FalhaViva", "/en/"),
        ("Week", "/en/"),
        ("All", "/en/flaws/"),
        ("Glossary", "/en/glossary/"),
        ("RSS", "/en/rss.xml"),
        ("Português", "/falhas/"),
    ]


def test_com_um_idioma_so_o_cabecalho_nao_leva_ao_outro() -> None:
    textos = [texto for texto, _ in _ligacoes(_SO_PORTUGUES, _FOLHA, "header")]
    assert textos == ["FalhaViva", "Semana", "Todas", "Glossário", "RSS"]


@pytest.mark.parametrize(
    ("folha", "etiqueta"), [(_FOLHA, "en"), (_EM_INGLES, "pt-BR")], ids=["pt", "en"]
)
def test_a_ligacao_para_o_outro_idioma_diz_o_idioma(folha: Folha, etiqueta: str) -> None:
    do_outro = [e for e in _ler(_SITE, folha) if e.marca == "a" and "lang" in e.atributos]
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
def test_o_item_do_menu_da_propria_pagina(item: Pagina | None, atuais: list[str]) -> None:
    elementos = _ler(_SITE, replace(_FOLHA, item_do_menu=item))
    marcados = [e.texto for e in elementos if e.atributos.get("aria-current") == "page"]
    assert marcados == atuais
    nao = [e.texto for e in elementos if e.atributos.get("aria-current") == "false"]
    assert sorted([*marcados, *nao]) == ["Glossário", "Todas"]


# ---------------------------------------------------------------------------
# Rodapé
# ---------------------------------------------------------------------------


def test_o_rodape_em_portugues() -> None:
    assert _ligacoes(_SITE, _FOLHA, "footer") == [
        ("Catálogo KEV, da CISA", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
        ("GitHub Advisory Database", "https://github.com/advisories"),
        ("Semana", "/"),
        ("Código", "https://github.com/ryanvmorais/falhaviva"),
        ("Glossário", "/glossario/"),
        ("RSS", "/rss.xml"),
        ("Newsletter", "https://ryanmorais.com.br/newsletter/"),
        ("termos de uso", "https://www.cve.org/Legal/TermsOfUse"),
        ("Política de Privacidade", "https://ryanmorais.com.br/politica-de-privacidade/"),
    ]


def test_o_rodape_em_ingles() -> None:
    assert _ligacoes(_SITE, _EM_INGLES, "footer") == [
        ("KEV catalog, by CISA", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
        ("GitHub Advisory Database", "https://github.com/advisories"),
        ("Week", "/en/"),
        ("Source code", "https://github.com/ryanvmorais/falhaviva"),
        ("Glossary", "/en/glossary/"),
        ("RSS", "/en/rss.xml"),
        ("Newsletter (Portuguese)", "https://ryanmorais.com.br/newsletter/"),
        ("terms of use", "https://www.cve.org/Legal/TermsOfUse"),
        ("Privacy Policy", "https://ryanmorais.com.br/en/privacy-policy/"),
    ]


def test_a_ficha_das_fontes() -> None:
    ficha = [e.texto for e in _ler(_SITE) if e.marca in {"dt", "dd"}]
    assert ficha == [
        "Falhas exploradas",
        "Catálogo KEV, da CISA (CC0)",
        "Pacotes atingidos",
        "GitHub Advisory Database (CC BY 4.0)",
        "Versão dos dados",
        "27 de novembro de 2026",
        "Vínculo",
        "Nenhum com a CISA, o GitHub ou a MITRE",
    ]
    em_ingles = [e.texto for e in _ler(_SITE, _EM_INGLES) if e.marca == "dd"]
    assert em_ingles[2] == "November 27, 2026"


def test_os_textos_do_rodape() -> None:
    paragrafos = [e.texto for e in _ler(_SITE) if e.marca == "p" and "footer" in e.dentro_de]
    assert paragrafos == [
        "FalhaViva",
        "O FalhaViva reúne as falhas de segurança (CVEs) que já estão sendo exploradas, separa as "
        "que atingem quem programa e explica cada uma delas em português e em inglês. Usa apenas "
        "dados públicos e não escaneia sistemas de ninguém.",
        "CVE é marca da MITRE (termos de uso).",
        "Código aberto, licença Apache 2.0.",
    ]


def test_com_um_idioma_so_a_pagina_nao_menciona_o_outro() -> None:
    sozinha = str(emoldurar(_SO_PORTUGUES, _FOLHA)).lower()
    com_os_dois = str(emoldurar(_SITE, _FOLHA)).lower()
    for vestigio in ("inglês", "english", "/en/", 'hreflang="en"'):
        assert vestigio not in sozinha
        # Controle: com os dois, cada um está lá.
        assert vestigio in com_os_dois


def test_os_menus_tem_nome() -> None:
    nomes = [e.atributos["aria-label"] for e in _ler(_SITE) if e.marca == "nav"]
    assert nomes == ["Principal", "Rodapé"]
    em_ingles = [e.atributos["aria-label"] for e in _ler(_SITE, _EM_INGLES) if e.marca == "nav"]
    assert em_ingles == ["Main", "Footer"]


# ---------------------------------------------------------------------------
# Medição
# ---------------------------------------------------------------------------


def test_sem_medicao_nao_ha_banner_nem_gerenciar() -> None:
    sem = _ler(_SITE)
    assert [e for e in sem if e.marca in {"section", "button"}] == []
    assert "G-" not in str(emoldurar(_SITE, _FOLHA))
    # Controle: com medição, o banner e os quatro botões existem, e a política fica nos dois casos.
    com = _ler(_COM_MEDICAO)
    assert [e.marca for e in com if e.marca in {"section", "button"}] == [
        "section",
        "button",
        "button",
        "button",
        "button",
    ]
    assert [e.texto for e in sem if e.marca == "a"].count("Política de Privacidade") == 1
    assert [e.texto for e in com if e.marca == "a"].count("Política de Privacidade") == 2


def test_o_banner_comeca_escondido_e_traz_o_identificador() -> None:
    [banner] = [e for e in _ler(_COM_MEDICAO) if e.marca == "section"]
    assert banner.atributos == {
        "class": "banner",
        "aria-labelledby": "consentimento",
        "data-medicao": _MEDICAO,
        "hidden": None,
    }


def test_o_titulo_do_banner_pode_receber_o_foco() -> None:
    [titulo] = [e for e in _ler(_COM_MEDICAO) if e.marca == "h2"]
    assert titulo.atributos == {"id": "consentimento", "tabindex": "-1"}
    assert titulo.texto == "Privacidade & Cookies"


def test_os_textos_do_banner() -> None:
    [aviso] = [e.texto for e in _ler(_COM_MEDICAO) if e.marca == "p" and "section" in e.dentro_de]
    assert aviso == (
        "Utilizo cookies para entender quais conteúdos são mais acessados e melhorar o site. Eles "
        "só são ativados se você aceitar. Saiba mais na Política de Privacidade."
    )
    assert _ligacoes(_COM_MEDICAO, _FOLHA, "section") == [
        ("Política de Privacidade", "https://ryanmorais.com.br/politica-de-privacidade/")
    ]
    assert _ligacoes(_COM_MEDICAO, _EM_INGLES, "section") == [
        ("Privacy Policy", "https://ryanmorais.com.br/en/privacy-policy/")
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
        replace(_SITE, medicao=medicao)
    # Controle: o da forma passa.
    assert replace(_SITE, medicao=_MEDICAO).medicao == _MEDICAO


# ---------------------------------------------------------------------------
# Desenhos
# ---------------------------------------------------------------------------


def test_todo_desenho_fica_escondido_do_leitor_de_tela() -> None:
    desenhos = [e for e in _ler(_COM_MEDICAO) if e.marca == "svg"]
    assert [e.atributos["aria-hidden"] for e in desenhos] == ["true"] * 3
