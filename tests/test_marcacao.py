"""
Testes da montagem de HTML e de XML, com o escape de todo valor.

Cada recusa vem com o controle positivo: a mesma marcação, ou o mesmo valor, na forma aceita.
Isolamento: funções puras; nada é lido do disco nem da rede.
"""

import xml.etree.ElementTree as ET
from collections.abc import Callable
from enum import IntEnum
from html.parser import HTMLParser
from string.templatelib import Template

import pytest

from falhaviva.paginas.marcacao import Marcado, html, xml
from falhaviva.tecnologias import Tecnologia

# A forma comum de `html` e de `xml`, para um teste receber as duas.
type Montar = Callable[[Template], Marcado]


# ---------------------------------------------------------------------------
# Construtores
# ---------------------------------------------------------------------------


# Fecha o texto, a marca e as duas aspas, e traz uma entidade que não pode ser lida como entidade.
_HOSTIL = """"><script>alert('x')</script>&lt;"""
_HOSTIL_ESCAPADO = "&quot;&gt;&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;&amp;lt;"
_INOFENSIVO = "Drupal Core"

_LINGUAGENS = pytest.mark.parametrize("montar", [html, xml], ids=["html", "xml"])


class _Leitor(HTMLParser):
    """
    Lê HTML e guarda o que um navegador veria.

    Attributes:
        marcas (list[tuple[str, dict[str, str | None]]]): Cada marca aberta, com os atributos.
        texto (str): O texto entre as marcas.
    """

    def __init__(self) -> None:
        """Começa sem nada lido."""
        super().__init__(convert_charrefs=True)
        self.marcas: list[tuple[str, dict[str, str | None]]] = []
        self.texto = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """
        Guarda uma marca aberta.

        Args:
            tag (str): O nome da marca.
            attrs (list[tuple[str, str | None]]): Os atributos.
        """
        self.marcas.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        """
        Guarda o texto.

        Args:
            data (str): Um pedaço do texto.
        """
        self.texto += data


def _ler(texto: str) -> _Leitor:
    """
    Lê HTML até o fim.

    Args:
        texto (str): O HTML.

    Returns:
        _Leitor: O leitor, com o que viu.
    """
    leitor = _Leitor()
    leitor.feed(texto)
    leitor.close()
    return leitor


# ---------------------------------------------------------------------------
# Escape
# ---------------------------------------------------------------------------


@_LINGUAGENS
@pytest.mark.parametrize(
    ("valor", "escapado"),
    [
        (_INOFENSIVO, _INOFENSIVO),
        (_HOSTIL, _HOSTIL_ESCAPADO),
        # Cada caractere sozinho: um que faltasse passaria despercebido no meio dos outros.
        ("&", "&amp;"),
        ("<", "&lt;"),
        (">", "&gt;"),
        ('"', "&quot;"),
        ("'", "&#x27;"),
        # O que não é marcação fica como está.
        ("ação — \u201cx\u201d\n😀", "ação — \u201cx\u201d\n😀"),
        ("", ""),
    ],
)
def test_escapa_o_valor_no_texto_e_no_atributo(montar: Montar, valor: str, escapado: str) -> None:
    assert str(montar(t"<p>{valor}</p>")) == f"<p>{escapado}</p>"
    assert str(montar(t'<p title="{valor}"></p>')) == f'<p title="{escapado}"></p>'


def test_um_leitor_de_html_ve_o_valor_hostil_como_texto() -> None:
    leitor = _ler(str(html(t'<p title="{_HOSTIL}">{_HOSTIL}</p>')))
    assert leitor.marcas == [("p", {"title": _HOSTIL})]
    assert leitor.texto == _HOSTIL
    # Controle: sem o escape, o mesmo leitor vê a marca.
    assert ("script", {}) in _ler(f"<p>{_HOSTIL}</p>").marcas


def test_um_leitor_de_xml_ve_o_valor_hostil_como_texto() -> None:
    documento = xml(t'<?xml version="1.0" encoding="utf-8"?><a b="{_HOSTIL}">{_HOSTIL}</a>')
    # O texto lido é o que a própria função montou.
    raiz = ET.fromstring(str(documento).encode())  # noqa: S314
    assert (raiz.tag, raiz.attrib, raiz.text, list(raiz)) == ("a", {"b": _HOSTIL}, _HOSTIL, [])


