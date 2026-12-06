"""
Testes da leitura dos avisos do GHSA.

Isolamento: funções puras sobre respostas montadas por ``construtores.py``; nada é lido do disco nem
da rede. Cada descarte e cada recusa troca um campo do aviso aceito, que é o controle positivo.
"""

import pytest

from falhaviva.erros import ErroDeColeta
from falhaviva.ghsa import AvisosDaCve, Faixa, Pacote, ler_avisos
from tests.construtores import AUSENTE, aviso_ghsa, em_bytes, faixa_ghsa

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_CVE = "CVE-2026-10001"

_VAZIO = AvisosDaCve(avisos=(), pacotes=())


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _ler(*avisos: object) -> AvisosDaCve:
    """
    Lê uma resposta com os avisos dados.

    Args:
        *avisos (object): Os avisos.

    Returns:
        AvisosDaCve: O resultado da leitura.
    """
    return ler_avisos(em_bytes(list(avisos)), _CVE)


def _mensagem(corpo: bytes) -> str:
    """
    Lê uma resposta que deve ser recusada e devolve a mensagem.

    Args:
        corpo (bytes): A resposta.

    Returns:
        str: O texto da exceção.
    """
    with pytest.raises(ErroDeColeta) as falha:
        ler_avisos(corpo, _CVE)
    return str(falha.value)


# ---------------------------------------------------------------------------
# Aviso aceito
# ---------------------------------------------------------------------------


def test_le_o_aviso_revisado_da_cve() -> None:
    """O resultado inteiro: nenhuma referência, descrição ou endereço da resposta entra nele."""
    assert _ler(aviso_ghsa()) == AvisosDaCve(
        avisos=("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",),
        pacotes=(Pacote("npm", "exemplo", (Faixa("< 1.2.3", "1.2.3"),)),),
    )


def test_le_so_os_campos_que_o_modelo_usa() -> None:
    """Campo que o projeto ignora pode faltar ou ter qualquer forma."""
    aviso = aviso_ghsa(
        references=7, description=None, html_url=AUSENTE, severity=AUSENTE, novo={"a": 1}
    )
    assert _ler(aviso) == _ler(aviso_ghsa())


def test_guarda_a_faixa_sem_versao_corrigida() -> None:
    (pacote,) = _ler(aviso_ghsa(vulnerabilities=[faixa_ghsa(first_patched_version=None)])).pacotes
    assert pacote.faixas == (Faixa("< 1.2.3", None),)


def test_um_aviso_revisado_sem_pacote_nao_e_erro() -> None:
    assert _ler(aviso_ghsa(vulnerabilities=[])) == AvisosDaCve(
        avisos=("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",), pacotes=()
    )


def test_reune_as_faixas_por_pacote_e_ordena_os_pacotes() -> None:
    aviso = aviso_ghsa(
        vulnerabilities=[
            faixa_ghsa("pip", "a", vulnerable_version_range="< 9"),
            faixa_ghsa("npm", "b", vulnerable_version_range="< 2"),
            faixa_ghsa("npm", "a", vulnerable_version_range="< 5"),
            # Fora de ordem de propósito: as faixas ficam na ordem da fonte.
            faixa_ghsa("npm", "b", vulnerable_version_range="< 1"),
            # Repetida, e depois a mesma faixa com outra versão corrigida.
            faixa_ghsa("npm", "b", vulnerable_version_range="< 2"),
            faixa_ghsa("npm", "b", vulnerable_version_range="< 2", first_patched_version="2.0.0"),
        ]
    )
    assert _ler(aviso).pacotes == (
        Pacote("npm", "a", (Faixa("< 5", "1.2.3"),)),
        Pacote(
            "npm",
            "b",
            (Faixa("< 2", "1.2.3"), Faixa("< 1", "1.2.3"), Faixa("< 2", "2.0.0")),
        ),
        Pacote("pip", "a", (Faixa("< 9", "1.2.3"),)),
    )


def test_reune_mais_de_um_aviso_da_cve() -> None:
    primeiro = aviso_ghsa(ghsa_id="GHSA-xxxx-xxxx-xxxx")
    segundo = aviso_ghsa(
        ghsa_id="GHSA-2222-2222-2222",
        vulnerabilities=[faixa_ghsa(), faixa_ghsa(vulnerable_version_range="< 3")],
    )
    assert _ler(primeiro, segundo) == AvisosDaCve(
        avisos=(
            "https://github.com/advisories/GHSA-xxxx-xxxx-xxxx",
            "https://github.com/advisories/GHSA-2222-2222-2222",
        ),
        pacotes=(Pacote("npm", "exemplo", (Faixa("< 1.2.3", "1.2.3"), Faixa("< 3", "1.2.3"))),),
    )


