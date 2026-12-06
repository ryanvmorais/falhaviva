"""
O glossário: os tipos das falhas que têm página, do mais visto ao menos visto.

Cada verbete é um bloco que abre, com os três textos, todas as falhas dele e os CWEs que reúne. A
âncora de cada um é o código, que não muda.
"""

import unicodedata
from collections.abc import Mapping, Sequence

from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.calendario import mes_de, mes_por_extenso
from falhaviva.paginas.dobra import montar_dobra, traco_do_tremor
from falhaviva.paginas.enderecos import Pagina, ancora_do_verbete, caminho, caminho_da_falha
from falhaviva.paginas.frases import no_comeco, nome_do_item
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import Interface, sem_palavra_sozinha, textos_dos_verbetes
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.moldura import ESPACO, Folha, Site
from falhaviva.textos import TextosDoVerbete, Verbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O tremor de um verbete, em décimos: um mínimo, mais um tanto por falha, até o que cabe na altura.
_AMPLITUDE_MINIMA = 40
_AMPLITUDE_POR_FALHA = 21
_AMPLITUDE_MAXIMA = 210


# ---------------------------------------------------------------------------
# Verbetes
# ---------------------------------------------------------------------------


def _sem_acentos(texto: str) -> str:
    """
    Tira os acentos de um texto, para o pôr em ordem.

    Args:
        texto (str): O texto.

    Returns:
        str: O texto só com as letras, para "código" ficar antes de "conflito".
    """
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(letra for letra in decomposto if not unicodedata.combining(letra))


def _falhas_por_verbete(modelo: Modelo) -> list[tuple[Verbete, list[Item]]]:
    """
    Reúne as falhas de cada verbete.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        list[tuple[Verbete, list[Item]]]: Os verbetes com alguma falha que tem página, do mais ao
        menos visto, cada um com as falhas dele, na ordem do modelo. O empate segue o nome em
        português, para a ordem ser a mesma nos dois idiomas.
    """
    reunidos = [
        (verbete, [item for item in modelo.itens if item.atinge and verbete.codigo in item.tipos])
        for verbete in modelo.glossario
    ]
    return sorted(
        ((verbete, falhas) for verbete, falhas in reunidos if falhas),
        key=lambda par: (-len(par[1]), _sem_acentos(par[0].pt.nome), par[0].codigo),
    )


def textos_do_tipo(textos: TextosDoVerbete, interface: Interface) -> Marcado:
    """
    Monta os três textos de um verbete, no glossário e na página da falha.

    Args:
        textos (TextosDoVerbete): Os textos.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco.
    """
    return html(
        t'<div class="verbete"><div><h3>{interface.texto("tipo.o-que-e")}</h3>'
        t"<p>{textos.o_que_e}</p></div>"
        t"<div><h3>{interface.texto('tipo.o-que-permite')}</h3>"
        t"<p>{textos.o_que_permite}</p></div>"
        t"<div><h3>{interface.texto('tipo.como-evitar')}</h3>"
        t"<p>{textos.como_evitar}</p></div></div>"
    )


def _falha(item: Item, idioma: Idioma) -> Marcado:
    """
    Monta a ligação para uma falha.

    Args:
        item (Item): O item.
        idioma (Idioma): O idioma da página.

    Returns:
        Marcado: O ``<li>``.
    """
    return html(
        t'<li><a class="alvo" href="{caminho_da_falha(item.cve, idioma)}">'
        t'<span class="nome">{nome_do_item(item)}</span>{ESPACO}'
        t'<span class="codigo">{item.cve}</span></a></li>'
    )


def _verbete(
    verbete: Verbete,
    textos: TextosDoVerbete,
    falhas: Sequence[Item],
    aberto: bool,
    interface: Interface,
) -> Marcado:
    """
    Monta um verbete.

    Args:
        verbete (Verbete): O verbete.
        textos (TextosDoVerbete): Os textos dele no idioma.
        falhas (Sequence[Item]): As falhas dele, da mais recente à mais antiga.
        aberto (bool): Se ele começa aberto.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco.
    """
    amplitude = min(_AMPLITUDE_MAXIMA, _AMPLITUDE_MINIMA + _AMPLITUDE_POR_FALHA * len(falhas))
    ligacoes = [_falha(item, interface.idioma) for item in falhas]
    cwes = [
        html(
            t'<p class="apoio">{interface.texto("glossario.cwe")} '
            t'<span class="codigo">{cwes}</span></p>'
        )
        for cwes in [", ".join(verbete.cwes)]
        if cwes
    ]
    return montar_dobra(
        ancora=ancora_do_verbete(verbete.codigo),
        traco=traco_do_tremor(amplitude),
        titulo=no_comeco(sem_palavra_sozinha(textos.nome)),
        quantidade=html(
            t'<span class="quantidade">{interface.plural("glossario.quantidade", len(falhas))}'
            t"</span>"
        ),
        conteudo=html(
            t'{textos_do_tipo(textos, interface)}<div class="do-verbete">'
            t"<h3>{interface.texto('glossario.falhas')}</h3><ul>{ligacoes}</ul>{cwes}</div>"
        ),
        aberta=aberto,
    )


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def _verbetes(
    verbetes: Sequence[tuple[Verbete, Sequence[Item]]],
    textos: Mapping[str, TextosDoVerbete],
    interface: Interface,
) -> list[Marcado]:
    """
    Monta a lista dos verbetes.

    Args:
        verbetes (Sequence[tuple[Verbete, Sequence[Item]]]): Os verbetes, com as falhas.
        textos (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: A lista, com o primeiro aberto; nada quando não há verbete.
    """
    if not verbetes:
        return []
    blocos = [
        _verbete(verbete, textos[verbete.codigo], falhas, posicao == 0, interface)
        for posicao, (verbete, falhas) in enumerate(verbetes)
    ]
    return [html(t'<div class="dobras"><div class="coluna">{blocos}</div></div>')]


def montar_glossario(modelo: Modelo, site: Site, idioma: Idioma) -> Folha:
    """
    Monta o glossário.

    Args:
        modelo (Modelo): O modelo.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma da página.

    Returns:
        Folha: A página, antes da moldura.

    Raises:
        KeyError: Se o idioma não é gerado.
        ValueError: Se um verbete usado não tiver texto no idioma.
    """
    interface = site.interfaces[idioma]
    verbetes = _falhas_por_verbete(modelo)
    mes = mes_por_extenso(mes_de(modelo.cobertura_desde), idioma)
    abertura = (
        interface.plural("glossario.abertura", len(verbetes), mes=mes)
        if verbetes
        else interface.texto("glossario.nenhum")
    )
    lista = _verbetes(verbetes, textos_dos_verbetes(modelo, idioma), interface)
    return Folha(
        idioma=idioma,
        titulo=interface.texto("glossario.titulo"),
        descricao=interface.texto("glossario.descricao"),
        caminhos={outro: caminho(Pagina.GLOSSARIO, outro) for outro in site.interfaces},
        conteudo=html(
            t'<main class="glossario"><div class="abertura"><div class="coluna">'
            t'<h1 class="titulo">{sem_palavra_sozinha(interface.texto("glossario.chamada"))}</h1>'
            t"<p>{sem_palavra_sozinha(abertura)}</p></div></div>{lista}</main>"
        ),
        item_do_menu=Pagina.GLOSSARIO,
        com_painel=True,
    )
