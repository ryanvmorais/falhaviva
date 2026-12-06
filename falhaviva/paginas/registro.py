"""
O registro: o traço de 26 semanas de cada tecnologia, com um tremor por semana com falha.

O desenho é decorativo, e o texto ao lado diz as contagens. Antes da semana em que a cobertura
começa não há traço: uma linha reta diria "nenhuma falha", o que não se sabe.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from falhaviva.modelo import Item
from falhaviva.paginas.calendario import (
    Semana,
    data_por_extenso,
    mes_curto,
    mes_de,
    semana_de,
    semana_por_extenso,
)
from falhaviva.paginas.frases import nome_da_tecnologia
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import Interface
from falhaviva.paginas.marcacao import Marcado, html
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Seis meses de semanas, da mais antiga à de referência.
SEMANAS = 26

# A ordem das linhas no desenho. Ela não é a do modelo, que é a dos códigos.
ORDEM = (
    Tecnologia.PHP,
    Tecnologia.PYTHON,
    Tecnologia.JS,
    Tecnologia.JAVA,
    Tecnologia.DOTNET,
    Tecnologia.CI,
    Tecnologia.LINUX,
    Tecnologia.DADOS,
    Tecnologia.OUTRAS,
)

# Em volta dos nomes das tecnologias, que só o script sabe quais são.
TECNOLOGIAS_POR_PREENCHER = "{tecnologias}"

# As medidas do desenho, em unidades do viewBox. O tremor ocupa o meio da semana: sobe, cruza a
# linha, desce e volta, nestas distâncias do centro.
_LARGURA_DA_SEMANA = 20
_LARGURA = SEMANAS * _LARGURA_DA_SEMANA
_BASE_DO_TREMOR = 7
_PICO_DO_TREMOR = 3

# Os dias das 26 semanas, e quantos têm de sobrar depois do começo de um mês para o nome dele
# caber antes da coluna seguinte, no celular.
_DIAS = SEMANAS * 7
_DIAS_DO_ROTULO = 21

# A menor contagem que ocupa a altura toda: uma falha isolada não pode parecer enorme.
_ESCALA_MINIMA = 4


@dataclass(frozen=True, slots=True)
class Quadro:
    """
    As medidas do desenho de uma página.

    Attributes:
        altura (int): A altura do desenho.
        amplitude (int): Quanto o maior tremor se afasta da linha do meio.
    """

    altura: int
    amplitude: int


# As medidas da seção Desenho da spec 003. A amplitude fica abaixo da metade da altura: a folga
# é a do traço.
QUADRO_DA_INICIAL = Quadro(altura=44, amplitude=20)
QUADRO_DA_FALHA = Quadro(altura=72, amplitude=32)


# ---------------------------------------------------------------------------
# Contagem
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Linha:
    """
    As 26 semanas de uma tecnologia.

    Attributes:
        tecnologia (Tecnologia): A tecnologia.
        ate (Semana): A última semana.
        contagens (tuple[int | None, ...]): As falhas de cada semana, da mais antiga à última;
            ``None`` antes da semana em que a cobertura começa.
    """

    tecnologia: Tecnologia
    ate: Semana
    contagens: tuple[int | None, ...]

    @property
    def na_ultima(self) -> int:
        """
        As falhas da última semana.

        Returns:
            int: A quantidade; zero também quando a semana é de antes da cobertura.
        """
        return self.contagens[-1] or 0

    @property
    def total(self) -> int:
        """
        As falhas das 26 semanas.

        Returns:
            int: A soma.
        """
        return sum(contagem or 0 for contagem in self.contagens)

    @property
    def tem_semana_sem_dados(self) -> bool:
        """
        Diz se a linha começa antes da cobertura.

        Returns:
            bool: Se alguma semana é de antes dela.
        """
        return None in self.contagens


def linha_da_tecnologia(
    itens: Iterable[Item], tecnologia: Tecnologia, ate: Semana, cobertura_desde: date
) -> Linha:
    """
    Conta as falhas de uma tecnologia nas 26 semanas que terminam numa dada.

    Args:
        itens (Iterable[Item]): Os itens do modelo.
        tecnologia (Tecnologia): A tecnologia.
        ate (Semana): A última semana.
        cobertura_desde (date): A data inicial da cobertura.

    Returns:
        Linha: As contagens.
    """
    por_semana = Counter(
        semana_de(item.entrada) for item in itens if tecnologia in item.tecnologias
    )
    primeira = semana_de(cobertura_desde)
    semanas = [ate.anterior(quantas) for quantas in reversed(range(SEMANAS))]
    return Linha(
        tecnologia,
        ate,
        tuple(por_semana[semana] if semana >= primeira else None for semana in semanas),
    )


def linhas_da_inicial(
    itens: Sequence[Item], ate: Semana, cobertura_desde: date
) -> tuple[Linha, ...]:
    """
    Monta as linhas da página inicial.

    Args:
        itens (Sequence[Item]): Os itens do modelo.
        ate (Semana): A semana de referência.
        cobertura_desde (date): A data inicial da cobertura.

    Returns:
        tuple[Linha, ...]: Uma linha por tecnologia, na ordem do desenho; a de ``outras`` só quando
        há algum item dela no período coberto.
    """
    return tuple(
        linha_da_tecnologia(itens, tecnologia, ate, cobertura_desde)
        for tecnologia in ORDEM
        if tecnologia is not Tecnologia.OUTRAS
        or any(tecnologia in item.tecnologias for item in itens)
    )


def escala_das_linhas(linhas: Iterable[Linha]) -> int:
    """
    Dá a contagem que ocupa a altura toda, comum às linhas de uma página.

    Args:
        linhas (Iterable[Linha]): As linhas.

    Returns:
        int: A maior contagem de uma semana, ou o mínimo da escala.
    """
    contagens = (contagem or 0 for linha in linhas for contagem in linha.contagens)
    return max([_ESCALA_MINIMA, *contagens])


# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------


def texto_da_linha(linha: Linha, interface: Interface) -> str:
    """
    Diz as contagens de uma linha.

    Args:
        linha (Linha): A linha.
        interface (Interface): Os textos do idioma.

    Returns:
        str: As contagens da última semana e das 26.
    """
    return interface.plural(
        "registro.linha",
        linha.na_ultima,
        tecnologia=nome_da_tecnologia(linha.tecnologia, interface),
        semana=semana_por_extenso(linha.ate, interface.idioma),
        total=linha.total,
        semanas=SEMANAS,
    )


def legenda_da_cobertura(
    linhas: Iterable[Linha], cobertura_desde: date, interface: Interface
) -> str | None:
    """
    Explica o trecho sem traço.

    Args:
        linhas (Iterable[Linha]): As linhas da página.
        cobertura_desde (date): A data inicial da cobertura.
        interface (Interface): Os textos do idioma.

    Returns:
        str: A legenda.
        None: Quando todas as semanas têm dados.
    """
    if not any(linha.tem_semana_sem_dados for linha in linhas):
        return None
    return interface.texto(
        "registro.sem-dados", data=data_por_extenso(cobertura_desde, interface.idioma)
    )


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------


def numero_da_fracao(numerador: int, denominador: int) -> str:
    """
    Escreve uma fração com até dois decimais, sem ponto flutuante.

    Args:
        numerador (int): O numerador, não negativo.
        denominador (int): O denominador.

    Returns:
        str: O número, arredondado para baixo e sem zeros no fim (``"2"``, ``"13.33"``).
    """
    inteiro, centesimos = divmod(numerador * 100 // denominador, 100)
    return f"{inteiro}.{centesimos:02}".rstrip("0").rstrip(".")


def _tracar(contagens: Sequence[int | None], primeira: int, quadro: Quadro, escala: int) -> str:
    """
    Calcula o traço de um trecho de semanas.

    Args:
        contagens (Sequence[int | None]): As contagens do trecho.
        primeira (int): A posição da primeira delas entre as 26.
        quadro (Quadro): As medidas do desenho.
        escala (int): A contagem que ocupa a altura toda.

    Returns:
        str: O atributo ``d`` de um ``<path>``; vazio sem nenhuma semana com dados.
    """
    # A cobertura começa uma vez só: depois da primeira semana com dados, todas têm.
    inicio = primeira + sum(contagem is None for contagem in contagens)
    fim = primeira + len(contagens)
    if inicio == fim:
        return ""
    meio = quadro.altura // 2
    pontos = [f"M{inicio * _LARGURA_DA_SEMANA} {meio}"]
    for posicao, contagem in enumerate(contagens, start=primeira):
        if not contagem:
            continue
        centro = posicao * _LARGURA_DA_SEMANA + _LARGURA_DA_SEMANA // 2
        desvio = contagem * quadro.amplitude
        pontos += [
            f"L{centro - _BASE_DO_TREMOR} {meio}",
            f"L{centro - _PICO_DO_TREMOR} {numero_da_fracao(meio * escala - desvio, escala)}",
            f"L{centro + _PICO_DO_TREMOR} {numero_da_fracao(meio * escala + desvio, escala)}",
            f"L{centro + _BASE_DO_TREMOR} {meio}",
        ]
    pontos.append(f"L{fim * _LARGURA_DA_SEMANA} {meio}")
    return "".join(pontos)


def desenho_da_linha(linha: Linha, quadro: Quadro, escala: int, destacar: bool = False) -> Marcado:
    """
    Desenha uma linha, com a última semana numa faixa clara.

    Args:
        linha (Linha): A linha.
        quadro (Quadro): As medidas do desenho.
        escala (int): A contagem que ocupa a altura toda, comum às linhas da página.
        destacar (bool, optional): Se o tremor da última semana é desenhado por cima. Padrão:
            ``False``.

    Returns:
        Marcado: O SVG, escondido de quem usa leitor de tela.
    """
    ultima = SEMANAS - 1
    traco = _tracar(linha.contagens, 0, quadro, escala)
    destaques: list[Marcado] = []
    if destacar:
        tremor = _tracar(linha.contagens[ultima:], ultima, quadro, escala)
        destaques.append(html(t'<path class="tremor" d="{tremor}"/>'))
    return html(
        t'<svg class="registro" aria-hidden="true" width="100%" height="{quadro.altura}" '
        t'viewBox="0 0 {_LARGURA} {quadro.altura}" preserveAspectRatio="none">'
        t'<rect class="semana" x="{_LARGURA - _LARGURA_DA_SEMANA}" y="0" '
        t'width="{_LARGURA_DA_SEMANA}" height="{quadro.altura}"/>'
        t'<path class="traco" d="{traco}"/>{destaques}</svg>'
    )


def eixo_dos_meses(ate: Semana, idioma: Idioma) -> Marcado:
    """
    Desenha os nomes dos meses, cada um no dia em que começa.

    Args:
        ate (Semana): A última das 26 semanas.
        idioma (Idioma): O idioma dos nomes.

    Returns:
        Marcado: O SVG, escondido de quem usa leitor de tela.
    """
    primeiro = ate.anterior(SEMANAS - 1).inicio
    meses: list[Marcado] = []
    for dia in range(_DIAS - _DIAS_DO_ROTULO + 1):
        data = primeiro + timedelta(days=dia)
        if data.day != 1:
            continue
        # A metade do divisor arredonda para o centésimo mais próximo.
        posicao = numero_da_fracao(dia * 10_000 + _DIAS // 2, _DIAS * 100)
        meses.append(html(t'<text x="{posicao}%" y="14">{mes_curto(mes_de(data), idioma)}</text>'))
    return html(t'<svg aria-hidden="true" width="100%" height="20">{meses}</svg>')