@_LINGUAGENS
def test_escapa_so_o_valor_e_mantem_a_ordem(montar: Montar) -> None:
    um, dois, tres = "<1>", "<2>", "<3>"
    montado = montar(t'<a b="{um}-{dois}">x{tres}{um}</a>')
    assert str(montado) == '<a b="&lt;1&gt;-&lt;2&gt;">x&lt;3&gt;&lt;1&gt;</a>'


@_LINGUAGENS
def test_o_texto_com_codigo_de_tecnologia_sai_pelo_valor(montar: Montar) -> None:
    assert str(montar(t"<p>{Tecnologia.DOTNET}</p>")) == "<p>dotnet</p>"


# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------


@_LINGUAGENS
@pytest.mark.parametrize(
    ("numero", "texto"), [(0, "0"), (-3, "-3"), (12345, "12345")], ids=["zero", "negativo", "maior"]
)
def test_aceita_numero_inteiro(montar: Montar, numero: int, texto: str) -> None:
    assert str(montar(t'<p data-n="{numero}">{numero}</p>')) == f'<p data-n="{texto}">{texto}</p>'


def test_o_inteiro_de_um_enum_sai_como_numero() -> None:
    class Contagem(IntEnum):
        """Uma contagem com nome."""

        TRES = 3

    assert str(html(t"<p>{Contagem.TRES}</p>")) == "<p>3</p>"


@_LINGUAGENS
@pytest.mark.parametrize(
    ("valor", "tipo"),
    [
        (None, "NoneType"),
        (True, "bool"),
        (1.5, "float"),
        (b"x", "bytes"),
        (("x",), "tuple"),
        ({"a": 1}, "dict"),
        # A lista só aceita marcação montada: um texto no meio dela seria juntado sem escape.
        (["x"], "list"),
        ([1], "list"),
        ([None], "list"),
        (t"x", "Template"),
    ],
)
def test_recusa_outro_tipo(montar: Montar, valor: object, tipo: str) -> None:
    with pytest.raises(TypeError) as erro:
        montar(t"<p>{valor}</p>")
    assert str(erro.value) == f"valor de valor: o tipo {tipo} não é aceito"


@_LINGUAGENS
def test_recusa_lista_com_um_texto_no_meio(montar: Montar) -> None:
    montado = montar(t"<b>x</b>")
    with pytest.raises(TypeError, match="o tipo list não é aceito"):
        montar(t"<p>{[montado, '<script>', montado]}</p>")
    # Controle: a mesma lista, com o texto montado.
    assert str(montar(t"<p>{[montado, montado]}</p>")) == "<p><b>x</b><b>x</b></p>"


@_LINGUAGENS
def test_recusa_conversao_e_formato(montar: Montar) -> None:
    valor = 7
    for modelo in (t"<p>{valor!r}</p>", t"<p>{valor!s}</p>", t"<p>{valor:03}</p>"):
        with pytest.raises(TypeError) as erro:
            montar(modelo)
        assert str(erro.value) == "valor de valor: conversão e formato não são aceitos"
    # Controle: o mesmo valor, sem elas.
    assert str(montar(t"<p>{valor}</p>")) == "<p>7</p>"


@_LINGUAGENS
@pytest.mark.parametrize(
    "caractere", ["\0", "\x01", "\x08", "\x0b", "\x1f", "\ud800", "\udfff", "\ufffe", "\uffff"]
)
def test_recusa_caractere_que_a_xml_nao_aceita(montar: Montar, caractere: str) -> None:
    valor = f"segredo{caractere}x"
    for modelo in (t"<p>{valor}</p>", t'<p title="{valor}"></p>'):
        with pytest.raises(ValueError, match="recusado") as erro:
            montar(modelo)
        # A mensagem não repete o valor.
        assert str(erro.value) == "valor de valor: tem caractere recusado"


@_LINGUAGENS
@pytest.mark.parametrize(
    "caractere",
    ["\t", "\n", "\r", " ", "~", "\ud7ff", "\ue000", "\ufffd", "\U00010000", "\U0010ffff"],
)
def test_aceita_o_vizinho_do_caractere_recusado(montar: Montar, caractere: str) -> None:
    assert str(montar(t"<p>{caractere}</p>")) == f"<p>{caractere}</p>"


# ---------------------------------------------------------------------------
# Marcação montada
# ---------------------------------------------------------------------------


