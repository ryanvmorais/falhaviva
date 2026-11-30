"""
Testes do reconhecimento de identificadores CVE.

Isolamento: função pura; nada é lido do disco nem da rede.
"""

import pytest

from falhaviva.identificador import eh_identificador_cve

# ---------------------------------------------------------------------------
# Identificadores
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
        "CVE-21-44228",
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
