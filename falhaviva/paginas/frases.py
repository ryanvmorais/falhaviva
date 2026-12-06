"""
O que se diz de uma falha: nome, resumo, ação, aviso, versões e o comando que mostra a instalada.

A ação nunca passa do que as fontes dizem: sem versão corrigida registrada, a frase manda conferir
o aviso, e não afirma que existe nem que não existe correção.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from falhaviva.explicacao import Acao, tem_correcao
from falhaviva.ghsa import Pacote
from falhaviva.modelo import Item
from falhaviva.paginas.enderecos import DOMINIO_DO_NVD, dominio, registro_no_nvd
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import Chave, Interface
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_TECNOLOGIAS: Mapping[Tecnologia, Chave] = MappingProxyType(
    {
        Tecnologia.PHP: "tecnologia.php",
        Tecnologia.JAVA: "tecnologia.java",
        Tecnologia.PYTHON: "tecnologia.python",
        Tecnologia.JS: "tecnologia.js",
        Tecnologia.DOTNET: "tecnologia.dotnet",
        Tecnologia.CI: "tecnologia.ci",
        Tecnologia.LINUX: "tecnologia.linux",
        Tecnologia.DADOS: "tecnologia.dados",
        Tecnologia.OUTRAS: "tecnologia.outras",
    }
)

_ACOES_CURTAS: Mapping[Acao, Chave] = MappingProxyType(
    {
        Acao.CONTER: "acao-curta.conter",
        Acao.ATUALIZAR: "acao-curta.atualizar",
        Acao.SEM_CORRECAO: "acao-curta.sem-correcao",
        Acao.AVISO: "acao-curta.aviso",
    }
)

# As ações que a fonte sustenta por inteiro; as outras mandam conferir o aviso.
_ACOES_EM_DESTAQUE = frozenset({Acao.CONTER, Acao.ATUALIZAR})

# O nome de cada ecossistema, que é próprio e não se traduz.
_ECOSSISTEMAS: Mapping[str, str] = MappingProxyType(
    {
        "actions": "GitHub Actions",
        "composer": "Packagist",
        "erlang": "Hex",
        "go": "Go",
        "maven": "Maven",
        "npm": "npm",
        "nuget": "NuGet",
        "pip": "PyPI",
        "pub": "pub.dev",
        "rubygems": "RubyGems",
        "rust": "crates.io",
        "swift": "Swift",
    }
)

# O que separa as palavras do nome de um fabricante ("Ray-Project", "Project MONAI").
_ENTRE_PALAVRAS = re.compile(r"[\W_]+")

# O comando de cada ecossistema e a forma aceita do nome. Alguém vai colar o comando num terminal:
# nenhuma forma aceita espaço, aspas, sinal do terminal ou nome que comece por "-", que o comando
# leria como opção. As classes são explícitas porque \w aceitaria letras de outros alfabetos.
_COMANDOS: Mapping[str, tuple[str, re.Pattern[str]]] = MappingProxyType(
    {
        "pip": ("pip show {nome}", re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")),
        "npm": (
            "npm ls {nome}",
            re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*"),
        ),
        "composer": (
            "composer show {nome}",
            re.compile(r"[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*"),
        ),
        # Entre aspas: o PowerShell parte no primeiro ponto uma opção que começa por "-".
        "maven": (
            'mvn dependency:tree "-Dincludes={nome}"',
            re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*:[A-Za-z0-9][A-Za-z0-9._-]*"),
        ),
        "go": (
            "go list -m {nome}",
            re.compile(
                r"[a-z0-9][a-z0-9-]*(?:\.[a-z0-9][a-z0-9-]*)+(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*"
            ),
        ),
    }
)

# Entre as faixas que têm a mesma versão corrigida.
_ENTRE_FAIXAS = " | "


# ---------------------------------------------------------------------------
# Nome, tecnologia e resumo
# ---------------------------------------------------------------------------


def no_comeco(texto: str) -> str:
    """
    Põe no começo de uma frase, ou num título, um texto escrito para o meio dela.

    Args:
        texto (str): O texto, que não é vazio.

    Returns:
        str: O mesmo texto, com a primeira letra maiúscula.
    """
    return f"{texto[0].upper()}{texto[1:]}"


def nome_do_item(item: Item) -> str:
    """
    Dá o nome com que um item aparece nas páginas.

    Args:
        item (Item): O item.

    Returns:
        str: O fabricante e o produto, ou só o produto quando ele já diz o fabricante.
    """
    fabricante, produto = item.fabricante.casefold(), item.produto.casefold()
    palavras = _ENTRE_PALAVRAS.split(fabricante)
    if fabricante in produto or produto.split()[0] in palavras:
        return item.produto
    return f"{item.fabricante} {item.produto}"


def nome_da_tecnologia(tecnologia: Tecnologia, interface: Interface) -> str:
    """
    Dá o nome de uma tecnologia.

    Args:
        tecnologia (Tecnologia): A tecnologia.
        interface (Interface): Os textos do idioma.

    Returns:
        str: O nome.
    """
    return interface.texto(_TECNOLOGIAS[tecnologia])


def nomes_das_tecnologias(item: Item, interface: Interface) -> str:
    """
    Dá os nomes das tecnologias de um item.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        str: Os nomes, na ordem do modelo, separados por vírgula.
    """
    return ", ".join(nome_da_tecnologia(tecnologia, interface) for tecnologia in item.tecnologias)


def resumo_do_item(item: Item, idioma: Idioma) -> tuple[str, Idioma]:
    """
    Dá o resumo de um item.

    Args:
        item (Item): O item.
        idioma (Idioma): O idioma da página.

    Returns:
        tuple[str, Idioma]: O texto e o idioma em que ele está: sem resumo em português, e sempre
        em inglês, é a descrição original da fonte.
    """
    if idioma is Idioma.PT and item.resumo is not None:
        return item.resumo, Idioma.PT
    return item.descricao, Idioma.EN


# ---------------------------------------------------------------------------
# Ação
# ---------------------------------------------------------------------------


def _acao(item: Item) -> Acao:
    """
    Dá a ação de um item que atinge quem programa.

    Args:
        item (Item): O item.

    Returns:
        Acao: A ação.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    if item.acao is None:
        raise ValueError(f"{item.cve}: não tem ação")
    return item.acao


