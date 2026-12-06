"""
Testes do registro: as contagens, a escala, o trecho sem dados, os textos e o desenho.

Isolamento: itens e semanas montados à mão e os textos versionados da interface; nada lê o relógio.
"""

import re
from dataclasses import replace
from datetime import date

import pytest

from falhaviva.classificacao import Motivo
from falhaviva.explicacao import Acao
from falhaviva.modelo import Item
from falhaviva.paginas.calendario import Semana
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import carregar_interface
from falhaviva.paginas.registro import (
    QUADRO_DA_FALHA,
    QUADRO_DA_INICIAL,
    SEMANAS,
    Linha,
    Quadro,
    desenho_da_linha,
    eixo_dos_meses,
    escala_das_linhas,
    legenda_da_cobertura,
    linha_da_tecnologia,
    linhas_da_inicial,
    texto_da_linha,
)
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PT = carregar_interface()[Idioma.PT]
_EN = carregar_interface()[Idioma.EN]

# A semana de referência, e a primeira das 26 que terminam nela.
_ATE = Semana(date(2026, 11, 23))
_PRIMEIRA = date(2026, 6, 1)

# Bem antes da janela: todas as semanas têm dados.
_COBERTURA = date(2025, 12, 1)

_ITEM = Item(
    cve="CVE-2026-10001",
    entrada=date(2026, 11, 27),
    fabricante="Exemplo",
    produto="Servidor",
    nome="Nome",
    descricao="Descrição.",
    cwes=(),
    ransomware=False,
    links=(),
    avisos=(),
    motivos=(Motivo.MAPA,),
    tecnologias=(Tecnologia.JS,),
    pacotes=(),
    tipos=(),
    resumo=None,
    acao=Acao.AVISO,
    sem_suporte=False,
)


# ---------------------------------------------------------------------------
# Construtores
# ---------------------------------------------------------------------------


def _item(entrada: date, *tecnologias: Tecnologia) -> Item:
    """
    Monta um item.

    Args:
        entrada (date): A data de entrada.
        *tecnologias (Tecnologia): As tecnologias.

    Returns:
        Item: O item.
    """
    return replace(_ITEM, entrada=entrada, tecnologias=tecnologias)


def _linha(
    *ultimas: int | None, antes: int | None = 0, tecnologia: Tecnologia = Tecnologia.JS
) -> Linha:
    """
    Monta uma linha pelas últimas semanas.

    Args:
        *ultimas (int | None): As contagens das últimas semanas.
        antes (int | None, optional): A contagem de cada uma das outras. Padrão: 0.
        tecnologia (Tecnologia, optional): A tecnologia. Padrão: ``Tecnologia.JS``.

    Returns:
        Linha: A linha, com 26 semanas.
    """
    return Linha(tecnologia, _ATE, (antes,) * (26 - len(ultimas)) + ultimas)


def _traco(linha: Linha, quadro: Quadro = QUADRO_DA_INICIAL, escala: int = 4) -> str:
    """
    Tira o traço do desenho de uma linha.

    Args:
        linha (Linha): A linha.
        quadro (Quadro, optional): As medidas. Padrão: as da inicial.
        escala (int, optional): A escala. Padrão: 4.

    Returns:
        str: O atributo ``d``.
    """
    desenho = str(desenho_da_linha(linha, quadro, escala))
    return desenho.split('<path class="traco" d="')[1].split('"')[0]


# ---------------------------------------------------------------------------
# Contagem
# ---------------------------------------------------------------------------


def test_sao_26_semanas_que_terminam_na_dada() -> None:
    linha = linha_da_tecnologia([], Tecnologia.JS, _ATE, _COBERTURA)
    assert SEMANAS == 26
    assert linha == Linha(Tecnologia.JS, _ATE, (0,) * 26)


