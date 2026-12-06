"""
Leitura dos textos do projeto: o glossário dos tipos de falha e os resumos por CVE.

Os dois arquivos TOML ficam na pasta ``textos/`` e são conferidos por inteiro a cada leitura, na
coleta e na suíte. O que está fora da forma derruba a leitura; o que falta explicar não é erro.
"""

import hashlib
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from falhaviva.campos import Leitor
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.identificador import (
    eh_identificador_cve,
    eh_identificador_cwe,
    ordem_da_cve,
    ordem_do_cwe,
)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A pasta tem o nome deste módulo e não tem __init__.py: o import acha o módulo primeiro.
PASTA = Path(__file__).with_name("textos")
_GLOSSARIO = "glossario.toml"
_RESUMOS = "resumos.toml"

# Tetos em caracteres (spec 002, "Leitura dos textos").
_MAXIMO_CODIGO = 40
_MAXIMO_NOME = 40
_MAXIMO_EXPLICACAO = 300
_MAXIMO_RESUMO = 220
_MAXIMO_CWE = 30
_MAXIMO_IMPRESSAO = 30

# O código vai ao modelo, e uma apresentação pode usá-lo num endereço.
_FORMA_CODIGO = re.compile(r"[a-z]+(?:-[a-z]+)*")

# O bastante para uma mudança de texto aparecer; não é defesa contra adulteração (spec 002, ADR-2).
_DIGITOS_DA_IMPRESSAO = 16
_FORMA_IMPRESSAO = re.compile(rf"[0-9a-f]{{{_DIGITOS_DA_IMPRESSAO}}}")

