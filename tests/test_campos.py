"""
Testes da conferência de campos.

Isolamento: funções puras; nada é lido do disco nem da rede. Cada recusa confere a mensagem inteira,
para a recusa ser a esperada, e tem ao lado o mesmo campo na forma aceita.
"""

from collections.abc import Callable

import pytest

from falhaviva.campos import Leitor, ler_json
from falhaviva.erros import ErroDeColeta, Etapa

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _leitor(**valores: object) -> Leitor:
    """
    Monta um leitor com os valores dados.

    Args:
        **valores (object): Os campos do objeto.

    Returns:
        Leitor: Um leitor da etapa do catálogo, no lugar ``"item 3"``.
    """
    return Leitor(valores, Etapa.CATALOGO, "item 3")


def _mensagem(leitura: Callable[[], object]) -> str:
    """
    Faz uma leitura que deve ser recusada e devolve a mensagem.

    Args:
        leitura (Callable[[], object]): A leitura.

    Returns:
        str: O texto da exceção.
    """
    with pytest.raises(ErroDeColeta) as falha:
        leitura()
    return str(falha.value)


# ---------------------------------------------------------------------------
# Erro
# ---------------------------------------------------------------------------


def test_as_etapas_da_geracao_dizem_o_que_falhou() -> None:
    etapas = [
        Etapa.MODELO,
        Etapa.INTERFACE,
        Etapa.ESTATICOS,
        Etapa.CONFERENCIA,
        Etapa.SITE,
    ]
    assert [str(etapa) for etapa in etapas] == [
        "leitura do modelo",
        "textos da interface",
        "arquivos das páginas",
        "conferência do site",
        "gravação do site",
    ]


def test_o_erro_guarda_a_etapa_e_a_mensagem() -> None:
    erro = ErroDeColeta(Etapa.AVISOS, "algo")
    assert (erro.etapa, erro.mensagem, str(erro)) == (
        Etapa.AVISOS,
        "algo",
        "avisos do GHSA: algo",
    )


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------


def test_le_um_json_em_utf8() -> None:
    assert ler_json('{"a": ["é", 1, null, 1.5]}'.encode(), Etapa.CATALOGO) == {
        "a": ["é", 1, None, 1.5]
    }


@pytest.mark.parametrize(
    "corpo",
    [
        pytest.param(b"", id="vazio"),
        pytest.param(b'{"a": 1', id="cortado"),
        pytest.param(b"<html>", id="html"),
        # O mesmo texto do caso aceito, em outra codificação.
        pytest.param('{"a": "é"}'.encode("latin-1"), id="latin-1"),
        # O json.loads descobriria o UTF-16 sozinho, a partir dos bytes.
        pytest.param('{"a": 1}'.encode("utf-16"), id="utf-16"),
        pytest.param(b'{"a": NaN}', id="nan"),
        pytest.param(b'{"a": -Infinity}', id="infinito"),
        pytest.param(b"[" * 200_000, id="aninhado-demais"),
    ],
)
def test_recusa_o_que_nao_e_json_em_utf8(corpo: bytes) -> None:
    with pytest.raises(ErroDeColeta) as falha:
        ler_json(corpo, Etapa.AVISOS)
    assert str(falha.value) == "avisos do GHSA: a resposta não é um JSON válido em UTF-8"
    # A exceção original leva o corpo recusado: ela não pode aparecer no rastro.
    assert falha.value.__suppress_context__
    assert falha.value.__cause__ is None


# ---------------------------------------------------------------------------
# Objeto
# ---------------------------------------------------------------------------


def test_monta_o_leitor_de_um_objeto() -> None:
    leitor = Leitor.de_objeto({"a": "x"}, Etapa.AVISOS, "aviso 1")
    assert leitor == Leitor({"a": "x"}, Etapa.AVISOS, "aviso 1")


@pytest.mark.parametrize("valor", [["a"], "a", None, 1])
def test_recusa_o_que_nao_e_objeto(valor: object) -> None:
    assert _mensagem(lambda: Leitor.de_objeto(valor, Etapa.AVISOS, "aviso 1")) == (
        "avisos do GHSA: aviso 1: não é um objeto"
    )


def test_le_um_objeto_aninhado_com_o_lugar_dele() -> None:
    interno = _leitor(a={"b": 1}).objeto("a")
    assert interno == Leitor({"b": 1}, Etapa.CATALOGO, "item 3: campo a")


def test_recusa_um_objeto_aninhado_nulo() -> None:
    assert _mensagem(lambda: _leitor(a=None).objeto("a")) == (
        "catálogo KEV: item 3: campo a: não é um objeto"
    )