# ---------------------------------------------------------------------------
# Aviso que não conta
# ---------------------------------------------------------------------------


def test_uma_cve_sem_aviso_nao_e_erro() -> None:
    assert _ler() == _VAZIO


# O aviso aceito com um só motivo para não contar.
_NAO_CONTAM = [
    pytest.param({"type": "unreviewed"}, id="nao-revisado"),
    pytest.param({"type": "malware"}, id="malware"),
    pytest.param({"withdrawn_at": "2026-11-28T00:00:00Z"}, id="retirado"),
    pytest.param({"cve_id": "CVE-2026-10002"}, id="outra-cve"),
    pytest.param({"cve_id": None}, id="sem-cve"),
]


@pytest.mark.parametrize("campos", _NAO_CONTAM)
def test_descarta_o_aviso_que_nao_conta(campos: dict[str, object]) -> None:
    descartado = aviso_ghsa(
        ghsa_id="GHSA-2222-2222-2222", vulnerabilities=[faixa_ghsa("pip", "outro")], **campos
    )
    assert _ler(descartado) == _VAZIO
    # Antes ou depois de um que conta, só o que conta fica.
    assert _ler(descartado, aviso_ghsa()) == _ler(aviso_ghsa())
    assert _ler(aviso_ghsa(), descartado) == _ler(aviso_ghsa())


@pytest.mark.parametrize("campos", _NAO_CONTAM)
def test_nao_confere_os_pacotes_do_aviso_que_nao_conta(campos: dict[str, object]) -> None:
    assert _ler(aviso_ghsa(ghsa_id="x", vulnerabilities=None, **campos)) == _VAZIO


# ---------------------------------------------------------------------------
# Resposta recusada
# ---------------------------------------------------------------------------


def test_recusa_o_que_nao_e_json() -> None:
    assert _mensagem(b"") == "avisos do GHSA: a resposta não é um JSON válido em UTF-8"


@pytest.mark.parametrize("valor", [{"message": "x"}, None, "x"])
def test_recusa_a_resposta_que_nao_e_lista(valor: object) -> None:
    assert _mensagem(em_bytes(valor)) == (
        "avisos do GHSA: CVE-2026-10001: a resposta não é uma lista"
    )


@pytest.mark.parametrize("tipo", ["reviewed", "unreviewed"])
def test_recusa_a_pagina_cheia(tipo: str) -> None:
    """Com 99 avisos a leitura segue; com 100, o tamanho da página, pode haver outra."""
    avisos = [aviso_ghsa(type=tipo)] * 100
    assert bool(_ler(*avisos[:99]).avisos) == (tipo == "reviewed")
    assert _mensagem(em_bytes(avisos)) == (
        "avisos do GHSA: CVE-2026-10001: a resposta encheu a página e pode estar cortada"
    )


def test_o_aviso_repetido_aparece_uma_vez() -> None:
    assert _ler(aviso_ghsa(), aviso_ghsa()) == _ler(aviso_ghsa())


@pytest.mark.parametrize("valor", ["x", None, [aviso_ghsa()]], ids=["texto", "nulo", "lista"])
def test_recusa_o_aviso_que_nao_e_objeto(valor: object) -> None:
    assert _mensagem(em_bytes([aviso_ghsa(), valor])) == (
        "avisos do GHSA: CVE-2026-10001: aviso 2: não é um objeto"
    )


@pytest.mark.parametrize(
    ("campo", "valor", "motivo"),
    [
        ("type", AUSENTE, "não existe"),
        ("type", None, "não é texto"),
        ("withdrawn_at", AUSENTE, "não existe"),
        ("withdrawn_at", False, "não é texto"),
        ("cve_id", AUSENTE, "não existe"),
        ("cve_id", 7, "não é texto"),
        ("ghsa_id", AUSENTE, "não existe"),
        ("ghsa_id", "GHSA-jfh8-c2jp-5v3q/../x", "não é um identificador GHSA"),
        ("ghsa_id", "CVE-2026-10001", "não é um identificador GHSA"),
        ("vulnerabilities", AUSENTE, "não existe"),
        ("vulnerabilities", None, "não é uma lista"),
    ],
)
def test_recusa_um_campo_do_aviso_fora_da_forma(campo: str, valor: object, motivo: str) -> None:
    assert _mensagem(em_bytes([aviso_ghsa(), aviso_ghsa(**{campo: valor})])) == (
        f"avisos do GHSA: CVE-2026-10001: aviso 2: campo {campo}: {motivo}"
    )


