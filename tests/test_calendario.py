"""
Testes das semanas, dos meses e das datas por extenso.

Isolamento: funções puras, com toda data dada pelo teste; nada lê o relógio, o disco ou a rede.
"""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from falhaviva.paginas.calendario import (
    Mes,
    Semana,
    data_curta,
    data_em_utc,
    data_por_extenso,
    dia_e_mes,
    mes_curto,
    mes_de,
    mes_por_extenso,
    semana_de,
    semana_de_referencia,
    semana_por_extenso,
)
from falhaviva.paginas.idiomas import Idioma

# ---------------------------------------------------------------------------
# Construtores
# ---------------------------------------------------------------------------


def _semana(ano: int, mes: int, dia: int) -> Semana:
    """
    Monta a semana que começa numa segunda-feira.

    Args:
        ano (int): O ano.
        mes (int): O mês.
        dia (int): O dia da segunda-feira.

    Returns:
        Semana: A semana.
    """
    return Semana(date(ano, mes, dia))


# ---------------------------------------------------------------------------
# Idiomas
# ---------------------------------------------------------------------------


def test_os_codigos_dos_idiomas_sao_estaveis() -> None:
    """Os códigos são as chaves de texto do modelo."""
    assert [idioma.value for idioma in Idioma] == ["pt", "en"]


# ---------------------------------------------------------------------------
# Semana
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "inicio"),
    [
        # O domingo fecha uma semana, e a segunda-feira vizinha abre a outra.
        (date(2026, 11, 22), date(2026, 11, 16)),
        (date(2026, 11, 23), date(2026, 11, 23)),
        (date(2026, 11, 29), date(2026, 11, 23)),
        (date(2026, 11, 30), date(2026, 11, 30)),
        # O dia 1º no meio da semana: a segunda-feira é do mês ou do ano de antes.
        (date(2026, 12, 1), date(2026, 11, 30)),
        (date(2026, 1, 1), date(2025, 12, 29)),
        (date(2026, 1, 4), date(2025, 12, 29)),
        (date(2026, 1, 5), date(2026, 1, 5)),
    ],
)
def test_a_semana_de_uma_data_comeca_na_segunda_feira(data: date, inicio: date) -> None:
    assert semana_de(data) == Semana(inicio)


def test_a_semana_termina_no_domingo() -> None:
    assert _semana(2026, 11, 23).fim == date(2026, 11, 29)


def test_a_semana_anterior_comeca_sete_dias_antes() -> None:
    assert _semana(2026, 1, 5).anterior() == _semana(2025, 12, 29)


def test_a_semana_volta_quantas_forem_pedidas() -> None:
    semana = _semana(2026, 11, 23)
    assert semana.anterior(0) == semana
    assert semana.anterior(25) == _semana(2026, 6, 1)


def test_as_semanas_se_ordenam_pela_data() -> None:
    """A ordem do texto poria o dia 9 depois do dia 30."""
    antes, meio, depois = _semana(2025, 12, 29), _semana(2026, 2, 9), _semana(2026, 11, 30)
    assert sorted([depois, antes, meio]) == [antes, meio, depois]


@pytest.mark.parametrize(
    "inicio",
    [
        date(2026, 11, 22),
        date(2026, 11, 24),
        # Uma segunda-feira com hora, mesmo a zero: só a hora a reprova.
        datetime(2026, 11, 23, tzinfo=UTC),
    ],
)
def test_recusa_semana_que_nao_comeca_numa_segunda_feira_sem_hora(inicio: date) -> None:
    with pytest.raises(ValueError, match=r"^a semana começa numa segunda-feira, sem hora$"):
        Semana(inicio)


def test_recusa_a_semana_de_um_momento() -> None:
    momento = datetime(2026, 11, 25, 12, tzinfo=UTC)
    with pytest.raises(ValueError, match="sem hora"):
        semana_de(momento)
    # Controle: só a hora reprova.
    assert semana_de(momento.date()) == _semana(2026, 11, 23)


