"""
Testes da página inicial: a frase da semana, o registro, a lista e o que o script vai usar.

Cada ausência ("não há ligação para as anteriores") tem ao lado a página em que a mesma coisa
existe. Isolamento: modelos montados à mão e os textos versionados da interface; a semana de
referência é a de 23 a 29 de novembro de 2026, e nada lê o relógio.
"""

from typing import Any

import pytest

from falhaviva.modelo import Modelo
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial, semanas_da_inicial
from falhaviva.paginas.moldura import Folha, emoldurar
from tests.construtores import (
    faixa_do_modelo,
    item_do_modelo,
    item_que_nao_atinge,
    pacote_do_modelo,
    textos_do_verbete,
    verbete,
)
from tests.paginas import SITE, SO_PORTUGUES, Elemento, com_classe, dentro, ler, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A semana de referência, as vizinhas e a primeira das 26.
_NA_SEMANA = "2026-11-27"
_UMA_ANTES = "2026-11-18"
_DUAS_ANTES = "2026-11-09"
_TRES_ANTES = "2026-11-08"
_PRIMEIRA = "2026-06-01"
_ANTES_DA_PRIMEIRA = "2026-05-31"


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _item(numero: int, entrada: str = _NA_SEMANA, **campos: object) -> dict[str, object]:
    """
    Monta um item que atinge quem programa.

    Args:
        numero (int): O fim da CVE.
        entrada (str, optional): A data de entrada. Padrão: a semana de referência.
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O item.
    """
    return item_do_modelo(**({"cve": f"CVE-2026-{20000 + numero}", "entrada": entrada} | campos))


def _de_fora(numero: int, entrada: str = _NA_SEMANA) -> dict[str, object]:
    """
    Monta um item que não atinge quem programa.

    Args:
        numero (int): O fim da CVE.
        entrada (str, optional): A data de entrada. Padrão: a semana de referência.

    Returns:
        dict[str, object]: O item.
    """
    return item_que_nao_atinge(cve=f"CVE-2026-{30000 + numero}", entrada=entrada)


def _folha(modelo: Modelo, idioma: Idioma = Idioma.PT) -> Folha:
    """
    Monta a inicial no site dos dois idiomas.

    Args:
        modelo (Modelo): O modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.

    Returns:
        Folha: A página.
    """
    return montar_inicial(modelo, SITE, idioma)


def _ler(*itens: object, idioma: Idioma = Idioma.PT, **campos: object) -> list[Elemento]:
    """
    Monta a inicial de um modelo e lê os elementos dela.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        list[Elemento]: Os elementos do ``<main>``, na ordem.
    """
    return ler(_folha(montar_modelo(*itens, **campos), idioma).conteudo)


def _frase(*itens: object, idioma: Idioma = Idioma.PT) -> str:
    """
    Lê a frase da semana.

    Args:
        *itens (object): Os itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.

    Returns:
        str: A frase.
    """
    elementos = _ler(*itens, idioma=idioma)
    [abertura] = com_classe(elementos, "abertura")
    [paragrafo] = [e for e in dentro(elementos, abertura) if e.marca == "p"]
    return paragrafo.texto


def _artigos(elementos: list[Elemento]) -> list[str]:
    """
    Lê as CVEs da lista.

    Args:
        elementos (list[Elemento]): Os elementos da página.

    Returns:
        list[str]: As CVEs, na ordem.
    """
    return [e.texto for e in com_classe(elementos, "codigo") if "article" in e.dentro_de]


# ---------------------------------------------------------------------------
# Folha
# ---------------------------------------------------------------------------


def test_a_folha_em_portugues() -> None:
    folha = _folha(montar_modelo())
    assert folha.idioma is Idioma.PT
    assert folha.titulo == "FalhaViva: painel de vulnerabilidades (CVEs) exploradas"
    assert folha.descricao == (
        "Painel das vulnerabilidades (CVEs) que já estão sendo exploradas e atingem quem programa: "
        "o que entrou na semana e o que fazer em cada uma."
    )
    assert folha.caminhos == {Idioma.PT: "/", Idioma.EN: "/en/"}
    assert folha.item_do_menu is None
    assert folha.com_painel
    assert folha.indexar