def frase_da_acao(item: Item, interface: Interface) -> str:
    """
    Dá a frase que diz o que fazer.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        str: A frase, sem ponto final.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    match _acao(item):
        case Acao.CONTER:
            return interface.texto("acao.conter")
        case Acao.ATUALIZAR:
            # Com mais de uma faixa, uma versão só estaria errada para parte de quem lê.
            if len(item.pacotes) == 1 and len(item.pacotes[0].faixas) == 1:
                (pacote,) = item.pacotes
                versao = pacote.faixas[0].corrigida
                if versao is not None:
                    return interface.texto(
                        "acao.atualizar.versao", pacote=pacote.nome, versao=versao
                    )
            return interface.texto("acao.atualizar.faixas")
        case Acao.SEM_CORRECAO:
            if len(item.pacotes) == 1:
                return interface.texto("acao.sem-correcao.pacote", pacote=item.pacotes[0].nome)
            return interface.texto("acao.sem-correcao.pacotes")
        case _:
            return interface.texto("acao.aviso")


def acao_curta(item: Item, interface: Interface) -> str:
    """
    Dá a forma curta da ação, para uma lista.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        str: A forma curta.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    return interface.texto(_ACOES_CURTAS[_acao(item)])


def acao_em_destaque(item: Item) -> bool:
    """
    Diz se a ação aparece na cor de sinal.

    Args:
        item (Item): O item.

    Returns:
        bool: Se a fonte diz o que fazer, e não só onde conferir.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    return _acao(item) in _ACOES_EM_DESTAQUE


def apoio_da_acao(item: Item, interface: Interface) -> str | None:
    """
    Dá o parágrafo que explica a ação, quando ela precisa de um.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        str: O parágrafo.
        None: Quando a frase e a lista de versões bastam.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    match _acao(item):
        case Acao.SEM_CORRECAO if len(item.pacotes) == 1:
            return interface.texto("apoio.sem-correcao.pacote")
        case Acao.SEM_CORRECAO:
            return interface.texto("apoio.sem-correcao.pacotes")
        case Acao.AVISO:
            return interface.texto("apoio.aviso")
        case _:
            return None


