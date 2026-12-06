"""
Testes da página de uma falha: a ordem das seções, cada ação e o que aparece só em alguns itens.

Cada ausência ("sem tipo, a seção não aparece") tem ao lado a página em que a mesma coisa existe.
Isolamento: modelos montados à mão e os textos versionados da interface; a semana de referência é
a de 23 a 29 de novembro de 2026, e nada lê o relógio.
"""

from dataclasses import replace
from typing import Any

import pytest

from falhaviva.paginas.falha import montar_falha
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.moldura import Folha, emoldurar
from tests.construtores import (
    faixa_do_modelo,
    item_do_modelo,
    item_que_nao_atinge,
    pacote_do_modelo,
    verbete,
)
from tests.paginas import (
    SITE,
    SO_PORTUGUES,
    Elemento,
    com_classe,
    conferir_nova_aba,
    dentro,
    item_da_cve,
    ler,
    montar_modelo,
)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A do item_do_modelo().
_CVE = "CVE-2026-10001"

# O que a ação aviso exige do item.
_AVISO: dict[str, Any] = {"acao": "aviso", "pacotes": [], "motivos": ["mapa"]}

# Uma faixa sem versão corrigida.
_SEM = faixa_do_modelo(corrigida=None)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _folha(
    *vizinhos: object,
    idioma: Idioma = Idioma.PT,
    raiz: dict[str, object] | None = None,
    **campos: object,
) -> Folha:
    """
    Monta a página do ``item_do_modelo()``.

    Args:
        *vizinhos (object): Os outros itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        raiz (dict[str, object] | None, optional): Os campos da raiz a trocar. Padrão: nenhum.
        **campos (object): Os campos do item a trocar.

    Returns:
        Folha: A página.
    """
    modelo = montar_modelo(item_do_modelo(**campos), *vizinhos, **(raiz or {}))
    return montar_falha(item_da_cve(modelo, _CVE), modelo, SITE, idioma)


def _ler(
    *vizinhos: object,
    idioma: Idioma = Idioma.PT,
    raiz: dict[str, object] | None = None,
    **campos: object,
) -> list[Elemento]:
    """
    Monta a página e lê os elementos dela.

    Args:
        *vizinhos (object): Os outros itens do modelo.
        idioma (Idioma, optional): O idioma. Padrão: português.
        raiz (dict[str, object] | None, optional): Os campos da raiz a trocar. Padrão: nenhum.
        **campos (object): Os campos do item a trocar.

    Returns:
        list[Elemento]: Os elementos do ``<main>``, na ordem.
    """
    return ler(_folha(*vizinhos, idioma=idioma, raiz=raiz, **campos).conteudo)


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


def _secao(elementos: list[Elemento], titulo: str) -> list[Elemento]:
    """
    Separa uma seção pelo título.

    Args:
        elementos (list[Elemento]): Os elementos da página.
        titulo (str): O texto do ``<h2>``.

    Returns:
        list[Elemento]: O que está na seção, na ordem.
    """
    [do_titulo] = [e for e in elementos if e.marca == "h2" and e.texto == titulo]
    return dentro(elementos, do_titulo.em_volta[-1])


def _outro(**campos: object) -> dict[str, object]:
    """
    Monta outro item que atinge quem programa.

    Args:
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O item.
    """
    return item_do_modelo(**({"cve": "CVE-2026-10003", "entrada": "2026-09-02"} | campos))


# ---------------------------------------------------------------------------
# Folha
# ---------------------------------------------------------------------------


def test_a_folha_em_portugues() -> None:
    folha = _folha()
    assert folha.idioma is Idioma.PT
    assert folha.titulo == "CVE-2026-10001: Exemplo Servidor | FalhaViva"
    assert folha.descricao == (
        "Exemplo Servidor (CVE-2026-10001): falha que já está sendo explorada. "
        "Atualize exemplo para a 1.2.3 ou mais nova."
    )
    assert folha.caminhos == {
        Idioma.PT: "/falhas/CVE-2026-10001/",
        Idioma.EN: "/en/flaws/CVE-2026-10001/",
    }
    assert folha.item_do_menu is None
    assert not folha.com_painel
    assert folha.indexar


def test_a_folha_em_ingles() -> None:
    folha = _folha(idioma=Idioma.EN)
    assert folha.idioma is Idioma.EN
    assert folha.descricao == (
        "Exemplo Servidor (CVE-2026-10001): a flaw already being exploited. "
        "Update exemplo to 1.2.3 or newer."
    )


