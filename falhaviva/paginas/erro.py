"""
A página de um endereço que não existe, uma por idioma.

Ela não diz nada sobre o endereço pedido, que pode ser qualquer texto: diz quais falhas têm página
e que a ausência de uma CVE não é sinal de segurança.
"""

from falhaviva.modelo import Modelo
from falhaviva.paginas.calendario import mes_de, mes_por_extenso
from falhaviva.paginas.enderecos import CATALOGO_KEV, Pagina, caminho
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import sem_palavra_sozinha
from falhaviva.paginas.marcacao import html
from falhaviva.paginas.moldura import Folha, Site, nova_aba

# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------


def montar_erro(modelo: Modelo, site: Site, idioma: Idioma) -> Folha:
    """
    Monta a página de erro.

    Args:
        modelo (Modelo): O modelo, de que só entra a data em que a cobertura começa.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma da página.

    Returns:
        Folha: A página, antes da moldura, que pede para não ser indexada.

    Raises:
        KeyError: Se o idioma não é gerado.
    """
    interface = site.interfaces[idioma]
    mes = mes_por_extenso(mes_de(modelo.cobertura_desde), idioma)
    return Folha(
        idioma=idioma,
        titulo=interface.texto("erro.titulo"),
        descricao=interface.texto("erro.descricao"),
        caminhos={outro: caminho(Pagina.ERRO, outro) for outro in site.interfaces},
        conteudo=html(
            t'<main class="erro"><div class="tambor"><div class="coluna">'
            t'<svg class="registro" aria-hidden="true" width="100%" height="88" '
            t'viewBox="0 0 520 88" preserveAspectRatio="none">'
            t'<rect class="semana" x="500" y="0" width="20" height="88"/>'
            t'<path class="traco" d="M0 44H520"/></svg>'
            t"<p>{sem_palavra_sozinha(interface.texto('erro.sinal'))}</p></div></div>"
            t'<div class="corpo"><div class="coluna">'
            t'<h1 class="titulo">{sem_palavra_sozinha(interface.texto("erro.chamada"))}</h1>'
            t'<p class="resumo">{sem_palavra_sozinha(interface.texto("erro.motivo"))}</p>'
            t"<p>{sem_palavra_sozinha(interface.texto('erro.quais', mes=mes))}</p>"
            t'<div class="botoes"><a class="botao" href="{caminho(Pagina.INICIAL, idioma)}">'
            t"{interface.texto('erro.semana')}</a>"
            t'<a class="botao vazado" href="{CATALOGO_KEV}" target="_blank" rel="noopener">'
            t'{interface.texto("erro.kev")}{nova_aba(interface)}</a>'
            t"</div></div></div></main>"
        ),
        indexar=False,
    )
