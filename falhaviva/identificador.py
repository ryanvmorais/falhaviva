"""
Reconhecimento e ordem de identificadores CVE, GHSA e CWE, e o da medição.

O identificador vem de fontes externas e vira nome de arquivo, endereço de página e parâmetro de
consulta. Por isso a forma aceita é fechada: o que não casa inteiro com ela é recusado, sem
limpeza nem conversão.
"""

import re

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A forma do esquema oficial do CVE: ano de 4 dígitos e sequência de 4 a 19. A classe [0-9] é
# explícita porque \d aceitaria dígitos de outros alfabetos.
_FORMA_CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,19}")

# A forma documentada pelo GitHub: três grupos de 4, num alfabeto sem vogais nem caracteres que se
# confundem.
_FORMA_GHSA = re.compile(r"GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}")

# Os CWEs em uso têm até 4 dígitos; a folga de 2 não muda o que o identificador pode conter.
_FORMA_CWE = re.compile(r"CWE-[0-9]{1,6}")

# A forma de um fluxo do Google Analytics 4. Vem do ambiente e vai para todas as páginas: um valor
# trocado por engano mandaria a medição para outro lugar.
_FORMA_MEDICAO = re.compile(r"G-[A-Z0-9]{10}")


# ---------------------------------------------------------------------------
# Identificadores
# ---------------------------------------------------------------------------


def eh_identificador_cve(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um identificador CVE.

    Args:
        texto (str): O texto a conferir, como veio da fonte.

    Returns:
        bool: ``True`` só quando o texto todo tem a forma ``CVE-AAAA-NNNN``, em maiúsculas e sem
        nada antes nem depois.
    """
    return _FORMA_CVE.fullmatch(texto) is not None


def eh_identificador_ghsa(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um identificador do GitHub Advisory Database.

    Args:
        texto (str): O texto a conferir, como veio da fonte.

    Returns:
        bool: ``True`` só quando o texto todo tem a forma ``GHSA-xxxx-xxxx-xxxx``, com o alfabeto
        do GitHub e sem nada antes nem depois.
    """
    return _FORMA_GHSA.fullmatch(texto) is not None


def eh_identificador_cwe(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um identificador CWE.

    Args:
        texto (str): O texto a conferir, como veio da fonte.

    Returns:
        bool: ``True`` só quando o texto todo tem a forma ``CWE-N``, em maiúsculas e sem nada
        antes nem depois.
    """
    return _FORMA_CWE.fullmatch(texto) is not None


def eh_identificador_de_medicao(texto: str) -> bool:
    """
    Diz se um texto é, por inteiro, um identificador de medição.

    Args:
        texto (str): O texto a conferir, como veio do ambiente.

    Returns:
        bool: ``True`` só quando o texto todo tem a forma ``G-`` mais dez letras maiúsculas ou
        números, sem nada antes nem depois.
    """
    return _FORMA_MEDICAO.fullmatch(texto) is not None


# ---------------------------------------------------------------------------
# Ordem
# ---------------------------------------------------------------------------


def ordem_da_cve(cve: str) -> tuple[int, int, str]:
    """
    Dá a chave da ordem de uma CVE.

    Args:
        cve (str): O identificador, já conferido.

    Returns:
        tuple[int, int, str]: O ano e a sequência como números e a CVE, que desempata duas
        sequências iguais a menos dos zeros à esquerda.
    """
    _, ano, sequencia = cve.split("-")
    return int(ano), int(sequencia), cve


def ordem_do_cwe(cwe: str) -> tuple[int, str]:
    """
    Dá a chave da ordem de um CWE.

    Args:
        cwe (str): O identificador, já conferido.

    Returns:
        tuple[int, str]: O número e o CWE, que desempata dois números iguais a menos dos zeros à
        esquerda.
    """
    _, numero = cwe.split("-")
    return int(numero), cwe