def test_com_um_idioma_so_a_folha_nao_cita_o_outro() -> None:
    modelo = montar_modelo()
    folha = montar_falha(modelo.itens[0], modelo, SO_PORTUGUES, Idioma.PT)
    assert folha.caminhos == {Idioma.PT: "/falhas/CVE-2026-10001/"}
    assert "/en/" not in str(emoldurar(SO_PORTUGUES, folha))
    # Controle: com os dois, a mesma página leva à outra.
    assert 'href="/en/flaws/CVE-2026-10001/"' in str(emoldurar(SITE, _folha()))


def test_recusa_o_item_que_nao_atinge() -> None:
    modelo = montar_modelo(item_do_modelo(), item_que_nao_atinge())
    with pytest.raises(ValueError, match=r"^CVE-2026-10002: não tem ação$"):
        montar_falha(item_da_cve(modelo, "CVE-2026-10002"), modelo, SITE, Idioma.PT)


def test_recusa_a_cve_fora_da_forma() -> None:
    modelo = montar_modelo()
    item = replace(modelo.itens[0], cve="../CVE-2026-10001")
    with pytest.raises(ValueError, match=r"^o endereço precisa de um identificador CVE$"):
        montar_falha(item, modelo, SITE, Idioma.PT)


def test_recusa_o_idioma_a_que_falta_um_verbete() -> None:
    raiz: dict[str, object] = {"glossario": [verbete()]}
    with pytest.raises(ValueError, match=r"^exemplo: não tem texto em en$"):
        _folha(raiz=raiz, idioma=Idioma.EN)
    # Controle: em português, o mesmo modelo tem tudo.
    assert "exemplo de\xa0falha" in str(_folha(raiz=raiz).conteudo)


def test_o_texto_da_fonte_e_escapado() -> None:
    hostil = '<script>alert("x")</script>'
    pagina = str(
        _folha(
            produto=hostil,
            descricao=hostil,
            resumo={},
            pacotes=[
                pacote_do_modelo(
                    nome=hostil, faixas=[faixa_do_modelo(versoes=hostil, corrigida=hostil)]
                )
            ],
        ).conteudo
    )
    escapado = "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    # Nome; resumo e descrição; frase da ação (pacote e versão); pacote, faixa e correção.
    assert pagina.count(escapado) == 8
    assert "<script" not in pagina


# ---------------------------------------------------------------------------
# Ordem
# ---------------------------------------------------------------------------


def test_a_ordem_das_secoes() -> None:
    elementos = _ler(_outro())
    ordem = [e.texto for e in elementos if e.marca in {"h1", "h2"}]
    assert ordem == [
        "Exemplo Servidor\xa0CVE-2026-10001",
        "Atualize exemplo para a 1.2.3 ou mais\xa0nova",
        "Versões atingidas",
        "Tipo de falha: exemplo\xa0pt",
        "Fontes",
        "Outras falhas deste produto",
    ]
    # O registro fica entre a entrada e a ação, e a descrição original depois das fontes.
    posicoes = [
        elementos.index(e)
        for e in (
            next(e for e in elementos if e.marca == "h1"),
            com_classe(elementos, "resumo")[0],
            com_classe(elementos, "apoio")[0],
            com_classe(elementos, "tambor")[0],
            com_classe(elementos, "acao")[0],
            com_classe(elementos, "pacote")[0],
            com_classe(elementos, "tipos")[0],
            com_classe(elementos, "ligacoes")[0],
            next(e for e in elementos if e.marca == "details"),
            com_classe(elementos, "ligacoes")[1],
        )
    ]
    assert posicoes == sorted(posicoes)
    assert [e.marca for e in elementos].count("main") == 1


def test_os_titulos_nao_pulam_nivel() -> None:
    elementos = _ler(_outro(), tipos=["exemplo", "outro"])
    titulos = [e.marca for e in elementos if e.marca in {"h1", "h2", "h3", "h4", "h5", "h6"}]
    assert titulos == ["h1", "h2", "h2", "h2", *["h3"] * 6, "h2", "h2"]


def test_nada_inline() -> None:
    elementos = _ler(_outro(), tipos=["exemplo", "outro"])
    atributos = {nome for e in elementos for nome in e.atributos}
    assert "href" in atributos
    assert [a for a in atributos if a == "style" or a.startswith("on")] == []
    assert [e for e in elementos if e.marca in {"script", "style", "button"}] == []


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


