"""
A lista completa: um bloco por mês, com as falhas que têm página e a tabela dos demais itens.

Sem script, tudo aparece, e a faixa da escolha não. O que o script usa vem em atributos: os textos
de quando há escolha e o traço do tremor de cada quantidade. Os demais itens não têm tecnologia, e a
escolha não os muda.
"""

from collections.abc import Mapping, Sequence

from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.calendario import Mes, data_curta, mes_de, mes_por_extenso
from falhaviva.paginas.dobra import montar_dobra, traco_do_tremor
from falhaviva.paginas.enderecos import (
    Pagina,
    ancora_do_mes,
    caminho,
    caminho_da_falha,
    registro_no_nvd,
)
from falhaviva.paginas.frases import (
    acao_curta,
    acao_em_destaque,
    no_comeco,
    nome_do_item,
    nomes_das_tecnologias,
)
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import (
    POR_PREENCHER,
    Interface,
    sem_palavra_sozinha,
    textos_dos_verbetes,
)
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.moldura import ESPACO, Folha, Site, nova_aba
from falhaviva.paginas.registro import TECNOLOGIAS_POR_PREENCHER
from falhaviva.textos import TextosDoVerbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O tremor de um mês, em décimos: um mínimo, mais um tanto por falha, até o que cabe na altura.
_AMPLITUDE_MINIMA = 20
_AMPLITUDE_POR_FALHA = 11
_AMPLITUDE_MAXIMA = 200

# Com menos que isto de um dos lados, a frase da abertura não concorda com a quantidade.
_MINIMO_DA_FRASE = 2

# Entre os traços que o script recebe: nenhum deles tem este caractere.
_ENTRE_TRACOS = "|"


# ---------------------------------------------------------------------------
# Tremor
# ---------------------------------------------------------------------------


def _traco(falhas: int) -> str:
    """
    Calcula o traço do tremor de um mês.

    Args:
        falhas (int): As falhas que atingem quem programa.

    Returns:
        str: O traço; uma linha reta quando não há nenhuma.
    """
    if not falhas:
        return traco_do_tremor(0)
    amplitude = _AMPLITUDE_MINIMA + _AMPLITUDE_POR_FALHA * falhas
    return traco_do_tremor(min(_AMPLITUDE_MAXIMA, amplitude))


# ---------------------------------------------------------------------------
# Falhas do mês
# ---------------------------------------------------------------------------


def _falha(item: Item, verbetes: Mapping[str, TextosDoVerbete], interface: Interface) -> Marcado:
    """
    Monta uma falha que atinge quem programa.

    Args:
        item (Item): O item.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O ``<li>``, com as tecnologias no atributo que o CSS usa.
    """
    idioma = interface.idioma
    entrada = data_curta(item.entrada, idioma)
    # Sem tipo, a célula fica vazia, para a ação não mudar de coluna.
    tipo = no_comeco(verbetes[item.tipos[0]].nome) if item.tipos else ""
    acao = "acao sinal" if acao_em_destaque(item) else "acao"
    return html(
        t'<li data-tec="{" ".join(item.tecnologias)}">'
        t'<a class="alvo" href="{caminho_da_falha(item.cve, idioma)}">'
        t'<span class="nome">{nome_do_item(item)}</span>{ESPACO}'
        t'<span class="codigo">{item.cve}</span></a>'
        t'<span class="apoio">{entrada}, {nomes_das_tecnologias(item, interface)}</span>'
        t'<span>{tipo}</span><span class="{acao}">{acao_curta(item, interface)}</span></li>'
    )


def _falhas(
    itens: Sequence[Item], verbetes: Mapping[str, TextosDoVerbete], interface: Interface
) -> Marcado:
    """
    Monta as falhas de um mês que atingem quem programa.

    Args:
        itens (Sequence[Item]): As falhas, da mais recente à mais antiga.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O título e a lista, ou o estado vazio: o do mês, ou o que o script mostra.
    """
    titulo = interface.texto("lista.atingem.todas", n=len(itens))
    marcadas = interface.texto("lista.atingem.marcadas", n=POR_PREENCHER)
    vazia_nas_marcadas = sem_palavra_sozinha(interface.texto("lista.vazia-nas-marcadas"))
    lista = (
        html(
            t"<p data-vazia hidden>{vazia_nas_marcadas}</p>"
            t'<ul class="falhas">{[_falha(item, verbetes, interface) for item in itens]}</ul>'
        )
        if itens
        else html(t"<p>{sem_palavra_sozinha(interface.texto('lista.vazia'))}</p>")
    )
    return html(
        t'<h3 data-atingem data-marcadas="{marcadas}">{sem_palavra_sozinha(titulo)}</h3>{lista}'
    )