# ---------------------------------------------------------------------------
# Semana de referência
# ---------------------------------------------------------------------------


def test_a_data_de_um_momento_e_a_de_utc() -> None:
    """22h do dia 29 a três horas de UTC já é 1h do dia 30, uma segunda-feira."""
    brasilia = timezone(timedelta(hours=-3))
    assert data_em_utc(datetime(2026, 11, 29, 22, tzinfo=brasilia)) == date(2026, 11, 30)
    assert data_em_utc(datetime(2026, 11, 29, 20, tzinfo=brasilia)) == date(2026, 11, 29)


def test_recusa_momento_sem_fuso() -> None:
    momento = datetime(2026, 11, 29, 22)
    with pytest.raises(ValueError, match=r"^o momento precisa de fuso$"):
        data_em_utc(momento)
    # Controle: só o fuso faltava.
    assert data_em_utc(momento.replace(tzinfo=UTC)) == date(2026, 11, 29)


@pytest.mark.parametrize(
    ("publicado_em", "entradas", "inicio"),
    [
        # A publicação é a mais tardia: uma semana sem nenhuma entrada.
        (datetime(2026, 11, 30, tzinfo=UTC), [date(2026, 11, 27)], date(2026, 11, 30)),
        # A entrada é a mais tardia, e não é a última da lista.
        (
            datetime(2026, 11, 29, 23, 59, tzinfo=UTC),
            [date(2026, 11, 20), date(2026, 11, 30), date(2026, 11, 27)],
            date(2026, 11, 30),
        ),
        # As duas na mesma semana, e nenhuma entrada.
        (datetime(2026, 11, 29, tzinfo=UTC), [date(2026, 11, 27)], date(2026, 11, 23)),
        (datetime(2026, 11, 29, tzinfo=UTC), [], date(2026, 11, 23)),
        # Domingo em UTC-3, segunda-feira em UTC.
        (
            datetime(2026, 11, 29, 22, tzinfo=timezone(timedelta(hours=-3))),
            [date(2026, 11, 27)],
            date(2026, 11, 30),
        ),
    ],
)
def test_a_semana_de_referencia_e_a_da_data_mais_tardia(
    publicado_em: datetime, entradas: list[date], inicio: date
) -> None:
    assert semana_de_referencia(publicado_em, entradas) == Semana(inicio)


# ---------------------------------------------------------------------------
# Mês
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "mes"),
    [
        (date(2025, 12, 31), Mes(2025, 12)),
        (date(2026, 1, 1), Mes(2026, 1)),
        (date(2026, 11, 30), Mes(2026, 11)),
        (date(2026, 12, 1), Mes(2026, 12)),
    ],
)
def test_o_mes_de_uma_data(data: date, mes: Mes) -> None:
    assert mes_de(data) == mes


def test_os_meses_se_ordenam_pelo_ano_e_depois_pelo_numero() -> None:
    """Pelo número primeiro, dezembro de 2025 viria por último; como texto, o 10 antes do 9."""
    antes, meio, depois = Mes(2025, 12), Mes(2026, 9), Mes(2026, 10)
    assert sorted([depois, antes, meio]) == [antes, meio, depois]


# De janeiro a dezembro, em português e em inglês, escritos à parte dos do módulo.
_MESES_POR_EXTENSO = [
    ("janeiro", "January"),
    ("fevereiro", "February"),
    ("março", "March"),
    ("abril", "April"),
    ("maio", "May"),
    ("junho", "June"),
    ("julho", "July"),
    ("agosto", "August"),
    ("setembro", "September"),
    ("outubro", "October"),
    ("novembro", "November"),
    ("dezembro", "December"),
]