def test_a_abertura() -> None:
    assert (
        '<main class="falha"><div class="abertura"><div class="coluna">'
        '<p><a class="alvo" href="/">Semana de 23 a 29 de\xa0novembro</a></p>'
        '<h1 class="titulo">Exemplo Servidor<span class="so-para-leitor">\xa0</span>'
        '<span class="codigo">CVE-2026-10001</span></h1>'
        '<p class="resumo" lang="pt-BR">O servidor de exemplo tem uma\xa0falha.</p>'
        '<p class="apoio">JavaScript. Entrou no catálogo de exploradas em '
        "27 de novembro de\xa02026.</p></div></div>"
    ) in str(_folha().conteudo)


def test_a_abertura_em_ingles() -> None:
    assert (
        '<p><a class="alvo" href="/en/">Week of November 23 to\xa029</a></p>'
        '<h1 class="titulo">Exemplo Servidor<span class="so-para-leitor">\xa0</span>'
        '<span class="codigo">CVE-2026-10001</span></h1>'
        '<p class="resumo" lang="en">Exemplo Servidor contains a\xa0vulnerability.</p>'
        '<p class="apoio">JavaScript. Added to the exploited list on November 27,\xa02026.</p>'
    ) in str(_folha(idioma=Idioma.EN).conteudo)


@pytest.mark.parametrize(
    ("entrada", "idioma", "href"),
    [
        ("2026-11-09", Idioma.PT, "/"),
        ("2026-11-08", Idioma.PT, "/falhas/#m2026-11"),
        # A semana começa em setembro: o mês é o da entrada.
        ("2026-10-01", Idioma.PT, "/falhas/#m2026-10"),
        ("2026-11-09", Idioma.EN, "/en/"),
        ("2026-11-08", Idioma.EN, "/en/flaws/#m2026-11"),
    ],
)
def test_a_semana_leva_a_quem_a_lista(entrada: str, idioma: Idioma, href: str) -> None:
    ligacao = com_classe(_ler(entrada=entrada, idioma=idioma), "alvo")[0]
    assert ligacao.atributos["href"] == href


def test_sem_resumo_aparece_a_descricao_marcada_como_ingles() -> None:
    [resumo] = com_classe(_ler(resumo={}), "resumo")
    assert resumo.texto == "Exemplo Servidor contains a\xa0vulnerability."
    assert resumo.atributos["lang"] == "en"


@pytest.mark.parametrize(
    ("ransomware", "sem_suporte", "alertas"),
    [
        (False, False, []),
        (True, False, ["Usada em campanhas de ransomware, segundo a\xa0CISA."]),
        (False, True, ["Pode estar sem suporte: planeje a\xa0troca."]),
        (
            True,
            True,
            [
                "Usada em campanhas de ransomware, segundo a\xa0CISA.",
                "Pode estar sem suporte: planeje a\xa0troca.",
            ],
        ),
    ],
)
def test_os_alertas(ransomware: bool, sem_suporte: bool, alertas: list[str]) -> None:
    elementos = _ler(ransomware=ransomware, sem_suporte=sem_suporte)
    achados = com_classe(elementos, "alerta")
    assert [e.texto for e in achados] == alertas
    # Junto do resumo, e não em outro lugar da página.
    assert all("abertura" in e.em_volta[1].classes for e in achados)


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


def test_o_registro_termina_na_semana_da_entrada() -> None:
    pagina = str(_folha(_outro(), entrada="2026-11-18").conteudo)
    assert (
        '<section class="tambor" aria-label="Registro de 26 semanas"><div class="coluna">'
        '<p class="contagens">JavaScript: 1 falha na semana de 16 a 22 de novembro, '
        "2 em 26\xa0semanas</p>"
        '<svg class="registro" aria-hidden="true" width="100%" height="72" '
        'viewBox="0 0 520 72" preserveAspectRatio="none">'
        '<rect class="semana" x="500" y="0" width="20" height="72"/>'
        '<path class="traco" d="M0 36L283 36L287 28L293 44L297 36'
        'L503 36L507 28L513 44L517 36L520 36"/>'
        '<path class="tremor" d="M500 36L503 36L507 28L513 44L517 36L520 36"/></svg>'
        '<div class="pontas"><span>Semana de 25 a 31 de maio</span>'
        "<span>16 a 22 de novembro</span></div></div></section>"
    ) in pagina