def test_a_folha_em_ingles() -> None:
    folha = _folha(montar_modelo(), Idioma.EN)
    assert folha.idioma is Idioma.EN
    assert folha.titulo == "FalhaViva: exploited vulnerabilities (CVEs) dashboard"
    assert folha.descricao.startswith("Dashboard of the vulnerabilities (CVEs) already being ")


def test_com_um_idioma_so_a_folha_nao_cita_o_outro() -> None:
    folha = montar_inicial(montar_modelo(), SO_PORTUGUES, Idioma.PT)
    assert folha.caminhos == {Idioma.PT: "/"}
    assert "/en/" not in str(emoldurar(SO_PORTUGUES, folha))
    # Controle: com os dois, a mesma página leva à outra.
    assert 'href="/en/"' in str(emoldurar(SITE, _folha(montar_modelo())))


def test_recusa_o_idioma_a_que_falta_um_verbete() -> None:
    modelo = montar_modelo(glossario=[verbete()])
    with pytest.raises(ValueError, match=r"^exemplo: não tem texto em en$"):
        _folha(modelo, Idioma.EN)
    # Controle: em português, o mesmo modelo tem tudo.
    assert "exemplo de falha" in str(_folha(modelo).conteudo)


def test_os_titulos_nao_pulam_nivel() -> None:
    elementos = _ler(_item(1), _item(2, _DUAS_ANTES))
    titulos = [e.marca for e in elementos if e.marca in {"h1", "h2", "h3", "h4", "h5", "h6"}]
    assert titulos == ["h1", "h2", "h2", "h3", "h4", "h3", "h3", "h4"]
    assert elementos[0].marca == "main"
    assert [e.marca for e in elementos].count("main") == 1


def test_o_produto_da_fonte_e_escapado() -> None:
    hostil = '<script>alert("x")</script>'
    pagina = str(
        _folha(montar_modelo(_item(1, produto=hostil, descricao=hostil, resumo={}))).conteudo
    )
    escapado = "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    # No nome e na descrição, e em nenhum lugar como marcação.
    assert pagina.count(escapado) == 2
    assert "<script" not in pagina


# ---------------------------------------------------------------------------
# Semanas e frase
# ---------------------------------------------------------------------------


def test_as_tres_semanas_da_inicial() -> None:
    inicios = [semana.inicio.isoformat() for semana in semanas_da_inicial(montar_modelo())]
    assert inicios == ["2026-11-23", "2026-11-16", "2026-11-09"]


def test_a_semana_de_referencia_e_a_da_publicacao_quando_ela_e_mais_tardia() -> None:
    catalogo = {"versao": "2026.11.30", "publicado_em": "2026-11-30T18:03:12.573Z"}
    modelo = montar_modelo(_item(1), catalogo=catalogo)
    assert semanas_da_inicial(modelo)[0].inicio.isoformat() == "2026-11-30"


def test_a_semana_de_referencia_e_a_da_entrada_mais_tardia_que_a_publicacao() -> None:
    """Também quando a entrada é de um item que não atinge quem programa."""
    modelo = montar_modelo(_item(1), _de_fora(1, "2026-12-01"))
    assert semanas_da_inicial(modelo)[0].inicio.isoformat() == "2026-11-30"


# O começo da frase em todos os casos.
_SEMANA = "Na semana de 23 a 29 de novembro, "


