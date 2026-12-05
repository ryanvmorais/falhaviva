"""
Testes do glossário: a ordem dos verbetes, o que cada um traz e o que só aparece em alguns.

Cada ausência tem ao lado a página em que a mesma coisa existe. Isolamento: modelos montados à mão
e os textos versionados da interface.
"""

import pytest

from falhaviva.paginas.enderecos import Pagina
from falhaviva.paginas.glossario import montar_glossario
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.moldura import Folha
from tests.construtores import item_do_modelo, item_que_nao_atinge, textos_do_verbete, verbete
from tests.paginas import (
    SITE,
    SO_PORTUGUES,
    Elemento,
    com_classe,
    dentro,
    ler,
    montar_modelo,
    verbete_nos_dois_idiomas,
)

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _item(numero: int, *tipos: str, **campos: object) -> dict[str, object]:
    """
    Monta um item que atinge quem programa.

    Args:
        numero (int): O fim da CVE.
        *tipos (str): Os códigos dos verbetes.
        **campos (object): Os outros campos a trocar.

    Returns:
        dict[str, object]: O item.
    """
    base = {"cve": f"CVE-2026-{20000 + numero}", "tipos": list(tipos)}
    return item_do_modelo(**(base | campos))


def _verbete(codigo: str, nome: str, en: str = "x") -> dict[str, object]:
    """
    Monta um verbete com um nome.

    Args:
        codigo (str): O código.
        nome (str): O nome em português.
        en (str, optional): O nome em inglês. Padrão: um texto qualquer.

    Returns:
        dict[str, object]: O verbete.
    """
    return verbete(codigo=codigo, pt=textos_do_verbete(nome=nome), en=textos_do_verbete(nome=en))


