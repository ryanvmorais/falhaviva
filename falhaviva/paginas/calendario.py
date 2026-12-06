"""
Semanas, meses e datas por extenso, nos idiomas das páginas.

Nada aqui lê o relógio, o fuso ou o ``locale`` da máquina: a mesma data dá sempre o mesmo texto. O
português sai em minúsculas, para caber no meio de uma frase.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from types import MappingProxyType

from falhaviva.paginas.idiomas import Idioma

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# De janeiro a dezembro.
_MESES: Mapping[Idioma, tuple[str, ...]] = MappingProxyType(
    {
        Idioma.PT: (
            "janeiro",
            "fevereiro",
            "março",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        ),
        Idioma.EN: (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
    }
)

# As três primeiras letras distinguem os doze meses nos dois idiomas.
_LETRAS_DO_MES_CURTO = 3

# De uma segunda-feira à seguinte.
_DIAS_DA_SEMANA = 7


# ---------------------------------------------------------------------------
# Semanas e meses
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, order=True)
class Semana:
    """
    Uma semana, de segunda-feira a domingo.

    Attributes:
        inicio (date): A segunda-feira.
    """

    inicio: date

    def __post_init__(self) -> None:
        """
        Confere que a semana começa numa segunda-feira.

        Raises:
            ValueError: Se o início não for uma segunda-feira, ou se tiver hora.
        """
        # datetime é subclasse de date: a hora ficaria no início e mudaria a comparação.
        if isinstance(self.inicio, datetime) or self.inicio.weekday() != 0:
            raise ValueError("a semana começa numa segunda-feira, sem hora")

    @property
    def fim(self) -> date:
        """
        O domingo da semana.

        Returns:
            date: O último dia, inclusive.
        """
        return self.inicio + timedelta(days=_DIAS_DA_SEMANA - 1)

    def anterior(self, quantas: int = 1) -> Semana:
        """
        Volta algumas semanas.

        Args:
            quantas (int, optional): Quantas semanas voltar. Padrão: 1.

        Returns:
            Semana: A semana de antes.
        """
        return Semana(self.inicio - timedelta(days=_DIAS_DA_SEMANA * quantas))


@dataclass(frozen=True, slots=True, order=True)
class Mes:
    """
    Um mês de um ano.

    Attributes:
        ano (int): O ano.
        numero (int): O mês, de 1 a 12.
    """

    ano: int
    numero: int


def semana_de(data: date) -> Semana:
    """
    Dá a semana de uma data.

    Args:
        data (date): A data, sem hora.

    Returns:
        Semana: A semana em que a data cai.

    Raises:
        ValueError: Se a data tiver hora.
    """
    return Semana(data - timedelta(days=data.weekday()))


def mes_de(data: date) -> Mes:
    """
    Dá o mês de uma data.

    Args:
        data (date): A data.

    Returns:
        Mes: O mês em que a data cai.
    """
    return Mes(data.year, data.month)


def data_em_utc(momento: datetime) -> date:
    """
    Dá a data de um momento, em UTC.

    Args:
        momento (datetime): O momento, com fuso.

    Returns:
        date: A data dele em UTC.

    Raises:
        ValueError: Se o momento não tiver fuso: a conversão usaria o da máquina.
    """
    if momento.utcoffset() is None:
        raise ValueError("o momento precisa de fuso")
    return momento.astimezone(UTC).date()


def semana_de_referencia(publicado_em: datetime, entradas: Iterable[date]) -> Semana:
    """
    Dá a semana de que a página inicial fala.

    Args:
        publicado_em (datetime): A publicação do catálogo, com fuso.
        entradas (Iterable[date]): As datas de entrada dos itens, em qualquer ordem.

    Returns:
        Semana: A semana da mais tardia entre a publicação e as entradas.

    Raises:
        ValueError: Se a publicação não tiver fuso.
    """
    return semana_de(max([data_em_utc(publicado_em), *entradas]))


# ---------------------------------------------------------------------------
# Por extenso
# ---------------------------------------------------------------------------


def _dia(data: date, idioma: Idioma) -> str:
    """
    Escreve o dia de uma data.

    Args:
        data (date): A data.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: O número do dia, com o ordinal do dia 1º em português.
    """
    return "1º" if idioma is Idioma.PT and data.day == 1 else str(data.day)


def dia_e_mes(data: date, idioma: Idioma) -> str:
    """
    Escreve o dia e o mês de uma data, sem o ano.

    Args:
        data (date): A data.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"1º de junho"`` ou ``"June 1"``.
    """
    mes = _MESES[idioma][data.month - 1]
    dia = _dia(data, idioma)
    return f"{dia} de {mes}" if idioma is Idioma.PT else f"{mes} {dia}"


def data_por_extenso(data: date, idioma: Idioma) -> str:
    """
    Escreve uma data com o ano.

    Args:
        data (date): A data.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"18 de novembro de 2026"`` ou ``"November 18, 2026"``.
    """
    juncao = " de " if idioma is Idioma.PT else ", "
    return f"{dia_e_mes(data, idioma)}{juncao}{data.year}"


def data_curta(data: date, idioma: Idioma) -> str:
    """
    Escreve uma data sem o ano, para uma lista que já o diz.

    Args:
        data (date): A data.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"09/11"`` ou ``"Nov 9"``.
    """
    if idioma is Idioma.PT:
        return f"{data.day:02}/{data.month:02}"
    return f"{mes_curto(mes_de(data), idioma)} {data.day}"


def mes_por_extenso(mes: Mes, idioma: Idioma) -> str:
    """
    Escreve um mês com o ano.

    Args:
        mes (Mes): O mês.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"novembro de 2026"`` ou ``"November 2026"``.
    """
    juncao = " de " if idioma is Idioma.PT else " "
    return f"{_MESES[idioma][mes.numero - 1]}{juncao}{mes.ano}"


def mes_curto(mes: Mes, idioma: Idioma) -> str:
    """
    Escreve um mês abreviado, sem o ano.

    Args:
        mes (Mes): O mês.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"nov"`` ou ``"Nov"``.
    """
    return _MESES[idioma][mes.numero - 1][:_LETRAS_DO_MES_CURTO]


def semana_por_extenso(semana: Semana, idioma: Idioma) -> str:
    """
    Escreve uma semana pelas datas, sem repetir o mês e com o ano só na virada.

    Args:
        semana (Semana): A semana.
        idioma (Idioma): O idioma do texto.

    Returns:
        str: ``"23 a 29 de novembro"`` ou ``"November 23 to 29"``; na virada do ano, as duas datas
        inteiras.
    """
    inicio, fim = semana.inicio, semana.fim
    portugues = idioma is Idioma.PT
    if inicio.year != fim.year:
        # Em inglês, o ano no meio da frase pede uma vírgula depois.
        juncao = " a " if portugues else ", to "
        return f"{data_por_extenso(inicio, idioma)}{juncao}{data_por_extenso(fim, idioma)}"
    juncao = " a " if portugues else " to "
    if inicio.month != fim.month:
        return f"{dia_e_mes(inicio, idioma)}{juncao}{dia_e_mes(fim, idioma)}"
    # O mês acompanha o último dia em português e o primeiro em inglês.
    if portugues:
        return f"{_dia(inicio, idioma)}{juncao}{dia_e_mes(fim, idioma)}"
    return f"{dia_e_mes(inicio, idioma)}{juncao}{_dia(fim, idioma)}"