def test_o_registro_nao_muda_com_o_que_entra_depois() -> None:
    def registro(*vizinhos: object) -> str:
        """
        Separa o registro de uma página.

        Args:
            *vizinhos (object): Os outros itens do modelo.

        Returns:
            str: A seção.
        """
        pagina = str(_folha(*vizinhos, entrada="2026-11-18").conteudo)
        return pagina[pagina.index("<section") : pagina.index("</section>")]

    depois = [_outro(cve=f"CVE-2026-1010{n}", entrada="2026-11-23") for n in range(6)]
    assert registro(*depois) == registro()
    # Controle: uma que entrou antes o muda.
    assert registro(_outro()) != registro()


def test_a_primeira_semana_da_cobertura_diz_desde_quando_ha_dados() -> None:
    [contagens] = com_classe(_ler(entrada="2025-12-01"), "contagens")
    assert contagens.texto == (
        "JavaScript: 1 falha na semana de 1º a 7 de dezembro, 1 em 26 semanas, "
        "sem dados antes de 1º de dezembro de\xa02025"
    )


@pytest.mark.parametrize(("entrada", "sem_dados"), [("2026-05-24", True), ("2026-05-25", False)])
def test_o_trecho_sem_dados_acaba_na_26a_semana(entrada: str, sem_dados: bool) -> None:
    [contagens] = com_classe(_ler(entrada=entrada), "contagens")
    assert contagens.texto.endswith(", sem dados antes de 1º de dezembro de\xa02025") is sem_dados
    assert contagens.texto.startswith("JavaScript: 1 falha na semana de ")


def test_o_item_de_duas_tecnologias_tem_os_dois_registros_na_mesma_escala() -> None:
    php = [
        _outro(cve=f"CVE-2026-1010{n}", entrada="2026-11-16", tecnologias=["php"]) for n in range(8)
    ]
    elementos = _ler(*php, tecnologias=["php", "js"])
    assert [e.texto for e in com_classe(elementos, "contagens")] == [
        "PHP e CMS: 1 falha na semana de 23 a 29 de novembro, 9 em 26\xa0semanas",
        "JavaScript: 1 falha na semana de 23 a 29 de novembro, 1 em 26\xa0semanas",
    ]
    # Uma em oito nos dois: sem o PHP, o tremor do JavaScript seria o de uma em quatro.
    tremores = [e.atributos["d"] for e in com_classe(elementos, "tremor")]
    assert tremores == ["M500 36L503 36L507 32L513 40L517 36L520 36"] * 2


# ---------------------------------------------------------------------------
# Ação
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campos", "classes", "frase", "passos", "apoio"),
    [
        (
            {"acao": "atualizar"},
            ["destaque", "sinal"],
            "Atualize exemplo para a 1.2.3 ou mais\xa0nova",
            [],
            [],
        ),
        (
            {"acao": "conter"},
            ["destaque", "sinal"],
            "Remova a versão maliciosa e troque as credenciais antes de\xa0atualizar",
            [
                "Remova a versão maliciosa dos projetos, das máquinas e da\xa0CI.",
                "Troque as credenciais que estavam ao alcance dela: tokens, chaves e\xa0senhas.",
                "Só então atualize para uma versão da lista\xa0abaixo.",
            ],
            [],
        ),
        (
            {"acao": "sem-correcao", "pacotes": [pacote_do_modelo(faixas=[_SEM])]},
            ["destaque"],
            "Sem correção registrada para exemplo: confira o\xa0aviso",
            [],
            [
                "O GitHub Advisory Database não registra uma versão corrigida deste pacote. "
                "Confira no aviso se o fabricante já publicou\xa0uma."
            ],
        ),
        (
            _AVISO,
            ["destaque"],
            "Veja no aviso se há versão\xa0corrigida",
            [],
            [
                "O GitHub Advisory Database não liga esta falha a um pacote. Procure as versões "
                "corrigidas, se houver, no aviso indicado pela\xa0fonte."
            ],
        ),
    ],
    ids=["atualizar", "conter", "sem-correcao", "aviso"],
)
def test_cada_acao(
    campos: dict[str, Any],
    classes: list[str],
    frase: str,
    passos: list[str],
    apoio: list[str],
) -> None:
    elementos = _ler(**campos)
    secao = _secao(elementos, frase)
    assert sorted(secao[0].classes) == classes
    assert _textos(secao, "ol") == (["".join(passos)] if passos else [])
    assert _textos(secao, "li") == passos
    assert _textos(secao, "p") == [
        *apoio,
        "Abrir o aviso (example.com)\xa0(abre em nova aba)",
        "O FalhaViva não verifica a versão que você instalou: "
        "confira sempre o aviso do\xa0fabricante.",
    ]


