"""
Testes do bloco que abre e fecha: o traço do tremor e a marcação.

Isolamento: só funções puras, com valores escritos aqui.
"""

import pytest

from falhaviva.paginas.dobra import montar_dobra, traco_do_tremor
from falhaviva.paginas.marcacao import Marcado, html

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _dobra(titulo: str = "Título", aberta: bool = False) -> Marcado:
    """
    Monta um bloco de exemplo.

    Args:
        titulo (str, optional): O título. Padrão: um texto qualquer.
        aberta (bool, optional): Se ele começa aberto. Padrão: ``False``.

    Returns:
        Marcado: O bloco.
    """
    return montar_dobra(
        ancora="exemplo",
        traco="M0 22L54 22",
        titulo=titulo,
        quantidade=html(t"<span>2 falhas</span>"),
        conteudo=html(t"<p>conteúdo</p>"),
        aberta=aberta,
    )


# ---------------------------------------------------------------------------
# Tremor
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amplitude", "traco"),
    [
        (0, "M0 22L54 22"),
        (1, "M0 22L17 22L23 21.9L31 22.1L37 22L54 22"),
        (174, "M0 22L17 22L23 4.6L31 39.4L37 22L54 22"),
        (200, "M0 22L17 22L23 2L31 42L37 22L54 22"),
    ],
)
def test_o_traco_de_cada_amplitude(amplitude: int, traco: str) -> None:
    assert traco_do_tremor(amplitude) == traco


# ---------------------------------------------------------------------------
# Bloco
# ---------------------------------------------------------------------------


def test_o_bloco_fechado_por_inteiro() -> None:
    assert str(_dobra()) == (
        '<details class="dobra" id="exemplo"><summary>'
        '<svg class="tremor" aria-hidden="true" width="54" height="44" viewBox="0 0 54 44">'
        '<path d="M0 22L54 22"/></svg><h2>Título</h2><span>2 falhas</span>'
        '<svg class="seta" aria-hidden="true" width="16" height="16" viewBox="0 0 16 16">'
        '<path d="M5.5 2.5L11 8L5.5 13.5"/></svg></summary>'
        "<div><p>conteúdo</p></div></details>"
    )


def test_o_bloco_aberto_so_muda_o_atributo() -> None:
    fechado = str(_dobra())
    assert str(_dobra(aberta=True)) == fechado.replace('id="exemplo">', 'id="exemplo" open>')


def test_o_titulo_e_escapado() -> None:
    assert "<h2>&lt;b&gt; &amp; &quot;</h2>" in str(_dobra(titulo='<b> & "'))