# Um texto do projeto não leva marcação nem endereço: ele vai a uma página, e um endereço poderia
# apontar para código de exploração.
_FORMA_MARCACAO = re.compile(r"[<>]")
_FORMA_ENDERECO = re.compile(r"://|www\.", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextosDoVerbete:
    """
    Os textos de um verbete num idioma.

    Attributes:
        nome (str): O nome curto.
        o_que_e (str): O que é a falha.
        o_que_permite (str): O que ela permite a quem ataca.
        como_evitar (str): Como não a repetir no código.
    """

    nome: str
    o_que_e: str
    o_que_permite: str
    como_evitar: str


@dataclass(frozen=True, slots=True)
class Verbete:
    """
    Um tipo de falha do glossário.

    Attributes:
        codigo (str): O código estável do tipo.
        cwes (tuple[str, ...]): Os CWEs que o verbete reúne, em ordem numérica.
        pt (TextosDoVerbete): Os textos em português.
        en (TextosDoVerbete | None): Os textos em inglês, ou ``None`` enquanto não há.
    """

    codigo: str
    cwes: tuple[str, ...]
    pt: TextosDoVerbete
    en: TextosDoVerbete | None = None


@dataclass(frozen=True, slots=True)
class Resumo:
    """
    O resumo de uma CVE.

    Attributes:
        descricao (str): A impressão da descrição da fonte de que o resumo partiu.
        maliciosa (bool): Se a fonte diz que uma versão maliciosa foi publicada sem dar o CWE-506.
        texto (str): O resumo, em português.
    """

    descricao: str
    maliciosa: bool
    texto: str


@dataclass(frozen=True, slots=True)
class Textos:
    """
    Os textos do projeto, lidos e conferidos.

    Attributes:
        verbetes (tuple[Verbete, ...]): Os verbetes, em ordem de código.
        sem_verbete (frozenset[str]): Os CWEs que ficam sem verbete, por decisão.
        resumos (Mapping[str, Resumo]): O resumo de cada CVE, em ordem de CVE.
    """

    verbetes: tuple[Verbete, ...]
    sem_verbete: frozenset[str]
    resumos: Mapping[str, Resumo]


# ---------------------------------------------------------------------------
# Impressão
# ---------------------------------------------------------------------------


def juntar_espacos(texto: str) -> str:
    """
    Deixa um texto na forma em que os espaços não contam.

    Serve só para comparar; o texto que vai ao modelo é o da fonte.

    Args:
        texto (str): O texto.

    Returns:
        str: O texto com cada sequência de espaços trocada por um espaço, sem os das pontas.
    """
    return " ".join(texto.split())


def tirar_impressao(descricao: str) -> str:
    """
    Calcula a impressão de uma descrição da fonte.

    Args:
        descricao (str): A descrição, como a fonte a escreve.

    Returns:
        str: Os 16 primeiros dígitos hexadecimais do SHA-256 da descrição, a menos de espaços.
    """
    resumo = hashlib.sha256(juntar_espacos(descricao).encode("utf-8"))
    return resumo.hexdigest()[:_DIGITOS_DA_IMPRESSAO]


# ---------------------------------------------------------------------------
# Conferência comum
# ---------------------------------------------------------------------------


def ler_toml(corpo: bytes, arquivo: str, etapa: Etapa = Etapa.TEXTOS) -> Leitor:
    """
    Lê um arquivo TOML em UTF-8.

    Args:
        corpo (bytes): O conteúdo do arquivo.
        arquivo (str): O nome do arquivo, citado na falha.
        etapa (Etapa, optional): A etapa citada na falha. Padrão: ``Etapa.TEXTOS``.

    Returns:
        Leitor: O leitor da raiz.

    Raises:
        ErroDeColeta: Se o conteúdo não for UTF-8 ou não for um TOML válido, o que inclui a tabela
            repetida, ou for aninhado demais.
    """
    try:
        raiz = tomllib.loads(corpo.decode("utf-8"))
    except tomllib.TOMLDecodeError as erro:
        # Só a linha: a mensagem original pode repetir uma chave do arquivo.
        mensagem = f"{arquivo}: linha {erro.lineno}: não é um TOML válido"
        raise ErroDeColeta(etapa, mensagem) from None
    except ValueError, RecursionError:
        # ValueError cobre o UnicodeDecodeError e o inteiro com dígitos demais.
        mensagem = f"{arquivo}: não é um TOML válido em UTF-8"
        raise ErroDeColeta(etapa, mensagem) from None
    return Leitor(raiz, etapa, arquivo)


def conferir_chaves(leitor: Leitor, conhecidas: frozenset[str]) -> None:
    """
    Recusa chave que o projeto não conhece.

    A fonte aqui é o próprio repositório: uma chave estranha é erro de digitação.

    Args:
        leitor (Leitor): O leitor da tabela.
        conhecidas (frozenset[str]): As chaves aceitas.

    Raises:
        ErroDeColeta: Se houver outra chave.
    """
    if not leitor.valores.keys() <= conhecidas:
        raise ErroDeColeta(leitor.etapa, f"{leitor.onde}: tem chave desconhecida")


def ler_texto(leitor: Leitor, campo: str, maximo: int) -> str:
    """
    Lê um texto do projeto, que vai ao modelo ou a uma página.

    Args:
        leitor (Leitor): O leitor da tabela.
        campo (str): O nome do campo.
        maximo (int): O tamanho máximo, em caracteres.

    Returns:
        str: O texto, sem mudança.

    Raises:
        ErroDeColeta: Se o texto não passar na conferência.
    """
    texto = leitor.texto(campo, maximo)
    if texto != juntar_espacos(texto):
        leitor.falhar(campo, "tem espaço nas pontas, repetido ou diferente do comum")
    if _FORMA_MARCACAO.search(texto):
        leitor.falhar(campo, "tem < ou >")
    if _FORMA_ENDERECO.search(texto):
        leitor.falhar(campo, "tem endereço")
    return texto


# ---------------------------------------------------------------------------
# Glossário
# ---------------------------------------------------------------------------


def eh_codigo_de_verbete(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um código de verbete.

    Args:
        texto (str): O texto a conferir.

    Returns:
        bool: ``True`` só para letras minúsculas do ASCII, com hífens simples no meio.
    """
    return _FORMA_CODIGO.fullmatch(texto) is not None


def _ler_cwes(leitor: Leitor, campo: str) -> tuple[str, ...]:
    """
    Lê uma lista de CWEs.

    Args:
        leitor (Leitor): O leitor da tabela.
        campo (str): O nome do campo.

    Returns:
        tuple[str, ...]: Os identificadores, em ordem numérica.

    Raises:
        ErroDeColeta: Se houver um valor que não é um CWE, um repetido ou um fora da ordem.
    """
    cwes: list[str] = []
    for valor in leitor.lista(campo):
        cwe = leitor.conferir_texto(campo, valor, _MAXIMO_CWE)
        if not eh_identificador_cwe(cwe):
            leitor.falhar(campo, "tem um valor que não é um identificador CWE")
        if cwe in cwes:
            leitor.falhar(campo, f"{cwe} está repetido")
        if cwes and ordem_do_cwe(cwe) < ordem_do_cwe(cwes[-1]):
            leitor.falhar(campo, f"{cwe} está fora da ordem numérica")
        cwes.append(cwe)
    return tuple(cwes)


def _ler_textos_do_verbete(leitor: Leitor) -> TextosDoVerbete:
    """
    Lê os textos de um verbete num idioma.

    Args:
        leitor (Leitor): O leitor da tabela do idioma.

    Returns:
        TextosDoVerbete: Os textos.

    Raises:
        ErroDeColeta: Se um texto não passar na conferência.
    """
    conferir_chaves(leitor, frozenset({"nome", "o_que_e", "o_que_permite", "como_evitar"}))
    return TextosDoVerbete(
        nome=ler_texto(leitor, "nome", _MAXIMO_NOME),
        o_que_e=ler_texto(leitor, "o_que_e", _MAXIMO_EXPLICACAO),
        o_que_permite=ler_texto(leitor, "o_que_permite", _MAXIMO_EXPLICACAO),
        como_evitar=ler_texto(leitor, "como_evitar", _MAXIMO_EXPLICACAO),
    )


def _ler_verbete(leitor: Leitor, codigo: str) -> Verbete:
    """
    Lê um verbete.

    Args:
        leitor (Leitor): O leitor do verbete.
        codigo (str): O código já conferido.

    Returns:
        Verbete: O verbete.

    Raises:
        ErroDeColeta: Se um campo não passar na conferência.
    """
    conferir_chaves(leitor, frozenset({"codigo", "cwes", "pt", "en"}))
    cwes = _ler_cwes(leitor, "cwes")
    if not cwes:
        leitor.falhar("cwes", "está vazio")
    return Verbete(
        codigo=codigo,
        cwes=cwes,
        pt=_ler_textos_do_verbete(leitor.objeto("pt")),
        en=_ler_textos_do_verbete(leitor.objeto("en")) if "en" in leitor.valores else None,
    )


def ler_glossario(corpo: bytes) -> tuple[tuple[Verbete, ...], frozenset[str]]:
    """
    Lê e confere o glossário.

    Args:
        corpo (bytes): O conteúdo do arquivo.

    Returns:
        tuple[tuple[Verbete, ...], frozenset[str]]: Os verbetes, em ordem de código, e os CWEs sem
        verbete.

    Raises:
        ErroDeColeta: Se o arquivo ou um verbete não passar na conferência.
    """
    raiz = ler_toml(corpo, _GLOSSARIO)
    conferir_chaves(raiz, frozenset({"sem_verbete", "verbete"}))

    # 1. Os verbetes, e de quem é cada CWE
    verbetes: list[Verbete] = []
    codigos: set[str] = set()
    cwes: set[str] = set()
    for posicao, valor in enumerate(raiz.lista("verbete"), start=1):
        onde = f"{_GLOSSARIO}: verbete {posicao}"
        por_posicao = Leitor.de_objeto(valor, raiz.etapa, onde)
        codigo = por_posicao.texto("codigo", _MAXIMO_CODIGO)
        if not eh_codigo_de_verbete(codigo):
            por_posicao.falhar("codigo", "não tem a forma de um código")

        # Daqui em diante o código está conferido e pode ir na mensagem.
        leitor = Leitor(por_posicao.valores, raiz.etapa, f"{_GLOSSARIO}: {codigo}")
        if codigo in codigos:
            leitor.falhar("codigo", "está repetido")
        if verbetes and codigo < verbetes[-1].codigo:
            leitor.falhar("codigo", "está fora da ordem alfabética")
        codigos.add(codigo)
        verbete = _ler_verbete(leitor, codigo)
        for cwe in verbete.cwes:
            if cwe in cwes:
                leitor.falhar("cwes", f"{cwe} já está em outro verbete")
        cwes.update(verbete.cwes)
        verbetes.append(verbete)

    # 2. Os sem verbete, que não podem ter um
    sem_verbete = _ler_cwes(raiz, "sem_verbete")
    for cwe in sem_verbete:
        if cwe in cwes:
            raiz.falhar("sem_verbete", f"{cwe} tem verbete")
    return tuple(verbetes), frozenset(sem_verbete)


# ---------------------------------------------------------------------------
# Resumos
# ---------------------------------------------------------------------------


def _ler_resumo(leitor: Leitor) -> Resumo:
    """
    Lê um resumo.

    Args:
        leitor (Leitor): O leitor do resumo.

    Returns:
        Resumo: O resumo.

    Raises:
        ErroDeColeta: Se um campo não passar na conferência.
    """
    conferir_chaves(leitor, frozenset({"descricao", "maliciosa", "pt"}))
    descricao = leitor.texto("descricao", _MAXIMO_IMPRESSAO)
    if not _FORMA_IMPRESSAO.fullmatch(descricao):
        leitor.falhar("descricao", "não tem 16 dígitos hexadecimais minúsculos")
    maliciosa = "maliciosa" in leitor.valores
    if maliciosa and leitor.valores["maliciosa"] is not True:
        leitor.falhar("maliciosa", "só pode ser true")
    return Resumo(descricao, maliciosa, ler_texto(leitor, "pt", _MAXIMO_RESUMO))


def ler_resumos(corpo: bytes) -> Mapping[str, Resumo]:
    """
    Lê e confere os resumos.

    Args:
        corpo (bytes): O conteúdo do arquivo.

    Returns:
        Mapping[str, Resumo]: O resumo de cada CVE, em ordem de CVE.

    Raises:
        ErroDeColeta: Se o arquivo ou um resumo não passar na conferência.
    """
    raiz = ler_toml(corpo, _RESUMOS)
    resumos: dict[str, Resumo] = {}
    anterior = ""
    for posicao, (cve, valor) in enumerate(raiz.valores.items(), start=1):
        if not eh_identificador_cve(cve):
            mensagem = f"{_RESUMOS}: resumo {posicao}: não é de um identificador CVE"
            raise ErroDeColeta(raiz.etapa, mensagem)
        leitor = Leitor.de_objeto(valor, raiz.etapa, f"{_RESUMOS}: {cve}")
        if anterior and ordem_da_cve(cve) < ordem_da_cve(anterior):
            raise ErroDeColeta(raiz.etapa, f"{leitor.onde}: está fora da ordem de CVE")
        anterior = cve
        resumos[cve] = _ler_resumo(leitor)
    return MappingProxyType(resumos)


# ---------------------------------------------------------------------------
# Arquivos
# ---------------------------------------------------------------------------


def abrir(pasta: Path, arquivo: str, etapa: Etapa = Etapa.TEXTOS) -> bytes:
    """
    Lê os bytes de um arquivo de textos.

    Args:
        pasta (Path): A pasta dos textos.
        arquivo (str): O nome do arquivo.
        etapa (Etapa, optional): A etapa citada na falha. Padrão: ``Etapa.TEXTOS``.

    Returns:
        bytes: O conteúdo.

    Raises:
        ErroDeColeta: Se o arquivo não puder ser lido.
    """
    try:
        return (pasta / arquivo).read_bytes()
    except OSError:
        # Sem encadear: a exceção original traz o caminho da máquina.
        raise ErroDeColeta(etapa, f"{arquivo}: não pode ser lido") from None


def carregar_textos(pasta: Path = PASTA) -> Textos:
    """
    Lê e confere os dois arquivos de textos.

    Args:
        pasta (Path, optional): A pasta dos textos. Padrão: a do pacote.

    Returns:
        Textos: Os textos.

    Raises:
        ErroDeColeta: Se um arquivo não puder ser lido ou não passar na conferência.
    """
    verbetes, sem_verbete = ler_glossario(abrir(pasta, _GLOSSARIO))
    return Textos(verbetes, sem_verbete, ler_resumos(abrir(pasta, _RESUMOS)))