@_LINGUAGENS
def test_o_que_ja_foi_montado_nao_escapa_duas_vezes(montar: Montar) -> None:
    dentro = montar(t"<b>{_HOSTIL}</b>")
    fora = montar(t"<p>{dentro}</p>")
    assert str(fora) == f"<p><b>{_HOSTIL_ESCAPADO}</b></p>"
    # Controle: o mesmo texto, sem passar por aqui, é escapado.
    assert str(montar(t"<p>{str(dentro)}</p>")).startswith("<p>&lt;b&gt;&amp;quot;")


@_LINGUAGENS
def test_junta_uma_lista_na_ordem_e_sem_separador(montar: Montar) -> None:
    itens = [montar(t"<li>{valor}</li>") for valor in ("b", "<a>", "c")]
    assert str(montar(t"<ul>{itens}</ul>")) == "<ul><li>b</li><li>&lt;a&gt;</li><li>c</li></ul>"
    assert str(montar(t"<ul>{[]}</ul>")) == "<ul></ul>"


@_LINGUAGENS
def test_recusa_marcacao_montada_em_atributo(montar: Montar) -> None:
    montado = montar(t'<b id="x"></b>')
    for valor in (montado, [montado], []):
        with pytest.raises(TypeError) as erro:
            montar(t'<p title="{valor}"></p>')
        assert str(erro.value) == "valor de valor: marcação montada não entra em atributo"
        # Controle: no texto, entra.
        montar(t"<p>{valor}</p>")


@pytest.mark.parametrize(
    ("dentro", "fora"), [(html, xml), (xml, html)], ids=["html-em-xml", "xml-em-html"]
)
def test_recusa_marcacao_de_outra_linguagem(dentro: Montar, fora: Montar) -> None:
    alheio, proprio = dentro(t"<b>x</b>"), fora(t"<b>x</b>")
    for valor in (alheio, [proprio, alheio]):
        with pytest.raises(TypeError) as erro:
            fora(t"<p>{valor}</p>")
        assert str(erro.value) == "valor de valor: marcação de outra linguagem"
    # Controle: só a linguagem muda.
    assert str(fora(t"<p>{[proprio, proprio]}</p>")) == "<p><b>x</b><b>x</b></p>"


def test_marcado_nao_e_criado_direto() -> None:
    with pytest.raises(TypeError, match=r"^um Marcado só sai de html\(\) ou de xml\(\)$"):
        Marcado()


# ---------------------------------------------------------------------------
# Posições
# ---------------------------------------------------------------------------


@_LINGUAGENS
@pytest.mark.parametrize(
    ("recusado", "aceito"),
    [
        # Nome de marca.
        (t"<{'b'}>x</b>", t"<b>{'b'}</b>"),
        (t"<h{1}>x</h1>", t"<h1>{1}</h1>"),
        (t"<b>x</{'b'}>", t"<b>x{'b'}</b>"),
        # Nome de atributo, inteiro ou em parte.
        (t'<b {"id"}="x"></b>', t'<b id="{"id"}"></b>'),
        (t'<b data-{"id"}="x"></b>', t'<b data-id="{"id"}"></b>'),
        (t"<b {'id'}></b>", t"<b>{'id'}</b>"),
        # Sem aspas, com aspas simples, e ao lado de aspas já fechadas.
        (t"<b id={'x'}></b>", t'<b id="{"x"}"></b>'),
        (t"<b id='{'x'}'></b>", t'<b id="{"x"}"></b>'),
        (t'<b id="x"{"y"}></b>', t'<b id="x{"y"}"></b>'),
        (t'<b id={"x"}"></b>', t'<b id="{"x"}"></b>'),
        (t'<b id="{"x"}></b>', t'<b id="{"x"}"></b>'),
        # Dentro de um comentário e de uma seção CDATA.
        (t"<!-- {'x'} -->", t"<b>{'x'}</b>"),
        (t"<![CDATA[{'x'}]]>", t"<b>{'x'}</b>"),
        # Uma marca que termina noutra t-string.
        (t"{'x'}<b", t"{'x'}<b>"),
        (t'<b id="', t'<b id="">'),
        (t'{"x"}">', t'{"x"}"'),
    ],
)
def test_recusa_valor_fora_do_texto_e_do_atributo_entre_aspas(
    montar: Montar, recusado: Template, aceito: Template
) -> None:
    with pytest.raises(ValueError, match="fora da forma aceita"):
        montar(recusado)
    assert str(montar(aceito))


