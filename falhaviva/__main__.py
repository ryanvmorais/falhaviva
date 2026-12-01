"""
Comandos do projeto, na forma ``python -m falhaviva COMANDO``.

``coletar --saida CAMINHO`` lê o token de leitura do GitHub na variável ``GITHUB_TOKEN`` e os textos
do projeto, coleta, grava o modelo e mostra o relatório. ``gerar --modelo CAMINHO --saida PASTA`` lê
o modelo gravado e gera o site, sem rede; com a variável ``GA_MEASUREMENT_ID``, as páginas têm
medição. ``comparar --site PASTA`` vê quais páginas de falha que estão no ar não existem no site
gerado, e falha se forem muitas.

O código de saída é 0 no sucesso, 1 na falha de uma etapa e 2 no argumento errado.
"""

import argparse
import os
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType

from falhaviva.coleta import Coleta, coletar
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.identificador import eh_identificador_de_medicao
from falhaviva.kev import ItemKev
from falhaviva.modelo import gravar
from falhaviva.paginas.gerador import Geracao, gerar
from falhaviva.publicacao.comparacao import Comparacao, comparar
from falhaviva.rede import Cliente, Visitante
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import carregar_textos, tirar_impressao

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_VARIAVEL_DO_TOKEN = "GITHUB_TOKEN"  # noqa: S105 - é o nome da variável, não o token
# Sem ela, o site sai sem medição e sem banner.
_VARIAVEL_DA_MEDICAO = "GA_MEASUREMENT_ID"

# O nome de cada comando, na mensagem de falha.
_NOMES: Mapping[str, str] = MappingProxyType(
    {"coletar": "coleta", "gerar": "geração", "comparar": "comparação"}
)

_SUCESSO = 0
_FALHA = 1

# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------


def _linha(texto: str) -> str:
    """
    Escreve uma linha do relatório que tem dado de fonte.

    O log do GitHub Actions lê como comando a linha que começa por ``::`` e a que tem ``##[`` em
    qualquer ponto. O marcador tira o dado do começo da linha, e o espaço desfaz a segunda forma.

    Args:
        texto (str): O texto da linha, já sem caractere de controle.

    Returns:
        str: A linha.
    """
    return f"- {texto.replace('##[', '## [')}"


def _bloco(titulo: str, textos: Iterable[str]) -> list[str]:
    """
    Escreve um bloco do relatório: o título, com a contagem, e uma linha por texto.

    Args:
        titulo (str): O título.
        textos (Iterable[str]): O texto de cada linha.

    Returns:
        list[str]: As linhas, com uma em branco antes.
    """
    linhas = [_linha(texto) for texto in textos]
    return ["", f"{titulo}: {len(linhas)}", *linhas]


def _descrever(item: ItemKev) -> str:
    """
    Descreve um item a explicar ou a rever.

    Args:
        item (ItemKev): O item.

    Returns:
        str: O item e a impressão da descrição coletada, para quem escreve o resumo registrá-la.
    """
    impressao = tirar_impressao(item.descricao)
    return f"{item.cve}: {item.fabricante}: {item.produto} ({impressao})"


