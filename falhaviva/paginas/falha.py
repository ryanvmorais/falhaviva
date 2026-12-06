"""
A página de uma falha: o que fazer vem antes da explicação.

O registro termina na semana em que a falha entrou, e por isso não muda depois. As seções sem o que
dizer (pacotes, tipo, outras falhas do produto) não aparecem.
"""

from collections.abc import Mapping, Sequence

from falhaviva.explicacao import Acao
from falhaviva.ghsa import Pacote
from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.calendario import (
    data_por_extenso,
    mes_de,
    semana_de,
    semana_por_extenso,
)
from falhaviva.paginas.enderecos import (
    DOMINIO_DO_NVD,
    Pagina,
    ancora_do_mes,
    caminho,
    caminho_da_falha,
    caminho_do_verbete,
    dominio,
)
from falhaviva.paginas.frases import (
    Versoes,
    acao_em_destaque,
    apoio_da_acao,
    comando_de_versao,
    endereco_do_aviso,
    frase_da_acao,
    nome_do_ecossistema,
    nome_do_item,
    nomes_das_tecnologias,
    passos_da_acao,
    resumo_do_item,
    texto_do_aviso,
    versoes_do_pacote,
)
from falhaviva.paginas.glossario import textos_do_tipo
from falhaviva.paginas.idiomas import ETIQUETAS, Idioma
from falhaviva.paginas.inicio import semanas_da_inicial
from falhaviva.paginas.interface import Interface, sem_palavra_sozinha, textos_dos_verbetes
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.moldura import ESPACO, Folha, Site, nova_aba
from falhaviva.paginas.registro import (
    QUADRO_DA_FALHA,
    SEMANAS,
    Linha,
    desenho_da_linha,
    escala_das_linhas,
    legenda_da_cobertura,
    linha_da_tecnologia,
    texto_da_linha,
)
from falhaviva.textos import TextosDoVerbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Os pacotes que aparecem sem abrir nada.
_PACOTES_A_VISTA = 4

# Todo endereço do modelo começa assim: a leitura recusa os outros.
_ESQUEMA = "https://"


# ---------------------------------------------------------------------------
# Abertura
# ---------------------------------------------------------------------------


def _caminho_da_semana(item: Item, modelo: Modelo, idioma: Idioma) -> str:
    """
    Dá onde a semana da falha está listada.

    Args:
        item (Item): O item.
        modelo (Modelo): O modelo.
        idioma (Idioma): O idioma da página.

    Returns:
        str: A inicial, enquanto ela lista a semana; depois, o mês na lista completa.
    """
    if semana_de(item.entrada) in semanas_da_inicial(modelo):
        return caminho(Pagina.INICIAL, idioma)
    return f"{caminho(Pagina.LISTA, idioma)}#{ancora_do_mes(mes_de(item.entrada))}"


def _abertura(item: Item, modelo: Modelo, interface: Interface) -> Marcado:
    """
    Monta o nome, a CVE, o resumo, a entrada e os alertas.

    Args:
        item (Item): O item.
        modelo (Modelo): O modelo.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O bloco.
    """
    idioma = interface.idioma
    semana = semana_por_extenso(semana_de(item.entrada), idioma)
    resumo, do_resumo = resumo_do_item(item, idioma)
    entrada = interface.texto(
        "falha.entrada",
        tecnologia=nomes_das_tecnologias(item, interface),
        data=data_por_extenso(item.entrada, idioma),
    )
    alertas: list[Marcado] = []
    if item.ransomware:
        ransomware = sem_palavra_sozinha(interface.texto("falha.ransomware"))
        alertas.append(html(t'<p class="alerta">{ransomware}</p>'))
    if item.sem_suporte:
        sem_suporte = sem_palavra_sozinha(interface.texto("falha.sem-suporte"))
        alertas.append(html(t'<p class="alerta">{sem_suporte}</p>'))
    return html(
        t'<div class="abertura"><div class="coluna">'
        t'<p><a class="alvo" href="{_caminho_da_semana(item, modelo, idioma)}">'
        t"{sem_palavra_sozinha(interface.texto('semana.titulo', semana=semana))}</a></p>"
        t'<h1 class="titulo">{nome_do_item(item)}{ESPACO}'
        t'<span class="codigo">{item.cve}</span></h1>'
        t'<p class="resumo" lang="{ETIQUETAS[do_resumo]}">{sem_palavra_sozinha(resumo)}</p>'
        t'<p class="apoio">{sem_palavra_sozinha(entrada)}</p>{alertas}</div></div>'
    )


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


