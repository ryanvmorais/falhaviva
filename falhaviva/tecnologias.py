"""
As tecnologias em que uma vulnerabilidade pode cair, e o ecossistema do GHSA de cada uma.

A lista é fechada, e os códigos são estáveis: eles vão para o modelo, e uma apresentação pode
guardá-los como a escolha de alguém.
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType

# ---------------------------------------------------------------------------
# Tecnologias
# ---------------------------------------------------------------------------


class Tecnologia(StrEnum):
    """
    Código de uma tecnologia. A ordem dos membros é a ordem no modelo.

    Attributes:
        PHP (str): PHP e CMS.
        JAVA (str): Java.
        PYTHON (str): Python e IA.
        JS (str): JavaScript.
        DOTNET (str): .NET.
        CI (str): Repositórios e CI.
        LINUX (str): Linux e servidores.
        DADOS (str): Bancos de dados.
        OUTRAS (str): Outras linguagens.
    """

    PHP = "php"
    JAVA = "java"
    PYTHON = "python"
    JS = "js"
    DOTNET = "dotnet"
    CI = "ci"
    LINUX = "linux"
    DADOS = "dados"
    OUTRAS = "outras"


# ---------------------------------------------------------------------------
# Ecossistemas
# ---------------------------------------------------------------------------


# Todos os ecossistemas que a API do GHSA documenta. Um que não esteja aqui é desconhecido, e o
# relatório da coleta o aponta.
ECOSSISTEMAS: Mapping[str, Tecnologia] = MappingProxyType(
    {
        "actions": Tecnologia.CI,
        "composer": Tecnologia.PHP,
        "erlang": Tecnologia.OUTRAS,
        "go": Tecnologia.OUTRAS,
        "maven": Tecnologia.JAVA,
        "npm": Tecnologia.JS,
        "nuget": Tecnologia.DOTNET,
        "other": Tecnologia.OUTRAS,
        "pip": Tecnologia.PYTHON,
        "pub": Tecnologia.OUTRAS,
        "rubygems": Tecnologia.OUTRAS,
        "rust": Tecnologia.OUTRAS,
        "swift": Tecnologia.OUTRAS,
    }
)