# ---------------------------------------------------------------------------
# Presença
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "leitura",
    [
        pytest.param(lambda leitor: leitor.texto("a", 10), id="texto"),
        pytest.param(lambda leitor: leitor.texto_ou_vazio("a", 10), id="texto-ou-vazio"),
        pytest.param(lambda leitor: leitor.texto_ou_nulo("a", 10), id="texto-ou-nulo"),
        pytest.param(lambda leitor: leitor.inteiro("a"), id="inteiro"),
        pytest.param(lambda leitor: leitor.booleano("a"), id="booleano"),
        pytest.param(lambda leitor: leitor.lista("a"), id="lista"),
        pytest.param(lambda leitor: leitor.objeto("a"), id="objeto"),
    ],
)
def test_recusa_o_campo_que_nao_existe(leitura: Callable[[Leitor], object]) -> None:
    assert _mensagem(lambda: leitura(_leitor(b="x"))) == (
        "catálogo KEV: item 3: campo a: não existe"
    )


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        "x",
        # No teto exato, contado em caracteres e não em bytes.
        "é" * 10,
        # Espaço nas bordas e espaço especial (Zs): ficam como vieram.
        " a b ",
        "a\u202fb",
        "a\u2013b™",
    ],
)
def test_le_o_texto_sem_mudar_nada(valor: str) -> None:
    assert _leitor(a=valor).texto("a", 10) == valor
    assert _leitor(a=valor).texto_ou_vazio("a", 10) == valor
    assert _leitor(a=valor).texto_ou_nulo("a", 10) == valor


@pytest.mark.parametrize("valor", [1, True, None, ["a"], {"a": "b"}])
def test_recusa_o_que_nao_e_texto(valor: object) -> None:
    esperada = "catálogo KEV: item 3: campo a: não é texto"
    assert _mensagem(lambda: _leitor(a=valor).texto("a", 10)) == esperada
    assert _mensagem(lambda: _leitor(a=valor).texto_ou_vazio("a", 10)) == esperada


def test_recusa_um_caractere_acima_do_teto() -> None:
    esperada = "catálogo KEV: item 3: campo a: passa de 10 caracteres"
    assert _mensagem(lambda: _leitor(a="é" * 11).texto("a", 10)) == esperada
    assert _mensagem(lambda: _leitor(a="é" * 11).texto_ou_nulo("a", 10)) == esperada


@pytest.mark.parametrize(
    "caractere",
    [
        pytest.param("\n", id="Cc-quebra-de-linha"),
        pytest.param("\x1b", id="Cc-escape"),
        pytest.param("\x85", id="Cc-c1"),
        pytest.param("\u202e", id="Cf-direcao"),
        pytest.param("\u200b", id="Cf-largura-zero"),
        pytest.param("\ud800", id="Cs-substituto"),
        pytest.param("\ue000", id="Co-uso-privado"),
        pytest.param("\u2028", id="Zl-linha"),
        pytest.param("\u2029", id="Zp-paragrafo"),
    ],
)
@pytest.mark.parametrize("molde", ["{}ab", "a{}b", "ab{}"])
def test_recusa_caractere_de_controle_em_qualquer_posicao(molde: str, caractere: str) -> None:
    mensagem = _mensagem(lambda: _leitor(a=molde.format(caractere)).texto("a", 10))
    # A mensagem inteira, para o caractere recusado não aparecer nela.
    assert mensagem == "catálogo KEV: item 3: campo a: tem caractere de controle ou de formatação"


@pytest.mark.parametrize("valor", ["", "  ", "\u202f"])
def test_so_o_texto_com_conteudo_recusa_o_vazio(valor: str) -> None:
    esperada = "catálogo KEV: item 3: campo a: está em branco"
    assert _mensagem(lambda: _leitor(a=valor).texto("a", 10)) == esperada
    assert _mensagem(lambda: _leitor(a=valor).texto_ou_nulo("a", 10)) == esperada
    assert _leitor(a=valor).texto_ou_vazio("a", 10) == valor


def test_so_o_texto_ou_nulo_aceita_o_nulo() -> None:
    assert _leitor(a=None).texto_ou_nulo("a", 10) is None


# ---------------------------------------------------------------------------
# Inteiro
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [0, 1808, -1])
def test_le_o_inteiro(valor: int) -> None:
    assert _leitor(a=valor).inteiro("a") == valor


@pytest.mark.parametrize("valor", [True, "1", 1.0, None])
def test_recusa_o_que_nao_e_inteiro(valor: object) -> None:
    assert _mensagem(lambda: _leitor(a=valor).inteiro("a")) == (
        "catálogo KEV: item 3: campo a: não é um número inteiro"
    )


# ---------------------------------------------------------------------------
# Booleano
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [True, False])
def test_le_o_booleano(valor: bool) -> None:
    assert _leitor(a=valor).booleano("a") is valor


@pytest.mark.parametrize("valor", [1, 0, "true", None, []])
def test_recusa_o_que_nao_e_booleano(valor: object) -> None:
    assert _mensagem(lambda: _leitor(a=valor).booleano("a")) == (
        "catálogo KEV: item 3: campo a: não é true nem false"
    )


# ---------------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------------


def test_le_a_lista_ate_o_teto() -> None:
    assert _leitor(a=[1, "b"]).lista("a", 2) == [1, "b"]
    assert _leitor(a=[]).lista("a", 2) == []


def test_sem_teto_le_a_lista_inteira() -> None:
    assert _leitor(a=list(range(5000))).lista("a") == list(range(5000))


def test_recusa_um_item_acima_do_teto() -> None:
    assert _mensagem(lambda: _leitor(a=[1, 2, 3]).lista("a", 2)) == (
        "catálogo KEV: item 3: campo a: passa de 2 itens"
    )


@pytest.mark.parametrize("valor", ["ab", {"a": 1}, None])
def test_recusa_o_que_nao_e_lista(valor: object) -> None:
    assert _mensagem(lambda: _leitor(a=valor).lista("a", 2)) == (
        "catálogo KEV: item 3: campo a: não é uma lista"
    )