def _linha(linha: Linha, escala: int, modelo: Modelo, interface: Interface) -> Marcado:
    """
    Monta o registro de uma tecnologia.

    Args:
        linha (Linha): A linha.
        escala (int): A contagem que ocupa a altura toda.
        modelo (Modelo): O modelo.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: As contagens e, quando há, desde quando há dados, com o desenho.
    """
    legenda = legenda_da_cobertura([linha], modelo.cobertura_desde, interface)
    sem_dados = "" if legenda is None else f", {legenda}"
    contagens = sem_palavra_sozinha(f"{texto_da_linha(linha, interface)}{sem_dados}")
    return html(
        t'<p class="contagens">{contagens}</p>'
        t"{desenho_da_linha(linha, QUADRO_DA_FALHA, escala, destacar=True)}"
    )


def _registro(item: Item, modelo: Modelo, interface: Interface) -> Marcado:
    """
    Monta o registro das tecnologias do item, até a semana em que ele entrou.

    Args:
        item (Item): O item.
        modelo (Modelo): O modelo.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<section>``.
    """
    idioma = interface.idioma
    ate = semana_de(item.entrada)
    linhas = [
        linha_da_tecnologia(modelo.itens, tecnologia, ate, modelo.cobertura_desde)
        for tecnologia in item.tecnologias
    ]
    escala = escala_das_linhas(linhas)
    desenhos = [_linha(linha, escala, modelo, interface) for linha in linhas]
    de = semana_por_extenso(ate.anterior(SEMANAS - 1), idioma)
    nome = interface.texto("registro.nome", semanas=SEMANAS)
    return html(
        t'<section class="tambor" aria-label="{nome}"><div class="coluna">{desenhos}'
        t'<div class="pontas"><span>{interface.texto("semana.titulo", semana=de)}</span>'
        t"<span>{semana_por_extenso(ate, idioma)}</span></div></div></section>"
    )


# ---------------------------------------------------------------------------
# Ação e pacotes
# ---------------------------------------------------------------------------


def _acao(item: Item, interface: Interface) -> Marcado:
    """
    Monta o que fazer.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<section>``, com a ligação para o aviso.
    """
    destaque = "destaque sinal" if acao_em_destaque(item) else "destaque"
    passos = [
        html(t"<li>{sem_palavra_sozinha(passo)}</li>") for passo in passos_da_acao(item, interface)
    ]
    lista = [html(t'<ol class="passos">{passos}</ol>')] if passos else []
    texto_de_apoio = apoio_da_acao(item, interface)
    apoio = (
        [] if texto_de_apoio is None else [html(t"<p>{sem_palavra_sozinha(texto_de_apoio)}</p>")]
    )
    frase = sem_palavra_sozinha(frase_da_acao(item, interface))
    return html(
        t'<section class="acao"><h2 class="{destaque}">{frase}</h2>'
        t'{lista}{apoio}<p class="do-aviso"><a class="botao" href="{endereco_do_aviso(item)}" '
        t'target="_blank" rel="noopener">{texto_do_aviso(item, interface)}{nova_aba(interface)}'
        t"</a></p>"
        t'<p class="confira">{sem_palavra_sozinha(interface.texto("falha.confira"))}</p>'
        t"</section>"
    )


def _comando(pacote: Pacote, interface: Interface) -> list[Marcado]:
    """
    Monta o comando que mostra a versão instalada.

    Args:
        pacote (Pacote): O pacote.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: O comando, que só quebra entre os argumentos; nada quando não há um.
    """
    comando = comando_de_versao(pacote)
    if comando is None:
        return []
    argumentos = [html(t"<span>{argumento}</span> ") for argumento in comando.split(" ")]
    return [
        html(
            t'<div class="comando"><dt>{interface.texto("pacotes.conferir")}</dt>'
            t"<dd><code>{argumentos}</code></dd></div>"
        )
    ]


