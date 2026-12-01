"""
Testes da lista completa: os meses, as falhas, a tabela dos demais e o que o script vai usar.

Cada ausência tem ao lado a página em que a mesma coisa existe. Isolamento: modelos montados à mão
e os textos versionados da interface; nada lê o relógio.
"""

import json
from typing import Any

import pytest

from falhaviva.paginas.enderecos import Pagina
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.lista import montar_lista
from falhaviva.paginas.moldura import Folha
from tests.construtores import item_do_modelo, item_que_nao_atinge, verbete
from tests.paginas import SITE, SO_PORTUGUES, Elemento, com_classe, dentro, ler, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Uma data em cada mês, do mais recente ao mais antigo.
_NOVEMBRO = "2026-11-27"
_OUTUBRO = "2026-10-31"
_DEZEMBRO = "2025-12-01"

# O que a ação aviso e a conter exigem do item.
_AVISO: dict[str, Any] = {"acao": "aviso", "pacotes": [], "motivos": ["mapa"]}
_CONTER: dict[str, Any] = {"acao": "conter"}

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _item(numero: int, entrada: str = _NOVEMBRO, **campos: object) -> dict[str, object]:
    """
    Monta um item que atinge quem programa.

    Args:
        numero (int): O fim da CVE.
        entrada (str, optional): A data de entrada. Padrão: em novembro.
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O item.
    """
    return item_do_modelo(**({"cve": f"CVE-2026-{20000 + numero}", "entrada": entrada} | campos))


def _de_fora(numero: int, entrada: str = _NOVEMBRO, **campos: object) -> dict[str, object]:
    """
    Monta um item que não atinge quem programa.

    Args:
        numero (int): O fim da CVE.
        entrada (str, optional): A data de entrada. Padrão: em novembro.
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O item.
    """
    base = {"cve": f"CVE-2026-{30000 + numero}", "entrada": entrada}
    return item_que_nao_atinge(**(base | campos))


