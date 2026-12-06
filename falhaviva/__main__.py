"""
Comandos do projeto, na forma ``python -m falhaviva COMANDO``.

``coletar --saida CAMINHO`` lê o token de leitura do GitHub na variável ``GITHUB_TOKEN`` e os textos
do projeto, coleta, grava o modelo e mostra o relatório; com ``--anotar``, mostra também a linha que
o GitHub Actions lê como aviso. ``gerar --modelo CAMINHO --saida PASTA`` lê o modelo gravado e gera
o site, sem rede; com a variável ``GA_MEASUREMENT_ID``, as páginas têm medição. ``comparar --site
PASTA`` vê quais páginas de falha que estão no ar não existem no site gerado, e falha se forem
muitas. ``conferir --site PASTA`` pede o site publicado e falha se ele não for o gerado.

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
from falhaviva.publicacao.no_ar import Verificacao, conferir_no_ar
from falhaviva.rede import Cliente, Visitante, visitar_sem_tls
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
    {
        "coletar": "coleta",
        "gerar": "geração",
        "comparar": "comparação",
        "conferir": "conferência",
    }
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


def _listar_pendencias(coleta: Coleta) -> list[tuple[str, list[str]]]:
    """
    Lista o que há a conferir no mapa e nos textos.

    Args:
        coleta (Coleta): O resultado da coleta.

    Returns:
        list[tuple[str, list[str]]]: O título de cada tipo e as pendências dele, que podem ser
        nenhuma.
    """
    do_mapa = coleta.pendencias
    de_texto = coleta.pendencias_de_texto
    return [
        (
            "A conferir, sem pacote nem regra do mapa",
            [f"{item.cve}: {item.fabricante}: {item.produto}" for item in do_mapa.a_conferir],
        ),
        (
            "Regras do mapa sem uso",
            [
                f"{regra.fabricante}: {regra.produto}" if regra.produto else regra.fabricante
                for regra in do_mapa.regras_sem_uso
            ],
        ),
        ("Ecossistemas desconhecidos", list(do_mapa.ecossistemas_desconhecidos)),
        ("A explicar, sem resumo", list(map(_descrever, de_texto.a_explicar))),
        ("A rever, a descrição da fonte mudou", list(map(_descrever, de_texto.a_rever))),
        ("CWEs sem verbete nem decisão", list(de_texto.cwes_sem_decisao)),
        ("Resumos sem item que atinge quem programa", list(de_texto.resumos_sem_item)),
    ]


def montar_anotacao(coleta: Coleta) -> str | None:
    """
    Monta o aviso das pendências, na forma que o GitHub Actions lê como comando.

    Só leva textos fixos e contagens: um dado de fonte aqui seria parte do comando.

    Args:
        coleta (Coleta): O resultado da coleta.

    Returns:
        str | None: A linha, ou ``None`` se não há pendência.
    """
    contagens = [
        f"{titulo}: {len(textos)}" for titulo, textos in _listar_pendencias(coleta) if textos
    ]
    return f"::warning title=Pendências::{'; '.join(contagens)}" if contagens else None


def montar_relatorio(coleta: Coleta) -> str:
    """
    Monta o relatório de uma coleta.

    Args:
        coleta (Coleta): O resultado da coleta.

    Returns:
        str: O relatório, com as contagens e o que há a conferir no mapa e nos textos.
    """
    modelo = coleta.modelo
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
    for titulo, textos in _listar_pendencias(coleta):
        linhas += _bloco(titulo, textos)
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


def _contar_com_problema(verificacoes: Iterable[Verificacao]) -> int:
    """
    Conta as verificações que não passaram.

    Args:
        verificacoes (Iterable[Verificacao]): As verificações.

    Returns:
        int: Quantas têm algum problema.
    """
    return sum(1 for verificacao in verificacoes if verificacao.problemas)


def _descrever_verificacao(verificacao: Verificacao) -> str:
    """
    Descreve uma verificação.

    Args:
        verificacao (Verificacao): A verificação.

    Returns:
        str: O nome, o que não passou e, se houve mais de uma, em que tentativa ela terminou.
    """
    desfecho = "; ".join(verificacao.problemas) or "certo"
    tentativa = f" (tentativa {verificacao.tentativas})" if verificacao.tentativas > 1 else ""
    return f"{verificacao.nome}: {desfecho}{tentativa}"


def montar_relatorio_da_conferencia(verificacoes: Sequence[Verificacao]) -> str:
    """
    Monta o relatório de uma conferência do site no ar.

    Args:
        verificacoes (Sequence[Verificacao]): As verificações.

    Returns:
        str: O texto, com uma linha por verificação.
    """
    linhas = [f"Com problema: {_contar_com_problema(verificacoes)}"]
    linhas += _bloco("Verificações", map(_descrever_verificacao, verificacoes))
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
        argparse.Namespace: O comando, em ``comando``, e os argumentos dele.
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
    de_coletar.add_argument(
        "--anotar",
        action="store_true",
        help="mostra também quantas pendências há, como aviso do GitHub Actions",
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
    de_conferir = comandos.add_parser(
        "conferir",
        help="confere se o que está no ar é o site gerado",
        description="Pede o site publicado e falha se ele não for o gerado.",
        allow_abbrev=False,
    )
    de_conferir.add_argument(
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


def _conferir(site: Path) -> None:
    """
    Confere o site no ar e mostra cada verificação.

    Args:
        site (Path): A pasta do site gerado.

    Raises:
        ErroDeColeta: Se a conferência não puder ser feita, ou se uma verificação não passar.
    """
    verificacoes = conferir_no_ar(
        site,
        Visitante(relogio=time.monotonic).visitar,
        visitar_sem_tls,
        relogio=time.monotonic,
        esperar=time.sleep,
    )
    # Já na saída: a mensagem da falha vai à de erros, que passaria à frente.
    print(montar_relatorio_da_conferencia(verificacoes), flush=True)
    if com_problema := _contar_com_problema(verificacoes):
        raise ErroDeColeta(
            Etapa.NO_AR, f"{com_problema} de {len(verificacoes)} verificações com problema"
        )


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
                coleta = _coletar(lidos.saida)
                print(montar_relatorio(coleta))
                if lidos.anotar and (anotacao := montar_anotacao(coleta)) is not None:
                    print(anotacao)
            case "gerar":
                print(montar_relatorio_da_geracao(_gerar(lidos.modelo, lidos.saida)))
            case "comparar":
                visitante = Visitante(relogio=time.monotonic)
                print(montar_relatorio_da_comparacao(comparar(lidos.site, visitante.visitar)))
            case _:
                _conferir(lidos.site)
    except ErroDeColeta as erro:
        print(f"Falha na {_NOMES[lidos.comando]}: {erro}", file=sys.stderr)
        return _FALHA
    return _SUCESSO


if __name__ == "__main__":
    sys.exit(main())
