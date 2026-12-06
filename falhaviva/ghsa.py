"""
Leitura dos avisos do GitHub Advisory Database (GHSA).

Recebe a resposta já baixada da consulta por uma CVE e devolve os pacotes que os avisos revisados
apontam. As referências, a descrição e os créditos do aviso não são lidos: as referências podem
levar a código de exploração.
"""

from dataclasses import dataclass

from falhaviva.campos import Leitor, ler_json
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.identificador import eh_identificador_ghsa

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O tamanho da página pedida à API, que é o máximo dela. Uma resposta cheia poderia ter outra
# página, e os avisos da seguinte se perderiam.
AVISOS_POR_PAGINA = 100

# O endereço público de um aviso; o identificador conferido entra no fim.
_ENDERECO_DO_AVISO = "https://github.com/advisories/"

# Tetos em caracteres, com folga sobre o maior valor medido (spec 001, "Conferência de campos").
_MAXIMO_TIPO = 30
_MAXIMO_IDENTIFICADOR = 30
_MAXIMO_DATA = 40
_MAXIMO_ECOSSISTEMA = 50
_MAXIMO_PACOTE = 300
_MAXIMO_VERSOES = 200
_MAXIMO_CORRIGIDA = 100
_MAXIMO_FAIXAS = 2_000


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Faixa:
    """
    Uma faixa de versões afetadas de um pacote.

    Attributes:
        versoes (str): A expressão do GHSA (``">= 19.0.0, < 19.0.1"``).
        corrigida (str | None): A primeira versão corrigida, ou ``None`` quando não há.
    """

    versoes: str
    corrigida: str | None


@dataclass(frozen=True, slots=True)
class Pacote:
    """
    Um pacote afetado.

    Attributes:
        ecossistema (str): O ecossistema, como o GHSA o escreve.
        nome (str): O nome do pacote no registro.
        faixas (tuple[Faixa, ...]): As faixas afetadas, na ordem da fonte e sem repetição.
    """

    ecossistema: str
    nome: str
    faixas: tuple[Faixa, ...]


@dataclass(frozen=True, slots=True)
class AvisosDaCve:
    """
    O que o GHSA diz de uma CVE.

    Attributes:
        avisos (tuple[str, ...]): O endereço de cada aviso revisado, na ordem da fonte.
        pacotes (tuple[Pacote, ...]): Os pacotes de todos eles, por ecossistema e nome.
    """

    avisos: tuple[str, ...]
    pacotes: tuple[Pacote, ...]


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------


def _vale(aviso: Leitor, cve: str) -> bool:
    """
    Diz se um aviso conta: revisado, não retirado e da CVE consultada.

    A consulta já pede só os revisados; a conferência aqui não depende de um padrão da API.

    Args:
        aviso (Leitor): O leitor do aviso.
        cve (str): A CVE consultada.

    Returns:
        bool: Se os pacotes do aviso entram no resultado.

    Raises:
        ErroDeColeta: Se um dos campos que decidem não passar na conferência.
    """
    if aviso.texto("type", _MAXIMO_TIPO) != "reviewed":
        return False
    if aviso.texto_ou_nulo("withdrawn_at", _MAXIMO_DATA) is not None:
        return False
    return aviso.texto_ou_nulo("cve_id", _MAXIMO_IDENTIFICADOR) == cve


def _ler_endereco(aviso: Leitor) -> str:
    """
    Monta o endereço de um aviso a partir do identificador.

    Args:
        aviso (Leitor): O leitor do aviso.

    Returns:
        str: O endereço público do aviso.

    Raises:
        ErroDeColeta: Se o identificador não tiver a forma do GHSA.
    """
    campo = "ghsa_id"
    identificador = aviso.texto(campo, _MAXIMO_IDENTIFICADOR)
    if not eh_identificador_ghsa(identificador):
        aviso.falhar(campo, "não é um identificador GHSA")
    return f"{_ENDERECO_DO_AVISO}{identificador}"


def ler_avisos(corpo: bytes, cve: str) -> AvisosDaCve:
    """
    Lê a resposta da consulta ao GHSA por uma CVE.

    Args:
        corpo (bytes): O JSON da resposta, como chegou.
        cve (str): A CVE consultada, já conferida.

    Returns:
        AvisosDaCve: Os avisos que contam e os pacotes deles; vazio quando nenhum conta.

    Raises:
        ErroDeColeta: Se a resposta ou um aviso que conta não passar na conferência.
    """
    etapa = Etapa.AVISOS
    valor = ler_json(corpo, etapa)
    if not isinstance(valor, list):
        raise ErroDeColeta(etapa, f"{cve}: a resposta não é uma lista")
    if len(valor) >= AVISOS_POR_PAGINA:
        raise ErroDeColeta(etapa, f"{cve}: a resposta encheu a página e pode estar cortada")

    avisos: list[str] = []
    # O dicionário de dentro faz de conjunto ordenado: tira a faixa repetida e mantém a ordem.
    faixas: dict[tuple[str, str], dict[Faixa, None]] = {}
    for posicao, objeto in enumerate(valor, start=1):
        onde = f"{cve}: aviso {posicao}"
        aviso = Leitor.de_objeto(objeto, etapa, onde)
        if not _vale(aviso, cve):
            continue
        avisos.append(_ler_endereco(aviso))
        for numero, afetado in enumerate(aviso.lista("vulnerabilities", _MAXIMO_FAIXAS), start=1):
            leitor = Leitor.de_objeto(afetado, etapa, f"{onde}: faixa {numero}")
            pacote = leitor.objeto("package")
            chave = (
                pacote.texto("ecosystem", _MAXIMO_ECOSSISTEMA),
                pacote.texto("name", _MAXIMO_PACOTE),
            )
            faixa = Faixa(
                leitor.texto("vulnerable_version_range", _MAXIMO_VERSOES),
                leitor.texto_ou_nulo("first_patched_version", _MAXIMO_CORRIGIDA),
            )
            faixas.setdefault(chave, {})[faixa] = None

    pacotes = (Pacote(*chave, tuple(faixas[chave])) for chave in sorted(faixas))
    return AvisosDaCve(tuple(dict.fromkeys(avisos)), tuple(pacotes))