@pytest.mark.parametrize(
    ("entrada", "posicao"),
    [
        # A segunda-feira e o domingo das duas pontas, com o vizinho de fora.
        (date(2026, 5, 31), None),
        (_PRIMEIRA, 0),
        (date(2026, 6, 7), 0),
        (date(2026, 6, 8), 1),
        (date(2026, 11, 22), 24),
        (date(2026, 11, 23), 25),
        (date(2026, 11, 29), 25),
        (date(2026, 11, 30), None),
    ],
)
def test_a_falha_conta_na_semana_em_que_entrou(entrada: date, posicao: int | None) -> None:
    itens = [_item(entrada, Tecnologia.JS)]
    contagens = linha_da_tecnologia(itens, Tecnologia.JS, _ATE, _COBERTURA).contagens
    assert contagens == tuple(int(numero == posicao) for numero in range(26))


def test_conta_so_as_falhas_da_tecnologia() -> None:
    dia = date(2026, 11, 27)
    itens = [
        _item(dia, Tecnologia.JS),
        _item(dia, Tecnologia.PHP),
        _item(dia, Tecnologia.JAVA, Tecnologia.JS),
        _item(dia),
    ]
    linhas = {
        tecnologia: linha_da_tecnologia(itens, tecnologia, _ATE, _COBERTURA).na_ultima
        for tecnologia in (Tecnologia.JS, Tecnologia.PHP, Tecnologia.JAVA, Tecnologia.CI)
    }
    assert linhas == {
        Tecnologia.JS: 2,
        Tecnologia.PHP: 1,
        Tecnologia.JAVA: 1,
        Tecnologia.CI: 0,
    }


def test_a_ultima_semana_e_o_total() -> None:
    linha = _linha(3, 0, 2, antes=None)
    assert (linha.na_ultima, linha.total) == (2, 5)
    assert _linha(5, None).na_ultima == 0


# ---------------------------------------------------------------------------
# Cobertura
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cobertura", "sem_dados"),
    [
        pytest.param(date(2025, 12, 1), 0, id="antes-da-janela"),
        pytest.param(_PRIMEIRA, 0, id="na-primeira-semana"),
        pytest.param(date(2026, 6, 7), 0, id="no-domingo-da-primeira"),
        pytest.param(date(2026, 6, 8), 1, id="na-segunda-semana"),
        pytest.param(date(2026, 8, 26), 12, id="no-meio-de-uma-semana"),
        pytest.param(date(2026, 11, 23), 25, id="na-ultima-semana"),
        pytest.param(date(2026, 11, 30), 26, id="depois-da-janela"),
    ],
)
def test_nao_ha_contagem_antes_da_cobertura(cobertura: date, sem_dados: int) -> None:
    linha = linha_da_tecnologia([], Tecnologia.JS, _ATE, cobertura)
    assert linha.contagens == (None,) * sem_dados + (0,) * (26 - sem_dados)
    assert linha.tem_semana_sem_dados is (sem_dados > 0)


def test_a_semana_em_que_a_cobertura_comeca_conta() -> None:
    itens = [_item(date(2026, 8, 26), Tecnologia.JS)]
    contagens = linha_da_tecnologia(itens, Tecnologia.JS, _ATE, date(2026, 8, 26)).contagens
    assert contagens == (None,) * 12 + (1,) + (0,) * 13


def test_a_legenda_so_aparece_com_trecho_sem_dados() -> None:
    cobertura = date(2026, 6, 1)
    com, sem = _linha(0, antes=None), _linha(0)
    assert legenda_da_cobertura([sem, com], cobertura, _PT) == (
        "sem dados antes de 1º de junho de 2026"
    )
    assert legenda_da_cobertura([com], cobertura, _EN) == "no data before June 1, 2026"
    assert legenda_da_cobertura([sem, sem], cobertura, _PT) is None


# ---------------------------------------------------------------------------
# Inicial
# ---------------------------------------------------------------------------


_ORDEM = ["php", "python", "js", "java", "dotnet", "ci", "linux", "dados"]


def test_uma_linha_por_tecnologia_na_ordem_do_desenho() -> None:
    linhas = linhas_da_inicial([], _ATE, _COBERTURA)
    assert [linha.tecnologia.value for linha in linhas] == _ORDEM
    assert {linha.ate for linha in linhas} == {_ATE}


