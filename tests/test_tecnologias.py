"""
Testes das tecnologias e dos ecossistemas.

Isolamento: só constantes; nada é lido do disco nem da rede. Os valores esperados são literais, para
um código ou uma ordem que mude aparecer aqui.
"""

from falhaviva.tecnologias import ECOSSISTEMAS, Tecnologia

# ---------------------------------------------------------------------------
# Tecnologias
# ---------------------------------------------------------------------------


def test_os_codigos_e_a_ordem_sao_os_da_spec() -> None:
    assert [tecnologia.value for tecnologia in Tecnologia] == [
        "php",
        "java",
        "python",
        "js",
        "dotnet",
        "ci",
        "linux",
        "dados",
        "outras",
    ]


# ---------------------------------------------------------------------------
# Ecossistemas
# ---------------------------------------------------------------------------


def test_cada_ecossistema_do_ghsa_leva_a_sua_tecnologia() -> None:
    assert {ecossistema: tecnologia.value for ecossistema, tecnologia in ECOSSISTEMAS.items()} == {
        "actions": "ci",
        "composer": "php",
        "erlang": "outras",
        "go": "outras",
        "maven": "java",
        "npm": "js",
        "nuget": "dotnet",
        "other": "outras",
        "pip": "python",
        "pub": "outras",
        "rubygems": "outras",
        "rust": "outras",
        "swift": "outras",
    }
