"""
Testes do reconhecimento e da ordem de identificadores CVE, GHSA e CWE, e do da medição.

Isolamento: funções puras; nada é lido do disco nem da rede.
"""

from itertools import pairwise

import pytest

from falhaviva.identificador import (
    eh_identificador_cve,
    eh_identificador_cwe,
    eh_identificador_de_medicao,
    eh_identificador_ghsa,
    ordem_da_cve,
    ordem_do_cwe,
)

# ---------------------------------------------------------------------------
# CVE
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "CVE-2021-44228",
        "CVE-1999-0001",
        # As duas pontas da sequência: 4 e 19 dígitos.
        "CVE-2026-1234",
        "CVE-2026-1234567890123456789",
    ],
)
def test_aceita_a_forma_oficial(texto: str) -> None:
    assert eh_identificador_cve(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "cve-2021-44228",
        "GHSA-jfh8-c2jp-5v3q",
        # Um dígito além de cada ponta do ano.
        "CVE-202-44228",
        "CVE-20211-44228",
        # Um dígito além de cada ponta da sequência.
        "CVE-2021-123",
        "CVE-2026-12345678901234567890",
        # Texto antes ou depois: nome de arquivo e endereço saem daqui.
        "CVE-2021-44228/../x",
        "../CVE-2021-44228",
        "CVE-2021-44228\n",
        " CVE-2021-44228",
        # Dígitos de outro alfabeto, que o \d aceitaria, no ano e na sequência.
        "CVE-٢٠٢١-44228",
        "CVE-2021-٤٤٢٢٨",
    ],
)
def test_recusa_o_que_nao_e_por_inteiro_um_cve(texto: str) -> None:
    assert not eh_identificador_cve(texto)


# ---------------------------------------------------------------------------
# GHSA
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "GHSA-jfh8-c2jp-5v3q",
        # Os 23 caracteres do alfabeto, em três posições.
        "GHSA-2345-6789-cfgh",
        "GHSA-jmpq-rvwx-2345",
    ],
)
def test_aceita_a_forma_do_ghsa(texto: str) -> None:
    assert eh_identificador_ghsa(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "CVE-2021-44228",
        "ghsa-jfh8-c2jp-5v3q",
        "GHSA-JFH8-c2jp-5v3q",
        # Um caractere fora do alfabeto, em cada grupo.
        "GHSA-afh8-c2jp-5v3q",
        "GHSA-jfh8-c1jp-5v3q",
        "GHSA-jfh8-c2jp-5v3l",
        # Um caractere e um grupo a menos ou a mais.
        "GHSA-jfh8-c2jp-5v3",
        "GHSA-jfh8-c2jp-5v3qq",
        "GHSA-jfh8-c2jp",
        "GHSA-jfh8-c2jp-5v3q-5v3q",
        # Texto antes ou depois: o endereço do aviso sai daqui.
        "GHSA-jfh8-c2jp-5v3q/../x",
        "../GHSA-jfh8-c2jp-5v3q",
        "GHSA-jfh8-c2jp-5v3q\n",
        " GHSA-jfh8-c2jp-5v3q",
        "GHSA-jfh8-c2jp-5v3٢",
    ],
)
def test_recusa_o_que_nao_e_por_inteiro_um_ghsa(texto: str) -> None:
    assert not eh_identificador_ghsa(texto)


# ---------------------------------------------------------------------------
# CWE
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("texto", ["CWE-1", "CWE-502", "CWE-123456"])
def test_aceita_a_forma_do_cwe(texto: str) -> None:
    assert eh_identificador_cwe(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "CWE-",
        "CWE-1234567",
        "cwe-502",
        "CWE 502",
        "CWE-502a",
        "NVD-CWE-noinfo",
        "CWE-502/../x",
        "xCWE-502",
        "CWE-502\n",
        " CWE-502",
        "CWE-٥٠٢",
    ],
)
def test_recusa_o_que_nao_e_por_inteiro_um_cwe(texto: str) -> None:
    assert not eh_identificador_cwe(texto)


# ---------------------------------------------------------------------------
# Ordem
# ---------------------------------------------------------------------------


def test_a_ordem_das_cves_e_a_do_ano_e_da_sequencia_como_numeros() -> None:
    # Em texto, 9999 viria depois de 10000. Os zeros à esquerda só desempatam.
    em_ordem = ["CVE-2025-99999", "CVE-2026-9999", "CVE-2026-010000", "CVE-2026-10000"]
    assert all(ordem_da_cve(antes) < ordem_da_cve(depois) for antes, depois in pairwise(em_ordem))


def test_a_ordem_dos_cwes_e_a_do_numero() -> None:
    em_ordem = ["CWE-9", "CWE-022", "CWE-22", "CWE-100"]
    assert all(ordem_do_cwe(antes) < ordem_do_cwe(depois) for antes, depois in pairwise(em_ordem))


# ---------------------------------------------------------------------------
# Medição
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("texto", ["G-ABCDEFGHIJ", "G-0123456789", "G-A1B2C3D4E5"])
def test_aceita_o_identificador_de_medicao(texto: str) -> None:
    """Controle positivo das recusas."""
    assert eh_identificador_de_medicao(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "G-",
        # Um caractere a menos e um a mais.
        "G-A1B2C3D4E",
        "G-A1B2C3D4E5F",
        # Outra caixa, no prefixo e no resto.
        "g-A1B2C3D4E5",
        "G-a1B2C3D4E5",
        "A1B2C3D4E5",
        "UA-A1B2C3D4E5",
        " G-A1B2C3D4E5",
        "G-A1B2C3D4E5\n",
        'G-A1B2C3D4E"',
        # Dígito e letra de outros alfabetos.
        "G-A1B2C3D4E\N{ARABIC-INDIC DIGIT FIVE}",
        "G-A1B2C3D4EÉ",
    ],
)
def test_recusa_o_que_nao_e_um_identificador_de_medicao(texto: str) -> None:
    assert not eh_identificador_de_medicao(texto)
