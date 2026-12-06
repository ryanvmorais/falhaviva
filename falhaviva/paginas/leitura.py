"""
Leitura do modelo já gravado, com cada campo conferido de novo.

O arquivo pode ter sido trocado entre a coleta e a geração, e dele saem endereços, nomes de pasta e
textos de página. Um campo que falta, de outro tipo ou fora da forma derruba a leitura; um campo a
mais é ignorado, porque o formato só cresce.
"""

from collections.abc import Set as ConjuntoDe
from contextlib import suppress
from datetime import date, datetime
from enum import StrEnum

from falhaviva.campos import Leitor, ler_json
from falhaviva.classificacao import Motivo
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.explicacao import Acao, acao_dos_pacotes
from falhaviva.ghsa import Faixa, Pacote
from falhaviva.identificador import eh_identificador_cve, eh_identificador_cwe
from falhaviva.kev import eh_link
from falhaviva.modelo import FORMATO, Catalogo, Item, Modelo, momento_em_texto
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import TextosDoVerbete, Verbete, eh_codigo_de_verbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Tetos em caracteres. A coleta já conferiu cada campo com o teto dele; aqui bastam três, para um
# arquivo trocado não levar um texto sem fim a uma página.
_MAXIMO_CURTO = 50
_MAXIMO_TEXTO = 4_000
_MAXIMO_ENDERECO = 2_000


# ---------------------------------------------------------------------------
# Campos
# ---------------------------------------------------------------------------


def _ler_data(leitor: Leitor, campo: str) -> date:
    """
    Lê uma data na forma em que o modelo a escreve.

    Args:
        leitor (Leitor): O leitor do objeto.
        campo (str): O nome do campo.

    Returns:
        date: A data.

    Raises:
        ErroDeColeta: Se o campo não for uma data ``AAAA-MM-DD``.
    """
    texto = leitor.texto(campo, _MAXIMO_CURTO)
    with suppress(ValueError):
        data = date.fromisoformat(texto)
        # A volta recusa as outras formas da ISO 8601, que o fromisoformat também aceita.
        if data.isoformat() == texto:
            return data
    leitor.falhar(campo, "não é uma data AAAA-MM-DD")


def _ler_momento(leitor: Leitor, campo: str) -> datetime:
    """
    Lê um momento na forma em que o modelo o escreve.

    Args:
        leitor (Leitor): O leitor do objeto.
        campo (str): O nome do campo.

    Returns:
        datetime: O momento, em UTC.

    Raises:
        ErroDeColeta: Se o campo não for um momento em UTC, com milissegundos e ``Z``.
    """
    texto = leitor.texto(campo, _MAXIMO_CURTO)
    with suppress(ValueError):
        momento = datetime.fromisoformat(texto)
        # A volta recusa o que não tem fuso, o que tem outro e as outras formas da ISO 8601.
        if momento_em_texto(momento) == texto:
            return momento
    leitor.falhar(campo, "não é um momento em UTC, com milissegundos e Z")


def _ler_cwes(leitor: Leitor) -> tuple[str, ...]:
    """
    Lê os CWEs de um item ou de um verbete.

    Args:
        leitor (Leitor): O leitor do objeto.

    Returns:
        tuple[str, ...]: Os identificadores, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se o campo não for uma lista de identificadores CWE.
    """
    campo = "cwes"
    cwes = []
    for valor in leitor.lista(campo):
        cwe = leitor.conferir_texto(campo, valor, _MAXIMO_CURTO)
        if not eh_identificador_cwe(cwe):
            leitor.falhar(campo, "tem um valor que não é um identificador CWE")
        cwes.append(cwe)
    return tuple(cwes)