def test_a_acao_leva_ao_aviso() -> None:
    [botao] = com_classe(_ler(), "botao")
    assert botao.texto == "Abrir o aviso (example.com)\xa0(abre em nova aba)"
    assert botao.atributos == {
        "class": "botao",
        "href": "https://example.com/aviso",
        "target": "_blank",
        "rel": "noopener",
    }


# ---------------------------------------------------------------------------
# Pacotes
# ---------------------------------------------------------------------------


def test_um_pacote() -> None:
    assert (
        '<section><h2 class="bloco">Versões atingidas</h2>'
        '<dl class="pacote"><div><dt>npm</dt><dd class="codigo nome">exemplo</dd></div>'
        '<div><dt>Versões</dt><dd class="codigo">&lt; 1.2.3</dd></div>'
        '<div><dt>Corrigida em</dt><dd class="codigo corrigida">1.2.3</dd></div>'
        '<div class="comando"><dt>Conferir a sua versão (na pasta do projeto)</dt>'
        "<dd><code><span>npm</span> <span>ls</span> <span>exemplo</span> </code></dd></div>"
        "</dl></section>"
    ) in str(_folha().conteudo)


def test_sem_pacote_a_secao_nao_aparece() -> None:
    elementos = _ler(**_AVISO)
    assert "Veja no aviso se há versão\xa0corrigida" in _textos(elementos, "h2")
    assert "Versões atingidas" not in _textos(elementos, "h2")
    assert com_classe(elementos, "pacote") == []


def test_as_versoes_maliciosas_tem_outro_titulo() -> None:
    titulos = _textos(_ler(acao="conter"), "h2")
    assert "Versões maliciosas" in titulos
    assert "Versões atingidas" not in titulos


def test_a_versao_sem_correcao_nao_e_codigo() -> None:
    """A faixa ao lado, com correção, é."""
    faixas = [faixa_do_modelo(), faixa_do_modelo(versoes=">= 2", corrigida=None)]
    elementos = _ler(pacotes=[pacote_do_modelo(faixas=faixas)])
    assert [(e.texto, sorted(e.classes)) for e in com_classe(elementos, "corrigida")] == [
        ("1.2.3", ["codigo", "corrigida"]),
        ("sem correção registrada", ["corrigida"]),
    ]


def test_o_comando_vem_so_na_ultima_linha_do_pacote() -> None:
    faixas = [faixa_do_modelo(), faixa_do_modelo(versoes=">= 2, < 2.1", corrigida="2.1")]
    elementos = _ler(
        pacotes=[
            pacote_do_modelo(nome="um", faixas=faixas),
            pacote_do_modelo(nome="dois", faixas=faixas),
        ]
    )
    linhas = [
        (
            [e.texto for e in com_classe(dentro(elementos, linha), "nome")],
            [e.texto.strip() for e in dentro(elementos, linha) if e.marca == "code"],
        )
        for linha in com_classe(elementos, "pacote")
    ]
    assert linhas == [
        (["um"], []),
        (["um"], ["npm ls um"]),
        (["dois"], []),
        (["dois"], ["npm ls dois"]),
    ]


def test_o_pacote_sem_comando_aparece_sem_ele() -> None:
    pacotes = [
        pacote_do_modelo(nome="; rm"),
        pacote_do_modelo(ecossistema="actions", nome="a/b"),
        pacote_do_modelo(),
    ]
    elementos = _ler(pacotes=pacotes)
    assert [e.texto for e in com_classe(elementos, "nome") if e.marca == "dd"] == [
        "; rm",
        "a/b",
        "exemplo",
    ]
    assert [e.texto for e in elementos if e.marca == "code"] == ["npm ls exemplo "]