def _versoes(
    pacote: Pacote, versoes: Versoes, comando: list[Marcado], interface: Interface
) -> Marcado:
    """
    Monta as versões de um pacote que têm a mesma correção.

    Args:
        pacote (Pacote): O pacote.
        versoes (Versoes): As versões.
        comando (list[Marcado]): O comando, ou nada.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<dl>``.
    """
    corrigida = "codigo corrigida" if versoes.tem_correcao else "corrigida"
    return html(
        t'<dl class="pacote"><div><dt>{nome_do_ecossistema(pacote, interface)}</dt>'
        t'<dd class="codigo nome">{pacote.nome}</dd></div>'
        t"<div><dt>{interface.texto('pacotes.versoes')}</dt>"
        t'<dd class="codigo">{versoes.atingidas}</dd></div>'
        t"<div><dt>{interface.texto('pacotes.corrigida')}</dt>"
        t'<dd class="{corrigida}">{versoes.corrigida}</dd></div>{comando}</dl>'
    )


def _pacote(pacote: Pacote, interface: Interface) -> list[Marcado]:
    """
    Monta um pacote, com o comando só na última linha dele.

    Args:
        pacote (Pacote): O pacote.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: Uma ``<dl>`` por versão corrigida.
    """
    *antes, ultima = versoes_do_pacote(pacote, interface)
    return [
        *(_versoes(pacote, versoes, [], interface) for versoes in antes),
        _versoes(pacote, ultima, _comando(pacote, interface), interface),
    ]


def _pacotes(item: Item, interface: Interface) -> list[Marcado]:
    """
    Monta os pacotes, com os que passam de quatro num bloco que abre.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: A ``<section>``; nada quando não há pacote.
    """
    if not item.pacotes:
        return []
    titulo = interface.texto(
        "pacotes.maliciosas" if item.acao is Acao.CONTER else "pacotes.atingidas"
    )
    montados = [_pacote(pacote, interface) for pacote in item.pacotes]
    a_vista = [linha for pacote in montados[:_PACOTES_A_VISTA] for linha in pacote]
    outros = montados[_PACOTES_A_VISTA:]
    bloco: list[Marcado] = []
    if outros:
        resumo = (
            interface.texto("pacotes.outro")
            if len(outros) == 1
            else interface.texto("pacotes.outros", n=len(outros))
        )
        linhas = [linha for pacote in outros for linha in pacote]
        bloco.append(html(t"<details><summary>{resumo}</summary>{linhas}</details>"))
    return [html(t'<section><h2 class="bloco">{titulo}</h2>{a_vista}{bloco}</section>')]


# ---------------------------------------------------------------------------
# Tipo
# ---------------------------------------------------------------------------


def _tipos(
    item: Item, verbetes: Mapping[str, TextosDoVerbete], interface: Interface
) -> list[Marcado]:
    """
    Monta o tipo principal, aberto, e os outros, que abrem.

    Args:
        item (Item): O item.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: A ``<section>``; nada quando não há tipo.
    """
    if not item.tipos:
        return []
    principal, *outros = (verbetes[tipo] for tipo in item.tipos)
    tambem = [
        html(
            t"<details><summary>{interface.texto('tipo.tambem', nome=outro.nome)}</summary>"
            t"{textos_do_tipo(outro, interface)}</details>"
        )
        for outro in outros
    ]
    titulo = sem_palavra_sozinha(interface.texto("tipo.principal", nome=principal.nome))
    return [
        html(
            t'<section class="tipos">'
            t'<h2 class="bloco">{titulo}</h2>'
            t"{textos_do_tipo(principal, interface)}{tambem}"
            t'<p><a class="alvo" href="{caminho_do_verbete(item.tipos[0], interface.idioma)}">'
            t"{interface.texto('tipo.glossario')}</a></p></section>"
        )
    ]


# ---------------------------------------------------------------------------
# Fontes e outras falhas
# ---------------------------------------------------------------------------


def _fonte(endereco: str, nome: str, interface: Interface) -> Marcado:
    """
    Monta a ligação para uma fonte.

    Args:
        endereco (str): O endereço, já conferido na leitura.
        nome (str): O que ela é.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O ``<li>``, com o endereço à vista.
    """
    return html(
        t'<li><a href="{endereco}" target="_blank" rel="noopener">'
        t'<span class="nome">{nome}</span>{ESPACO}'
        t'<span class="apoio">{endereco.removeprefix(_ESQUEMA)}</span>'
        t"{nova_aba(interface)}</a></li>"
    )