def _ler_enderecos(leitor: Leitor, campo: str) -> tuple[str, ...]:
    """
    Lê uma lista de endereços.

    Args:
        leitor (Leitor): O leitor do item.
        campo (str): O nome do campo.

    Returns:
        tuple[str, ...]: Os endereços, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se o campo não for uma lista de endereços que podem virar link.
    """
    enderecos = []
    for valor in leitor.lista(campo):
        endereco = leitor.conferir_texto(campo, valor, _MAXIMO_ENDERECO)
        if not eh_link(endereco):
            leitor.falhar(campo, "tem um endereço que não é https, ou com usuário ou porta")
        enderecos.append(endereco)
    return tuple(enderecos)


def _ler_codigos[Codigo: StrEnum](
    leitor: Leitor, campo: str, codigos: type[Codigo]
) -> tuple[Codigo, ...]:
    """
    Lê uma lista de códigos de uma lista fechada.

    Args:
        leitor (Leitor): O leitor do item.
        campo (str): O nome do campo.
        codigos (type[Codigo]): A lista fechada.

    Returns:
        tuple[Codigo, ...]: Os códigos, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se o campo não for uma lista, ou se um código for desconhecido ou repetido.
    """
    lidos: list[Codigo] = []
    for valor in leitor.lista(campo):
        texto = leitor.conferir_texto(campo, valor, _MAXIMO_CURTO)
        if texto not in codigos:
            leitor.falhar(campo, "tem um código desconhecido")
        codigo = codigos(texto)
        if codigo in lidos:
            leitor.falhar(campo, f"{codigo} está repetido")
        lidos.append(codigo)
    return tuple(lidos)


# ---------------------------------------------------------------------------
# Glossário
# ---------------------------------------------------------------------------


def _ler_textos_do_verbete(leitor: Leitor) -> TextosDoVerbete:
    """
    Lê os textos de um verbete num idioma.

    Args:
        leitor (Leitor): O leitor do idioma.

    Returns:
        TextosDoVerbete: Os textos.

    Raises:
        ErroDeColeta: Se um texto não passar na conferência.
    """
    return TextosDoVerbete(
        nome=leitor.texto("nome", _MAXIMO_TEXTO),
        o_que_e=leitor.texto("o_que_e", _MAXIMO_TEXTO),
        o_que_permite=leitor.texto("o_que_permite", _MAXIMO_TEXTO),
        como_evitar=leitor.texto("como_evitar", _MAXIMO_TEXTO),
    )


def _ler_glossario(raiz: Leitor) -> tuple[Verbete, ...]:
    """
    Lê os verbetes.

    Args:
        raiz (Leitor): O leitor da raiz.

    Returns:
        tuple[Verbete, ...]: Os verbetes, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se um verbete não passar na conferência ou estiver repetido.
    """
    verbetes: dict[str, Verbete] = {}
    for posicao, valor in enumerate(raiz.lista("glossario"), start=1):
        por_posicao = Leitor.de_objeto(valor, raiz.etapa, f"verbete {posicao}")
        codigo = por_posicao.texto("codigo", _MAXIMO_CURTO)
        if not eh_codigo_de_verbete(codigo):
            por_posicao.falhar("codigo", "não tem a forma de um código")
        # Daqui em diante o código está conferido e pode ir na mensagem.
        leitor = Leitor(por_posicao.valores, raiz.etapa, f"verbete {codigo}")
        if codigo in verbetes:
            leitor.falhar("codigo", "está repetido")
        verbetes[codigo] = Verbete(
            codigo=codigo,
            cwes=_ler_cwes(leitor),
            pt=_ler_textos_do_verbete(leitor.objeto("pt")),
            en=_ler_textos_do_verbete(leitor.objeto("en")) if "en" in leitor.valores else None,
        )
    return tuple(verbetes.values())


# ---------------------------------------------------------------------------
# Itens
# ---------------------------------------------------------------------------