@_LINGUAGENS
@pytest.mark.parametrize(
    ("recusado", "aceito"),
    [
        # Os mesmos erros sem valor nenhum: o texto fixo também é conferido.
        (t"<b id=x></b>", t'<b id="x"></b>'),
        (t"<b id='x'></b>", t'<b id="x"></b>'),
        (t'<b id="x"lang="y"></b>', t'<b id="x" lang="y"></b>'),
        (t'<b id="a<b"></b>', t'<b id="a>b"></b>'),
        (t'<b id = "x"></b>', t'<b id="x"></b>'),
        (t"a < b", t"a &lt; b"),
        (t"a > b", t"a &gt; b"),
        (t"<>", t"<b>"),
        (t"< b>", t"<b>"),
        (t"<1b>", t"<b1>"),
        (t'</b id="x">', t"</b>"),
        (t"<b/ >", t"<b />"),
        (t"<!DOCTYPE html>", t"<b>"),
        (t"<!-- x -->", t"<b>x</b>"),
        (t"<?php x ?>", t"<b>x</b>"),
        # O erro depois de um trecho aceito, e não só no começo.
        (t"<b>x</b><i", t"<b>x</b><i>"),
    ],
)
def test_recusa_texto_fixo_fora_da_gramatica(
    montar: Montar, recusado: Template, aceito: Template
) -> None:
    with pytest.raises(ValueError, match="fora da forma aceita"):
        montar(recusado)
    assert str(montar(aceito)) == aceito.strings[0]


@pytest.mark.parametrize(
    ("recusado", "aceito"),
    [
        # Um valor em código não tem escape que o proteja.
        (t"<script>{'x'}</script>", t'<script src="{"x"}"></script>'),
        (t"<script>x</script>", t'<script src="x"></script>'),
        (t'<script src="x">', t'<script src="x"></script>'),
        (t'<script src="x"> </script>', t'<script src="x" defer></script>'),
        (t"<script src={'x'}></script>", t'<script src="{"x"}"></script>'),
        (t"<script {'x'}></script>", t"<script defer></script>"),
        (t"<script/>", t"<scripts/>"),
        (t"</script>", t"</scripts>"),
        (t"<SCRIPT>{'x'}</SCRIPT>", t"<SCRIPTS>{'x'}</SCRIPTS>"),
        (t'<Script src="x"></Script>', t'<script src="x"></script>'),
        (t"<style>{'x'}</style>", t"<styles>{'x'}</styles>"),
        (t'<style media="x">', t'<styles media="x">'),
        (t"</style>", t"</styles>"),
        (t"<STYLE>", t"<STYLES>"),
        # A declaração do XML não existe no HTML.
        (t'<?xml version="1.0" encoding="utf-8"?>', t"<!doctype html>"),
    ],
)
def test_o_html_recusa_codigo_na_pagina(recusado: Template, aceito: Template) -> None:
    with pytest.raises(ValueError, match="fora da forma aceita"):
        html(recusado)
    assert str(html(aceito))


@pytest.mark.parametrize(
    ("recusado", "aceito"),
    [
        # O navegador desfaz o escape e lê o conteúdo como script, como CSS ou como página.
        (t'<b onclick="{"x"}">x</b>', t'<b title="{"x"}">x</b>'),
        (t'<svg onload="{"x"}"></svg>', t'<svg viewBox="{"x"}"></svg>'),
        (t'<b ONCLICK="{"x"}">x</b>', t'<b DATA-ONCLICK="{"x"}">x</b>'),
        (t'<b id="a" onfocus="{"x"}">x</b>', t'<b id="a" class="{"x"}">x</b>'),
        (t'<b\n    onclick="{"x"}"\n>x</b>', t'<b\n    title="{"x"}"\n>x</b>'),
        (t'<script src="x" onload="{"x"}"></script>', t'<script src="x" type="{"x"}"></script>'),
        (t'<b style="{"x"}">x</b>', t'<b styles="{"x"}">x</b>'),
        (t'<b Style="{"x"}">x</b>', t'<b data-style="{"x"}">x</b>'),
        (t'<iframe srcdoc="{"x"}"></iframe>', t'<iframe srcdocs="{"x"}"></iframe>'),
        (t'<iframe SRCDOC="{"x"}"></iframe>', t'<iframe src="{"x"}"></iframe>'),
        # Todo nome que começa por `on`, como na conferência da página pronta.
        (t'<b on="{"x"}">x</b>', t'<b o="{"x"}">x</b>'),
        (t'<b on-x="{"x"}">x</b>', t'<b no-x="{"x"}">x</b>'),
        (t'<b oN:x="{"x"}">x</b>', t'<b xlink:on="{"x"}">x</b>'),
        (t'<img src="x" onerror="{"x"}" />', t'<img src="x" alt="{"x"}" />'),
        # Já `style` e `srcdoc` são recusados só pelo nome exato, também como na conferência.
        (t'<b style="{"x"}">x</b>', t'<b style-x="{"x"}">x</b>'),
        (t'<b style="{"x"}">x</b>', t'<b style:x="{"x"}">x</b>'),
        (t'<b srcdoc="{"x"}">x</b>', t'<b srcdoc-x="{"x"}">x</b>'),
        # Com valor fixo ou sem valor, também: a página pronta não pode ter esses atributos.
        (t'<b onclick="x">x</b>', t'<b title="x">x</b>'),
        (t"<b onclick>x</b>", t"<b hidden>x</b>"),
        (t"<script onload></script>", t"<script defer></script>"),
        (t"<b style>x</b>", t"<b hidden>x</b>"),
        (t"<iframe srcdoc></iframe>", t"<iframe hidden></iframe>"),
    ],
)
def test_o_html_recusa_atributo_que_o_navegador_le_como_codigo(
    recusado: Template, aceito: Template
) -> None:
    with pytest.raises(ValueError, match="fora da forma aceita"):
        html(recusado)
    assert str(html(aceito)) == "x".join(aceito.strings)