@pytest.mark.parametrize(
    ("atingem", "de_fora", "frase"),
    [
        (0, 0, "nenhuma falha entrou no catálogo de\xa0exploradas."),
        (
            1,
            0,
            "1 falha entrou no catálogo de exploradas. Ela é de tecnologia de quem\xa0programa.",
        ),
        (
            0,
            1,
            "1 falha entrou no catálogo de exploradas. Ela não é de tecnologia de"
            " quem\xa0programa.",
        ),
        (
            0,
            2,
            "2 falhas entraram no catálogo de exploradas. "
            "Destas, nenhuma é de tecnologia de quem\xa0programa.",
        ),
        (
            1,
            1,
            "2 falhas entraram no catálogo de exploradas. "
            "Destas, 1 é de tecnologia de quem\xa0programa.",
        ),
        (
            2,
            1,
            "3 falhas entraram no catálogo de exploradas. "
            "Destas, 2 são de tecnologias de quem\xa0programa.",
        ),
    ],
)
def test_a_frase_da_semana(atingem: int, de_fora: int, frase: str) -> None:
    da_semana = [_item(n) for n in range(atingem)] + [_de_fora(n) for n in range(de_fora)]
    # As vizinhas da semana não contam; o catálogo é publicado nela.
    vizinhas = [_item(8, "2026-11-22"), _de_fora(9, "2026-11-22")]
    assert _frase(*da_semana, *vizinhas) == _SEMANA + frase


def test_a_frase_da_semana_em_ingles() -> None:
    assert _frase(_item(1), _item(2), _de_fora(1), idioma=Idioma.EN) == (
        "In the week of November 23 to 29, 3 flaws joined the exploited list. "
        "Of these, 2 are in technologies developers\xa0use."
    )


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


def test_uma_linha_do_registro() -> None:
    """Por inteiro: o que se vê, o texto para o leitor de tela e o botão por cima."""
    pagina = str(_folha(montar_modelo(_item(1), _item(2, _UMA_ANTES))).conteudo)
    frase = "JavaScript: 1 falha na semana de 23 a 29 de novembro, 2 em 26 semanas"
    assert (
        '<div class="linha"><span class="nome" aria-hidden="true">'
        '<span class="caixa so-com-script"><svg aria-hidden="true" width="14" height="14" '
        'viewBox="0 0 14 14"><path d="M2 7.5L5.5 11L12 3"/></svg></span>JavaScript</span>'
        '<svg class="registro" aria-hidden="true" width="100%" height="44" '
        'viewBox="0 0 520 44" preserveAspectRatio="none">'
        '<rect class="semana" x="500" y="0" width="20" height="44"/>'
        '<path class="traco" d="M0 22L483 22L487 17L493 27L497 22'
        'L503 22L507 17L513 27L517 22L520 22"/></svg>'
        '<span class="contagem" aria-hidden="true">1</span>'
        f'<p class="so-para-leitor so-sem-script">{frase}</p>'
        '<button class="so-com-script" type="button" aria-pressed="false" '
        f'aria-label="{frase}" data-tecnologia="js"></button></div>'
    ) in pagina


def test_as_linhas_seguem_a_ordem_do_desenho() -> None:
    elementos = _ler(_item(1))
    codigos = [
        e.atributos["data-tecnologia"] for e in elementos if "data-tecnologia" in e.atributos
    ]
    assert codigos == ["php", "python", "js", "java", "dotnet", "ci", "linux", "dados"]


def test_a_linha_de_outras_so_aparece_com_item() -> None:
    nomes = [e.texto for e in com_classe(_ler(_item(1, tecnologias=["outras"])), "nome")]
    assert len(nomes) == 9
    assert nomes[-1] == "Outras linguagens"


def test_a_escala_e_a_mesma_em_todas_as_linhas() -> None:
    """Cinco numa semana de PHP diminuem o tremor de uma falha de JavaScript."""
    php = [_item(n, _UMA_ANTES, tecnologias=["php"]) for n in range(5)]
    assert "L507 18L513 26" in str(_folha(montar_modelo(_item(9), *php)).conteudo)
    # Controle: sem elas, a mesma falha tem o tremor da escala mínima.
    assert "L507 17L513 27" in str(_folha(montar_modelo(_item(9))).conteudo)