def _ler_pacotes(leitor: Leitor) -> tuple[Pacote, ...]:
    """
    Lê os pacotes de um item.

    Args:
        leitor (Leitor): O leitor do item.

    Returns:
        tuple[Pacote, ...]: Os pacotes, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se um pacote não passar na conferência ou não tiver faixa.
    """
    pacotes = []
    for posicao, valor in enumerate(leitor.lista("pacotes"), start=1):
        pacote = Leitor.de_objeto(valor, leitor.etapa, f"{leitor.onde}: pacote {posicao}")
        faixas = []
        for numero, objeto in enumerate(pacote.lista("faixas"), start=1):
            faixa = Leitor.de_objeto(objeto, pacote.etapa, f"{pacote.onde}: faixa {numero}")
            faixas.append(
                Faixa(
                    faixa.texto("versoes", _MAXIMO_TEXTO),
                    faixa.texto_ou_nulo("corrigida", _MAXIMO_TEXTO),
                )
            )
        if not faixas:
            pacote.falhar("faixas", "está vazio")
        pacotes.append(
            Pacote(
                pacote.texto("ecossistema", _MAXIMO_CURTO),
                pacote.texto("nome", _MAXIMO_TEXTO),
                tuple(faixas),
            )
        )
    return tuple(pacotes)


def _ler_tipos(leitor: Leitor, codigos: ConjuntoDe[str]) -> tuple[str, ...]:
    """
    Lê os tipos de um item.

    Args:
        leitor (Leitor): O leitor do item.
        codigos (ConjuntoDe[str]): Os códigos dos verbetes do modelo.

    Returns:
        tuple[str, ...]: Os códigos, o principal primeiro.

    Raises:
        ErroDeColeta: Se o campo não for uma lista, ou se um tipo não tiver verbete ou se repetir.
    """
    campo = "tipos"
    tipos: list[str] = []
    for valor in leitor.lista(campo):
        tipo = leitor.conferir_texto(campo, valor, _MAXIMO_CURTO)
        if tipo not in codigos:
            leitor.falhar(campo, "tem um código sem verbete")
        if tipo in tipos:
            leitor.falhar(campo, f"{tipo} está repetido")
        tipos.append(tipo)
    return tuple(tipos)


def _ler_acao(leitor: Leitor) -> Acao | None:
    """
    Lê a ação de um item.

    Args:
        leitor (Leitor): O leitor do item.

    Returns:
        Acao: A ação que cabe.
        None: Quando o item não atinge quem programa.

    Raises:
        ErroDeColeta: Se o campo não existir ou for um código desconhecido.
    """
    campo = "acao"
    texto = leitor.texto_ou_nulo(campo, _MAXIMO_CURTO)
    if texto is None:
        return None
    if texto not in Acao:
        leitor.falhar(campo, "é um código desconhecido")
    return Acao(texto)


def _ler_item(leitor: Leitor, cve: str, codigos: ConjuntoDe[str]) -> Item:
    """
    Lê os campos de um item.

    Args:
        leitor (Leitor): O leitor do item.
        cve (str): O identificador já conferido.
        codigos (ConjuntoDe[str]): Os códigos dos verbetes do modelo.

    Returns:
        Item: O item.

    Raises:
        ErroDeColeta: Se um campo não passar na conferência, ou se dois se contradisserem.
    """
    resumo = leitor.objeto("resumo")
    item = Item(
        cve=cve,
        entrada=_ler_data(leitor, "entrada"),
        fabricante=leitor.texto("fabricante", _MAXIMO_TEXTO),
        produto=leitor.texto("produto", _MAXIMO_TEXTO),
        nome=leitor.texto("nome", _MAXIMO_TEXTO),
        descricao=leitor.texto("descricao", _MAXIMO_TEXTO),
        cwes=_ler_cwes(leitor),
        ransomware=leitor.booleano("ransomware"),
        links=_ler_enderecos(leitor, "links"),
        avisos=_ler_enderecos(leitor, "avisos"),
        motivos=_ler_codigos(leitor, "motivos", Motivo),
        tecnologias=_ler_codigos(leitor, "tecnologias", Tecnologia),
        pacotes=_ler_pacotes(leitor),
        tipos=_ler_tipos(leitor, codigos),
        resumo=resumo.texto("pt", _MAXIMO_TEXTO) if "pt" in resumo.valores else None,
        acao=_ler_acao(leitor),
        sem_suporte=leitor.booleano("sem_suporte"),
    )
    # Quem atinge tem página, e a página precisa de uma tecnologia e de uma ação.
    if leitor.booleano("atinge") is not item.atinge:
        leitor.falhar("atinge", "não concorda com motivos")
    if bool(item.tecnologias) is not item.atinge:
        leitor.falhar("tecnologias", "não concorda com motivos")
    if (item.acao is not None) is not item.atinge:
        leitor.falhar("acao", "não concorda com motivos")
    # A frase da ação sai dos pacotes: com outra ação, ela prometeria uma versão que não existe.
    if item.acao not in (None, Acao.CONTER, acao_dos_pacotes(item.pacotes)):
        leitor.falhar("acao", "não concorda com pacotes")
    return item