@pytest.mark.parametrize(
    ("quantos", "resumo"),
    [(4, None), (5, "Ver o outro pacote"), (6, "Ver os outros 2 pacotes")],
)
def test_os_pacotes_que_passam_de_quatro_abrem(quantos: int, resumo: str | None) -> None:
    # Duas linhas por pacote: o limite é de pacotes, e não de linhas.
    faixas = [faixa_do_modelo(), faixa_do_modelo(versoes=">= 2, < 2.1", corrigida="2.1")]
    pacotes = [pacote_do_modelo(nome=f"p{n}", faixas=faixas) for n in range(quantos)]
    secao = _secao(_ler(pacotes=pacotes), "Versões atingidas")
    assert _textos(secao, "summary") == ([] if resumo is None else [resumo])
    nomes = [e for e in com_classe(secao, "nome") if e.marca == "dd"]
    a_vista = [e.texto for e in nomes if "details" not in e.dentro_de]
    escondidos = [e.texto for e in nomes if "details" in e.dentro_de]
    assert a_vista == ["p0", "p0", "p1", "p1", "p2", "p2", "p3", "p3"]
    assert escondidos == [f"p{n}" for n in range(4, quantos) for _ in range(2)]


# ---------------------------------------------------------------------------
# Tipo
# ---------------------------------------------------------------------------


def test_um_tipo() -> None:
    assert (
        '<section class="tipos"><h2 class="bloco">Tipo de falha: exemplo\xa0pt</h2>'
        '<div class="verbete"><div><h3>O que é</h3><p>exemplo é pt</p></div>'
        "<div><h3>O que permite a quem ataca</h3><p>exemplo permite pt</p></div>"
        "<div><h3>Como evitar no código</h3><p>exemplo evitar pt</p></div></div>"
        '<p><a class="alvo" href="/glossario/#exemplo">Ver todos os tipos no glossário</a></p>'
        "</section>"
    ) in str(_folha().conteudo)


def test_sem_tipo_a_secao_nao_aparece() -> None:
    elementos = _ler(tipos=[])
    assert "Fontes" in _textos(elementos, "h2")
    assert com_classe(elementos, "tipos") == []


def test_o_principal_vem_aberto_e_os_outros_abrem() -> None:
    elementos = _ler(tipos=["outro", "exemplo"], idioma=Idioma.EN)
    secao = _secao(elementos, "Type of flaw: outro\xa0en")
    assert [(e.texto, "details" in e.dentro_de) for e in secao if e.marca == "p"] == [
        ("outro é en", False),
        ("outro permite en", False),
        ("outro evitar en", False),
        ("exemplo é en", True),
        ("exemplo permite en", True),
        ("exemplo evitar en", True),
        ("See every type in the glossary", False),
    ]
    assert _textos(secao, "summary") == ["Also: exemplo en"]
    [bloco] = [e for e in secao if e.marca == "details"]
    assert "open" not in bloco.atributos
    [glossario] = com_classe(secao, "alvo")
    assert glossario.atributos["href"] == "/en/glossary/#outro"


# ---------------------------------------------------------------------------
# Fontes
# ---------------------------------------------------------------------------


# Um endereço de cada fonte que tem nome próprio.
_NVD = "https://nvd.nist.gov/vuln/detail/CVE-2026-10001"
_GHSA = "https://github.com/advisories/GHSA-jfh8-c2jp-5v3q"


def _fontes(**campos: Any) -> list[tuple[str, str | None, list[str]]]:
    """
    Lê as fontes de uma página.

    Args:
        **campos (Any): Os campos do item a trocar.

    Returns:
        list[tuple[str, str | None, list[str]]]: O nome, o endereço e o que aparece dele.
    """
    secao = _secao(_ler(**campos), "Fontes")
    return [
        (
            com_classe(dentro(secao, e), "nome")[0].texto,
            e.atributos["href"],
            [d.texto for d in com_classe(dentro(secao, e), "apoio")],
        )
        for e in secao
        if e.marca == "a"
    ]


def test_as_fontes_na_ordem_do_modelo() -> None:
    links = ["https://example.com/aviso", _NVD, "https://example.org/a?b=c#d"]
    assert _fontes(links=links) == [
        ("Aviso", "https://example.com/aviso", ["example.com/aviso"]),
        ("Registro no NVD", _NVD, ["nvd.nist.gov/vuln/detail/CVE-2026-10001"]),
        ("Aviso", "https://example.org/a?b=c#d", ["example.org/a?b=c#d"]),
        (
            "Aviso no GitHub Advisory Database",
            _GHSA,
            ["github.com/advisories/GHSA-jfh8-c2jp-5v3q"],
        ),
    ]