def montar_relatorio(coleta: Coleta) -> str:
    """
    Monta o relatório de uma coleta.

    Args:
        coleta (Coleta): O resultado da coleta.

    Returns:
        str: O relatório, com as contagens e o que há a conferir no mapa e nos textos.
    """
    modelo = coleta.modelo
    pendencias = coleta.pendencias
    de_texto = coleta.pendencias_de_texto
    atingem = [item for item in modelo.itens if item.atinge]
    por_tecnologia = Counter(tecnologia for item in atingem for tecnologia in item.tecnologias)

    linhas = [
        f"Itens desde {modelo.cobertura_desde.isoformat()}: {len(modelo.itens)}",
        f"Atingem quem programa: {len(atingem)}",
        _linha(f"catálogo {modelo.catalogo.versao}"),
        "",
        # Um item com mais de uma tecnologia conta em cada uma.
        "Por tecnologia:",
        *(f"- {tecnologia}: {por_tecnologia[tecnologia]}" for tecnologia in Tecnologia),
    ]
    linhas += _bloco(
        "A conferir, sem pacote nem regra do mapa",
        (f"{item.cve}: {item.fabricante}: {item.produto}" for item in pendencias.a_conferir),
    )
    linhas += _bloco(
        "Regras do mapa sem uso",
        (
            f"{regra.fabricante}: {regra.produto}" if regra.produto else regra.fabricante
            for regra in pendencias.regras_sem_uso
        ),
    )
    linhas += _bloco("Ecossistemas desconhecidos", pendencias.ecossistemas_desconhecidos)
    linhas += _bloco("A explicar, sem resumo", map(_descrever, de_texto.a_explicar))
    linhas += _bloco("A rever, a descrição da fonte mudou", map(_descrever, de_texto.a_rever))
    linhas += _bloco("CWEs sem verbete nem decisão", de_texto.cwes_sem_decisao)
    linhas += _bloco("Resumos sem item que atinge quem programa", de_texto.resumos_sem_item)
    return "\n".join(linhas)


def montar_relatorio_da_geracao(geracao: Geracao) -> str:
    """
    Monta o relatório de uma geração.

    Args:
        geracao (Geracao): O resultado da geração.

    Returns:
        str: O texto, com quantas páginas há em cada idioma, o peso da maior e o que falta ao idioma
        que não foi gerado.
    """
    conferencia = geracao.conferencia
    linhas = [
        "Páginas por idioma:",
        *(f"- {idioma}: {quantas}" for idioma, quantas in conferencia.paginas.items()),
        "",
        f"Maior página: {conferencia.mais_pesada} ({conferencia.peso} bytes, com o que carrega)",
    ]
    for idioma, codigos in geracao.faltam.items():
        linhas += _bloco(f"Idioma {idioma} não gerado, verbetes sem texto", codigos)
    if geracao.sobra is not None:
        linhas += _bloco("Pasta anterior que não pôde ser apagada", [geracao.sobra])
    return "\n".join(linhas)


def montar_relatorio_da_comparacao(comparacao: Comparacao) -> str:
    """
    Monta o relatório de uma comparação.

    Args:
        comparacao (Comparacao): O resultado da comparação.

    Returns:
        str: O texto, com quantas páginas de falha estão no ar e quais deixam de existir.
    """
    linhas = [f"Páginas de falha no ar: {comparacao.no_ar}"]
    linhas += _bloco("Deixam de existir", comparacao.sumiram)
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------


def _ler_argumentos(argumentos: Sequence[str] | None) -> argparse.Namespace:
    """
    Lê a linha de comando. Um argumento errado encerra o processo com o código 2.

    Args:
        argumentos (Sequence[str] | None): Os argumentos, ou ``None`` para os do processo.

    Returns:
        argparse.Namespace: O comando, em ``comando``, e os caminhos dele.
    """
    leitor = argparse.ArgumentParser(
        prog="python -m falhaviva",
        description="Painel de vulnerabilidades (CVEs) exploradas que atingem quem programa.",
        allow_abbrev=False,
    )
    comandos = leitor.add_subparsers(required=True, metavar="comando", dest="comando")
    de_coletar = comandos.add_parser(
        "coletar",
        help="coleta os dados públicos e grava o modelo em JSON",
        description=f"Coleta os dados públicos com o token da variável {_VARIAVEL_DO_TOKEN}.",
        allow_abbrev=False,
    )
    de_coletar.add_argument(
        "--saida",
        required=True,
        type=Path,
        metavar="CAMINHO",
        help="o arquivo JSON a gravar, numa pasta que já existe",
    )
    de_gerar = comandos.add_parser(
        "gerar",
        help="gera o site a partir do modelo gravado",
        description=(
            f"Gera o site, sem rede. Com a variável {_VARIAVEL_DA_MEDICAO}, as páginas têm medição."
        ),
        allow_abbrev=False,
    )
    de_gerar.add_argument(
        "--modelo",
        required=True,
        type=Path,
        metavar="CAMINHO",
        help="o arquivo JSON que o comando coletar gravou",
    )
    de_gerar.add_argument(
        "--saida",
        required=True,
        type=Path,
        metavar="PASTA",
        help="a pasta do site: nova, vazia ou de uma geração anterior, que é substituída",
    )
    de_comparar = comandos.add_parser(
        "comparar",
        help="compara o site gerado com o que está no ar",
        description="Falha se muitas páginas de falha que estão no ar não existem no site gerado.",
        allow_abbrev=False,
    )
    de_comparar.add_argument(
        "--site",
        required=True,
        type=Path,
        metavar="PASTA",
        help="a pasta que o comando gerar gravou",
    )
    return leitor.parse_args(argumentos)


