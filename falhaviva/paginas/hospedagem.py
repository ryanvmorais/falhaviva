"""
Os arquivos que a hospedagem lê, e o que diz por onde relatar uma falha do projeto.

Os cabeçalhos saem da geração, com a política que vale para ela: um texto mantido à parte ficaria
velho sem ninguém ver.
"""

from collections.abc import Mapping
from datetime import datetime, timedelta
from types import MappingProxyType

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.modelo import momento_em_texto
from falhaviva.paginas.enderecos import (
    CABECALHOS,
    POLITICA_DE_SEGURANCA,
    RELATO_PRIVADO,
    SECURITY_TXT,
    endereco,
)
from falhaviva.paginas.estaticos import RAIZ
from falhaviva.paginas.politica import politica

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O que o site não usa, negado a ele e ao que ele viesse a incluir.
_RECURSOS_NEGADOS = (
    "camera",
    "microphone",
    "geolocation",
    "payment",
    "usb",
    "bluetooth",
    "serial",
    "accelerometer",
    "gyroscope",
    "magnetometer",
)

# Em toda resposta, depois da política. O Cache-Control fica de fora: a hospedagem soma os valores
# das regras que servem ao mesmo endereço, e o padrão dela já manda revalidar.
_EM_TODAS: Mapping[str, str] = MappingProxyType(
    {
        "Strict-Transport-Security": "max-age=31536000",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": ", ".join(f"{recurso}=()" for recurso in _RECURSOS_NEGADOS),
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
)

# O endereço de um estático muda com o conteúdo: o que foi guardado nunca fica velho.
NOS_ESTATICOS: Mapping[str, str] = MappingProxyType(
    {"Cache-Control": "public, max-age=31536000, immutable"}
)

# O limite da hospedagem. Ele vale para a linha inteira, com o nome e o recuo.
_MAXIMO_DA_LINHA = 2_000

# Quanto o security.txt vale. Se a publicação parar, o contato deixa de ser dado como atual.
_VALIDADE = timedelta(days=90)

# Os idiomas em que um relato é lido, e não os das páginas geradas.
_IDIOMAS_DO_RELATO = "pt, en"


# ---------------------------------------------------------------------------
# Cabeçalhos
# ---------------------------------------------------------------------------


def _linha(nome: str, valor: str) -> str:
    """
    Escreve um cabeçalho de uma regra.

    Args:
        nome (str): O nome do cabeçalho.
        valor (str): O valor.

    Returns:
        str: A linha, com a quebra do fim.

    Raises:
        ErroDeColeta: Se a linha passar do limite, ou se tiver o que não é ASCII visível. Uma quebra
            no valor abriria outro cabeçalho, ou outra regra.
    """
    linha = f"  {nome}: {valor}"
    if not (linha.isascii() and linha.isprintable()):
        raise ErroDeColeta(Etapa.MONTAGEM, f"{CABECALHOS}: {nome} tem um caractere recusado")
    if len(linha) > _MAXIMO_DA_LINHA:
        raise ErroDeColeta(Etapa.MONTAGEM, f"{CABECALHOS}: {nome} é longo demais")
    return f"{linha}\n"


def _regra(padrao: str, cabecalhos: Mapping[str, str]) -> str:
    """
    Escreve uma regra.

    Args:
        padrao (str): Os endereços a que ela vale.
        cabecalhos (Mapping[str, str]): O valor de cada cabeçalho, pelo nome.

    Returns:
        str: O texto da regra.

    Raises:
        ErroDeColeta: Se um valor for recusado.
    """
    return f"{padrao}\n" + "".join(_linha(nome, valor) for nome, valor in cabecalhos.items())


def em_todas(medicao: bool) -> Mapping[str, str]:
    """
    Dá os cabeçalhos de toda resposta.

    Args:
        medicao (bool): Se as páginas têm medição.

    Returns:
        Mapping[str, str]: O valor de cada um, pelo nome, na ordem do arquivo.
    """
    return MappingProxyType({"Content-Security-Policy": politica(medicao), **_EM_TODAS})


def montar_cabecalhos(medicao: bool) -> str:
    """
    Monta o arquivo de cabeçalhos.

    Args:
        medicao (bool): Se as páginas têm medição.

    Returns:
        str: O texto, com a regra de todos os endereços e a dos estáticos.

    Raises:
        ErroDeColeta: Se um valor for recusado.
    """
    return f"{_regra('/*', em_todas(medicao))}\n{_regra(f'{RAIZ}*', NOS_ESTATICOS)}"


# ---------------------------------------------------------------------------
# Exclusões
# ---------------------------------------------------------------------------


def montar_exclusoes(marca: str) -> str:
    """
    Monta a lista do que a hospedagem não deve receber.

    Args:
        marca (str): O nome da marca que fica na raiz da pasta gerada.

    Returns:
        str: O texto. O arquivo de cabeçalhos e esta lista já ficam de fora sem estar nela.
    """
    return f"/{marca}\n"


# ---------------------------------------------------------------------------
# Relato
# ---------------------------------------------------------------------------


def montar_security_txt(coletado_em: datetime) -> str:
    """
    Monta o ``security.txt``, na forma da RFC 9116.

    Args:
        coletado_em (datetime): O momento da coleta, em UTC. A validade parte dele, sem relógio.

    Returns:
        str: O texto.

    Raises:
        ErroDeColeta: Se a validade passar da última data que existe.
    """
    try:
        validade = coletado_em + _VALIDADE
    except OverflowError:
        raise ErroDeColeta(
            Etapa.MONTAGEM, f"{SECURITY_TXT}: a validade passa da última data"
        ) from None
    return (
        f"Contact: {RELATO_PRIVADO}\n"
        f"Expires: {momento_em_texto(validade)}\n"
        f"Preferred-Languages: {_IDIOMAS_DO_RELATO}\n"
        f"Canonical: {endereco(SECURITY_TXT)}\n"
        f"Policy: {POLITICA_DE_SEGURANCA}\n"
    )