# ---------------------------------------------------------------------------
# Faixa recusada
# ---------------------------------------------------------------------------


def test_recusa_faixas_demais() -> None:
    faixas = [faixa_ghsa(nome=f"p{n}") for n in range(2_001)]
    assert len(_ler(aviso_ghsa(vulnerabilities=faixas[:2_000])).pacotes) == 2_000
    assert _mensagem(em_bytes([aviso_ghsa(vulnerabilities=faixas)])) == (
        "avisos do GHSA: CVE-2026-10001: aviso 1: campo vulnerabilities: passa de 2000 itens"
    )


@pytest.mark.parametrize(
    ("faixa", "motivo"),
    [
        pytest.param("x", "não é um objeto", id="nao-objeto"),
        pytest.param(faixa_ghsa(package=AUSENTE), "campo package: não existe", id="sem-pacote"),
        pytest.param(faixa_ghsa(package=None), "campo package: não é um objeto", id="pacote-nulo"),
        pytest.param(
            faixa_ghsa(ecossistema=AUSENTE),
            "campo package: campo ecosystem: não existe",
            id="sem-ecossistema",
        ),
        pytest.param(
            faixa_ghsa(ecossistema=" "),
            "campo package: campo ecosystem: está em branco",
            id="ecossistema-em-branco",
        ),
        pytest.param(
            faixa_ghsa(nome=AUSENTE), "campo package: campo name: não existe", id="sem-nome"
        ),
        pytest.param(
            faixa_ghsa(nome="a\x07"),
            "campo package: campo name: tem caractere de controle ou de formatação",
            id="nome-com-controle",
        ),
        pytest.param(
            faixa_ghsa(nome=" "), "campo package: campo name: está em branco", id="nome-em-branco"
        ),
        pytest.param(
            faixa_ghsa(vulnerable_version_range=AUSENTE),
            "campo vulnerable_version_range: não existe",
            id="sem-versoes",
        ),
        pytest.param(
            faixa_ghsa(vulnerable_version_range=None),
            "campo vulnerable_version_range: não é texto",
            id="versoes-nulas",
        ),
        pytest.param(
            faixa_ghsa(vulnerable_version_range=""),
            "campo vulnerable_version_range: está em branco",
            id="versoes-em-branco",
        ),
        pytest.param(
            faixa_ghsa(first_patched_version=AUSENTE),
            "campo first_patched_version: não existe",
            id="sem-corrigida",
        ),
        pytest.param(
            faixa_ghsa(first_patched_version={"identifier": "1"}),
            "campo first_patched_version: não é texto",
            id="corrigida-objeto",
        ),
        pytest.param(
            faixa_ghsa(first_patched_version=""),
            "campo first_patched_version: está em branco",
            id="corrigida-em-branco",
        ),
    ],
)
def test_recusa_uma_faixa_fora_da_forma(faixa: object, motivo: str) -> None:
    assert _mensagem(em_bytes([aviso_ghsa(vulnerabilities=[faixa_ghsa(), faixa])])) == (
        f"avisos do GHSA: CVE-2026-10001: aviso 1: faixa 2: {motivo}"
    )


def test_cada_texto_da_faixa_vai_ate_o_teto() -> None:
    no_teto = faixa_ghsa(
        "e" * 50, "n" * 300, vulnerable_version_range="v" * 200, first_patched_version="c" * 100
    )
    assert _ler(aviso_ghsa(vulnerabilities=[no_teto])).pacotes == (
        Pacote("e" * 50, "n" * 300, (Faixa("v" * 200, "c" * 100),)),
    )


@pytest.mark.parametrize(
    ("faixa", "motivo"),
    [
        pytest.param(
            faixa_ghsa(ecossistema="e" * 51),
            "campo package: campo ecosystem: passa de 50 caracteres",
            id="ecossistema",
        ),
        pytest.param(
            faixa_ghsa(nome="n" * 301),
            "campo package: campo name: passa de 300 caracteres",
            id="nome",
        ),
        pytest.param(
            faixa_ghsa(vulnerable_version_range="v" * 201),
            "campo vulnerable_version_range: passa de 200 caracteres",
            id="versoes",
        ),
        pytest.param(
            faixa_ghsa(first_patched_version="c" * 101),
            "campo first_patched_version: passa de 100 caracteres",
            id="corrigida",
        ),
    ],
)
def test_recusa_um_texto_da_faixa_acima_do_teto(faixa: object, motivo: str) -> None:
    assert _mensagem(em_bytes([aviso_ghsa(vulnerabilities=[faixa])])) == (
        f"avisos do GHSA: CVE-2026-10001: aviso 1: faixa 1: {motivo}"
    )