def passos_da_acao(item: Item, interface: Interface) -> tuple[str, ...]:
    """
    Dá os passos de uma versão maliciosa, na ordem em que valem.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        tuple[str, ...]: Os três passos; vazio para as outras ações.

    Raises:
        ValueError: Se o item não tiver ação.
    """
    if _acao(item) is not Acao.CONTER:
        return ()
    return (
        interface.texto("passo.remover"),
        interface.texto("passo.trocar"),
        # Sem versão corrigida não há lista para onde mandar.
        interface.texto("passo.atualizar" if tem_correcao(item.pacotes) else "passo.voltar"),
    )


# ---------------------------------------------------------------------------
# Aviso
# ---------------------------------------------------------------------------


def endereco_do_aviso(item: Item) -> str:
    """
    Escolhe o aviso a que a página leva.

    Args:
        item (Item): O item.

    Returns:
        str: O primeiro endereço das notas da fonte fora do NVD; sem ele, o primeiro aviso do GHSA;
        sem os dois, o registro no NVD.

    Raises:
        ValueError: Se for preciso o registro no NVD e a CVE estiver fora da forma.
    """
    for link in item.links:
        if dominio(link) != DOMINIO_DO_NVD:
            return link
    return item.avisos[0] if item.avisos else registro_no_nvd(item.cve)


def texto_do_aviso(item: Item, interface: Interface) -> str:
    """
    Dá o texto da ligação para o aviso, com o domínio dele.

    Args:
        item (Item): O item.
        interface (Interface): Os textos do idioma.

    Returns:
        str: O texto.

    Raises:
        ValueError: Se não houver aviso e a CVE estiver fora da forma.
    """
    return interface.texto("aviso.abrir", dominio=dominio(endereco_do_aviso(item)))


# ---------------------------------------------------------------------------
# Versões
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Versoes:
    """
    As versões atingidas de um pacote que têm a mesma correção.

    Attributes:
        atingidas (str): As faixas, separadas por ``|``.
        corrigida (str): A versão corrigida, ou o texto que diz que não há uma registrada.
        tem_correcao (bool): Se ``corrigida`` é uma versão.
    """

    atingidas: str
    corrigida: str
    tem_correcao: bool


def versoes_do_pacote(pacote: Pacote, interface: Interface) -> tuple[Versoes, ...]:
    """
    Lista as versões de um pacote, com a correção de cada faixa.

    Args:
        pacote (Pacote): O pacote.
        interface (Interface): Os textos do idioma.

    Returns:
        tuple[Versoes, ...]: Uma entrada por versão corrigida, na ordem em que a fonte a traz.
    """
    por_correcao: dict[str | None, list[str]] = {}
    for faixa in pacote.faixas:
        por_correcao.setdefault(faixa.corrigida, []).append(faixa.versoes)
    return tuple(
        Versoes(
            atingidas=_ENTRE_FAIXAS.join(versoes),
            corrigida=interface.texto("versao.sem-correcao") if corrigida is None else corrigida,
            tem_correcao=corrigida is not None,
        )
        for corrigida, versoes in por_correcao.items()
    )


def nome_do_ecossistema(pacote: Pacote, interface: Interface) -> str:
    """
    Dá o nome do ecossistema de um pacote.

    Args:
        pacote (Pacote): O pacote.
        interface (Interface): Os textos do idioma.

    Returns:
        str: O nome; para um que o projeto não conhece, um texto que não o nomeia.
    """
    nome = _ECOSSISTEMAS.get(pacote.ecossistema)
    return interface.texto("ecossistema.outro") if nome is None else nome


def comando_de_versao(pacote: Pacote) -> str | None:
    """
    Dá o comando que mostra a versão instalada de um pacote.

    Args:
        pacote (Pacote): O pacote.

    Returns:
        str: O comando, pronto para um terminal.
        None: Quando o ecossistema não tem comando, ou quando o nome está fora da forma dele.
    """
    if pacote.ecossistema not in _COMANDOS:
        return None
    comando, forma = _COMANDOS[pacote.ecossistema]
    if not forma.fullmatch(pacote.nome):
        return None
    return comando.format(nome=pacote.nome)