def test_o_mes_por_extenso_leva_o_ano() -> None:
    for numero, (portugues, ingles) in enumerate(_MESES_POR_EXTENSO, start=1):
        mes = Mes(2026, numero)
        assert mes_por_extenso(mes, Idioma.PT) == f"{portugues} de 2026"
        assert mes_por_extenso(mes, Idioma.EN) == f"{ingles} 2026"


def test_o_mes_curto_tem_tres_letras_e_nao_se_repete() -> None:
    meses = [Mes(2026, numero) for numero in range(1, 13)]
    portugues = [mes_curto(mes, Idioma.PT) for mes in meses]
    ingles = [mes_curto(mes, Idioma.EN) for mes in meses]
    assert " ".join(portugues) == "jan fev mar abr mai jun jul ago set out nov dez"
    assert " ".join(ingles) == "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec"


# ---------------------------------------------------------------------------
# Datas por extenso
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "portugues", "ingles"),
    [
        (date(2026, 11, 18), "18 de novembro de 2026", "November 18, 2026"),
        # Só o dia 1º tem ordinal, e só em português.
        (date(2026, 6, 1), "1º de junho de 2026", "June 1, 2026"),
        (date(2026, 6, 2), "2 de junho de 2026", "June 2, 2026"),
        (date(2026, 6, 11), "11 de junho de 2026", "June 11, 2026"),
    ],
)
def test_a_data_por_extenso(data: date, portugues: str, ingles: str) -> None:
    assert data_por_extenso(data, Idioma.PT) == portugues
    assert data_por_extenso(data, Idioma.EN) == ingles


@pytest.mark.parametrize(
    ("data", "portugues", "ingles"),
    [
        (date(2026, 11, 18), "18 de novembro", "November 18"),
        (date(2026, 6, 1), "1º de junho", "June 1"),
    ],
)
def test_o_dia_e_o_mes(data: date, portugues: str, ingles: str) -> None:
    assert dia_e_mes(data, Idioma.PT) == portugues
    assert dia_e_mes(data, Idioma.EN) == ingles


@pytest.mark.parametrize(
    ("data", "portugues", "ingles"),
    [
        (date(2026, 11, 27), "27/11", "Nov 27"),
        (date(2026, 11, 9), "09/11", "Nov 9"),
        # O dia e o mês não se confundem, e o dia 1º não leva ordinal.
        (date(2026, 2, 1), "01/02", "Feb 1"),
    ],
)
def test_a_data_curta(data: date, portugues: str, ingles: str) -> None:
    assert data_curta(data, Idioma.PT) == portugues
    assert data_curta(data, Idioma.EN) == ingles


@pytest.mark.parametrize(
    ("semana", "portugues", "ingles"),
    [
        (_semana(2026, 11, 23), "23 a 29 de novembro", "November 23 to 29"),
        # A virada de mês, e as vizinhas que começam e terminam no dia 1º.
        (
            _semana(2026, 11, 30),
            "30 de novembro a 6 de dezembro",
            "November 30 to December 6",
        ),
        (_semana(2026, 6, 1), "1º a 7 de junho", "June 1 to 7"),
        (_semana(2026, 5, 25), "25 a 31 de maio", "May 25 to 31"),
        (_semana(2026, 1, 26), "26 de janeiro a 1º de fevereiro", "January 26 to February 1"),
        # A virada de ano, e a semana seguinte, que não diz o ano.
        (
            _semana(2025, 12, 29),
            "29 de dezembro de 2025 a 4 de janeiro de 2026",
            "December 29, 2025, to January 4, 2026",
        ),
        (_semana(2026, 1, 5), "5 a 11 de janeiro", "January 5 to 11"),
        # A que termina em 31 de dezembro não vira o ano.
        (_semana(2028, 12, 25), "25 a 31 de dezembro", "December 25 to 31"),
    ],
)
def test_a_semana_por_extenso(semana: Semana, portugues: str, ingles: str) -> None:
    assert semana_por_extenso(semana, Idioma.PT) == portugues
    assert semana_por_extenso(semana, Idioma.EN) == ingles