def _folha(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> Folha:
    """
    Monta a lista no site dos dois idiomas.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        Folha: A página.
    """
    return montar_lista(montar_modelo(*itens, **campos), SITE, idioma)


def _ler(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> list[Elemento]:
    """
    Monta a lista e lê os elementos dela.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        list[Elemento]: Os elementos do ``<main>``, na ordem.
    """
    return ler(_folha(*itens, idioma=idioma, **campos).conteudo)


def _meses(elementos: list[Elemento]) -> list[list[Elemento]]:
    """
    Separa os elementos de cada mês.

    Args:
        elementos (list[Elemento]): Os elementos da página.

    Returns:
        list[list[Elemento]]: Os de dentro de cada bloco, na ordem.
    """
    return [dentro(elementos, bloco) for bloco in com_classe(elementos, "dobra")]


def _textos(elementos: list[Elemento], marca: str) -> list[str]:
    """
    Lê os textos dos elementos de uma marca.

    Args:
        elementos (list[Elemento]): Os elementos.
        marca (str): A marca.

    Returns:
        list[str]: Os textos, na ordem.
    """
    return [e.texto for e in elementos if e.marca == marca]


def _com_atributo(elementos: list[Elemento], nome: str) -> list[Elemento]:
    """
    Separa os elementos que têm um atributo.

    Args:
        elementos (list[Elemento]): Os elementos.
        nome (str): O nome do atributo.

    Returns:
        list[Elemento]: Os que o têm, na ordem.
    """
    return [e for e in elementos if nome in e.atributos]


# ---------------------------------------------------------------------------
# Folha
# ---------------------------------------------------------------------------


def test_a_folha_em_portugues() -> None:
    folha = _folha()
    assert folha.idioma is Idioma.PT
    assert folha.titulo == "Todas as falhas exploradas desde dezembro de 2025 | FalhaViva"
    assert folha.descricao == (
        "As vulnerabilidades (CVEs) que entraram no catálogo de exploradas, mês a mês: as que"
        " atingem quem programa, com página própria, e os demais itens."
    )
    assert dict(folha.caminhos) == {Idioma.PT: "/falhas/", Idioma.EN: "/en/flaws/"}
    assert folha.item_do_menu is Pagina.LISTA
    assert folha.indexar


def test_a_folha_em_ingles() -> None:
    folha = _folha(idioma=Idioma.EN)
    assert folha.idioma is Idioma.EN
    assert folha.titulo == "All exploited flaws since December 2025 | FalhaViva"
    assert folha.descricao == (
        "The vulnerabilities (CVEs) added to the exploited list, month by month: the ones that"
        " affect developers, each with its own page, and the other items."
    )


def test_com_um_idioma_so_a_folha_nao_cita_o_outro() -> None:
    folha = montar_lista(montar_modelo(), SO_PORTUGUES, Idioma.PT)
    assert dict(folha.caminhos) == {Idioma.PT: "/falhas/"}


def test_recusa_o_idioma_a_que_falta_um_verbete() -> None:
    modelo = montar_modelo(glossario=[verbete()])
    with pytest.raises(ValueError, match=r"^exemplo: não tem texto em en$"):
        montar_lista(modelo, SITE, Idioma.EN)
    # Controle: em português, o mesmo modelo tem tudo.
    assert "Exemplo de falha" in str(montar_lista(modelo, SITE, Idioma.PT).conteudo)


def test_os_titulos_nao_pulam_nivel() -> None:
    elementos = _ler(_item(1), _de_fora(1), _item(2, _OUTUBRO))
    titulos = [e.marca for e in elementos if e.marca in {"h1", "h2", "h3", "h4", "h5", "h6"}]
    assert titulos == ["h1", "h2", "h3", "h3", "h2", "h3"]
    assert elementos[0].marca == "main"
    assert elementos[0].classes == {"completa"}


def test_os_textos_da_fonte_sao_escapados() -> None:
    hostil = '<script>alert("x")</script>'
    pagina = str(
        _folha(_item(1, produto=hostil), _de_fora(1, produto=hostil, fabricante=hostil)).conteudo
    )
    escapado = "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    # No nome da falha, no produto e duas vezes no fabricante.
    assert pagina.count(escapado) == 4
    assert "<script" not in pagina


def test_nada_inline() -> None:
    elementos = _ler(_item(1), _de_fora(1))
    atributos = {nome for e in elementos for nome in e.atributos}
    assert "data-tec" in atributos
    assert [a for a in atributos if a == "style" or a.startswith("on")] == []
    assert [e for e in elementos if e.marca in {"script", "style"}] == []


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


def _abertura(
    atingem: int, de_fora: int, idioma: Idioma = Idioma.PT, **campos: object
) -> tuple[str, str]:
    """
    Lê a abertura de um modelo com tantos itens de cada lado.

    Args:
        atingem (int): Os que atingem quem programa.
        de_fora (int): Os outros.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        tuple[str, str]: O título e a frase.
    """
    itens = [_item(n) for n in range(atingem)] + [_de_fora(n) for n in range(de_fora)]
    campos = {"itens": itens} | campos
    elementos = _ler(idioma=idioma, **campos)
    [bloco] = com_classe(elementos, "abertura")
    de_dentro = dentro(elementos, bloco)
    [titulo] = _textos(de_dentro, "h1")
    return titulo, _textos(de_dentro, "p")[0]


def test_a_abertura_em_portugues() -> None:
    assert _abertura(3, 2) == (
        "Todas as falhas desde dezembro de 2025",
        "Das 5 falhas que entraram no catálogo de exploradas, 3 atingem quem programa e têm página"
        " aqui. As outras 2 ficam numa tabela em cada mês, com a ligação para o registro no NVD.",
    )


def test_a_abertura_em_ingles() -> None:
    assert _abertura(2, 3, Idioma.EN) == (
        "All flaws since December 2025",
        "Of the 5 flaws added to the exploited list, 2 affect developers and have a page here. The"
        " other 3 are in a table in each month, with a link to the NVD record.",
    )


@pytest.mark.parametrize(("atingem", "de_fora"), [(0, 0), (1, 5), (5, 1), (0, 4), (4, 0)])
def test_com_menos_de_duas_de_um_lado_a_abertura_e_so_de_contagens(
    atingem: int, de_fora: int
) -> None:
    assert _abertura(atingem, de_fora)[1] == (
        f"Falhas que entraram no catálogo de exploradas: {atingem + de_fora}. Atingem quem programa"
        f" e têm página aqui: {atingem}. Demais, numa tabela em cada mês, com a ligação para o"
        f" registro no NVD: {de_fora}."
    )


def test_a_abertura_de_contagens_em_ingles() -> None:
    assert _abertura(1, 5, Idioma.EN)[1] == (
        "Flaws added to the exploited list: 6. Affecting developers, with a page here: 1. Others,"
        " in a table in each month, with a link to the NVD record: 5."
    )


def test_o_titulo_diz_desde_quando_e_a_cobertura() -> None:
    titulo, _ = _abertura(1, 0, cobertura_desde="2026-02-10")
    assert titulo == "Todas as falhas desde fevereiro de 2026"


# ---------------------------------------------------------------------------
# Meses
# ---------------------------------------------------------------------------


def test_um_bloco_por_mes_do_mais_recente_ao_mais_antigo() -> None:
    """A virada do ano e os dois dias vizinhos de um fim de mês."""
    elementos = _ler(
        _item(1, "2026-11-01"),
        _item(2, _OUTUBRO),
        _de_fora(1, "2026-01-31"),
        _item(3, _DEZEMBRO),
    )
    assert [e.atributos["id"] for e in com_classe(elementos, "dobra")] == [
        "m2026-11",
        "m2026-10",
        "m2026-01",
        "m2025-12",
    ]
    assert _textos(elementos, "h2") == [
        "Novembro de 2026",
        "Outubro de 2026",
        "Janeiro de 2026",
        "Dezembro de 2025",
    ]


def test_os_meses_estao_em_ordem_mesmo_num_modelo_fora_dela() -> None:
    elementos = _ler(_item(1, _DEZEMBRO), _item(2), _item(3, _OUTUBRO), _item(4))
    assert [e.atributos["id"] for e in com_classe(elementos, "dobra")] == [
        "m2026-11",
        "m2026-10",
        "m2025-12",
    ]


def test_so_o_primeiro_mes_comeca_aberto() -> None:
    blocos = com_classe(_ler(_item(1), _item(2, _OUTUBRO), _item(3, _DEZEMBRO)), "dobra")
    assert ["open" in e.atributos for e in blocos] == [True, False, False]


def test_cada_item_fica_no_mes_dele() -> None:
    novembro, outubro = _meses(
        _ler(_item(1), _de_fora(1), _item(2, _OUTUBRO), _de_fora(2, _OUTUBRO))
    )
    codigos = [[e.texto for e in com_classe(mes, "codigo")] for mes in (novembro, outubro)]
    assert codigos == [
        ["CVE-2026-20001", "CVE-2026-30001"],
        ["CVE-2026-20002", "CVE-2026-30002"],
    ]


@pytest.mark.parametrize(
    ("idioma", "textos"),
    [
        (
            Idioma.PT,
            [
                "2 de quem programa, de 3 no catálogo",
                "{n} no que você usa, de 3 no catálogo",
                "2 de 3",
                "{n} de 3",
            ],
        ),
        (
            Idioma.EN,
            [
                "2 for developers, of 3 in the catalog",
                "{n} in what you use, of 3 in the catalog",
                "2 of 3",
                "{n} of 3",
            ],
        ),
    ],
)
def test_as_quantidades_de_um_mes(idioma: Idioma, textos: list[str]) -> None:
    """O item do outro mês não conta."""
    elementos = _ler(_item(1), _item(2), _de_fora(1), _item(3, _OUTUBRO), idioma=idioma)
    mes = _meses(elementos)[0]
    largo, celular = _com_atributo(mes, "data-quantidade")
    assert [
        largo.texto,
        largo.atributos["data-marcadas"],
        celular.texto,
        celular.atributos["data-marcadas"],
    ] == textos
    assert largo.classes == {"so-no-largo"}
    assert celular.classes == {"so-no-celular"}
    assert all("quantidade" in e.em_volta[-1].classes for e in (largo, celular))


@pytest.mark.parametrize(
    ("falhas", "traco"),
    [
        (0, "M0 22L54 22"),
        (1, "M0 22L17 22L23 18.9L31 25.1L37 22L54 22"),
        (14, "M0 22L17 22L23 4.6L31 39.4L37 22L54 22"),
        (16, "M0 22L17 22L23 2.4L31 41.6L37 22L54 22"),
        (17, "M0 22L17 22L23 2L31 42L37 22L54 22"),
        (40, "M0 22L17 22L23 2L31 42L37 22L54 22"),
    ],
)
def test_o_tremor_cresce_com_as_que_atingem_ate_o_que_cabe(falhas: int, traco: str) -> None:
    elementos = _ler(_de_fora(1), _de_fora(2), *(_item(n) for n in range(falhas)))
    assert next(e.atributos["d"] for e in elementos if e.marca == "path") == traco


# ---------------------------------------------------------------------------
# Falhas
# ---------------------------------------------------------------------------


def _celulas(*itens: object, idioma: Idioma = Idioma.PT) -> list[str]:
    """
    Lê o que está na linha da primeira falha.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.

    Returns:
        list[str]: O texto da ligação e de cada célula, na ordem.
    """
    elementos = _ler(*itens, idioma=idioma)
    linha = next(e for e in elementos if e.marca == "li")
    return [e.texto for e in dentro(elementos, linha) if e.em_volta[-1] is linha]


def test_uma_falha_em_portugues() -> None:
    elementos = _ler(_item(1))
    [linha] = [e for e in elementos if e.marca == "li"]
    assert linha.atributos == {"data-tec": "js"}
    [ligacao] = [e for e in dentro(elementos, linha) if e.marca == "a"]
    assert ligacao.atributos["href"] == "/falhas/CVE-2026-20001/"
    assert [e.texto for e in dentro(elementos, ligacao)] == ["Exemplo Servidor", "CVE-2026-20001"]
    assert _celulas(_item(1)) == [
        "Exemplo ServidorCVE-2026-20001",
        "27/11, JavaScript",
        "Exemplo pt",
        "Atualizar",
    ]


def test_uma_falha_em_ingles() -> None:
    elementos = _ler(_item(1), idioma=Idioma.EN)
    [ligacao] = [e for e in elementos if e.marca == "a" and "li" in e.dentro_de]
    assert ligacao.atributos["href"] == "/en/flaws/CVE-2026-20001/"
    assert _celulas(_item(1), idioma=Idioma.EN) == [
        "Exemplo ServidorCVE-2026-20001",
        "Nov 27, JavaScript",
        "Exemplo en",
        "Update",
    ]


def test_so_o_tipo_principal_aparece() -> None:
    assert _celulas(_item(1, tipos=["outro", "exemplo"]))[2] == "Outro pt"


def test_sem_tipo_a_celula_fica_vazia_e_a_acao_nao_muda_de_coluna() -> None:
    assert _celulas(_item(1, tipos=[]))[2:] == ["", "Atualizar"]


def test_a_falha_de_duas_tecnologias() -> None:
    item = _item(1, tecnologias=["js", "php"])
    [linha] = [e for e in _ler(item) if e.marca == "li"]
    assert linha.atributos == {"data-tec": "js php"}
    assert _celulas(item)[1] == "27/11, JavaScript, PHP e CMS"


@pytest.mark.parametrize(
    ("campos", "texto", "classes"),
    [
        ({}, "Atualizar", {"acao", "sinal"}),
        (_CONTER, "Conter: versão maliciosa", {"acao", "sinal"}),
        (
            {
                "acao": "sem-correcao",
                "pacotes": [
                    {
                        "ecossistema": "npm",
                        "nome": "exemplo",
                        "faixas": [{"versoes": "< 1", "corrigida": None}],
                    }
                ],
            },
            "Sem correção registrada",
            {"acao", "sinal"},
        ),
        (_AVISO, "Conferir o aviso", {"acao"}),
    ],
)
def test_a_acao_curta_e_a_cor_dela(campos: dict[str, Any], texto: str, classes: set[str]) -> None:
    [acao] = com_classe(_ler(_item(1, **campos)), "acao")
    assert acao.texto == texto
    assert acao.classes == classes


def test_as_falhas_seguem_a_ordem_do_modelo() -> None:
    elementos = _ler(_item(2), _item(1), _item(3, "2026-11-20"))
    assert [e.texto for e in com_classe(elementos, "codigo")] == [
        "CVE-2026-20002",
        "CVE-2026-20001",
        "CVE-2026-20003",
    ]


@pytest.mark.parametrize(
    ("idioma", "titulo", "marcadas"),
    [
        (Idioma.PT, "Atingem quem programa: 2", "No que você usa: {n}"),
        (Idioma.EN, "Affecting developers: 2", "In what you use: {n}"),
    ],
)
def test_o_titulo_das_falhas(idioma: Idioma, titulo: str, marcadas: str) -> None:
    [elemento] = _com_atributo(_ler(_item(1), _item(2), _de_fora(1), idioma=idioma), "data-atingem")
    assert (elemento.marca, elemento.texto) == ("h3", titulo)
    assert elemento.atributos["data-marcadas"] == marcadas


@pytest.mark.parametrize(
    ("idioma", "texto"),
    [
        (Idioma.PT, "Nenhuma falha no que você marcou."),
        (Idioma.EN, "No flaws in what you picked."),
    ],
)
def test_o_mes_com_falha_traz_escondido_o_estado_vazio_da_escolha(
    idioma: Idioma, texto: str
) -> None:
    mes = _meses(_ler(_item(1), idioma=idioma))[0]
    [vazia] = [e for e in mes if e.marca == "p"]
    assert vazia.texto == texto
    assert vazia.atributos.keys() == {"data-vazia", "hidden"}


@pytest.mark.parametrize(
    ("idioma", "texto"),
    [
        (Idioma.PT, "Nenhuma falha de tecnologias de quem programa."),
        (Idioma.EN, "No flaws in technologies developers use."),
    ],
)
def test_o_mes_so_com_os_que_nao_atingem(idioma: Idioma, texto: str) -> None:
    mes = _meses(_ler(_de_fora(1), idioma=idioma))[0]
    [vazia] = [e for e in mes if e.marca == "p"]
    assert (vazia.texto, vazia.atributos) == (texto, {})
    assert com_classe(mes, "falhas") == []
    assert len(com_classe(mes, "demais")) == 1


# ---------------------------------------------------------------------------
# Demais itens
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idioma", "titulo", "cabecas", "data"),
    [
        (
            Idioma.PT,
            "Demais itens do catálogo em novembro de 2026: 1",
            ["CVE", "ProdutoProduto, fabricante e entrada", "Fabricante", "Entrou em"],
            "27/11",
        ),
        (
            Idioma.EN,
            "Other catalog items in November 2026: 1",
            ["CVE", "ProductProduct, vendor and date added", "Vendor", "Added on"],
            "Nov 27",
        ),
    ],
)
def test_a_tabela_dos_demais(idioma: Idioma, titulo: str, cabecas: list[str], data: str) -> None:
    mes = _meses(_ler(_item(1), _de_fora(1), idioma=idioma))[0]
    assert _textos(mes, "h3")[1] == titulo
    [tabela] = com_classe(mes, "demais")
    assert tabela.atributos["aria-label"] == titulo
    de_dentro = dentro(mes, tabela)
    assert _textos(de_dentro, "th") == cabecas
    assert {e.atributos["scope"] for e in de_dentro if e.marca == "th"} == {"col"}
    assert _textos(de_dentro, "td") == [
        "CVE-2026-30001",
        f"ServidorExemplo, {data}",
        "Exemplo",
        data,
    ]
    [ligacao] = [e for e in de_dentro if e.marca == "a"]
    assert ligacao.atributos["href"] == "https://nvd.nist.gov/vuln/detail/CVE-2026-30001"


def test_no_celular_o_fabricante_e_a_data_ficam_sob_o_produto() -> None:
    """Cada um aparece uma vez em cada largura: o que some numa está à vista na outra."""
    mes = _meses(_ler(_de_fora(1, fabricante="Fabrica")))[0]
    tabela = [e for e in mes if "table" in e.dentro_de]
    assert [e.texto for e in com_classe(tabela, "so-no-celular")] == [
        "Produto, fabricante e entrada",
        "Fabrica, 27/11",
    ]
    assert [(e.marca, e.texto) for e in com_classe(tabela, "so-no-largo")] == [
        ("span", "Produto"),
        ("th", "Fabricante"),
        ("th", "Entrou em"),
        ("td", "Fabrica"),
        ("td", "27/11"),
    ]
    assert len([e for e in tabela if e.marca == "br"]) == 1


def test_os_demais_nao_tem_pagina_nem_tecnologia() -> None:
    mes = _meses(_ler(_item(1), _de_fora(1), _de_fora(2)))[0]
    linhas = [e for e in mes if e.marca == "tr" and "tbody" in e.dentro_de]
    assert [e.atributos for e in linhas] == [{}, {}]
    ligacoes = [e.atributos["href"] or "" for e in mes if e.marca == "a"]
    assert [a for a in ligacoes if a.startswith("/")] == ["/falhas/CVE-2026-20001/"]


def test_o_mes_sem_os_demais_nao_tem_tabela() -> None:
    novembro, outubro = _meses(_ler(_item(1), _item(2, _OUTUBRO), _de_fora(1, _OUTUBRO)))
    assert com_classe(novembro, "demais") == []
    assert _textos(novembro, "h3") == ["Atingem quem programa: 1"]
    # Controle: o outro mês tem.
    assert len(com_classe(outubro, "demais")) == 1


# ---------------------------------------------------------------------------
# Escolha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idioma", "textos", "mudar", "inicial"),
    [
        (
            Idioma.PT,
            [
                ("Mostrando {n} de 2.", "Mostrando todas as 2."),
                (
                    "Só o que você usa: {tecnologias}. As tabelas do catálogo não mudam.",
                    "A sua escolha continua guardada neste navegador.",
                ),
                ("Ver todas", "Só o que eu uso"),
            ],
            "Mudar a escolha",
            "/",
        ),
        (
            Idioma.EN,
            [
                ("Showing {n} of 2.", "Showing all 2."),
                (
                    "Only what you use: {tecnologias}. The catalog tables do not change.",
                    "Your choice is still kept in this browser.",
                ),
                ("See all", "Only what I use"),
            ],
            "Change your choice",
            "/en/",
        ),
    ],
)
def test_a_faixa_traz_os_textos_que_o_script_poe(
    idioma: Idioma, textos: list[tuple[str, str]], mudar: str, inicial: str
) -> None:
    elementos = _ler(_item(1), _item(2, _OUTUBRO), _de_fora(1), idioma=idioma)
    [faixa] = com_classe(elementos, "faixa")
    de_dentro = dentro(elementos, faixa)
    partes = [
        _com_atributo(de_dentro, nome)[0] for nome in ("data-estado", "data-apoio", "data-trocar")
    ]
    assert [(e.atributos["data-marcadas"], e.atributos["data-todas"]) for e in partes] == textos
    # Só o botão tem nome antes do script: um botão sem nome não pode existir.
    assert [e.texto for e in partes] == ["", "", textos[2][0]]
    assert [e.atributos.get("aria-live") for e in de_dentro if e.marca == "p"] == ["polite"]
    [ligacao] = [e for e in de_dentro if e.marca == "a"]
    assert (ligacao.texto, ligacao.atributos["href"]) == (mudar, inicial)


