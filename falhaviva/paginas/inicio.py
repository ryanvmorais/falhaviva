"""
A página inicial: a contagem da semana, o registro, que é o seletor, e as falhas de três semanas.

Sem script, tudo o que há para ler está aqui, e nenhum controle aparece. O que o script usa vem em
atributos: as contagens, para somar o que foi marcado, e os textos prontos, no idioma da página.
"""

from collections.abc import Mapping, Sequence

from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.calendario import (
    Semana,
    data_curta,
    data_em_utc,
    dia_e_mes,
    semana_de,
    semana_de_referencia,
    semana_por_extenso,
)
from falhaviva.paginas.enderecos import Pagina, caminho, caminho_da_falha, caminho_do_verbete
from falhaviva.paginas.frases import (
    acao_em_destaque,
    frase_da_acao,
    no_comeco,
    nome_da_tecnologia,
    nome_do_item,
    nomes_das_tecnologias,
    resumo_do_item,
)
from falhaviva.paginas.idiomas import ETIQUETAS, Idioma
from falhaviva.paginas.interface import (
    POR_PREENCHER,
    Interface,
    sem_palavra_sozinha,
    textos_dos_verbetes,
)
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.moldura import Folha, Site
from falhaviva.paginas.registro import (
    QUADRO_DA_INICIAL,
    SEMANAS,
    TECNOLOGIAS_POR_PREENCHER,
    Linha,
    desenho_da_linha,
    eixo_dos_meses,
    escala_das_linhas,
    legenda_da_cobertura,
    linhas_da_inicial,
    texto_da_linha,
)
from falhaviva.textos import TextosDoVerbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A de referência e as duas anteriores.
_SEMANAS_DA_LISTA = 3


# ---------------------------------------------------------------------------
# Semanas
# ---------------------------------------------------------------------------


def semanas_da_inicial(modelo: Modelo) -> tuple[Semana, ...]:
    """
    Dá as semanas que a inicial lista.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        tuple[Semana, ...]: A de referência e as duas anteriores, da mais recente à mais antiga.
    """
    referencia = semana_de_referencia(
        modelo.catalogo.publicado_em, (item.entrada for item in modelo.itens)
    )
    return tuple(referencia.anterior(quantas) for quantas in range(_SEMANAS_DA_LISTA))


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


def _frase_da_semana(modelo: Modelo, semana: Semana, interface: Interface) -> str:
    """
    Diz quantas falhas entraram na semana, e quantas delas atingem quem programa.

    Args:
        modelo (Modelo): O modelo.
        semana (Semana): A semana de referência.
        interface (Interface): Os textos do idioma.

    Returns:
        str: A frase.
    """
    da_semana = [item for item in modelo.itens if semana_de(item.entrada) == semana]
    atingem = sum(item.atinge for item in da_semana)
    por_extenso = semana_por_extenso(semana, interface.idioma)
    if not da_semana:
        return interface.texto("inicio.entraram.nenhuma", semana=por_extenso)
    entraram = interface.plural("inicio.entraram", len(da_semana), semana=por_extenso)
    if len(da_semana) == 1:
        destas = interface.texto("inicio.unica.atinge" if atingem else "inicio.unica.nao-atinge")
    elif not atingem:
        destas = interface.texto("inicio.atingem.nenhuma")
    else:
        destas = interface.plural("inicio.atingem", atingem)
    return f"{entraram} {destas}"


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


def _linha(linha: Linha, escala: int, interface: Interface) -> Marcado:
    """
    Monta uma linha do registro.

    O que se vê é escondido do leitor de tela, que recebe as contagens numa frase: a do texto ao
    lado, sem script, ou a do botão, que fica por cima da linha e só existe com ele.

    Args:
        linha (Linha): A linha.
        escala (int): A contagem que ocupa a altura toda.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A linha.
    """
    nome = nome_da_tecnologia(linha.tecnologia, interface)
    contagens = texto_da_linha(linha, interface)
    return html(
        t'<div class="linha"><span class="nome" aria-hidden="true">'
        t'<span class="caixa so-com-script"><svg aria-hidden="true" width="14" height="14" '
        t'viewBox="0 0 14 14"><path d="M2 7.5L5.5 11L12 3"/></svg></span>{nome}</span>'
        t"{desenho_da_linha(linha, QUADRO_DA_INICIAL, escala)}"
        t'<span class="contagem" aria-hidden="true">{linha.na_ultima}</span>'
        t'<p class="so-para-leitor so-sem-script">{contagens}</p>'
        t'<button class="so-com-script" type="button" aria-pressed="false" '
        t'aria-label="{contagens}" data-tecnologia="{linha.tecnologia}"></button></div>'
    )


