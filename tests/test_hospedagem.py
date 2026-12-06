"""
Testes dos arquivos da hospedagem: os cabeçalhos, as exclusões e o ``security.txt``.

Os textos inteiros são comparados: uma linha a mais, a menos ou fora da regra dela muda o que vai em
cada resposta. Isolamento: funções puras, com a política trocada só nas recusas.
"""

from datetime import UTC, datetime, timedelta

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas import hospedagem as modulo
from falhaviva.paginas.estaticos import carregar_estaticos
from falhaviva.paginas.hospedagem import montar_cabecalhos, montar_exclusoes, montar_security_txt
from falhaviva.paginas.politica import politica

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O arquivo inteiro, com o lugar da política, que tem os testes dela.
_CABECALHOS = """\
/*
  Content-Security-Policy: {politica}
  Strict-Transport-Security: max-age=31536000
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=(), bluetooth=(), \
serial=(), accelerometer=(), gyroscope=(), magnetometer=()
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Resource-Policy: same-origin

/estaticos/*
  Cache-Control: public, max-age=31536000, immutable
"""

_COLETA = datetime(2026, 12, 1, 8, 17, 5, 432_000, tzinfo=UTC)

_SECURITY_TXT = """\
Contact: https://github.com/ryanvmorais/falhaviva/security/advisories/new
Expires: {validade}
Preferred-Languages: pt, en
Canonical: https://falhaviva.ryanmorais.com.br/.well-known/security.txt
Policy: https://github.com/ryanvmorais/falhaviva/blob/main/SECURITY.md
"""

# O que a linha da política tem além do valor.
_EM_VOLTA = len("  Content-Security-Policy: ")


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _trocar_politica(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    """
    Põe um valor no lugar da política.

    Args:
        monkeypatch (pytest.MonkeyPatch): A troca, desfeita no fim do teste.
        valor (str): O valor.
    """

    def outra(medicao: bool) -> str:
        return valor

    monkeypatch.setattr(modulo, "politica", outra)


def _recusa() -> str:
    """
    Monta os cabeçalhos, que têm de ser recusados.

    Returns:
        str: A mensagem.
    """
    with pytest.raises(ErroDeColeta) as erro:
        montar_cabecalhos(medicao=False)
    assert erro.value.etapa is Etapa.MONTAGEM
    return erro.value.mensagem


# ---------------------------------------------------------------------------
# Cabeçalhos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("medicao", [False, True])
def test_o_arquivo_de_cabecalhos_inteiro(medicao: bool) -> None:
    assert montar_cabecalhos(medicao) == _CABECALHOS.format(politica=politica(medicao))


def test_a_politica_muda_com_a_medicao() -> None:
    """Sem isto, o teste do arquivo inteiro passaria com a mesma política nos dois casos."""
    assert "googletagmanager" not in montar_cabecalhos(medicao=False)
    assert "googletagmanager" in montar_cabecalhos(medicao=True)


def test_a_regra_do_cache_longo_alcanca_cada_estatico_e_mais_nada() -> None:
    padroes = [linha for linha in montar_cabecalhos(False).splitlines() if linha.startswith("/")]
    assert padroes == ["/*", "/estaticos/*"]
    estaticos = carregar_estaticos()
    assert estaticos.arquivos
    comeco = padroes[1].removesuffix("*")
    assert all(estaticos.caminho(nome).startswith(comeco) for nome in estaticos.arquivos)


@pytest.mark.parametrize(
    "caractere",
    ["\n", "\r", "\x0b", "\x0c", "\x1c", "\x85", "\N{LINE SEPARATOR}", "\t", "\x00", "\x7f", "é"],
)
def test_o_valor_com_um_caractere_recusado(caractere: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _trocar_politica(monkeypatch, "um dois")
    assert "Content-Security-Policy: um dois\n" in montar_cabecalhos(medicao=False)

    _trocar_politica(monkeypatch, f"um{caractere}dois")
    assert _recusa() == "/_headers: Content-Security-Policy tem um caractere recusado"


def test_a_linha_maior_que_o_limite_da_hospedagem(monkeypatch: pytest.MonkeyPatch) -> None:
    """O limite conta o nome e o recuo, e não só o valor."""
    maior = "a" * (2_000 - _EM_VOLTA)
    _trocar_politica(monkeypatch, maior)
    assert max(map(len, montar_cabecalhos(medicao=False).splitlines())) == 2_000

    _trocar_politica(monkeypatch, f"{maior}a")
    assert _recusa() == "/_headers: Content-Security-Policy é longo demais"


# ---------------------------------------------------------------------------
# Exclusões
# ---------------------------------------------------------------------------


def test_as_exclusoes_tem_a_marca_da_raiz() -> None:
    assert montar_exclusoes(".marca") == "/.marca\n"


# ---------------------------------------------------------------------------
# Relato
# ---------------------------------------------------------------------------


def test_o_security_txt_inteiro() -> None:
    """Noventa dias depois da coleta, com o momento exato dela."""
    assert montar_security_txt(_COLETA) == _SECURITY_TXT.format(validade="2027-03-01T08:17:05.432Z")


def test_a_validade_muda_com_a_coleta() -> None:
    depois = montar_security_txt(_COLETA + timedelta(hours=12))
    assert depois == _SECURITY_TXT.format(validade="2027-03-01T20:17:05.432Z")


def test_a_validade_depois_da_ultima_data_e_recusada() -> None:
    ultima = datetime.max.replace(tzinfo=UTC) - timedelta(days=90)
    assert "Expires: 9999-12-31T23:59:59.999Z\n" in montar_security_txt(ultima)

    with pytest.raises(ErroDeColeta) as erro:
        montar_security_txt(ultima + timedelta(microseconds=1))
    assert erro.value.etapa is Etapa.MONTAGEM
    assert erro.value.mensagem == "/.well-known/security.txt: a validade passa da última data"
    # A exceção original não vai junto.
    assert erro.value.__suppress_context__