def test_outras_aparece_com_um_item_mesmo_de_antes_das_26_semanas() -> None:
    """O período coberto é maior que a janela."""
    itens = [_item(date(2025, 12, 5), Tecnologia.OUTRAS)]
    linhas = linhas_da_inicial(itens, _ATE, _COBERTURA)
    assert [linha.tecnologia.value for linha in linhas] == [*_ORDEM, "outras"]
    assert linhas[-1].total == 0
    # Todas as tecnologias têm lugar na ordem.
    assert {linha.tecnologia for linha in linhas} == set(Tecnologia)


def test_cada_linha_conta_a_sua_tecnologia() -> None:
    itens = [
        _item(date(2026, 11, 27), Tecnologia.PHP),
        _item(date(2026, 11, 20), Tecnologia.DADOS),
        _item(date(2026, 11, 28), Tecnologia.DADOS),
    ]
    linhas = linhas_da_inicial(itens, _ATE, date(2026, 11, 16))
    por_codigo = {linha.tecnologia.value: linha.contagens for linha in linhas}
    assert por_codigo["php"] == (None,) * 24 + (0, 1)
    assert por_codigo["dados"] == (None,) * 24 + (1, 1)
    assert por_codigo["ci"] == (None,) * 24 + (0, 0)


# ---------------------------------------------------------------------------
# Escala
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("linhas", "escala"),
    [
        pytest.param([], 4, id="sem-linha"),
        pytest.param([_linha(0)], 4, id="sem-falha"),
        pytest.param([_linha(1)], 4, id="uma-falha"),
        pytest.param([_linha(4)], 4, id="no-minimo"),
        pytest.param([_linha(5)], 5, id="acima-do-minimo"),
        pytest.param([_linha(7, 2, antes=None), _linha(6)], 7, id="a-maior-das-linhas"),
        pytest.param([_linha(6), _linha(7, 2)], 7, id="a-maior-na-segunda"),
    ],
)
def test_a_escala_e_a_maior_contagem_ou_o_minimo(linhas: list[Linha], escala: int) -> None:
    assert escala_das_linhas(linhas) == escala


# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("linha", "pt", "en"),
    [
        pytest.param(
            _linha(3, 0),
            "JavaScript: 0 falhas na semana de 23 a 29 de novembro, 3 em 26 semanas",
            "JavaScript: 0 flaws in the week of November 23 to 29, 3 in 26 weeks",
            id="nenhuma",
        ),
        pytest.param(
            _linha(3, 1, tecnologia=Tecnologia.PYTHON),
            "Python e IA: 1 falha na semana de 23 a 29 de novembro, 4 em 26 semanas",
            "Python and AI: 1 flaw in the week of November 23 to 29, 4 in 26 weeks",
            id="uma",
        ),
        pytest.param(
            _linha(3, 2),
            "JavaScript: 2 falhas na semana de 23 a 29 de novembro, 5 em 26 semanas",
            "JavaScript: 2 flaws in the week of November 23 to 29, 5 in 26 weeks",
            id="varias",
        ),
    ],
)
def test_o_texto_da_linha_diz_as_contagens(linha: Linha, pt: str, en: str) -> None:
    assert texto_da_linha(linha, _PT) == pt
    assert texto_da_linha(linha, _EN) == en


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------


def test_as_semanas_sem_falha_sao_uma_linha_reta() -> None:
    assert _traco(_linha(0)) == "M0 22L520 22"


def test_o_tremor_fica_no_meio_da_semana() -> None:
    contagens = (1, *(0,) * 24, 4)
    assert _traco(Linha(Tecnologia.JS, _ATE, contagens)) == (
        "M0 22L3 22L7 17L13 27L17 22L503 22L507 2L513 42L517 22L520 22"
    )


def test_a_altura_do_tremor_segue_a_escala() -> None:
    """Uma em sete ocupa um sétimo da altura, com dois decimais, para baixo."""
    assert _traco(_linha(1), escala=7) == "M0 22L503 22L507 19.14L513 24.85L517 22L520 22"
    assert _traco(_linha(7), escala=7) == "M0 22L503 22L507 2L513 42L517 22L520 22"
    assert _traco(_linha(1), escala=21) == "M0 22L503 22L507 21.04L513 22.95L517 22L520 22"
    assert _traco(_linha(1), escala=8) == "M0 22L503 22L507 19.5L513 24.5L517 22L520 22"


