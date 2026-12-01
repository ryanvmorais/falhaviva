"""
Os idiomas das páginas.

A lista é fechada. Os códigos são os mesmos das chaves de texto do modelo.
"""

from enum import StrEnum

# ---------------------------------------------------------------------------
# Idiomas
# ---------------------------------------------------------------------------


class Idioma(StrEnum):
    """
    Código de um idioma das páginas.

    Attributes:
        PT (str): Português.
        EN (str): Inglês.
    """

    PT = "pt"
    EN = "en"