def test_o_cabecalho_do_registro() -> None:
    elementos = _ler(_item(1))
    [tambor] = com_classe(elementos, "tambor")
    assert tambor.atributos["aria-label"] == "Registro de 26 semanas"
    [titulo] = [e for e in dentro(elementos, tambor) if e.marca == "h2"]
    assert [(e.texto, sorted(e.classes)) for e in dentro(elementos, titulo)] == [
        ("Marque o que você usa", ["so-com-script"]),
        ("Registro de 26 semanas", ["so-sem-script"]),
    ]
    [eixo] = com_classe(elementos, "eixo")
    assert eixo.atributos["aria-hidden"] == "true"
    assert [e.texto for e in dentro(elementos, eixo) if e.marca == "span"] == ["", "sem."]
    meses = [e.texto for e in dentro(elementos, eixo) if e.marca == "text"]
    assert meses == ["jun", "jul", "ago", "set", "out", "nov"]


@pytest.mark.parametrize(
    ("idioma", "linha"),
    [(Idioma.PT, "Conferido em 30 de novembro"), (Idioma.EN, "Checked on November 30")],
)
def test_o_registro_diz_o_dia_da_coleta_sem_o_ano(idioma: Idioma, linha: str) -> None:
    """A versão dos dados, que no site de teste é de 27 de novembro, fica no rodapé."""
    elementos = _ler(_item(1), idioma=idioma)
    [tambor] = com_classe(elementos, "tambor")
    data, *_ = [e.texto for e in dentro(elementos, tambor) if e.marca == "p"]
    assert data == linha


def _nota(elementos: list[Elemento]) -> str:
    """
    Lê a nota do registro, que é o último parágrafo dele.

    Args:
        elementos (list[Elemento]): Os elementos da página.

    Returns:
        str: O texto.
    """
    [tambor] = com_classe(elementos, "tambor")
    return [e.texto for e in dentro(elementos, tambor) if e.marca == "p"][-1]


# A parte da nota que não depende da cobertura.
_NOTA = (
    "Cada tremor é uma semana com falha explorada; a altura é a quantidade. "
    "A faixa clara é a semana de 23 a 29 de\xa0novembro."
)


def test_a_nota_do_registro() -> None:
    assert _nota(_ler(_item(1))) == f"{_NOTA} A sua escolha fica só neste\xa0navegador."


def test_a_nota_diz_desde_quando_ha_dados() -> None:
    assert _nota(_ler(_item(1), cobertura_desde="2026-07-01")) == (
        f"{_NOTA} Sem dados antes de 1º de julho de 2026. A sua escolha fica só neste\xa0navegador."
    )
    em_ingles = _ler(_item(1), cobertura_desde="2026-07-01", idioma=Idioma.EN)
    assert " No data before July 1, 2026. Your choice" in _nota(em_ingles)


# ---------------------------------------------------------------------------
# Sem script
# ---------------------------------------------------------------------------


def test_sem_script_nenhum_controle_aparece() -> None:
    botoes = [e for e in _ler(_item(1)) if e.marca == "button"]
    # Controle: uma linha por tecnologia e "Limpar".
    assert len(botoes) == 9
    assert [b for b in botoes if "so-com-script" not in b.classes] == []
    assert [b.texto for b in botoes if "data-limpar" in b.atributos] == ["Limpar"]


@pytest.mark.parametrize(
    "texto",
    [
        "Marque o que você usa",
        "Marque o que você usa para ver só o que\xa0interessa.",
        " A sua escolha fica só neste\xa0navegador.",
    ],
)
def test_sem_script_nada_fala_da_escolha(texto: str) -> None:
    [elemento] = [e for e in _ler(_item(1)) if e.texto == texto]
    assert "so-com-script" in elemento.classes