def _registro(modelo: Modelo, site: Site, semana: Semana, interface: Interface) -> Marcado:
    """
    Monta o registro das tecnologias.

    Args:
        modelo (Modelo): O modelo.
        site (Site): O que é igual em todas as páginas.
        semana (Semana): A semana de referência.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<section>``.
    """
    idioma = interface.idioma
    linhas = linhas_da_inicial(modelo.itens, semana, modelo.cobertura_desde)
    escala = escala_das_linhas(linhas)
    legenda = legenda_da_cobertura(linhas, modelo.cobertura_desde, interface)
    sem_dados = "" if legenda is None else f" {no_comeco(legenda)}."
    nota = sem_palavra_sozinha(
        interface.texto("inicio.nota", semana=semana_por_extenso(semana, idioma))
    )
    guardada = sem_palavra_sozinha(interface.texto("inicio.guardada"))
    nome = interface.texto("registro.nome", semanas=SEMANAS)
    # Sem o ano: com ele, a linha empurra o botão para baixo do título numa tela de 360 px.
    coleta = dia_e_mes(data_em_utc(site.coletado_em), idioma)
    return html(
        t'<section class="tambor" aria-label="{nome}"><div class="coluna">'
        t'<div class="topo-do-tambor"><div>'
        t'<h2><span class="so-com-script">{interface.texto("inicio.marque")}</span>'
        t'<span class="so-sem-script">{nome}</span></h2>'
        t"<p>{interface.texto('inicio.conferido', data=coleta)}</p>"
        t'</div><button class="limpar so-com-script" type="button" data-limpar>'
        t"{interface.texto('inicio.limpar')}</button></div>"
        t'<div class="eixo" aria-hidden="true"><span></span>{eixo_dos_meses(semana, idioma)}'
        t"<span>{interface.texto('inicio.coluna')}</span></div>"
        t'<div class="linhas">{[_linha(linha, escala, interface) for linha in linhas]}</div>'
        t'<p>{nota}{sem_dados}<span class="so-com-script"> {guardada}'
        t"</span></p></div></section>"
    )


# ---------------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------------


def _contagens(itens: Sequence[Item], semanas: Sequence[Semana]) -> str:
    """
    Conta as falhas por conjunto de tecnologias, para o script somar o que foi marcado.

    Por tecnologia, uma falha que atinge duas delas seria contada duas vezes.

    Args:
        itens (Sequence[Item]): Os itens que atingem quem programa.
        semanas (Sequence[Semana]): As semanas da lista, da mais recente à mais antiga.

    Returns:
        str: ``"js+php:1:4:9"`` por conjunto, separados por espaço: as falhas da semana de
        referência, as das 26 semanas e as anteriores à lista.
    """
    primeira = semanas[0].anterior(SEMANAS - 1)
    por_conjunto: dict[str, list[int]] = {}
    for item in itens:
        semana = semana_de(item.entrada)
        somas = por_conjunto.setdefault("+".join(sorted(item.tecnologias)), [0, 0, 0])
        somas[0] += semana == semanas[0]
        somas[1] += semana >= primeira
        somas[2] += semana < semanas[-1]
    return " ".join(
        ":".join([conjunto, *map(str, somas)]) for conjunto, somas in sorted(por_conjunto.items())
    )


def _item(item: Item, verbetes: Mapping[str, TextosDoVerbete], interface: Interface) -> Marcado:
    """
    Monta uma falha da lista.

    Args:
        item (Item): O item.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O ``<article>``, com as tecnologias no atributo que o CSS usa.
    """
    idioma = interface.idioma
    resumo, do_resumo = resumo_do_item(item, idioma)
    entrou = interface.texto(
        "item.entrou",
        tecnologia=nomes_das_tecnologias(item, interface),
        data=data_curta(item.entrada, idioma),
    )
    tipos = [
        html(
            t'<p class="do-tipo">{interface.texto("item.tipo")} '
            t'<a href="{caminho_do_verbete(tipo, idioma)}">{verbetes[tipo].nome}</a></p>'
        )
        for tipo in item.tipos[:1]
    ]
    acao = "acao sinal" if acao_em_destaque(item) else "acao"
    return html(
        t'<article data-tec="{" ".join(item.tecnologias)}"><div>'
        t'<h4><a href="{caminho_da_falha(item.cve, idioma)}">{nome_do_item(item)}</a></h4>'
        t'<p class="dados"><span class="codigo">{item.cve}</span><br>{entrou}</p></div>'
        t'<div><p class="resumo" lang="{ETIQUETAS[do_resumo]}">{sem_palavra_sozinha(resumo)}</p>'
        t"{tipos}</div>"
        t'<p class="{acao}">{sem_palavra_sozinha(frase_da_acao(item, interface))}</p></article>'
    )