def _ler_itens(raiz: Leitor, desde: date, codigos: ConjuntoDe[str]) -> tuple[Item, ...]:
    """
    Lê os itens.

    Args:
        raiz (Leitor): O leitor da raiz.
        desde (date): A data inicial da cobertura.
        codigos (ConjuntoDe[str]): Os códigos dos verbetes do modelo.

    Returns:
        tuple[Item, ...]: Os itens, na ordem do arquivo.

    Raises:
        ErroDeColeta: Se um item não passar na conferência, estiver repetido ou tiver entrado antes
            da cobertura.
    """
    itens: dict[str, Item] = {}
    for posicao, valor in enumerate(raiz.lista("itens"), start=1):
        por_posicao = Leitor.de_objeto(valor, raiz.etapa, f"item {posicao}")
        cve = por_posicao.texto("cve", _MAXIMO_CURTO)
        if not eh_identificador_cve(cve):
            por_posicao.falhar("cve", "não é um identificador CVE")
        # Daqui em diante a CVE está conferida e pode ir na mensagem.
        leitor = Leitor(por_posicao.valores, raiz.etapa, cve)
        if cve in itens:
            leitor.falhar("cve", "está repetido")
        itens[cve] = _ler_item(leitor, cve, codigos)
        # O registro não tem traço antes da cobertura: a falha sumiria dele.
        if itens[cve].entrada < desde:
            leitor.falhar("entrada", "é de antes da cobertura")
    return tuple(itens.values())


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------


def ler_modelo(corpo: bytes) -> Modelo:
    """
    Lê e confere o modelo.

    Args:
        corpo (bytes): O conteúdo do arquivo.

    Returns:
        Modelo: O modelo, igual ao que a coleta gravou.

    Raises:
        ErroDeColeta: Se o arquivo não for um modelo deste formato, ou se um campo não passar na
            conferência.
    """
    etapa = Etapa.MODELO
    raiz = Leitor.de_objeto(ler_json(corpo, etapa, "o arquivo"), etapa, "raiz")
    # O formato vem primeiro: noutro, os demais campos podem ter outro sentido.
    formato = raiz.inteiro("formato")
    if formato != FORMATO:
        raise ErroDeColeta(etapa, f"raiz: campo formato: não é {FORMATO}")
    catalogo = raiz.objeto("catalogo")
    glossario = _ler_glossario(raiz)
    cobertura_desde = _ler_data(raiz, "cobertura_desde")
    return Modelo(
        formato=formato,
        cobertura_desde=cobertura_desde,
        coletado_em=_ler_momento(raiz, "coletado_em"),
        catalogo=Catalogo(
            catalogo.texto("versao", _MAXIMO_CURTO), _ler_momento(catalogo, "publicado_em")
        ),
        itens=_ler_itens(raiz, cobertura_desde, {verbete.codigo for verbete in glossario}),
        glossario=glossario,
    )
