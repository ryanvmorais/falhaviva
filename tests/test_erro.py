"""
Testes da página de erro: os textos, as ligações e o pedido para não ser indexada.

Isolamento: modelos montados à mão e os textos versionados da interface.
"""

import pytest

from falhaviva.paginas.erro import montar_erro
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.moldura import Folha, emoldurar
from tests.paginas import (
    SITE,
    SO_PORTUGUES,
    Elemento,
    com_classe,
    conferir_nova_aba,
    ler,
    montar_modelo,
)

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _folha(idioma: Idioma = Idioma.PT, **campos: object) -> Folha:
    """
    Monta a página de erro no site dos dois idiomas.

    Args:
        idioma (Idioma, optional): O idioma. Padrão: português.
        **campos (object): Os campos da raiz do modelo a trocar.

    Returns:
        Folha: A página.
    """
    return montar_erro(montar_modelo(**campos), SITE, idioma)


def _textos(elementos: list[Elemento]) -> list[tuple[str, str]]:
    """
    Lê os textos da página.

    Args:
        elementos (list[Elemento]): Os elementos.

    Returns:
        list[tuple[str, str]]: A marca e o texto dos títulos, parágrafos e ligações.
    """
    return [(e.marca, e.texto) for e in elementos if e.marca in {"h1", "h2", "p", "a"}]


# ---------------------------------------------------------------------------
# Folha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idioma", "titulo", "descricao"),
    [
        (Idioma.PT, "Página não encontrada | FalhaViva", "Este endereço não existe no FalhaViva."),
        (Idioma.EN, "Page not found | FalhaViva", "This address does not exist on FalhaViva."),
    ],
)
def test_a_folha(idioma: Idioma, titulo: str, descricao: str) -> None:
    folha = _folha(idioma)
    assert (folha.idioma, folha.titulo, folha.descricao) == (idioma, titulo, descricao)
    assert dict(folha.caminhos) == {Idioma.PT: "/404.html", Idioma.EN: "/en/404.html"}
    # Nenhum item do menu é ela.
    assert folha.item_do_menu is None
    assert not folha.com_painel


def test_com_um_idioma_so_a_folha_nao_cita_o_outro() -> None:
    folha = montar_erro(montar_modelo(), SO_PORTUGUES, Idioma.PT)
    assert dict(folha.caminhos) == {Idioma.PT: "/404.html"}


def test_pede_para_nao_ser_indexada() -> None:
    robots = [
        e.atributos["content"]
        for e in ler(emoldurar(SITE, _folha()))
        if e.atributos.get("name") == "robots"
    ]
    assert robots == ["noindex"]


# ---------------------------------------------------------------------------
# Conteúdo
# ---------------------------------------------------------------------------


def test_os_textos_em_portugues() -> None:
    assert _textos(ler(_folha().conteudo)) == [
        ("p", "Sem sinal neste endereço"),
        ("h1", "Esta página não existe"),
        ("p", "O endereço pode ter sido digitado errado, ou a falha não tem página\xa0aqui."),
        (
            "p",
            "Só têm página as falhas que entraram no catálogo de exploradas desde dezembro de 2025"
            " e atingem quem programa. Uma CVE fora daqui ainda pode ser perigosa: confira o aviso"
            " do\xa0fabricante.",
        ),
        ("a", "Ver as falhas da semana"),
        ("a", "Procurar no catálogo KEV\xa0(abre em nova aba)"),
    ]


def test_os_textos_em_ingles() -> None:
    assert _textos(ler(_folha(Idioma.EN).conteudo)) == [
        ("p", "No signal at this\xa0address"),
        ("h1", "This page does not\xa0exist"),
        ("p", "The address may be mistyped, or the flaw has no page\xa0here."),
        (
            "p",
            "Only flaws added to the exploited list since December 2025 that affect developers"
            " have a page. A CVE missing here can still be dangerous: check the"
            " vendor\N{RIGHT SINGLE QUOTATION MARK}s\xa0advisory.",
        ),
        ("a", "See the week\N{RIGHT SINGLE QUOTATION MARK}s flaws"),
        ("a", "Search the KEV catalog\xa0(opens in a new tab)"),
    ]


def test_diz_desde_quando_e_a_cobertura_do_modelo() -> None:
    pagina = str(_folha(cobertura_desde="2026-02-10").conteudo)
    assert "desde fevereiro de 2026 e" in pagina


@pytest.mark.parametrize(("idioma", "inicial"), [(Idioma.PT, "/"), (Idioma.EN, "/en/")])
def test_leva_a_inicial_do_idioma_e_ao_catalogo(idioma: Idioma, inicial: str) -> None:
    ligacoes = com_classe(ler(_folha(idioma).conteudo), "botao")
    assert [e.atributos["href"] for e in ligacoes] == [
        inicial,
        "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
    ]
    assert ["vazado" in e.classes for e in ligacoes] == [False, True]
    aviso = "abre em nova aba" if idioma is Idioma.PT else "opens in a new tab"
    assert conferir_nova_aba(ler(_folha(idioma).conteudo), aviso) == 1


def test_o_registro_sem_sinal_por_inteiro() -> None:
    assert (
        '<svg class="registro" aria-hidden="true" width="100%" height="88" viewBox="0 0 520 88" '
        'preserveAspectRatio="none"><rect class="semana" x="500" y="0" width="20" height="88"/>'
        '<path class="traco" d="M0 44H520"/></svg>'
    ) in str(_folha().conteudo)


def test_um_main_que_envolve_tudo() -> None:
    elementos = ler(_folha().conteudo)
    assert elementos[0].marca == "main"
    assert elementos[0].classes == {"erro"}
    assert [e.marca for e in elementos].count("main") == 1