# ---------------------------------------------------------------------------
# Demais itens do mês
# ---------------------------------------------------------------------------


def _demais(mes: Mes, itens: Sequence[Item], interface: Interface) -> list[Marcado]:
    """
    Monta a tabela dos itens de um mês que não atingem quem programa.

    No celular, o fabricante e a data ficam sob o produto, e as colunas deles somem.

    Args:
        mes (Mes): O mês.
        itens (Sequence[Item]): Os itens, do mais recente ao mais antigo.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: O título e a tabela; nada quando não há item.
    """
    if not itens:
        return []
    idioma = interface.idioma
    titulo = interface.texto("lista.demais", mes=mes_por_extenso(mes, idioma), n=len(itens))
    linhas = [
        html(
            t'<tr><td><a class="alvo codigo" href="{registro_no_nvd(item.cve)}" target="_blank" '
            t'rel="noopener">{item.cve}{nova_aba(interface)}</a></td>'
            t'<td>{item.produto}<span class="so-no-celular apoio"><br>'
            t"{item.fabricante}, {data_curta(item.entrada, idioma)}</span></td>"
            t'<td class="so-no-largo">{item.fabricante}</td>'
            t'<td class="so-no-largo data">{data_curta(item.entrada, idioma)}</td></tr>'
        )
        for item in itens
    ]
    return [
        html(
            t'<h3>{titulo}</h3><table class="demais" aria-label="{titulo}"><thead><tr>'
            t'<th scope="col">CVE</th><th scope="col">'
            t'<span class="so-no-largo">{interface.texto("lista.coluna.produto")}</span>'
            t'<span class="so-no-celular">{interface.texto("lista.coluna.tudo")}</span></th>'
            t'<th class="so-no-largo" scope="col">{interface.texto("lista.coluna.fabricante")}</th>'
            t'<th class="so-no-largo" scope="col">{interface.texto("lista.coluna.entrada")}</th>'
            t"</tr></thead><tbody>{linhas}</tbody></table>"
        )
    ]


# ---------------------------------------------------------------------------
# Mês
# ---------------------------------------------------------------------------


def _quantidade(atingem: int, total: int, interface: Interface) -> Marcado:
    """
    Monta as quantidades do título de um mês.

    Args:
        atingem (int): As falhas que atingem quem programa.
        total (int): Todos os itens do mês.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A forma inteira e a curta, do celular, com os textos que o script troca.
    """
    inteira = interface.texto("lista.mes.inteira", n=atingem, total=total)
    marcadas = interface.texto("lista.mes.marcadas", n=POR_PREENCHER, total=total)
    curta = interface.texto("lista.mes.curta", n=atingem, total=total)
    curta_marcadas = interface.texto("lista.mes.curta", n=POR_PREENCHER, total=total)
    return html(
        t'<span class="quantidade"><span class="so-no-largo" data-quantidade '
        t'data-marcadas="{marcadas}">{inteira}</span><span class="so-no-celular" data-quantidade '
        t'data-marcadas="{curta_marcadas}">{curta}</span></span>'
    )


def _mes(
    mes: Mes,
    modelo: Modelo,
    verbetes: Mapping[str, TextosDoVerbete],
    aberto: bool,
    interface: Interface,
) -> Marcado:
    """
    Monta um mês.

    Args:
        mes (Mes): O mês.
        modelo (Modelo): O modelo.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        aberto (bool): Se ele começa aberto.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco.
    """
    do_mes = [item for item in modelo.itens if mes_de(item.entrada) == mes]
    atingem = [item for item in do_mes if item.atinge]
    demais = [item for item in do_mes if not item.atinge]
    return montar_dobra(
        ancora=ancora_do_mes(mes),
        traco=_traco(len(atingem)),
        titulo=no_comeco(mes_por_extenso(mes, interface.idioma)),
        quantidade=_quantidade(len(atingem), len(do_mes), interface),
        conteudo=html(t"{_falhas(atingem, verbetes, interface)}{_demais(mes, demais, interface)}"),
        aberta=aberto,
    )


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