def _folha(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> Folha:
    """
    Monta o glossário no site dos dois idiomas.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        Folha: A página.
    """
    return montar_glossario(montar_modelo(*itens, **campos), SITE, idioma)


def _ler(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> list[Elemento]:
    """
    Monta o glossário e lê os elementos dele.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        list[Elemento]: Os elementos do ``<main>``, na ordem.
    """
    return ler(_folha(*itens, idioma=idioma, **campos).conteudo)


def _codigos(elementos: list[Elemento]) -> list[str | None]:
    """
    Lê as âncoras dos verbetes.

    Args:
        elementos (list[Elemento]): Os elementos da página.

    Returns:
        list[str | None]: Os códigos, na ordem.
    """
    return [e.atributos["id"] for e in com_classe(elementos, "dobra")]


def _abertura(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> str:
    """
    Lê a frase da abertura.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        str: A frase.
    """
    elementos = _ler(*itens, idioma=idioma, **campos)
    [abertura] = com_classe(elementos, "abertura")
    [paragrafo] = [e for e in dentro(elementos, abertura) if e.marca == "p"]
    return paragrafo.texto


# ---------------------------------------------------------------------------
# Folha
# ---------------------------------------------------------------------------


def test_a_folha_em_portugues() -> None:
    folha = _folha()
    assert folha.idioma is Idioma.PT
    assert folha.titulo == "Glossário dos tipos de falha explorados | FalhaViva"
    assert folha.descricao == (
        "Os tipos das falhas que já estão sendo exploradas: o que é cada um, o que permite a quem"
        " ataca, como evitar no código e as falhas reais dele."
    )
    assert '<h1 class="titulo">Glossário dos tipos de falha\xa0explorados</h1>' in str(
        folha.conteudo
    )
    assert dict(folha.caminhos) == {Idioma.PT: "/glossario/", Idioma.EN: "/en/glossary/"}
    assert folha.item_do_menu is Pagina.GLOSSARIO
    assert folha.com_painel
    assert folha.indexar


def test_a_folha_em_ingles() -> None:
    folha = _folha(idioma=Idioma.EN)
    assert folha.idioma is Idioma.EN
    assert folha.titulo == "Glossary of exploited flaw types | FalhaViva"
    assert folha.descricao == (
        "The types of the flaws already being exploited: what each one is, what it allows, how to"
        " avoid it in code and its real flaws."
    )
    assert '<h1 class="titulo">Glossary of exploited flaw\xa0types</h1>' in str(folha.conteudo)


def test_com_um_idioma_so_a_folha_nao_cita_o_outro() -> None:
    folha = montar_glossario(montar_modelo(), SO_PORTUGUES, Idioma.PT)
    assert dict(folha.caminhos) == {Idioma.PT: "/glossario/"}


def test_recusa_o_idioma_a_que_falta_um_verbete() -> None:
    modelo = montar_modelo(glossario=[verbete()])
    with pytest.raises(ValueError, match=r"^exemplo: não tem texto em en$"):
        montar_glossario(modelo, SITE, Idioma.EN)
    # Controle: em português, o mesmo modelo tem tudo.
    assert "Exemplo de falha" in str(montar_glossario(modelo, SITE, Idioma.PT).conteudo)


def test_os_titulos_nao_pulam_nivel() -> None:
    elementos = _ler(_item(1, "exemplo", "outro"))
    titulos = [e.marca for e in elementos if e.marca in {"h1", "h2", "h3", "h4", "h5", "h6"}]
    assert titulos == ["h1", "h2", "h3", "h3", "h3", "h3", "h2", "h3", "h3", "h3", "h3"]
    assert elementos[0].marca == "main"
    assert elementos[0].classes == {"glossario"}


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tipos", "frase"),
    [
        ([], "Nenhuma das falhas que estão neste painel tem um tipo\xa0registrado."),
        (
            ["exemplo"],
            "1 tipo de falha neste painel desde dezembro de 2025: o que é, o que permite a quem"
            " ataca e como evitar no\xa0código.",
        ),
        (
            ["exemplo", "outro"],
            "Os 2 tipos das falhas que estão neste painel, do mais visto ao menos visto desde"
            " dezembro de 2025. Cada um diz o que é, o que permite a quem ataca e como evitar"
            " no\xa0código.",
        ),
    ],
)
def test_a_abertura_de_cada_quantidade(tipos: list[str], frase: str) -> None:
    assert _abertura(_item(1, *tipos)) == frase


@pytest.mark.parametrize(
    ("tipos", "frase"),
    [
        ([], "None of the flaws on this dashboard has a recorded\xa0type."),
        (
            ["exemplo"],
            "1 type of flaw on this dashboard since December 2025: what it is, what it allows and"
            " how to avoid it in\xa0code.",
        ),
        (
            ["exemplo", "outro"],
            "The 2 types of the flaws on this dashboard, from the most to the least seen since"
            " December 2025. Each one covers what it is, what it allows and how to avoid it in\xa0"
            "code.",
        ),
    ],
)
def test_a_abertura_em_ingles(tipos: list[str], frase: str) -> None:
    assert _abertura(_item(1, *tipos), idioma=Idioma.EN) == frase


@pytest.mark.parametrize(
    ("idioma", "falhas", "texto"),
    [
        (Idioma.PT, 1, "1 falha"),
        (Idioma.PT, 2, "2 falhas"),
        (Idioma.EN, 1, "1 flaw"),
        (Idioma.EN, 2, "2 flaws"),
    ],
)
def test_a_quantidade_de_falhas(idioma: Idioma, falhas: int, texto: str) -> None:
    elementos = _ler(*(_item(n, "exemplo") for n in range(falhas)), idioma=idioma)
    assert [e.texto for e in com_classe(elementos, "quantidade")] == [texto]


def test_a_abertura_diz_desde_quando_e_a_cobertura() -> None:
    frase = _abertura(_item(1, "exemplo"), cobertura_desde="2026-02-10")
    assert "neste painel desde fevereiro de 2026:" in frase


def test_sem_verbete_nao_ha_lista() -> None:
    assert com_classe(_ler(_item(1)), "dobras") == []
    # Controle: com um, há.
    assert len(com_classe(_ler(_item(1, "exemplo")), "dobras")) == 1


# ---------------------------------------------------------------------------
# Ordem
# ---------------------------------------------------------------------------


def test_do_mais_visto_ao_menos_visto() -> None:
    """Na ordem dos códigos, "exemplo" viria antes."""
    assert _codigos(_ler(_item(1, "outro"), _item(2, "exemplo"), _item(3, "outro"))) == [
        "outro",
        "exemplo",
    ]


def test_conta_o_verbete_que_nao_e_o_principal() -> None:
    assert _codigos(_ler(_item(1, "exemplo", "outro"), _item(2, "outro"))) == ["outro", "exemplo"]


@pytest.mark.parametrize("idioma", list(Idioma))
def test_o_empate_segue_o_nome_em_portugues_sem_os_acentos(idioma: Idioma) -> None:
    """Pelo código, pelo nome com acento ou pelo nome em inglês, a ordem seria outra."""
    glossario = [
        _verbete("a", "conflito", "a"),
        _verbete("b", "ética", "c"),
        _verbete("c", "código", "b"),
        _verbete("d", "fuga", "d"),
    ]
    elementos = _ler(_item(1, "a", "b", "c", "d"), idioma=idioma, glossario=glossario)
    assert _codigos(elementos) == ["c", "a", "b", "d"]


def test_o_nome_repetido_segue_o_codigo() -> None:
    glossario = [_verbete("b", "igual"), _verbete("a", "igual")]
    assert _codigos(_ler(_item(1, "a", "b"), glossario=glossario)) == ["a", "b"]


def test_so_o_primeiro_comeca_aberto() -> None:
    blocos = com_classe(_ler(_item(1, "exemplo", "outro")), "dobra")
    assert ["open" in e.atributos for e in blocos] == [True, False]


def test_so_entram_os_verbetes_de_falha_que_tem_pagina() -> None:
    """Um item que não atinge quem programa não conta, mesmo que o modelo lhe dê um tipo."""
    de_fora = item_que_nao_atinge(tipos=["outro"])
    elementos = _ler(_item(1, "exemplo"), de_fora)
    assert _codigos(elementos) == ["exemplo"]
    assert "CVE-2026-10002" not in elementos[0].texto
    # Controle: com uma falha que atinge, o verbete aparece.
    assert _codigos(_ler(_item(1, "exemplo"), _item(2, "outro"))) == ["exemplo", "outro"]


# ---------------------------------------------------------------------------
# Verbete
# ---------------------------------------------------------------------------


def test_um_verbete_por_inteiro() -> None:
    glossario = [verbete_nos_dois_idiomas("exemplo") | {"cwes": ["CWE-22", "CWE-23"]}]
    elementos = _ler(
        _item(2, "exemplo"),
        _item(1, "exemplo", entrada="2026-11-20", produto="Outro"),
        glossario=glossario,
    )
    [bloco] = com_classe(elementos, "dobra")
    de_dentro = dentro(elementos, bloco)
    textos = [(e.marca, e.texto) for e in de_dentro if e.marca in {"h2", "h3", "p", "a"}]
    assert textos == [
        ("h2", "Exemplo pt"),
        ("h3", "O que é"),
        ("p", "exemplo é pt"),
        ("h3", "O que permite a quem ataca"),
        ("p", "exemplo permite pt"),
        ("h3", "Como evitar no código"),
        ("p", "exemplo evitar pt"),
        ("h3", "Falhas deste tipo"),
        ("a", "Exemplo Servidor\xa0CVE-2026-20002"),
        ("a", "Exemplo Outro\xa0CVE-2026-20001"),
        ("p", "Na lista CWE: CWE-22, CWE-23"),
    ]
    assert [e.texto for e in com_classe(de_dentro, "quantidade")] == ["2 falhas"]
    assert [e.atributos["href"] for e in de_dentro if e.marca == "a"] == [
        "/falhas/CVE-2026-20002/",
        "/falhas/CVE-2026-20001/",
    ]
    assert [e.texto for e in com_classe(de_dentro, "codigo")] == [
        "CVE-2026-20002",
        "CVE-2026-20001",
        "CWE-22, CWE-23",
    ]


def test_um_verbete_em_ingles() -> None:
    elementos = _ler(_item(1, "exemplo"), idioma=Idioma.EN)
    [bloco] = com_classe(elementos, "dobra")
    de_dentro = dentro(elementos, bloco)
    textos = [(e.marca, e.texto) for e in de_dentro if e.marca in {"h2", "h3", "p"}]
    assert textos == [
        ("h2", "Exemplo en"),
        ("h3", "What it is"),
        ("p", "exemplo é en"),
        ("h3", "What it allows"),
        ("p", "exemplo permite en"),
        ("h3", "How to avoid it in code"),
        ("p", "exemplo evitar en"),
        ("h3", "Flaws of this type"),
        ("p", "In the CWE list: CWE-9, CWE-22"),
    ]
    assert [e.texto for e in com_classe(de_dentro, "quantidade")] == ["1 flaw"]
    [ligacao] = [e for e in de_dentro if e.marca == "a"]
    assert ligacao.atributos["href"] == "/en/flaws/CVE-2026-20001/"


def test_o_titulo_do_verbete_nao_deixa_palavra_sozinha() -> None:
    longo = _verbete("exemplo", "inclusão de código não confiável")
    [titulo] = [e.texto for e in _ler(_item(1, "exemplo"), glossario=[longo]) if e.marca == "h2"]
    assert titulo == "Inclusão de código não\xa0confiável"
    # Controle: o nome curto é um rótulo e fica como veio.
    curto = _verbete("exemplo", "código não confiável")
    [titulo] = [e.texto for e in _ler(_item(1, "exemplo"), glossario=[curto]) if e.marca == "h2"]
    assert titulo == "Código não confiável"


def test_o_verbete_sem_cwe_nao_tem_a_linha_deles() -> None:
    sem = verbete_nos_dois_idiomas("exemplo") | {"cwes": []}
    assert "CWE" not in _ler(_item(1, "exemplo"), glossario=[sem])[0].texto
    # Controle: com um, ela aparece.
    com = verbete_nos_dois_idiomas("exemplo")
    assert "Na lista CWE: CWE-9, CWE-22" in _ler(_item(1, "exemplo"), glossario=[com])[0].texto


@pytest.mark.parametrize(
    ("falhas", "traco"),
    [
        (1, "M0 22L17 22L23 15.9L31 28.1L37 22L54 22"),
        (2, "M0 22L17 22L23 13.8L31 30.2L37 22L54 22"),
        (8, "M0 22L17 22L23 1.2L31 42.8L37 22L54 22"),
        (9, "M0 22L17 22L23 1L31 43L37 22L54 22"),
        (30, "M0 22L17 22L23 1L31 43L37 22L54 22"),
    ],
)
def test_o_tremor_cresce_com_as_falhas_ate_o_que_cabe(falhas: int, traco: str) -> None:
    elementos = _ler(*(_item(n, "exemplo") for n in range(falhas)))
    desenhos = [e.atributos["d"] for e in elementos if e.marca == "path"]
    assert desenhos[0] == traco


def test_o_nome_da_fonte_e_escapado() -> None:
    hostil = '<script>alert("x")</script>'
    pagina = str(_folha(_item(1, "exemplo", produto=hostil)).conteudo)
    assert pagina.count("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;") == 1
    assert "<script" not in pagina


def test_nada_inline_e_nenhum_controle_de_script() -> None:
    elementos = _ler(_item(1, "exemplo"))
    marcas = {e.marca for e in elementos}
    atributos = {nome for e in elementos for nome in e.atributos}
    assert "details" in marcas
    assert "open" in atributos
    assert marcas & {"script", "style", "button", "input"} == set()
    assert [a for a in atributos if a == "style" or a.startswith("on")] == []