def test_a_faixa_da_o_nome_de_cada_tecnologia_na_ordem_do_registro() -> None:
    [faixa] = com_classe(_ler(_item(1)), "faixa")
    nomes = json.loads(faixa.atributos["data-nomes"] or "")
    assert list(nomes.items()) == [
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


def test_o_unico_botao_esta_na_faixa() -> None:
    """Sem escolha, e portanto sem script, a folha de estilo esconde a faixa."""
    elementos = _ler(_item(1), _de_fora(1))
    [botao] = [e for e in elementos if e.marca == "button"]
    assert botao.atributos["type"] == "button"
    assert "faixa" in {classe for e in botao.em_volta for classe in e.classes}


@pytest.mark.parametrize(
    ("itens", "tracos"),
    [
        ([_de_fora(1)], ["M0 22L54 22"]),
        (
            [_item(1), _item(2), _item(3, _OUTUBRO), _de_fora(1), _de_fora(2), _de_fora(3)],
            [
                "M0 22L54 22",
                "M0 22L17 22L23 18.9L31 25.1L37 22L54 22",
                "M0 22L17 22L23 17.8L31 26.2L37 22L54 22",
            ],
        ),
    ],
)
def test_os_tracos_vao_de_nenhuma_ate_o_maior_mes(
    itens: list[dict[str, object]], tracos: list[str]
) -> None:
    [lista] = com_classe(_ler(*itens), "dobras")
    assert (lista.atributos["data-tracos"] or "").split("|") == tracos