def _faixa(total: int, interface: Interface) -> Marcado:
    """
    Monta a faixa da escolha, que só aparece quando há uma.

    Args:
        total (int): As falhas que atingem quem programa.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco, com os textos que o script põe e troca.
    """
    marcadas = interface.texto("lista.faixa.marcadas", n=POR_PREENCHER, total=total)
    das_marcadas = interface.texto(
        "lista.faixa.apoio-das-marcadas", tecnologias=TECNOLOGIAS_POR_PREENCHER
    )
    todas = interface.texto("lista.faixa.todas", total=total)
    de_todas = interface.texto("lista.faixa.apoio-de-todas")
    ver_todas = interface.texto("lista.faixa.ver-todas")
    ver_marcadas = interface.texto("lista.faixa.ver-marcadas")
    return html(
        t'<div class="faixa">'
        t'<p aria-live="polite"><strong data-estado data-marcadas="{marcadas}" '
        t'data-todas="{todas}"></strong> <span data-apoio data-marcadas="{das_marcadas}" '
        t'data-todas="{de_todas}"></span></p>'
        t'<div><button type="button" data-trocar data-marcadas="{ver_todas}" '
        t'data-todas="{ver_marcadas}">{ver_todas}</button>'
        t'<a class="alvo" href="{caminho(Pagina.INICIAL, interface.idioma)}">'
        t"{interface.texto('lista.faixa.mudar')}</a></div></div>"
    )


def _abertura(modelo: Modelo, atingem: int, interface: Interface) -> Marcado:
    """
    Monta o título, as contagens e a faixa da escolha.

    Args:
        modelo (Modelo): O modelo.
        atingem (int): As falhas que atingem quem programa.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco.
    """
    total = len(modelo.itens)
    outras = total - atingem
    mes = mes_por_extenso(mes_de(modelo.cobertura_desde), interface.idioma)
    frase = interface.texto(
        (
            "lista.abertura.frase"
            if min(atingem, outras) >= _MINIMO_DA_FRASE
            else "lista.abertura.contagens"
        ),
        total=total,
        atingem=atingem,
        outras=outras,
    )
    return html(
        t'<div class="abertura"><div class="coluna">'
        t'<h1 class="titulo">{sem_palavra_sozinha(interface.texto("lista.chamada", mes=mes))}</h1>'
        t"<p>{sem_palavra_sozinha(frase)}</p>{_faixa(atingem, interface)}</div></div>"
    )


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def montar_lista(modelo: Modelo, site: Site, idioma: Idioma) -> Folha:
    """
    Monta a lista completa.

    Args:
        modelo (Modelo): O modelo.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma da página.

    Returns:
        Folha: A página, antes da moldura.

    Raises:
        KeyError: Se o idioma não é gerado.
        ValueError: Se uma CVE está fora da forma ou se um verbete usado não tiver texto no idioma.
    """
    interface = site.interfaces[idioma]
    verbetes = textos_dos_verbetes(modelo, idioma)
    meses = sorted({mes_de(item.entrada) for item in modelo.itens}, reverse=True)
    blocos = [
        _mes(mes, modelo, verbetes, posicao == 0, interface) for posicao, mes in enumerate(meses)
    ]
    atingem = [mes_de(item.entrada) for item in modelo.itens if item.atinge]
    # A escolha só diminui a quantidade: o script precisa dos traços até o do maior mês.
    maior = max((atingem.count(mes) for mes in meses), default=0)
    tracos = _ENTRE_TRACOS.join(_traco(falhas) for falhas in range(maior + 1))
    desde = mes_por_extenso(mes_de(modelo.cobertura_desde), idioma)
    return Folha(
        idioma=idioma,
        titulo=interface.texto("lista.titulo", mes=desde),
        descricao=interface.texto("lista.descricao"),
        caminhos={outro: caminho(Pagina.LISTA, outro) for outro in site.interfaces},
        conteudo=html(
            t'<main class="completa">{_abertura(modelo, len(atingem), interface)}'
            t'<div class="dobras" data-tracos="{tracos}"><div class="coluna">{blocos}</div></div>'
            t"</main>"
        ),
        item_do_menu=Pagina.LISTA,
        com_painel=True,
    )