def _coletar(saida: Path) -> Coleta:
    """
    Confere o que dá para conferir sem rede, coleta e grava.

    Args:
        saida (Path): O caminho do arquivo de saída.

    Returns:
        Coleta: O resultado, já gravado.

    Raises:
        ErroDeColeta: Se uma etapa falhar.
    """
    token = os.environ.get(_VARIAVEL_DO_TOKEN)
    if not token:
        raise ErroDeColeta(Etapa.PREPARO, f"falta a variável {_VARIAVEL_DO_TOKEN}")
    # Sem isto, a falta da pasta só apareceria na gravação, depois de minutos de consultas.
    if not saida.parent.is_dir():
        raise ErroDeColeta(Etapa.PREPARO, "a pasta do arquivo de saída não existe")
    if saida.is_dir():
        raise ErroDeColeta(Etapa.PREPARO, "o caminho de saída é uma pasta")

    # Antes da rede: um texto malformado não gasta a cota (spec 002, ADR-5).
    textos = carregar_textos()
    cliente = Cliente(token, relogio=time.monotonic, esperar=time.sleep)
    coleta = coletar(cliente, textos, lambda: datetime.now(UTC))
    gravar(coleta.modelo, saida)
    return coleta


def _gerar(modelo: Path, saida: Path) -> Geracao:
    """
    Confere a variável da medição e gera o site.

    Args:
        modelo (Path): O arquivo do modelo.
        saida (Path): A pasta de saída.

    Returns:
        Geracao: O resultado, já gravado.

    Raises:
        ErroDeColeta: Se uma etapa falhar.
    """
    # Vazia é o mesmo que ausente: é assim que o GitHub Actions entrega a que não foi definida.
    medicao = os.environ.get(_VARIAVEL_DA_MEDICAO) or None
    if medicao is not None and not eh_identificador_de_medicao(medicao):
        raise ErroDeColeta(Etapa.PREPARO, f"a variável {_VARIAVEL_DA_MEDICAO} está fora da forma")
    return gerar(modelo, saida, medicao)


def main(argumentos: Sequence[str] | None = None) -> int:
    """
    Roda um comando.

    Args:
        argumentos (Sequence[str] | None, optional): Os argumentos da linha de comando. Padrão:
            ``None``, que usa os do processo.

    Returns:
        int: O código de saída.
    """
    lidos = _ler_argumentos(argumentos)
    try:
        match lidos.comando:
            case "coletar":
                relatorio = montar_relatorio(_coletar(lidos.saida))
            case "gerar":
                relatorio = montar_relatorio_da_geracao(_gerar(lidos.modelo, lidos.saida))
            case _:
                visitante = Visitante(relogio=time.monotonic)
                relatorio = montar_relatorio_da_comparacao(comparar(lidos.site, visitante.visitar))
    except ErroDeColeta as erro:
        print(f"Falha na {_NOMES[lidos.comando]}: {erro}", file=sys.stderr)
        return _FALHA
    print(relatorio)
    return _SUCESSO


if __name__ == "__main__":
    sys.exit(main())
