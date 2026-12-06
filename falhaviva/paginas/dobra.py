"""
O bloco que abre e fecha: um verbete do glossário ou um mês da lista completa.

O título traz um tremor, que cresce com a quantidade e é decorativo: a quantidade está ao lado, em
texto. Sem script, o bloco abre e fecha do mesmo jeito.
"""

from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.registro import numero_da_fracao

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# As medidas do desenho: a linha do meio, em unidades do viewBox, e quantas partes tem cada unidade
# da amplitude.
_MEIO = 22
_PARTES = 10


# ---------------------------------------------------------------------------
# Tremor
# ---------------------------------------------------------------------------


def traco_do_tremor(amplitude: int) -> str:
    """
    Calcula o traço de um tremor.

    Args:
        amplitude (int): Quanto ele se afasta do meio, em décimos da unidade do desenho.

    Returns:
        str: O atributo ``d`` de um ``<path>``; uma linha reta com a amplitude zero.
    """
    if not amplitude:
        return f"M0 {_MEIO}L54 {_MEIO}"
    alto = numero_da_fracao(_MEIO * _PARTES - amplitude, _PARTES)
    baixo = numero_da_fracao(_MEIO * _PARTES + amplitude, _PARTES)
    return f"M0 {_MEIO}L17 {_MEIO}L23 {alto}L31 {baixo}L37 {_MEIO}L54 {_MEIO}"


# ---------------------------------------------------------------------------
# Bloco
# ---------------------------------------------------------------------------


def montar_dobra(
    ancora: str, traco: str, titulo: str, quantidade: Marcado, conteudo: Marcado, aberta: bool
) -> Marcado:
    """
    Monta um bloco.

    Args:
        ancora (str): A âncora dele, já conferida.
        traco (str): O traço do tremor.
        titulo (str): O título.
        quantidade (Marcado): O que fica ao lado do título.
        conteudo (Marcado): O que aparece quando ele abre.
        aberta (bool): Se ele começa aberto.

    Returns:
        Marcado: O ``<details>``.
    """
    dentro = html(
        t'<summary><svg class="tremor" aria-hidden="true" width="54" height="44" '
        t'viewBox="0 0 54 44"><path d="{traco}"/></svg><h2>{titulo}</h2>{quantidade}'
        t'<svg class="seta" aria-hidden="true" width="16" height="16" viewBox="0 0 16 16">'
        t'<path d="M5.5 2.5L11 8L5.5 13.5"/></svg></summary><div>{conteudo}</div>'
    )
    if aberta:
        return html(t'<details class="dobra" id="{ancora}" open>{dentro}</details>')
    return html(t'<details class="dobra" id="{ancora}">{dentro}</details>')