def test_o_quadro_da_falha_e_mais_alto() -> None:
    assert _traco(_linha(1), QUADRO_DA_FALHA) == "M0 36L503 36L507 28L513 44L517 36L520 36"
    assert _traco(_linha(4), QUADRO_DA_FALHA) == "M0 36L503 36L507 4L513 68L517 36L520 36"


def test_o_traco_comeca_na_semana_em_que_ha_dados() -> None:
    assert _traco(_linha(0, 1, antes=None)) == "M480 22L503 22L507 17L513 27L517 22L520 22"
    assert _traco(_linha(1, 0, antes=None)) == "M480 22L483 22L487 17L493 27L497 22L520 22"


def test_sem_nenhuma_semana_com_dados_nao_ha_traco() -> None:
    assert _traco(_linha(None, antes=None)) == ""


def test_o_desenho_da_inicial() -> None:
    assert str(desenho_da_linha(_linha(0), QUADRO_DA_INICIAL, 4)) == (
        '<svg class="registro" aria-hidden="true" width="100%" height="44" '
        'viewBox="0 0 520 44" preserveAspectRatio="none">'
        '<rect class="semana" x="500" y="0" width="20" height="44"/>'
        '<path class="traco" d="M0 22L520 22"/></svg>'
    )


def test_o_desenho_da_falha_destaca_so_o_tremor_da_ultima_semana() -> None:
    assert str(desenho_da_linha(_linha(1, 2), QUADRO_DA_FALHA, 4, destacar=True)) == (
        '<svg class="registro" aria-hidden="true" width="100%" height="72" '
        'viewBox="0 0 520 72" preserveAspectRatio="none">'
        '<rect class="semana" x="500" y="0" width="20" height="72"/>'
        '<path class="traco" d="M0 36L483 36L487 28L493 44L497 36'
        'L503 36L507 20L513 52L517 36L520 36"/>'
        '<path class="tremor" d="M500 36L503 36L507 20L513 52L517 36L520 36"/></svg>'
    )


# ---------------------------------------------------------------------------
# Eixo
# ---------------------------------------------------------------------------


def _meses(ate: date) -> list[tuple[str, str]]:
    """
    Lê os meses do eixo.

    Args:
        ate (date): A segunda-feira da última semana.

    Returns:
        list[tuple[str, str]]: A posição e o nome de cada um.
    """
    return re.findall(
        r'<text x="([0-9.]+)%" y="14">([a-z]+)</text>', str(eixo_dos_meses(Semana(ate), Idioma.PT))
    )


def test_o_eixo_por_inteiro() -> None:
    """Cada mês no dia em que começa; o primeiro da janela, que começa no dia 1º, na ponta."""
    assert str(eixo_dos_meses(_ATE, Idioma.EN)) == (
        '<svg aria-hidden="true" width="100%" height="20"><text x="0%" y="14">Jun</text>'
        '<text x="16.48%" y="14">Jul</text><text x="33.52%" y="14">Aug</text>'
        '<text x="50.55%" y="14">Sep</text><text x="67.03%" y="14">Oct</text>'
        '<text x="84.07%" y="14">Nov</text></svg>'
    )


def test_o_mes_que_comeca_antes_da_janela_nao_aparece() -> None:
    assert _meses(date(2026, 11, 16)) == [
        ("3.85", "jun"),
        ("20.33", "jul"),
        ("37.36", "ago"),
        ("54.4", "set"),
        ("70.88", "out"),
        ("87.91", "nov"),
    ]


def test_o_mes_que_comeca_perto_do_fim_nao_aparece() -> None:
    """O nome não caberia: com 21 dias pela frente aparece, com 20 não."""
    # 1º de março cai na segunda-feira, e 1º de dezembro, na terça.
    assert _meses(date(2027, 3, 15))[-1] == ("88.46", "mar")
    assert _meses(date(2026, 12, 14))[-1] == ("72.53", "nov")


def test_o_eixo_diz_os_meses_em_portugues() -> None:
    assert [nome for _, nome in _meses(date(2026, 11, 23))] == [
        "jun",
        "jul",
        "ago",
        "set",
        "out",
        "nov",
    ]