def test_sem_script_a_lista_mostra_tudo() -> None:
    elementos = _ler(_item(1), _item(2, _UMA_ANTES, tecnologias=["php"]))
    assert _artigos(elementos) == ["CVE-2026-20001", "CVE-2026-20002"]
    artigos = [e for e in elementos if e.marca == "article"]
    assert [a.atributos for a in artigos] == [{"data-tec": "js"}, {"data-tec": "php"}]


def test_nada_inline() -> None:
    elementos = _ler(_item(1), _item(2, _DUAS_ANTES))
    atributos = {nome for e in elementos for nome in e.atributos}
    assert "data-tec" in atributos
    assert [a for a in atributos if a == "style" or a.startswith("on")] == []
    assert [e for e in elementos if e.marca in {"script", "style"}] == []


# ---------------------------------------------------------------------------
# Contagem da semana
# ---------------------------------------------------------------------------


def _resposta(*itens: object) -> Elemento:
    """
    Lê a contagem da semana.

    Args:
        *itens (object): Os itens do modelo.

    Returns:
        Elemento: O título da lista.
    """
    [resposta] = com_classe(_ler(*itens), "destaque")
    return resposta


@pytest.mark.parametrize(
    ("quantas", "texto"),
    [
        (0, "Nenhuma falha nova na semana de 23 a 29 de novembro em todas as\xa0tecnologias"),
        (1, "1 falha nova na semana de 23 a 29 de novembro em todas as\xa0tecnologias"),
        (2, "2 falhas novas na semana de 23 a 29 de novembro em todas as\xa0tecnologias"),
    ],
)
def test_a_contagem_da_semana_so_tem_as_que_atingem(quantas: int, texto: str) -> None:
    itens = [_item(n) for n in range(quantas)]
    assert _resposta(*itens, _de_fora(1), _item(9, "2026-11-22")).texto == texto


def test_a_contagem_traz_os_textos_de_quando_ha_escolha() -> None:
    assert _resposta(_item(1)).atributos == {
        "class": "destaque",
        "aria-live": "polite",
        "data-resposta": None,
        "data-um": "{n} falha nova na semana de 23 a 29 de novembro no que você usa",
        "data-varios": "{n} falhas novas na semana de 23 a 29 de novembro no que você usa",
        "data-nenhuma": "Nenhuma falha nova na semana de 23 a 29 de novembro no que você usa",
    }


def test_o_apoio_da_contagem_traz_os_textos_de_quando_ha_escolha() -> None:
    [apoio] = com_classe(_ler(_item(1), idioma=Idioma.EN), "apoio")
    assert apoio.texto == "Pick what you use to see only what matters to\xa0you."
    assert apoio.atributos == {
        "class": "apoio so-com-script",
        "data-apoio": None,
        "data-um": "{tecnologias}: {n} flaw in the last 26 weeks.",
        "data-varios": "{tecnologias}: {n} flaws in the last 26 weeks.",
    }


def test_a_lista_diz_que_nao_verifica_a_versao_instalada() -> None:
    [confira] = com_classe(_ler(_item(1)), "confira")
    assert confira.texto == (
        "O FalhaViva não verifica a versão que você instalou: "
        "confira sempre o aviso do\xa0fabricante."
    )


def _contagens(*itens: object) -> str | None:
    """
    Lê as contagens que o script soma.

    Args:
        *itens (object): Os itens do modelo.

    Returns:
        str | None: O atributo.
    """
    [lista] = com_classe(_ler(*itens), "lista")
    assert lista.atributos["id"] == "semana"
    assert lista.atributos["aria-label"] == "Falhas no que você usa"
    return lista.atributos["data-contagens"]


@pytest.mark.parametrize(
    ("entrada", "contagens"),
    [
        (_NA_SEMANA, "js:2:2:0"),
        ("2026-11-23", "js:2:2:0"),
        ("2026-11-22", "js:1:2:0"),
        (_DUAS_ANTES, "js:1:2:0"),
        (_TRES_ANTES, "js:1:2:1"),
        (_PRIMEIRA, "js:1:2:1"),
        (_ANTES_DA_PRIMEIRA, "js:1:1:1"),
    ],
)
def test_as_contagens_de_cada_data(entrada: str, contagens: str) -> None:
    """Da semana, das 26 semanas e das anteriores à lista; a outra falha é a da semana."""
    assert _contagens(_item(1), _item(2, entrada)) == contagens