def _semana(
    semana: Semana,
    itens: Sequence[Item],
    verbetes: Mapping[str, TextosDoVerbete],
    interface: Interface,
) -> Marcado:
    """
    Monta uma semana da lista.

    Args:
        semana (Semana): A semana.
        itens (Sequence[Item]): Os itens que atingem quem programa, de todas as semanas.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco, com o estado vazio: o da semana, ou o que o script mostra.
    """
    da_semana = [
        _item(item, verbetes, interface) for item in itens if semana_de(item.entrada) == semana
    ]
    titulo = sem_palavra_sozinha(
        interface.texto("semana.titulo", semana=semana_por_extenso(semana, interface.idioma))
    )
    vazia = (
        html(
            t'<p class="vazia" data-vazia hidden>'
            t"{sem_palavra_sozinha(interface.texto('semana.vazia-nas-marcadas'))}</p>"
        )
        if da_semana
        else html(t'<p class="vazia">{sem_palavra_sozinha(interface.texto("semana.vazia"))}</p>')
    )
    return html(t'<div class="da-semana"><h3 class="bloco">{titulo}</h3>{vazia}{da_semana}</div>')


def _resposta(da_semana: int, semana: Semana, interface: Interface) -> Marcado:
    """
    Monta a contagem da semana, com os textos que o script troca quando há escolha.

    Args:
        da_semana (int): As falhas da semana de referência que atingem quem programa.
        semana (Semana): A semana de referência.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O título da lista, que anuncia a mudança, e o apoio dele.
    """
    por_extenso = semana_por_extenso(semana, interface.idioma)
    todas = sem_palavra_sozinha(
        interface.plural("resposta.todas", da_semana, semana=por_extenso)
        if da_semana
        else interface.texto("resposta.todas.nenhuma", semana=por_extenso)
    )
    um, varios = interface.formas("resposta.marcadas", semana=por_extenso)
    nenhuma = interface.texto("resposta.marcadas.nenhuma", semana=por_extenso)
    total_um, total_varios = interface.formas(
        "resposta.total", tecnologias=TECNOLOGIAS_POR_PREENCHER, semanas=SEMANAS
    )
    return html(
        t'<h2 class="destaque" aria-live="polite" data-resposta data-um="{um}" '
        t'data-varios="{varios}" data-nenhuma="{nenhuma}">{todas}</h2>'
        t'<p class="apoio so-com-script" data-apoio data-um="{total_um}" '
        t'data-varios="{total_varios}">{sem_palavra_sozinha(interface.texto("resposta.marque"))}</p>'
    )


def _anteriores(quantas: int, interface: Interface) -> list[Marcado]:
    """
    Monta a ligação para as falhas anteriores à lista.

    Args:
        quantas (int): Quantas são.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: A ligação; nada quando não há nenhuma.
    """
    if not quantas:
        return []
    uma = interface.texto("anteriores.uma")
    texto = uma if quantas == 1 else interface.texto("anteriores.varias", n=quantas)
    varias = interface.texto("anteriores.varias", n=POR_PREENCHER)
    return [
        html(
            t'<p class="anteriores" data-anteriores data-um="{uma}" data-varios="{varias}">'
            t'<a class="alvo" href="{caminho(Pagina.LISTA, interface.idioma)}">{texto}</a></p>'
        )
    ]


def _lista(modelo: Modelo, semanas: Sequence[Semana], interface: Interface) -> Marcado:
    """
    Monta a lista das três semanas.

    Args:
        modelo (Modelo): O modelo.
        semanas (Sequence[Semana]): As semanas, da mais recente à mais antiga.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<section>``.
    """
    itens = [item for item in modelo.itens if item.atinge]
    verbetes = textos_dos_verbetes(modelo, interface.idioma)
    da_semana = sum(semana_de(item.entrada) == semanas[0] for item in itens)
    antes = sum(semana_de(item.entrada) < semanas[-1] for item in itens)
    blocos = [_semana(semana, itens, verbetes, interface) for semana in semanas]
    return html(
        t'<section class="lista" id="semana" aria-label="{interface.texto("inicio.lista")}" '
        t'data-contagens="{_contagens(itens, semanas)}"><div class="coluna">'
        t"{_resposta(da_semana, semanas[0], interface)}"
        t'<p class="confira">{sem_palavra_sozinha(interface.texto("falha.confira"))}</p>'
        t"{blocos}{_anteriores(antes, interface)}</div></section>"
    )


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def montar_inicial(modelo: Modelo, site: Site, idioma: Idioma) -> Folha:
    """
    Monta a página inicial.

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
    semanas = semanas_da_inicial(modelo)
    return Folha(
        idioma=idioma,
        titulo=interface.texto("inicio.titulo"),
        descricao=interface.texto("inicio.descricao"),
        caminhos={outro: caminho(Pagina.INICIAL, outro) for outro in site.interfaces},
        conteudo=html(
            t'<main class="inicial"><div class="abertura"><div class="coluna">'
            t'<h1 class="titulo">{sem_palavra_sozinha(interface.texto("inicio.chamada"))}</h1>'
            t"<p>{sem_palavra_sozinha(_frase_da_semana(modelo, semanas[0], interface))}</p>"
            t"</div></div>"
            t"{_registro(modelo, site, semanas[0], interface)}"
            t"{_lista(modelo, semanas, interface)}</main>"
        ),
        com_painel=True,
    )
