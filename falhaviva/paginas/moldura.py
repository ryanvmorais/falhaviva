"""
O que envolve o conteúdo de toda página: cabeça, cabeçalho, aviso, rodapé e banner.

As páginas não têm script nem estilo escritos nelas. Com um idioma só, nenhuma delas cita o outro;
sem medição, nenhuma tem banner nem "Gerenciar Cookies".
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

from falhaviva.identificador import eh_identificador_de_medicao
from falhaviva.modelo import momento_em_texto
from falhaviva.paginas.calendario import data_em_utc, data_por_extenso
from falhaviva.paginas.enderecos import (
    AVISOS_DO_GITHUB,
    CATALOGO_KEV,
    CODIGO,
    NEWSLETTER,
    POLITICA_DE_PRIVACIDADE,
    TERMOS_DA_CVE,
    TOKENOMETRO,
    VIGIAS,
    Pagina,
    caminho,
    endereco,
)
from falhaviva.paginas.estaticos import (
    ALTURA_DA_PREVIA,
    ESTILO,
    FONTE_DO_CODIGO,
    FONTE_DO_TEXTO,
    ICONE,
    IMAGENS_DA_PREVIA,
    LARGURA_DA_PREVIA,
    MEDICAO,
    MENU,
    PAINEL,
    PREPARO,
    Estaticos,
)
from falhaviva.paginas.frases import nome_da_tecnologia
from falhaviva.paginas.idiomas import ETIQUETAS, LOCAIS, NOMES, Idioma
from falhaviva.paginas.interface import Interface
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.paginas.registro import ORDEM

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O desenho do cookie mordido: o contorno e as quatro gotas.
_COOKIE = (
    "M14.6 2.34A10 10 0 1 0 21.66 9.4A5.6 5.6 0 0 1 14.6 2.34Z"
    "M5.6 9.2a1.6 1.6 0 1 1 3.2 0a1.6 1.6 0 1 1 -3.2 0Z"
    "M6.6 15.6a1.6 1.6 0 1 1 3.2 0a1.6 1.6 0 1 1 -3.2 0Z"
    "M13 16.4a1.6 1.6 0 1 1 3.2 0a1.6 1.6 0 1 1 -3.2 0Z"
    "M11.2 11.6a1.2 1.2 0 1 1 2.4 0a1.2 1.2 0 1 1 -2.4 0Z"
)

# Entre duas partes de uma ligação ou de um título que a folha põe em linhas separadas: sem ela, o
# leitor de tela junta a última palavra de uma com a primeira da outra.
ESPACO = html(t'<span class="so-para-leitor">{"\xa0"}</span>')

# O ícone do nome do site, no cabeçalho e no rodapé: o traço de um sinal vital.
_PULSO = html(
    t'<svg aria-hidden="true" width="34" height="24" viewBox="0 0 34 24">'
    t'<path d="M1 12H10L13 3L18 21L21 12H33"/></svg>'
)


def nova_aba(interface: Interface) -> Marcado:
    """
    Monta o aviso do fim de uma ligação para outro site, que abre outra aba.

    A ligação leva ``target="_blank" rel="noopener"``, e a conferência das páginas exige os dois. O
    aviso não aparece na tela: só o leitor de tela o lê, para a pessoa saber que mudou de aba. O
    espaço antes do parêntese é o sem quebra, como o de ``ESPACO``: o comum, no começo de um texto
    fora do desenho, some, e o NVDA lia "Código Aberto(abre em nova aba)".

    Args:
        interface (Interface): Os textos do idioma.

    Returns:
        Marcado: O ``<span>``, para entrar antes do ``</a>``.
    """
    aviso = interface.texto("ligacao.nova-aba")
    return html(t'<span class="so-para-leitor">{"\xa0"}({aviso})</span>')


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Site:
    """
    O que é igual em todas as páginas.

    Attributes:
        interfaces (Mapping[Idioma, Interface]): Os textos de cada idioma gerado, e só deles.
        dados_de (date): A data da versão dos dados.
        coletado_em (datetime): O momento da coleta, em UTC.
        estaticos (Estaticos): Os arquivos que as páginas carregam.
        medicao (str | None): O identificador da medição; ``None`` sem medição.
    """

    interfaces: Mapping[Idioma, Interface]
    dados_de: date
    coletado_em: datetime
    estaticos: Estaticos
    medicao: str | None = None

    def __post_init__(self) -> None:
        """
        Confere o identificador da medição.

        Raises:
            ValueError: Se não tiver a forma de um.
        """
        if self.medicao is not None and not eh_identificador_de_medicao(self.medicao):
            raise ValueError("o identificador da medição está fora da forma")


@dataclass(frozen=True, slots=True)
class Folha:
    """
    Uma página, antes da moldura.

    Attributes:
        idioma (Idioma): O idioma dela.
        titulo (str): O título, inteiro.
        descricao (str): A descrição.
        caminhos (Mapping[Idioma, str]): O caminho da mesma página em cada idioma.
        conteudo (Marcado): O que fica entre o cabeçalho e o rodapé, com o ``<main>``.
        item_do_menu (Pagina | None): O item do menu que é a própria página; ``None`` se nenhum é.
        indexar (bool): Se os buscadores podem guardá-la; só a de erro diz que não.
        com_painel (bool): Se ela muda com a escolha ou tem um bloco que abre pela âncora.
    """

    idioma: Idioma
    titulo: str
    descricao: str
    caminhos: Mapping[Idioma, str]
    conteudo: Marcado
    item_do_menu: Pagina | None = None
    indexar: bool = True
    com_painel: bool = False


# ---------------------------------------------------------------------------
# Cabeça
# ---------------------------------------------------------------------------


def _marcas_de_busca(site: Site, folha: Folha) -> list[Marcado]:
    """
    Monta o endereço canônico e as alternativas de idioma.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        list[Marcado]: As marcas; numa página que não é indexada, só o pedido para não o ser.
    """
    if not folha.indexar:
        return [html(t'<meta name="robots" content="noindex">')]
    marcas = [html(t'<link rel="canonical" href="{endereco(folha.caminhos[folha.idioma])}">')]
    if len(site.interfaces) > 1:
        # Cada página aponta para todas, inclusive ela: é o que faz a marcação valer.
        marcas += [
            html(
                t'<link rel="alternate" hreflang="{ETIQUETAS[idioma]}" '
                t'href="{endereco(folha.caminhos[idioma])}">'
            )
            for idioma in site.interfaces
        ]
        padrao = endereco(folha.caminhos[Idioma.PT])
        marcas.append(html(t'<link rel="alternate" hreflang="x-default" href="{padrao}">'))
    return marcas


def _marcas_da_previa(site: Site, folha: Folha) -> list[Marcado]:
    """
    Monta o que uma conversa ou uma rede social mostra quando alguém compartilha o endereço.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        list[Marcado]: As marcas; nenhuma numa página que não é indexada.
    """
    if not folha.indexar:
        return []
    # Quem busca a imagem é outro serviço, que só entende o endereço inteiro.
    imagem = endereco(site.estaticos.caminho(IMAGENS_DA_PREVIA[folha.idioma]))
    propriedades = {
        "og:type": "website",
        "og:site_name": "FalhaViva",
        "og:locale": LOCAIS[folha.idioma],
        "og:url": endereco(folha.caminhos[folha.idioma]),
        "og:title": folha.titulo,
        "og:description": folha.descricao,
        "og:image": imagem,
        "og:image:width": str(LARGURA_DA_PREVIA),
        "og:image:height": str(ALTURA_DA_PREVIA),
        "og:image:alt": site.interfaces[folha.idioma].texto("previa.imagem"),
    }
    marcas = [
        html(t'<meta property="{nome}" content="{valor}">') for nome, valor in propriedades.items()
    ]
    # Sem esta, algumas redes mostram a imagem pequena, ao lado do texto.
    return [*marcas, html(t'<meta name="twitter:card" content="summary_large_image">')]


def _scripts(site: Site, folha: Folha) -> tuple[Marcado, list[Marcado]]:
    """
    Monta as marcas dos scripts.

    O preparo é síncrono e vem antes da folha de estilo, que o faria esperar. O menu, um módulo em
    toda página, não segura nada: sem ele, o menu do celular abre e fecha do mesmo jeito. O painel,
    outro módulo, segura a primeira pintura nos navegadores que o permitem: as contagens já aparecem
    certas. A medição não segura nada: o banner flutua sobre a página e não desloca o resto.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        tuple[Marcado, list[Marcado]]: O preparo, e os módulos que a página usa.
    """
    interface = site.interfaces[folha.idioma]
    nomes = {codigo: nome_da_tecnologia(codigo, interface) for codigo in ORDEM}
    preparo = html(
        t'<script src="{site.estaticos.caminho(PREPARO)}" '
        t'data-nomes="{json.dumps(nomes, ensure_ascii=False)}" '
        t'data-coleta="{momento_em_texto(site.coletado_em)}"></script>'
    )
    modulos = [html(t'<script type="module" src="{site.estaticos.caminho(MENU)}"></script>')]
    if folha.com_painel:
        painel = site.estaticos.caminho(PAINEL)
        modulos.append(html(t'<script type="module" src="{painel}" blocking="render"></script>'))
    if site.medicao is not None:
        modulos.append(
            html(t'<script type="module" src="{site.estaticos.caminho(MEDICAO)}"></script>')
        )
    return preparo, modulos


def _cabeca(site: Site, folha: Folha) -> Marcado:
    """
    Monta o ``<head>``.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        Marcado: O ``<head>``.
    """
    fontes = [
        # O crossorigin é exigido até para fonte do próprio site: sem ele, ela é baixada duas vezes.
        html(
            t'<link rel="preload" href="{site.estaticos.caminho(fonte)}" as="font" '
            t'type="font/woff2" crossorigin>'
        )
        for fonte in (FONTE_DO_TEXTO, FONTE_DO_CODIGO)
    ]
    preparo, modulos = _scripts(site, folha)
    return html(
        t'<head><meta charset="utf-8">'
        t'<meta name="viewport" content="width=device-width, initial-scale=1">'
        t"<title>{folha.titulo}</title>"
        t'<meta name="description" content="{folha.descricao}">'
        t'<meta name="referrer" content="no-referrer">'
        t"{_marcas_de_busca(site, folha)}{_marcas_da_previa(site, folha)}"
        t'<link rel="icon" type="image/svg+xml" href="{site.estaticos.caminho(ICONE)}">'
        t'<link rel="alternate" type="application/rss+xml" title="FalhaViva" '
        t'href="{caminho(Pagina.RSS, folha.idioma)}">'
        t"{fontes}{preparo}"
        t'<link rel="stylesheet" href="{site.estaticos.caminho(ESTILO)}">{modulos}</head>'
    )


# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------


def _atual(sim: bool) -> str:
    """
    Dá o valor do ``aria-current`` de um item do menu.

    Args:
        sim (bool): Se o item é a própria página.

    Returns:
        str: O valor; ``"false"`` é o mesmo que não ter o atributo.
    """
    return "page" if sim else "false"


def _seletor(site: Site, folha: Folha) -> list[Marcado]:
    """
    Monta o seletor de idioma, PT · EN.

    O idioma da página não é uma ligação: é marcado como o atual. A sigla é o que se vê; o leitor de
    tela lê o nome, no próprio idioma.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        list[Marcado]: O ``<nav>``, ou nada com um idioma só: não haveria para onde ir.
    """
    if len(site.interfaces) < 2:
        return []
    interface = site.interfaces[folha.idioma]
    idiomas: list[Marcado] = []
    for idioma in Idioma:
        if idioma not in site.interfaces:
            continue
        etiqueta = ETIQUETAS[idioma]
        conteudo = html(
            t'<span aria-hidden="true">{idioma.value.upper()}</span>'
            t'<span class="so-para-leitor">{NOMES[idioma]}</span>'
        )
        if idioma is folha.idioma:
            idiomas.append(
                html(
                    t'<span class="idioma" lang="{etiqueta}" aria-current="page">{conteudo}</span>'
                )
            )
        else:
            idiomas.append(
                html(
                    t'<a class="idioma" href="{folha.caminhos[idioma]}" lang="{etiqueta}" '
                    t'hreflang="{etiqueta}">{conteudo}</a>'
                )
            )
    rotulo = interface.texto("menu.idioma")
    return [html(t'<nav class="seletor" aria-label="{rotulo}">{idiomas}</nav>')]


def _cabecalho(site: Site, folha: Folha) -> Marcado:
    """
    Monta o cabeçalho.

    O menu aparece duas vezes, e a folha de estilo mostra uma por largura: em linha a partir de
    760 px, e abaixo disso num ``<details>``, que abre e fecha sem script.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        Marcado: O ``<header>``, com o seletor de idioma quando o outro é gerado.
    """
    interface = site.interfaces[folha.idioma]
    inicial = caminho(Pagina.INICIAL, folha.idioma)
    rss = caminho(Pagina.RSS, folha.idioma)
    semana = interface.texto("menu.semana")
    paginas = [
        (caminho(pagina, folha.idioma), texto, _atual(folha.item_do_menu is pagina))
        for pagina, texto in (
            (Pagina.LISTA, interface.texto("menu.todas")),
            (Pagina.GLOSSARIO, interface.texto("menu.glossario")),
        )
    ]
    em_linha = [
        html(t'<a class="alvo" href="{href}" aria-current="{atual}">{texto}</a>')
        for href, texto, atual in paginas
    ]
    no_painel = [
        html(t'<li><a href="{href}" aria-current="{atual}">{texto}</a></li>')
        for href, texto, atual in paginas
    ]
    principal = interface.texto("menu.principal")
    return html(
        t'<header class="cabecalho"><div class="coluna">'
        t'<a class="marca" href="{inicial}">{_PULSO}FalhaViva</a>'
        t'<nav class="menu" aria-label="{principal}">'
        t'<a class="alvo" href="{inicial}">{semana}</a>{em_linha}'
        t'<a class="alvo" href="{rss}">RSS</a></nav>'
        t'<div class="acoes">{_seletor(site, folha)}'
        t'<nav class="menu-celular" aria-label="{principal}"><details data-menu>'
        t'<summary class="menu-botao">'
        t'<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">'
        t'<path class="traco traco-cima" d="M4 7h16"/><path class="traco traco-meio" d="M4 12h16"/>'
        t'<path class="traco traco-baixo" d="M4 17h16"/></svg>'
        t'<span class="so-para-leitor">{interface.texto("menu.icone")}</span></summary>'
        t'<ul class="menu-painel"><li><a href="{inicial}">{semana}</a></li>{no_painel}'
        t'<li><a href="{rss}">RSS</a></li></ul></details></nav></div>'
        t"</div></header>"
    )


# ---------------------------------------------------------------------------
# Aviso de dado parado
# ---------------------------------------------------------------------------


def _aviso(site: Site, interface: Interface) -> Marcado:
    """
    Monta o aviso de que o dado parou, que a folha esconde até o preparo dizer que sim.

    Ele não vai ao resumo dos buscadores: está em toda página, e quase sempre escondido.

    Args:
        site (Site): O que é igual em todas as páginas.
        interface (Interface): Os textos.

    Returns:
        Marcado: A faixa.
    """
    coleta = data_por_extenso(data_em_utc(site.coletado_em), interface.idioma)
    antes, depois = interface.em_volta("parado.consulte", "kev")
    return html(
        t'<div class="dado-parado" role="status" data-nosnippet><p class="coluna">'
        t"<strong>{interface.texto('parado.desde', data=coleta)}</strong> "
        t"{interface.texto('parado.motivo')} {antes}"
        t'<a href="{CATALOGO_KEV}" target="_blank" rel="noopener">'
        t"{interface.texto('parado.kev')}{nova_aba(interface)}</a>{depois}</p></div>"
    )


# ---------------------------------------------------------------------------
# Rodapé
# ---------------------------------------------------------------------------


def _ficha(site: Site, interface: Interface) -> Marcado:
    """
    Monta a ficha das fontes.

    Args:
        site (Site): O que é igual em todas as páginas.
        interface (Interface): Os textos.

    Returns:
        Marcado: A ``<dl>``.
    """
    return html(
        t'<dl class="ficha"><dt>{interface.texto("rodape.exploradas")}</dt>'
        t'<dd><a href="{CATALOGO_KEV}" target="_blank" rel="noopener">'
        t"{interface.texto('rodape.kev')}{nova_aba(interface)}</a> (CC0)</dd>"
        t"<dt>{interface.texto('rodape.pacotes')}</dt>"
        t'<dd><a href="{AVISOS_DO_GITHUB}" target="_blank" rel="noopener">'
        t"GitHub Advisory Database{nova_aba(interface)}</a> (CC BY 4.0)</dd>"
        t"<dt>{interface.texto('rodape.versao')}</dt>"
        t"<dd>{data_por_extenso(site.dados_de, interface.idioma)}</dd>"
        t"<dt>{interface.texto('rodape.conferencia')}</dt>"
        t"<dd>{data_por_extenso(data_em_utc(site.coletado_em), interface.idioma)}</dd></dl>"
    )


def _fora(endereco: str, texto: str, interface: Interface, lingua: str | None = None) -> Marcado:
    """
    Monta um item de grupo que leva a outro site, numa aba nova.

    Args:
        endereco (str): O endereço.
        texto (str): O texto da ligação.
        interface (Interface): Os textos.
        lingua (str | None): A etiqueta do idioma da página de destino, quando é outro.

    Returns:
        Marcado: O ``<li>``.
    """
    if lingua is None:
        return html(
            t'<li><a class="alvo" href="{endereco}" target="_blank" rel="noopener">'
            t"{texto}{nova_aba(interface)}</a></li>"
        )
    return html(
        t'<li><a class="alvo" href="{endereco}" hreflang="{lingua}" target="_blank" '
        t'rel="noopener">{texto}{nova_aba(interface)}</a></li>'
    )


def _grupo(titulo: str, itens: list[Marcado]) -> Marcado:
    """
    Monta um grupo de ligações do rodapé, com o título.

    Args:
        titulo (str): O título do grupo.
        itens (list[Marcado]): Os ``<li>``.

    Returns:
        Marcado: O grupo.
    """
    return html(t'<div class="grupo"><h2 class="grupo-titulo">{titulo}</h2><ul>{itens}</ul></div>')


def _grupos(interface: Interface) -> Marcado:
    """
    Monta os grupos de ligações do rodapé: o projeto, por onde acompanhar e as outras ferramentas.

    Args:
        interface (Interface): Os textos.

    Returns:
        Marcado: O ``<nav>``.
    """
    idioma = interface.idioma
    portugues = ETIQUETAS[Idioma.PT]
    projeto = [
        html(
            t'<li><a class="alvo" href="{caminho(Pagina.INICIAL, idioma)}">'
            t"{interface.texto('menu.semana')}</a></li>"
        ),
        html(
            t'<li><a class="alvo" href="{caminho(Pagina.GLOSSARIO, idioma)}">'
            t"{interface.texto('menu.glossario')}</a></li>"
        ),
        _fora(CODIGO, interface.texto("rodape.codigo"), interface),
    ]
    acompanhe = [
        html(t'<li><a class="alvo" href="{caminho(Pagina.RSS, idioma)}">RSS</a></li>'),
        _fora(NEWSLETTER, interface.texto("rodape.newsletter"), interface, portugues),
    ]
    outras = [
        _fora(TOKENOMETRO, interface.texto("rodape.tokenometro"), interface, portugues),
        *(_fora(enderecos[idioma], nome, interface) for nome, enderecos in VIGIAS),
    ]
    return html(
        t'<nav class="grupos" aria-label="{interface.texto("menu.rodape")}">'
        t"{_grupo(interface.texto('rodape.projeto'), projeto)}"
        t"{_grupo(interface.texto('rodape.acompanhe'), acompanhe)}"
        t"{_grupo(interface.texto('rodape.outras'), outras)}</nav>"
    )


def _legal(site: Site, interface: Interface) -> Marcado:
    """
    Monta a barra de baixo do rodapé: o aviso de marca e de vínculo, a privacidade e a licença.

    Args:
        site (Site): O que é igual em todas as páginas.
        interface (Interface): Os textos.

    Returns:
        Marcado: A barra, com "Gerenciar Cookies" quando há medição.
    """
    gerenciar: list[Marcado] = []
    if site.medicao is not None:
        gerenciar.append(
            html(
                t'<button class="alvo so-com-script" type="button" data-abre-banner>'
                t"{interface.texto('privacidade.gerenciar')}</button>"
            )
        )
    return html(
        t'<div class="legal"><p>{interface.texto("rodape.marca")} '
        t'(<a href="{TERMOS_DA_CVE}" target="_blank" rel="noopener">'
        t"{interface.texto('rodape.termos')}{nova_aba(interface)}</a>). "
        t"{interface.texto('rodape.vinculo')}</p>"
        t'<div class="legal-links">'
        t'<a class="alvo" href="{POLITICA_DE_PRIVACIDADE[interface.idioma]}" target="_blank" '
        t'rel="noopener">{interface.texto("privacidade.politica")}{nova_aba(interface)}</a>'
        t"{gerenciar}<p>{interface.texto('rodape.licenca')}</p></div></div>"
    )


def _rodape(site: Site, interface: Interface) -> Marcado:
    """
    Monta o rodapé.

    Args:
        site (Site): O que é igual em todas as páginas.
        interface (Interface): Os textos.

    Returns:
        Marcado: O ``<footer>``.
    """
    sobre = interface.texto(
        "rodape.sobre.idiomas" if len(site.interfaces) > 1 else "rodape.sobre.idioma"
    )
    return html(
        t'<footer class="rodape"><div class="coluna"><div class="rodape-topo">'
        t'<div class="sobre"><p class="marca">{_PULSO}FalhaViva</p><p>{sobre}</p>'
        t"{_ficha(site, interface)}</div>{_grupos(interface)}</div>"
        t"{_legal(site, interface)}</div></footer>"
    )


# ---------------------------------------------------------------------------
# Banner
# ---------------------------------------------------------------------------


def _banner(medicao: str, interface: Interface) -> Marcado:
    """
    Monta o banner do consentimento, escondido até o script o abrir.

    Args:
        medicao (str): O identificador da medição, já conferido.
        interface (Interface): Os textos.

    Returns:
        Marcado: A ``<section>``.
    """
    return html(
        t'<section class="banner" aria-labelledby="consentimento" data-medicao="{medicao}" hidden>'
        t'<div><div><h2 id="consentimento" tabindex="-1">'
        t'<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24">'
        t'<path d="{_COOKIE}"/></svg>{interface.texto("privacidade.titulo")}</h2>'
        t"<p>{interface.texto('privacidade.texto')} {interface.texto('privacidade.saiba')} "
        t'<a href="{POLITICA_DE_PRIVACIDADE[interface.idioma]}" target="_blank" rel="noopener">'
        t"{interface.texto('privacidade.politica')}{nova_aba(interface)}</a>.</p></div>"
        t'<div class="respostas"><button type="button" data-resposta="recusar">'
        t"{interface.texto('privacidade.recusar')}</button>"
        t'<button type="button" data-resposta="aceitar">'
        t"{interface.texto('privacidade.aceitar')}</button></div>"
        t'<button class="fechar" type="button" data-resposta="recusar" '
        t'aria-label="{interface.texto("privacidade.fechar")}">'
        t'<svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16">'
        t'<path d="M3 3L13 13M13 3L3 13"/></svg></button></div></section>'
    )


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def emoldurar(site: Site, folha: Folha) -> Marcado:
    """
    Monta uma página inteira.

    Args:
        site (Site): O que é igual em todas as páginas.
        folha (Folha): A página.

    Returns:
        Marcado: O documento.

    Raises:
        KeyError: Se o idioma da página não é gerado, ou se falta o caminho dela num que é.
    """
    interface = site.interfaces[folha.idioma]
    banner = [] if site.medicao is None else [_banner(site.medicao, interface)]
    return html(
        t'<!doctype html><html lang="{ETIQUETAS[folha.idioma]}">{_cabeca(site, folha)}'
        t"<body>{banner}{_cabecalho(site, folha)}{_aviso(site, interface)}{folha.conteudo}"
        t"{_rodape(site, interface)}</body></html>"
    )