@pytest.mark.parametrize(
    ("recusado", "aceito"),
    [
        # O XML não tem atributo sem valor nem esta declaração.
        (t"<b hidden></b>", t'<b hidden="hidden"></b>'),
        (t"<!doctype html>", t'<?xml version="1.0" encoding="utf-8"?>'),
        (t'<?xml version="1.1" encoding="utf-8"?>', t'<?xml version="1.0" encoding="utf-8"?>'),
        (t'<?xml version="1x0" encoding="utf-8"?>', t'<?xml version="1.0" encoding="utf-8"?>'),
    ],
)
def test_o_xml_recusa_o_que_e_so_do_html(recusado: Template, aceito: Template) -> None:
    with pytest.raises(ValueError, match="fora da forma aceita"):
        xml(recusado)
    assert str(xml(aceito)) == aceito.strings[0]


@pytest.mark.parametrize(
    "texto",
    [
        t"",
        t"só texto, com \"aspas\" e 'apóstrofo' e &amp;",
        t'<!doctype html>\n<html lang="pt-BR">\n</html>',
        t'<input type="checkbox" checked disabled>',
        t"<br><br/><br />",
        t'<a\n    href="/x"\n    rel="noopener"\n>x</a>',
        t'<svg viewBox="0 0 1 1" aria-hidden="true"><path d="M0 0"/></svg>',
        t'<h1>x</h1><use xlink:href="#x"/>',
        t'<b id="">x</b>',
        t'<script src="/a.js" type="module"></script>',
    ],
)
def test_o_html_aceita_o_que_as_paginas_usam(texto: Template) -> None:
    assert str(html(texto)) == "".join(texto.strings)


@_LINGUAGENS
def test_recusa_caractere_nulo_no_texto_fixo(montar: Montar) -> None:
    """Ele é a lacuna da gramática: aceito, um valor trocaria de posição com ele."""
    with pytest.raises(ValueError, match=r"^marcação com caractere nulo no texto fixo$"):
        montar(t"<p>\0</p>")


@_LINGUAGENS
def test_a_recusa_mostra_o_texto_fixo_e_nunca_o_valor(montar: Montar) -> None:
    segredo = "segredo"
    cauda = "x" * 100
    modelo = t"<p>ok</p><b id={segredo}>" + Template(cauda)
    with pytest.raises(ValueError, match="fora da forma aceita") as erro:
        montar(modelo)
    nome = "HTML" if montar is html else "XML"
    trecho = f"<b id={{}}>{cauda}"[:61]
    assert str(erro.value) == f"marcação {nome} fora da forma aceita em {trecho!r}"


@_LINGUAGENS
def test_a_marcacao_e_conferida_antes_dos_valores(montar: Montar) -> None:
    """Com os dois erros, a posição fala primeiro."""
    with pytest.raises(ValueError, match="fora da forma aceita"):
        montar(t"<p>{None}</p><b id={'x'}>")
    # Controle: sem o erro de posição, o do tipo aparece.
    with pytest.raises(TypeError, match="o tipo NoneType não é aceito"):
        montar(t'<p>{None}</p><b id="{"x"}">')