def _fontes(item: Item, interface: Interface) -> Marcado:
    """
    Monta as fontes e a descrição original.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: A ``<section>``, só com os endereços que o modelo traz, sem repetição.
    """
    nomes = {aviso: interface.texto("fontes.ghsa") for aviso in item.avisos}
    for link in item.links:
        nomes[link] = interface.texto(
            "fontes.nvd" if dominio(link) == DOMINIO_DO_NVD else "fontes.aviso"
        )
    enderecos = dict.fromkeys([*item.links, *item.avisos])
    fontes = [_fonte(endereco, nomes[endereco], interface) for endereco in enderecos]
    lista = [html(t'<ul class="ligacoes">{fontes}</ul>')] if fontes else []
    return html(
        t'<section><h2 class="bloco">{interface.texto("fontes.titulo")}</h2>{lista}'
        t"<details><summary>{interface.texto('fontes.original')}</summary>"
        t'<p lang="{ETIQUETAS[Idioma.EN]}">{item.descricao}</p></details></section>'
    )


def _outra(item: Item, verbetes: Mapping[str, TextosDoVerbete], interface: Interface) -> Marcado:
    """
    Monta a ligação para outra falha do mesmo produto.

    Args:
        item (Item): A outra falha.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O ``<li>``.
    """
    data = data_por_extenso(item.entrada, interface.idioma)
    texto = sem_palavra_sozinha(
        interface.texto("outras.com-tipo", tipo=verbetes[item.tipos[0]].nome, data=data)
        if item.tipos
        else interface.texto("outras.sem-tipo", data=data)
    )
    return html(
        t'<li><a href="{caminho_da_falha(item.cve, interface.idioma)}">'
        t'<span class="codigo nome">{item.cve}</span>{ESPACO}<span class="apoio">{texto}</span>'
        t"</a></li>"
    )


def _outras(
    outras: Sequence[Item], verbetes: Mapping[str, TextosDoVerbete], interface: Interface
) -> list[Marcado]:
    """
    Monta as outras falhas do mesmo produto.

    Args:
        outras (Sequence[Item]): As outras falhas, da mais recente à mais antiga.
        verbetes (Mapping[str, TextosDoVerbete]): Os textos dos verbetes, pelo código.
        interface (Interface): Os textos do idioma.

    Returns:
        list[Marcado]: A ``<section>``; nada quando não há outra.
    """
    if not outras:
        return []
    itens = [_outra(outra, verbetes, interface) for outra in outras]
    return [
        html(
            t'<section><h2 class="bloco">{interface.texto("outras.titulo")}</h2>'
            t'<ul class="ligacoes">{itens}</ul></section>'
        )
    ]


def _do_mesmo_produto(item: Item, modelo: Modelo) -> list[Item]:
    """
    Procura as outras falhas do mesmo produto que têm página.

    Args:
        item (Item): O item.
        modelo (Modelo): O modelo.

    Returns:
        list[Item]: As outras, na ordem do modelo.
    """
    return [
        outro
        for outro in modelo.itens
        if outro.atinge
        and outro.cve != item.cve
        and (outro.fabricante, outro.produto) == (item.fabricante, item.produto)
    ]


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def montar_falha(item: Item, modelo: Modelo, site: Site, idioma: Idioma) -> Folha:
    """
    Monta a página de uma falha.

    Args:
        item (Item): O item, que atinge quem programa.
        modelo (Modelo): O modelo, com o item.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma da página.

    Returns:
        Folha: A página, antes da moldura.

    Raises:
        KeyError: Se o idioma não é gerado.
        ValueError: Se o item não atinge quem programa, se a CVE está fora da forma ou se um
            verbete usado não tiver texto no idioma.
    """
    interface = site.interfaces[idioma]
    verbetes = textos_dos_verbetes(modelo, idioma)
    outras = _do_mesmo_produto(item, modelo)
    fim = "fim duas" if outras else "fim"
    nome = nome_do_item(item)
    return Folha(
        idioma=idioma,
        titulo=interface.texto("falha.titulo", cve=item.cve, nome=nome),
        descricao=interface.texto(
            "falha.descricao", nome=nome, cve=item.cve, acao=frase_da_acao(item, interface)
        ),
        caminhos={outro: caminho_da_falha(item.cve, outro) for outro in site.interfaces},
        conteudo=html(
            t'<main class="falha">{_abertura(item, modelo, interface)}'
            t'{_registro(item, modelo, interface)}<div class="corpo"><div class="coluna">'
            t'<div class="resposta">{_acao(item, interface)}{_pacotes(item, interface)}</div>'
            t"{_tipos(item, verbetes, interface)}"
            t'<div class="{fim}">{_fontes(item, interface)}'
            t"{_outras(outras, verbetes, interface)}</div></div></div></main>"
        ),
    )