def test_o_leitor_de_tela_separa_a_fonte_do_endereco() -> None:
    [ligacao] = [e for e in _secao(_ler(links=[_NVD]), "Fontes") if e.atributos.get("href") == _NVD]
    assert ligacao.texto == (
        "Registro no NVD\xa0nvd.nist.gov/vuln/detail/CVE-2026-10001\xa0(abre em nova aba)"
    )


@pytest.mark.parametrize(
    ("idioma", "aviso"), [(Idioma.PT, "abre em nova aba"), (Idioma.EN, "opens in a new tab")]
)
def test_as_ligacoes_para_outro_site_abrem_outra_aba(idioma: Idioma, aviso: str) -> None:
    """O aviso e as fontes abrem outra aba; as ligações do próprio site, a mesma."""
    elementos = _ler(links=[_NVD], idioma=idioma)
    # Controle: a página tem ligações do próprio site.
    assert [e for e in elementos if str(e.atributos.get("href")).startswith("/")]
    assert conferir_nova_aba(elementos, aviso) == 3


def test_a_fonte_repetida_aparece_uma_vez() -> None:
    """O mesmo endereço nas notas e nos avisos; com outro, aparecem os dois."""
    assert [(nome, href) for nome, href, _ in _fontes(links=[_GHSA, _NVD, _GHSA])] == [
        ("Aviso", _GHSA),
        ("Registro no NVD", _NVD),
    ]
    assert [href for _, href, _ in _fontes(links=[_NVD])] == [_NVD, _GHSA]


def test_sem_fonte_so_fica_a_descricao() -> None:
    secao = _secao(_ler(links=[], avisos=[]), "Fontes")
    assert [e for e in secao if e.marca in {"ul", "a"}] == []
    assert _textos(secao, "summary") == ["Descrição original da fonte, em inglês"]
    # Controle: com fonte, há uma lista.
    assert len(_textos(_secao(_ler(), "Fontes"), "ul")) == 1


def test_a_descricao_original_abre_e_esta_em_ingles() -> None:
    [descricao] = [e for e in _secao(_ler(), "Fontes") if e.marca == "p"]
    assert descricao.texto == "Exemplo Servidor contains a vulnerability."
    assert descricao.atributos == {"lang": "en"}
    assert "details" in descricao.dentro_de


# ---------------------------------------------------------------------------
# Outras falhas
# ---------------------------------------------------------------------------


def test_as_outras_falhas_do_produto() -> None:
    elementos = _ler(_outro(), _outro(cve="CVE-2026-10004", entrada="2026-06-08", tipos=[]))
    secao = _secao(elementos, "Outras falhas deste produto")
    assert [(e.atributos["href"], e.texto) for e in secao if e.marca == "a"] == [
        (
            "/falhas/CVE-2026-10003/",
            "CVE-2026-10003\xa0exemplo pt, entrou em 2 de setembro de\xa02026",
        ),
        ("/falhas/CVE-2026-10004/", "CVE-2026-10004\xa0Entrou em 8 de junho de\xa02026"),
    ]
    [fim] = com_classe(elementos, "fim")
    assert fim.classes == {"fim", "duas"}


def test_as_outras_falhas_em_ingles() -> None:
    elementos = _ler(
        _outro(), _outro(cve="CVE-2026-10004", entrada="2026-06-08", tipos=[]), idioma=Idioma.EN
    )
    secao = _secao(elementos, "Other flaws in this product")
    assert [(e.atributos["href"], e.texto) for e in secao if e.marca == "a"] == [
        (
            "/en/flaws/CVE-2026-10003/",
            "CVE-2026-10003\xa0exemplo en, added on September 2,\xa02026",
        ),
        ("/en/flaws/CVE-2026-10004/", "CVE-2026-10004\xa0Added on June 8,\xa02026"),
    ]


@pytest.mark.parametrize(
    "vizinho",
    [
        _outro(produto="Cliente"),
        _outro(fabricante="Outro"),
        item_que_nao_atinge(entrada="2026-09-02"),
    ],
    ids=["outro-produto", "outro-fabricante", "nao-atinge"],
)
def test_sem_outra_falha_do_produto_a_secao_nao_aparece(vizinho: object) -> None:
    elementos = _ler(vizinho)
    assert "Fontes" in _textos(elementos, "h2")
    assert "Outras falhas deste produto" not in _textos(elementos, "h2")
    [fim] = com_classe(elementos, "fim")
    assert fim.classes == {"fim"}
