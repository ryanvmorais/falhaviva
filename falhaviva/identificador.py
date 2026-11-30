"""
Reconhecimento de identificadores CVE.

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