def test_as_contagens_sao_por_conjunto_de_tecnologias() -> None:
    """A falha de duas tecnologias é contada uma vez, qualquer que seja a ordem delas."""
    assert (
        _contagens(
            _item(1, tecnologias=["php", "js"]),
            _item(2, _UMA_ANTES, tecnologias=["php", "js"]),
            _item(3, tecnologias=["php"]),
            _item(4, tecnologias=["js"]),
            _de_fora(1),
        )
        == "js:1:1:0 js+php:1:2:0 php:1:1:0"
    )


# ---------------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------------


def test_uma_falha_da_lista() -> None:
    pagina = str(_folha(montar_modelo(_item(1, tipos=["outro", "exemplo"]))).conteudo)
    assert (
        '<article data-tec="js"><div>'
        '<h4><a href="/falhas/CVE-2026-20001/">Exemplo Servidor</a></h4>'
        '<p class="dados"><span class="codigo">CVE-2026-20001</span><br>'
        "JavaScript, entrou em 27/11</p></div>"
        '<div><p class="resumo" lang="pt-BR">O servidor de exemplo tem uma\xa0falha.</p>'
        '<p class="do-tipo">Tipo: <a href="/glossario/#outro">outro pt</a></p></div>'
        '<p class="acao sinal">Atualize exemplo para a 1.2.3 ou mais\xa0nova</p></article>'
    ) in pagina
    # Só o tipo principal: o outro tem lugar na página da falha.
    assert "exemplo pt" not in pagina


def test_uma_falha_da_lista_em_ingles() -> None:
    pagina = str(_folha(montar_modelo(_item(1)), Idioma.EN).conteudo)
    assert (
        '<h4><a href="/en/flaws/CVE-2026-20001/">Exemplo Servidor</a></h4>'
        '<p class="dados"><span class="codigo">CVE-2026-20001</span><br>'
        "JavaScript, added on Nov 27</p></div>"
        '<div><p class="resumo" lang="en">Exemplo Servidor contains a\xa0vulnerability.</p>'
        '<p class="do-tipo">Type: <a href="/en/glossary/#exemplo">exemplo en</a></p></div>'
        '<p class="acao sinal">Update exemplo to 1.2.3 or\xa0newer</p></article>'
    ) in pagina


def test_a_falha_sem_resumo_mostra_a_descricao_marcada_como_ingles() -> None:
    com, sem = com_classe(_ler(_item(1), _item(2, resumo={})), "resumo")
    assert (com.texto, com.atributos["lang"]) == (
        "O servidor de exemplo tem uma\xa0falha.",
        "pt-BR",
    )
    assert (sem.texto, sem.atributos["lang"]) == (
        "Exemplo Servidor contains a\xa0vulnerability.",
        "en",
    )


def test_a_falha_sem_tipo_nao_tem_a_linha_do_tipo() -> None:
    elementos = _ler(_item(1), _item(2, tipos=[]))
    assert _artigos(elementos) == ["CVE-2026-20001", "CVE-2026-20002"]
    assert [e.texto for e in com_classe(elementos, "do-tipo")] == ["Tipo: exemplo pt"]


def test_a_falha_de_duas_tecnologias() -> None:
    elementos = _ler(_item(1, tecnologias=["php", "js"]))
    [artigo] = [e for e in elementos if e.marca == "article"]
    # Separadas por espaço: é o que o seletor do CSS procura.
    assert artigo.atributos["data-tec"] == "php js"
    [dados] = com_classe(elementos, "dados")
    assert dados.texto == "CVE-2026-20001PHP e CMS, JavaScript, entrou em 27/11"


