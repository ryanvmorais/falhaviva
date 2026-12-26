"""
Os idiomas das páginas.

A lista é fechada. Os códigos são os mesmos das chaves de texto do modelo.
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType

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


# ---------------------------------------------------------------------------
# Etiquetas e nomes
# ---------------------------------------------------------------------------


# O que o HTML diz do idioma: no ``lang`` e nas marcas de alternativa.
ETIQUETAS: Mapping[Idioma, str] = MappingProxyType({Idioma.PT: "pt-BR", Idioma.EN: "en"})

# O que a prévia de um link diz do idioma: o formato dela pede também o país.
LOCAIS: Mapping[Idioma, str] = MappingProxyType({Idioma.PT: "pt_BR", Idioma.EN: "en_US"})

# O nome de cada um no próprio idioma, que é o que quem o lê reconhece: não se traduz.
NOMES: Mapping[Idioma, str] = MappingProxyType({Idioma.PT: "Português", Idioma.EN: "English"})