# O pacote que a ação sem-correcao exige.
_SEM_CORRECAO = [pacote_do_modelo(faixas=[faixa_do_modelo(corrigida=None)])]


@pytest.mark.parametrize(
    ("campos", "classes"),
    [
        ({"acao": "atualizar"}, ["acao", "sinal"]),
        ({"acao": "conter"}, ["acao", "sinal"]),
        ({"acao": "sem-correcao", "pacotes": _SEM_CORRECAO}, ["acao"]),
        ({"acao": "aviso", "pacotes": [], "motivos": ["mapa"]}, ["acao"]),
    ],
)
def test_a_cor_da_acao(campos: dict[str, Any], classes: list[str]) -> None:
    [acao] = com_classe(_ler(_item(1, **campos)), "acao")
    assert sorted(acao.classes) == classes


def test_cada_falha_fica_na_semana_dela() -> None:
    elementos = _ler(
        _item(1),
        _de_fora(1),
        _item(2, "2026-11-22"),
        _item(3, "2026-11-16"),
        _item(4, "2026-11-15"),
        _item(5, _DUAS_ANTES),
        _item(6, _TRES_ANTES),
    )
    por_semana = [
        (
            [e.texto for e in dentro(elementos, bloco) if e.marca == "h3"],
            _artigos(dentro(elementos, bloco)),
        )
        for bloco in com_classe(elementos, "da-semana")
    ]
    assert por_semana == [
        (["Semana de 23 a 29 de\xa0novembro"], ["CVE-2026-20001"]),
        (["Semana de 16 a 22 de\xa0novembro"], ["CVE-2026-20002", "CVE-2026-20003"]),
        (["Semana de 9 a 15 de\xa0novembro"], ["CVE-2026-20004", "CVE-2026-20005"]),
    ]


def test_a_semana_sem_falha_diz_que_nao_houve_nenhuma() -> None:
    """A vizinha, com falha, traz escondido o texto de quando nada foi marcado nela."""
    vazias = com_classe(_ler(_item(1), _de_fora(1, _UMA_ANTES)), "vazia")
    nas_marcadas = (
        "Nenhuma falha nova no que você\xa0marcou.",
        {"class": "vazia", "data-vazia": None, "hidden": None},
    )
    nenhuma = ("Nenhuma falha nova de tecnologias de quem\xa0programa.", {"class": "vazia"})
    assert [(e.texto, e.atributos) for e in vazias] == [nas_marcadas, nenhuma, nenhuma]


@pytest.mark.parametrize(("quantas", "texto"), [(1, "Ver a anterior"), (2, "Ver as 2 anteriores")])
def test_a_ligacao_para_as_anteriores(quantas: int, texto: str) -> None:
    antes = [_item(n, _TRES_ANTES) for n in range(quantas)]
    elementos = _ler(_item(9), *antes, _de_fora(1, _TRES_ANTES))
    [anteriores] = com_classe(elementos, "anteriores")
    assert anteriores.atributos == {
        "class": "anteriores",
        "data-anteriores": None,
        "data-um": "Ver a anterior",
        "data-varios": "Ver as {n} anteriores",
    }
    [ligacao] = dentro(elementos, anteriores)
    assert (ligacao.texto, ligacao.atributos["href"]) == (texto, "/falhas/")


def test_sem_falha_anterior_nao_ha_ligacao() -> None:
    """Nem quando o que há de anterior não atinge quem programa."""
    elementos = _ler(_item(1), _item(2, _DUAS_ANTES), _de_fora(1, _TRES_ANTES))
    assert len(_artigos(elementos)) == 2
    assert com_classe(elementos, "anteriores") == []


def test_o_nome_do_tipo_e_o_do_idioma_da_pagina() -> None:
    dos_dois = verbete(en=textos_do_verbete(nome="flaw example"))
    elementos = _ler(_item(1), idioma=Idioma.EN, glossario=[dos_dois])
    assert [e.texto for e in com_classe(elementos, "do-tipo")] == ["Type: flaw example"]
