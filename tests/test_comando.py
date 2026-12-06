"""
Testes dos comandos, da linha de comando ao arquivo.

Isolamento: o servidor falso no lugar da conexão HTTPS, a espera trocada por uma que só anota, o
ambiente sem o token nem a medição de quem roda a suíte, os textos da coleta numa pasta própria e o
que é gravado no ``tmp_path`` do teste. Só o teste do módulo inteiro lê os textos versionados da
coleta; a geração usa os da interface.
"""

import json
import os
import runpy
import sys
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path

import pytest

from falhaviva import __main__ as modulo
from falhaviva.__main__ import (
    main,
    montar_anotacao,
    montar_relatorio,
    montar_relatorio_da_comparacao,
    montar_relatorio_da_conferencia,
    montar_relatorio_da_geracao,
)
from falhaviva.classificacao import Motivo, Pendencias
from falhaviva.coleta import Coleta
from falhaviva.explicacao import PendenciasDeTexto
from falhaviva.kev import ItemKev
from falhaviva.mapa import Regra
from falhaviva.modelo import Catalogo, Item, Modelo
from falhaviva.paginas.conferencia import Conferencia
from falhaviva.paginas.gerador import MARCA, Geracao
from falhaviva.paginas.idiomas import Idioma
from falhaviva.publicacao.comparacao import Comparacao
from falhaviva.publicacao.no_ar import Verificacao
from falhaviva.rede import Visita
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import carregar_textos
from tests.construtores import (
    aviso_ghsa,
    catalogo_kev,
    em_bytes,
    em_toml,
    glossario,
    item_kev,
    modelo_gravado,
    resumo,
    resumos,
    verbete,
)
from tests.publicado import respostas
from tests.servidor import Conexao, Servidor, resposta

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Reconhecível e sem caractere que mude ao ser codificado: num vazamento, sai como está aqui.
_TOKEN = "TokenDeTeste0123456789"  # noqa: S105 - inventado

# O conteúdo que uma falha tem de deixar como estava.
_ANTERIOR = b"o modelo anterior\n"

_AVISOS = resposta(em_bytes([aviso_ghsa()]))

# O glossário que explica o tipo do item_kev().
_GLOSSARIO = glossario(verbete(cwes=["CWE-502"]))

_SEM_PENDENCIA = Pendencias((), (), ())
_SEM_PENDENCIA_DE_TEXTO = PendenciasDeTexto((), (), (), ())


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def ambiente(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Define o token de teste, no lugar do que houver no ambiente de quem roda a suíte.

    Args:
        monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.
    """
    monkeypatch.setenv("GITHUB_TOKEN", _TOKEN)
    monkeypatch.delenv("GA_MEASUREMENT_ID", raising=False)


@pytest.fixture(autouse=True)
def textos(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    Põe os textos numa pasta do teste, no lugar da versionada, sem nada a explicar.

    Args:
        tmp_path_factory (pytest.TempPathFactory): Cria a pasta fora da do arquivo de saída.
        monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.

    Returns:
        Path: A pasta.
    """
    pasta = tmp_path_factory.mktemp("textos")
    (pasta / "glossario.toml").write_bytes(_GLOSSARIO)
    (pasta / "resumos.toml").write_bytes(resumos())
    monkeypatch.setattr(modulo, "carregar_textos", partial(carregar_textos, pasta))
    return pasta


@pytest.fixture
def esperas(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """
    Troca a espera por uma que só anota.

    Args:
        monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.

    Returns:
        list[float]: Os segundos de cada espera pedida.
    """
    pedidas: list[float] = []
    monkeypatch.setattr(time, "sleep", pedidas.append)
    return pedidas


@pytest.fixture
def saida(tmp_path: Path) -> Path:
    """
    Põe um modelo anterior no caminho de saída.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: O caminho de saída.
    """
    caminho = tmp_path / "modelo.json"
    caminho.write_bytes(_ANTERIOR)
    return caminho


def _coletar(saida: Path, *opcoes: str) -> int:
    """
    Roda o comando de coleta.

    Args:
        saida (Path): O caminho de saída.
        *opcoes (str): As outras opções.

    Returns:
        int: O código de saída.
    """
    return main(["coletar", "--saida", str(saida), *opcoes])


def _ficou_como_estava(saida: Path) -> bool:
    """
    Confere que a falha não mexeu no arquivo nem deixou outro.

    Args:
        saida (Path): O caminho de saída.

    Returns:
        bool: Se o modelo anterior está inteiro e sozinho na pasta.
    """
    return saida.read_bytes() == _ANTERIOR and list(saida.parent.iterdir()) == [saida]


# ---------------------------------------------------------------------------
# Sucesso
# ---------------------------------------------------------------------------


def test_coleta_grava_e_mostra_o_relatorio(
    saida: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    antes = datetime.now(UTC)
    assert _coletar(saida) == 0
    depois = datetime.now(UTC)

    modelo = json.loads(saida.read_bytes())
    (item,) = modelo["itens"]
    assert (item["cve"], item["motivos"], item["tecnologias"]) == (
        "CVE-2026-10001",
        ["pacote"],
        ["js"],
    )
    assert (item["tipos"], item["resumo"], item["acao"], item["sem_suporte"]) == (
        ["exemplo"],
        {"pt": "O servidor de exemplo tem uma falha."},
        "atualizar",
        False,
    )
    assert [usado["codigo"] for usado in modelo["glossario"]] == ["exemplo"]
    assert list(saida.parent.iterdir()) == [saida]
    # O modelo corta o momento em milissegundos.
    coletado_em = datetime.fromisoformat(modelo["coletado_em"])
    assert antes - timedelta(milliseconds=1) <= coletado_em <= depois

    impresso = capsys.readouterr()
    assert impresso.out.startswith(
        "Itens desde 2025-12-01: 1\nAtingem quem programa: 1\n- catálogo 2026.11.27\n"
    )
    assert "\n- js: 1\n" in impresso.out
    assert impresso.out.endswith(
        "\n\nA explicar, sem resumo: 0\n"
        "\nA rever, a descrição da fonte mudou: 0\n"
        "\nCWEs sem verbete nem decisão: 0\n"
        "\nResumos sem item que atinge quem programa: 0\n"
    )
    assert impresso.err == ""


@pytest.mark.parametrize(
    ("arquivo", "conteudo", "bloco"),
    [
        pytest.param(
            "resumos.toml",
            em_toml({}),
            "A explicar, sem resumo: 1\n- CVE-2026-10001: Exemplo: Servidor (df4bef4bd77886a1)\n",
            id="a-explicar",
        ),
        pytest.param(
            "resumos.toml",
            resumos(**{"CVE-2026-10001": resumo(descricao="0" * 16)}),
            "A rever, a descrição da fonte mudou: 1\n"
            "- CVE-2026-10001: Exemplo: Servidor (df4bef4bd77886a1)\n",
            id="a-rever",
        ),
        pytest.param(
            "glossario.toml",
            glossario(),
            "CWEs sem verbete nem decisão: 1\n- CWE-502\n",
            id="cwe-sem-decisao",
        ),
        pytest.param(
            "resumos.toml",
            resumos(**{"CVE-2026-10002": resumo()}),
            "Resumos sem item que atinge quem programa: 1\n- CVE-2026-10002\n",
            id="resumo-sem-item",
        ),
    ],
)
def test_a_pendencia_de_texto_nao_impede_a_coleta(
    arquivo: str,
    conteudo: bytes,
    bloco: str,
    textos: Path,
    saida: Path,
    servidor: Servidor,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (textos / arquivo).write_bytes(conteudo)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 0
    (item,) = json.loads(saida.read_bytes())["itens"]
    assert (item["cve"], item["acao"]) == ("CVE-2026-10001", "atualizar")
    impresso = capsys.readouterr()
    assert f"\n\n{bloco}" in impresso.out
    assert impresso.err == ""


def test_o_token_vai_a_api_e_a_mais_nenhum_lugar(
    saida: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 0
    assert [(pedido.host, pedido.cabecalhos["authorization"]) for pedido in servidor.pedidos] == [
        ("api.github.com", f"Bearer {_TOKEN}")
    ] * 2
    impresso = capsys.readouterr()
    assert impresso.out != ""
    assert _TOKEN not in impresso.out + impresso.err
    assert saida.read_bytes() != _ANTERIOR
    assert _TOKEN.encode() not in saida.read_bytes()


def test_a_falha_passageira_usa_a_espera_do_sistema(
    saida: Path, servidor: Servidor, esperas: list[float]
) -> None:
    servidor.roteirizar(
        resposta(catalogo_kev()), resposta(status=503), resposta(status=503), _AVISOS
    )
    assert _coletar(saida) == 0
    assert esperas == [2.0, 4.0]


def test_o_prazo_usa_o_relogio_que_nao_volta(
    saida: Path, servidor: Servidor, esperas: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    instantes = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: instantes[0])

    def passar() -> None:
        instantes[0] += 30.5

    servidor.roteirizar([passar, resposta(catalogo_kev())], resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 0
    assert len(servidor.pedidos) == 3
    assert esperas == [2.0]


# ---------------------------------------------------------------------------
# Preparo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [None, ""])
def test_sem_o_token_nada_e_consultado(
    valor: str | None,
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if valor is None:
        monkeypatch.delenv("GITHUB_TOKEN")
    else:
        monkeypatch.setenv("GITHUB_TOKEN", valor)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == "Falha na coleta: preparo: falta a variável GITHUB_TOKEN\n"
    assert impresso.out == ""
    assert servidor.pedidos == []
    assert _ficou_como_estava(saida)


def test_o_token_recusado_nao_aparece_na_mensagem(
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", f"{_TOKEN} com espaço")
    assert _coletar(saida) == 1
    assert capsys.readouterr().err == (
        "Falha na coleta: preparo: o token está vazio ou tem espaço ou caractere fora do ASCII\n"
    )
    assert servidor.pedidos == []


def test_a_pasta_que_nao_existe_e_falha_antes_da_consulta(
    tmp_path: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _coletar(tmp_path / "ausente" / "modelo.json") == 1
    assert capsys.readouterr().err == (
        "Falha na coleta: preparo: a pasta do arquivo de saída não existe\n"
    )
    assert servidor.pedidos == []
    assert list(tmp_path.iterdir()) == []


def test_a_saida_que_e_pasta_e_falha_antes_da_consulta(
    tmp_path: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _coletar(tmp_path) == 1
    assert capsys.readouterr().err == "Falha na coleta: preparo: o caminho de saída é uma pasta\n"
    assert servidor.pedidos == []


@pytest.mark.parametrize(
    ("arquivo", "conteudo", "mensagem"),
    [
        pytest.param(
            "glossario.toml",
            glossario(verbete(codigo="Exemplo")),
            "textos: glossario.toml: verbete 1: campo codigo: não tem a forma de um código",
            id="glossario",
        ),
        pytest.param(
            "resumos.toml",
            resumos(**{"CVE-2026-10001": resumo(pt="a <b>")}),
            "textos: resumos.toml: CVE-2026-10001: campo pt: tem < ou >",
            id="resumos",
        ),
        pytest.param(
            "resumos.toml",
            None,
            "textos: resumos.toml: não pode ser lido",
            id="ausente",
        ),
    ],
)
def test_o_texto_malformado_e_falha_antes_da_consulta(
    arquivo: str,
    conteudo: bytes | None,
    mensagem: str,
    textos: Path,
    saida: Path,
    servidor: Servidor,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caminho = textos / arquivo
    valido = caminho.read_bytes()
    if conteudo is None:
        caminho.unlink()
    else:
        caminho.write_bytes(conteudo)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == f"Falha na coleta: {mensagem}\n"
    assert impresso.out == ""
    assert servidor.pedidos == []
    assert _ficou_como_estava(saida)

    # O controle: o mesmo comando, com o texto válido de volta, faz os pedidos e grava.
    caminho.write_bytes(valido)
    assert _coletar(saida) == 0
    assert len(servidor.pedidos) == 2
    assert saida.read_bytes() != _ANTERIOR


# ---------------------------------------------------------------------------
# Falha de cada etapa
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("conexoes", "mensagem"),
    [
        pytest.param(
            [resposta(status=404)], "catálogo KEV: a resposta foi 404", id="catalogo-na-rede"
        ),
        pytest.param(
            [resposta(catalogo_kev(count=7))],
            "catálogo KEV: raiz: campo count: difere do número de itens",
            id="catalogo-na-leitura",
        ),
        pytest.param(
            [resposta(catalogo_kev()), resposta(status=401)],
            "avisos do GHSA: CVE-2026-10001: a resposta foi 401",
            id="avisos-na-rede",
        ),
        pytest.param(
            [resposta(catalogo_kev()), resposta(b"{}")],
            "avisos do GHSA: CVE-2026-10001: a resposta não é uma lista",
            id="avisos-na-leitura",
        ),
        pytest.param(
            [
                resposta(
                    catalogo_kev(*(item_kev(cveID=f"CVE-2026-{n}") for n in range(20_000, 20_901)))
                )
            ],
            "avisos do GHSA: o período tem 901 CVEs, e o máximo é 900",
            id="cota",
        ),
    ],
)
def test_a_falha_de_uma_etapa_deixa_o_arquivo_intacto(
    conexoes: list[bytes],
    mensagem: str,
    saida: Path,
    servidor: Servidor,
    capsys: pytest.CaptureFixture[str],
) -> None:
    servidor.roteirizar(*conexoes)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == f"Falha na coleta: {mensagem}\n"
    assert impresso.out == ""
    assert len(servidor.pedidos) == len(conexoes)
    assert _ficou_como_estava(saida)


def test_a_falha_da_gravacao_deixa_o_arquivo_intacto(
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def falhar(*_: Path) -> None:
        raise PermissionError(13, "negado")

    monkeypatch.setattr(os, "replace", falhar)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == (
        "Falha na coleta: gravação do modelo: o arquivo de saída não foi gravado: negado\n"
    )
    assert impresso.out == ""
    assert _ficou_como_estava(saida)


@pytest.mark.parametrize(
    "conexao",
    [
        pytest.param([resposta(_TOKEN.encode(), 401, motivo=_TOKEN)], id="recusa"),
        pytest.param([resposta(_TOKEN.encode())], id="corpo"),
        pytest.param([resposta(catalogo_kev(catalogVersion=[_TOKEN]))], id="campo"),
        pytest.param(ConnectionResetError(_TOKEN), id="corte"),
    ],
)
def test_o_token_nao_aparece_na_saida_da_falha(
    conexao: Conexao,
    saida: Path,
    servidor: Servidor,
    esperas: list[float],
    capsys: pytest.CaptureFixture[str],
) -> None:
    servidor.repetir(conexao)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err.startswith("Falha na coleta: catálogo KEV: ")
    assert _TOKEN not in impresso.out + impresso.err
    assert len(servidor.pedidos) == len(esperas) + 1


# ---------------------------------------------------------------------------
# Argumentos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "argumentos",
    [
        pytest.param([], id="nenhum"),
        pytest.param(["coletar"], id="sem-saida"),
        pytest.param(["coletar", "--saida"], id="sem-caminho"),
        pytest.param(["coletar", "--sai", "modelo.json"], id="abreviado"),
        pytest.param(["coletar", "--saida", "modelo.json", "sobra"], id="sobra"),
        pytest.param(["outro", "--saida", "modelo.json"], id="outro-comando"),
        pytest.param(["gerar"], id="gerar-sem-nada"),
        pytest.param(["gerar", "--saida", "site"], id="gerar-sem-modelo"),
        pytest.param(["gerar", "--modelo", "modelo.json"], id="gerar-sem-saida"),
        pytest.param(["gerar", "--mod", "m.json", "--saida", "site"], id="gerar-abreviado"),
        pytest.param(["coletar", "--modelo", "m.json", "--saida", "site"], id="modelo-em-coletar"),
        pytest.param(["comparar"], id="comparar-sem-site"),
        pytest.param(["comparar", "--sit", "site"], id="comparar-abreviado"),
        pytest.param(["comparar", "--saida", "site"], id="saida-em-comparar"),
        pytest.param(["comparar", "--site", "site", "--anotar"], id="anotar-em-comparar"),
        pytest.param(["coletar", "--saida", "m.json", "--anota"], id="anotar-abreviado"),
        pytest.param(["coletar", "--anotar"], id="anotar-sem-saida"),
        pytest.param(["conferir"], id="conferir-sem-site"),
        pytest.param(["conferir", "--sit", "site"], id="conferir-abreviado"),
        pytest.param(["conferir", "--saida", "site"], id="saida-em-conferir"),
    ],
)
def test_o_argumento_errado_encerra_com_2(
    argumentos: list[str],
    servidor: Servidor,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as encerramento:
        main(argumentos)
    assert encerramento.value.code == 2
    assert capsys.readouterr().err.startswith("usage: python -m falhaviva")
    assert servidor.pedidos == []
    assert list(tmp_path.iterdir()) == []


def test_o_caminho_relativo_grava_na_pasta_atual(
    saida: Path, servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(saida.parent)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(Path("modelo.json")) == 0
    assert saida.read_bytes() != _ANTERIOR


@pytest.mark.parametrize(
    ("preparar", "codigo"),
    [
        pytest.param(lambda ambiente: ambiente.delenv("GITHUB_TOKEN"), 1, id="falha"),
        pytest.param(lambda ambiente: None, 0, id="sucesso"),
    ],
)
def test_o_modulo_encerra_com_o_codigo_do_comando(
    preparar: Callable[[pytest.MonkeyPatch], None],
    codigo: int,
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preparar(monkeypatch)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    monkeypatch.setattr(sys, "argv", ["falhaviva", "coletar", "--saida", str(saida)])
    # O runpy avisa quando o módulo que vai rodar já foi importado, como foi aqui em cima.
    monkeypatch.delitem(sys.modules, "falhaviva.__main__")
    with pytest.raises(SystemExit) as encerramento:
        runpy.run_module("falhaviva", run_name="__main__")
    assert encerramento.value.code == codigo


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------


def _item(cve: str, *tecnologias: Tecnologia) -> Item:
    """
    Monta um item do modelo.

    Args:
        cve (str): O identificador.
        *tecnologias (Tecnologia): As tecnologias; sem nenhuma, o item não atinge quem programa.

    Returns:
        Item: O item.
    """
    return Item(
        cve=cve,
        entrada=date(2026, 11, 27),
        fabricante="Exemplo",
        produto="Servidor",
        nome="nome",
        descricao="descrição",
        cwes=(),
        ransomware=False,
        links=(),
        avisos=(),
        motivos=(Motivo.PACOTE,) if tecnologias else (),
        tecnologias=tecnologias,
        pacotes=(),
        tipos=(),
        resumo=None,
        acao=None,
        sem_suporte=False,
    )


def _pendente(fabricante: str, produto: str, descricao: str = "descrição") -> ItemKev:
    """
    Monta um item a conferir, a explicar ou a rever.

    Args:
        fabricante (str): O fabricante.
        produto (str): O produto.
        descricao (str, optional): A descrição. Padrão: ``"descrição"``.

    Returns:
        ItemKev: O item.
    """
    return ItemKev(
        cve="CVE-2026-10009",
        entrada=date(2026, 11, 27),
        fabricante=fabricante,
        produto=produto,
        nome="nome",
        descricao=descricao,
        cwes=(),
        ransomware=False,
        links=(),
    )


def _coleta(
    *itens: Item,
    versao: str = "2026.11.27",
    pendencias: Pendencias = _SEM_PENDENCIA,
    de_texto: PendenciasDeTexto = _SEM_PENDENCIA_DE_TEXTO,
) -> Coleta:
    """
    Monta o resultado de uma coleta.

    Args:
        *itens (Item): Os itens do modelo.
        versao (str, optional): A versão do catálogo. Padrão: ``"2026.11.27"``.
        pendencias (Pendencias, optional): As pendências do mapa. Padrão: nenhuma.
        de_texto (PendenciasDeTexto, optional): As pendências de texto. Padrão: nenhuma.

    Returns:
        Coleta: O resultado.
    """
    momento = datetime(2026, 11, 30, tzinfo=UTC)
    modelo = Modelo(1, date(2025, 12, 1), momento, Catalogo(versao, momento), itens, ())
    return Coleta(modelo, pendencias, de_texto)


def test_o_relatorio_inteiro() -> None:
    coleta = _coleta(
        _item("CVE-2026-10001", Tecnologia.JAVA, Tecnologia.JS),
        _item("CVE-2026-10002", Tecnologia.JS),
        _item("CVE-2026-10003"),
        pendencias=Pendencias(
            a_conferir=(_pendente("Fabricante", "Produto"),),
            regras_sem_uso=(Regra("Sozinho", "", None), Regra("Com", "Produto", Tecnologia.PHP)),
            ecossistemas_desconhecidos=("julia", "zig"),
        ),
        de_texto=PendenciasDeTexto(
            a_explicar=(_pendente("Um", "Novo"), _pendente("Outro", "Novo", "another one")),
            a_rever=(_pendente("Um", "Mudado"),),
            cwes_sem_decisao=("CWE-9", "CWE-78"),
            resumos_sem_item=("CVE-2025-0001", "CVE-2026-0001"),
        ),
    )
    assert montar_relatorio(coleta).split("\n") == [
        "Itens desde 2025-12-01: 3",
        "Atingem quem programa: 2",
        "- catálogo 2026.11.27",
        "",
        "Por tecnologia:",
        "- php: 0",
        "- java: 1",
        "- python: 0",
        "- js: 2",
        "- dotnet: 0",
        "- ci: 0",
        "- linux: 0",
        "- dados: 0",
        "- outras: 0",
        "",
        "A conferir, sem pacote nem regra do mapa: 1",
        "- CVE-2026-10009: Fabricante: Produto",
        "",
        "Regras do mapa sem uso: 2",
        "- Sozinho",
        "- Com: Produto",
        "",
        "Ecossistemas desconhecidos: 2",
        "- julia",
        "- zig",
        "",
        "A explicar, sem resumo: 2",
        "- CVE-2026-10009: Um: Novo (69cc91f41d846b95)",
        "- CVE-2026-10009: Outro: Novo (08518b71617eb0b4)",
        "",
        "A rever, a descrição da fonte mudou: 1",
        "- CVE-2026-10009: Um: Mudado (69cc91f41d846b95)",
        "",
        "CWEs sem verbete nem decisão: 2",
        "- CWE-9",
        "- CWE-78",
        "",
        "Resumos sem item que atinge quem programa: 2",
        "- CVE-2025-0001",
        "- CVE-2026-0001",
    ]


def test_o_relatorio_sem_pendencia() -> None:
    assert montar_relatorio(_coleta()).split("\n")[-14:] == [
        "",
        "A conferir, sem pacote nem regra do mapa: 0",
        "",
        "Regras do mapa sem uso: 0",
        "",
        "Ecossistemas desconhecidos: 0",
        "",
        "A explicar, sem resumo: 0",
        "",
        "A rever, a descrição da fonte mudou: 0",
        "",
        "CWEs sem verbete nem decisão: 0",
        "",
        "Resumos sem item que atinge quem programa: 0",
    ]


@pytest.mark.parametrize("comando", ["::error::texto", "##[error]texto"])
def test_o_dado_da_fonte_nao_vira_comando_do_log(comando: str) -> None:
    """O runner lê ``::`` no começo da linha, depois de espaços, e ``##[`` em qualquer ponto."""
    coleta = _coleta(
        versao=comando,
        pendencias=Pendencias(
            a_conferir=(_pendente(comando, comando),),
            regras_sem_uso=(),
            ecossistemas_desconhecidos=(comando,),
        ),
        de_texto=PendenciasDeTexto(
            a_explicar=(_pendente(comando, comando),),
            a_rever=(_pendente(comando, comando),),
            cwes_sem_decisao=(comando,),
            resumos_sem_item=(comando,),
        ),
    )
    linhas = montar_relatorio(coleta).split("\n")
    # O controle: o dado está no relatório, nos dez lugares.
    assert sum(linha.count("error") for linha in linhas) == 10
    assert [linha for linha in linhas if linha.lstrip().startswith("::") or "##[" in linha] == []


# ---------------------------------------------------------------------------
# Anotação
# ---------------------------------------------------------------------------


def test_a_anotacao_inteira() -> None:
    """As quantidades são todas diferentes: uma trocada por outra apareceria."""
    coleta = _coleta(
        pendencias=Pendencias(
            a_conferir=(_pendente("Fabricante", "Produto"),) * 7,
            regras_sem_uso=(Regra("Sozinho", "", None),) * 6,
            ecossistemas_desconhecidos=("julia",) * 5,
        ),
        de_texto=PendenciasDeTexto(
            a_explicar=(_pendente("Um", "Novo"),) * 4,
            a_rever=(_pendente("Um", "Mudado"),) * 3,
            cwes_sem_decisao=("CWE-9",) * 2,
            resumos_sem_item=("CVE-2025-0001",),
        ),
    )
    assert montar_anotacao(coleta) == (
        "::warning title=Pendências::"
        "A conferir, sem pacote nem regra do mapa: 7; "
        "Regras do mapa sem uso: 6; "
        "Ecossistemas desconhecidos: 5; "
        "A explicar, sem resumo: 4; "
        "A rever, a descrição da fonte mudou: 3; "
        "CWEs sem verbete nem decisão: 2; "
        "Resumos sem item que atinge quem programa: 1"
    )


def test_o_tipo_sem_pendencia_nao_entra_na_anotacao() -> None:
    coleta = _coleta(
        de_texto=PendenciasDeTexto((), (_pendente("Um", "Mudado"),), (), ()),
    )
    assert montar_anotacao(coleta) == (
        "::warning title=Pendências::A rever, a descrição da fonte mudou: 1"
    )


def test_sem_pendencia_nao_ha_anotacao() -> None:
    assert montar_anotacao(_coleta(_item("CVE-2026-10001", Tecnologia.JS))) is None


@pytest.mark.parametrize("comando", ["::error::texto", "##[error]texto", "a%0A::error::texto"])
def test_o_dado_da_fonte_nao_entra_na_anotacao(comando: str) -> None:
    coleta = _coleta(
        versao=comando,
        pendencias=Pendencias(
            a_conferir=(_pendente(comando, comando),),
            regras_sem_uso=(),
            ecossistemas_desconhecidos=(comando,),
        ),
        de_texto=PendenciasDeTexto(
            a_explicar=(_pendente(comando, comando),),
            a_rever=(_pendente(comando, comando),),
            cwes_sem_decisao=(comando,),
            resumos_sem_item=(comando,),
        ),
    )
    anotacao = montar_anotacao(coleta)
    assert anotacao is not None
    # O controle: os seis tipos foram contados, e o dado está no relatório.
    assert anotacao.count(": 1") == 6
    assert "error" in montar_relatorio(coleta)
    assert "error" not in anotacao


@pytest.mark.parametrize(
    ("opcoes", "pendente", "linhas"),
    [
        pytest.param(
            ["--anotar"],
            True,
            ["::warning title=Pendências::CWEs sem verbete nem decisão: 1"],
            id="com-a-opcao",
        ),
        pytest.param([], True, [], id="sem-a-opcao"),
        pytest.param(["--anotar"], False, [], id="sem-pendencia"),
    ],
)
def test_a_anotacao_vem_depois_do_relatorio_e_so_a_pedido(
    opcoes: list[str],
    pendente: bool,
    linhas: list[str],
    saida: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Nem a opção nem a pendência mudam o código de saída, o relatório e o modelo gravado."""
    de_texto = PendenciasDeTexto((), (), ("CWE-9",) if pendente else (), ())
    coleta = _coleta(de_texto=de_texto)
    monkeypatch.setattr(modulo, "coletar", lambda *_: coleta)
    assert _coletar(saida, *opcoes) == 0
    impresso = capsys.readouterr()
    assert impresso.out.splitlines() == [*montar_relatorio(coleta).splitlines(), *linhas]
    assert impresso.err == ""
    assert not _ficou_como_estava(saida)


def test_a_coleta_que_falha_nao_anota(
    saida: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(status=404))
    assert _coletar(saida, "--anotar") == 1
    assert capsys.readouterr().out == ""


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------


_MEDICAO = "G-A1B2C3D4E5"


@pytest.fixture
def modelo(tmp_path: Path) -> Path:
    """
    Grava o modelo mínimo, cujo verbete só tem o português.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: O arquivo.
    """
    arquivo = tmp_path / "modelo.json"
    arquivo.write_bytes(modelo_gravado())
    return arquivo


def _gerar(modelo: Path) -> int:
    """
    Roda o comando de geração, com a saída ao lado do modelo.

    Args:
        modelo (Path): O arquivo do modelo.

    Returns:
        int: O código de saída.
    """
    return main(["gerar", "--modelo", str(modelo), "--saida", str(modelo.with_name("site"))])


def test_gera_e_mostra_o_relatorio(
    modelo: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # A geração não usa a rede, e por isso não precisa do token.
    monkeypatch.delenv("GITHUB_TOKEN")
    assert _gerar(modelo) == 0
    impresso = capsys.readouterr()
    linhas = impresso.out.splitlines()
    assert linhas[:3] == ["Páginas por idioma:", "- pt: 5", ""]
    assert linhas[3].startswith("Maior página: /")
    assert linhas[4:] == ["", "Idioma en não gerado, verbetes sem texto: 1", "- exemplo"]
    assert impresso.err == ""
    assert servidor.pedidos == []
    assert (modelo.with_name("site") / "falhas/CVE-2026-10001/index.html").is_file()


@pytest.mark.parametrize(
    ("valor", "com_medicao"),
    [(None, False), ("", False), (_MEDICAO, True)],
    ids=["ausente", "vazia", "válida"],
)
def test_a_medicao_vem_da_variavel(
    valor: str | None, com_medicao: bool, modelo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if valor is not None:
        monkeypatch.setenv("GA_MEASUREMENT_ID", valor)
    assert _gerar(modelo) == 0
    inicial = (modelo.with_name("site") / "index.html").read_bytes()
    assert (f'data-medicao="{_MEDICAO}"'.encode() in inicial) is com_medicao
    assert (b"data-medicao" in inicial) is com_medicao


@pytest.mark.parametrize("valor", ["UA-12345", "G-a1b2c3d4e5", f" {_MEDICAO}", f"{_MEDICAO}0"])
def test_a_medicao_fora_da_forma_e_falha(
    valor: str, modelo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GA_MEASUREMENT_ID", valor)
    assert _gerar(modelo) == 1
    impresso = capsys.readouterr()
    assert impresso.err == (
        "Falha na geração: preparo: a variável GA_MEASUREMENT_ID está fora da forma\n"
    )
    assert impresso.out == ""
    assert list(modelo.parent.iterdir()) == [modelo]


def test_a_falha_da_geracao_diz_a_etapa_e_deixa_a_saida_intacta(
    modelo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    site = modelo.with_name("site")
    site.mkdir()
    (site / MARCA).write_bytes(_ANTERIOR)
    modelo.write_bytes(modelo_gravado(formato=2))
    assert _gerar(modelo) == 1
    impresso = capsys.readouterr()
    assert impresso.err == ("Falha na geração: leitura do modelo: raiz: campo formato: não é 1\n")
    assert impresso.out == ""
    assert [caminho.name for caminho in site.iterdir()] == [MARCA]
    assert (site / MARCA).read_bytes() == _ANTERIOR


def test_o_relatorio_da_geracao_inteiro() -> None:
    conferencia = Conferencia({Idioma.PT: 104, Idioma.EN: 103}, "/falhas/", 93_993)
    assert montar_relatorio_da_geracao(Geracao(conferencia, {}, None)).splitlines() == [
        "Páginas por idioma:",
        "- pt: 104",
        "- en: 103",
        "",
        "Maior página: /falhas/ (93993 bytes, com o que carrega)",
    ]
    faltam = {Idioma.EN: ("um", "dois")}
    com_tudo = montar_relatorio_da_geracao(Geracao(conferencia, faltam, ".site.0a.anterior"))
    assert com_tudo.splitlines()[5:] == [
        "",
        "Idioma en não gerado, verbetes sem texto: 2",
        "- um",
        "- dois",
        "",
        "Pasta anterior que não pôde ser apagada: 1",
        "- .site.0a.anterior",
    ]


# ---------------------------------------------------------------------------
# Comparação
# ---------------------------------------------------------------------------


@pytest.fixture
def site(modelo: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    """
    Gera o site do modelo mínimo, com uma página de falha, em português.

    Args:
        modelo (Path): O arquivo do modelo.
        capsys (pytest.CaptureFixture[str]): Descarta o relatório da geração.

    Returns:
        Path: A pasta do site.
    """
    assert _gerar(modelo) == 0
    capsys.readouterr()
    return modelo.with_name("site")


def _mapa_no_ar(site: Path, quantas: int) -> bytes:
    """
    Monta um mapa no ar, a partir do gerado, com falhas que o gerado não tem.

    Args:
        site (Path): A pasta do site gerado.
        quantas (int): Quantas falhas a mais.

    Returns:
        bytes: O mapa.
    """
    endereco = "https://falhaviva.ryanmorais.com.br/falhas/CVE-2026-2000"
    a_mais = "".join(f"<url><loc>{endereco}{n}/</loc></url>" for n in range(quantas))
    gerado = (site / "sitemap.xml").read_bytes()
    return gerado.replace(b"</urlset>", f"{a_mais}</urlset>".encode())


def _comparar(site: Path) -> int:
    """
    Roda o comando de comparação.

    Args:
        site (Path): A pasta do site gerado.

    Returns:
        int: O código de saída.
    """
    return main(["comparar", "--site", str(site)])


def test_compara_e_mostra_o_relatorio(
    site: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """O token do ambiente não vai ao site, e a comparação não precisa dele."""
    servidor.roteirizar(*[resposta(_mapa_no_ar(site, 0))] * 2)
    assert _comparar(site) == 0
    monkeypatch.delenv("GITHUB_TOKEN")
    assert _comparar(site) == 0
    impresso = capsys.readouterr()
    assert impresso.out == "Páginas de falha no ar: 1\n\nDeixam de existir: 0\n" * 2
    assert impresso.err == ""
    assert [(pedido.host, pedido.linha) for pedido in servidor.pedidos] == [
        ("falhaviva.ryanmorais.com.br", "GET /sitemap.xml HTTP/1.1")
    ] * 2
    assert "authorization" not in servidor.pedidos[0].cabecalhos


def test_a_comparacao_no_limite_diz_o_que_some(
    site: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(_mapa_no_ar(site, 5)))
    assert _comparar(site) == 0
    impresso = capsys.readouterr()
    assert impresso.out.splitlines() == [
        "Páginas de falha no ar: 6",
        "",
        "Deixam de existir: 5",
        *(f"- /falhas/CVE-2026-2000{n}/" for n in range(5)),
    ]
    assert impresso.err == ""


def test_a_comparacao_acima_do_limite_e_falha(
    site: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(_mapa_no_ar(site, 6)))
    assert _comparar(site) == 1
    impresso = capsys.readouterr()
    assert impresso.out == ""
    assert impresso.err.splitlines() == [
        "Falha na comparação: comparação com o que está no ar: "
        "6 páginas de falha deixariam de existir, e o limite é 5:",
        *(f"- /falhas/CVE-2026-2000{n}/" for n in range(6)),
    ]


@pytest.mark.parametrize(
    ("conexao", "motivo"),
    [
        pytest.param(resposta(status=404), "a resposta foi 404", id="ausente"),
        pytest.param(resposta(status=500), "a resposta foi 500", id="erro"),
        pytest.param(
            resposta(status=307, Location="https://exemplo.com/"),
            "a resposta foi 307",
            id="redirecionamento",
        ),
        pytest.param(resposta(declarado=2_000_001), "a resposta passa de 2000000 bytes", id="teto"),
        pytest.param(ConnectionResetError(), "a conexão foi interrompida", id="conexao"),
        pytest.param(TimeoutError(), "o tempo esgotou", id="tempo"),
    ],
)
def test_o_mapa_que_nao_vem_e_falha(
    conexao: Conexao | bytes,
    motivo: str,
    site: Path,
    servidor: Servidor,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Na primeira vez: o roteiro só tem uma conexão."""
    servidor.roteirizar(conexao)
    assert _comparar(site) == 1
    impresso = capsys.readouterr()
    assert impresso.out == ""
    assert impresso.err == (
        "Falha na comparação: comparação com o que está no ar: "
        f"o mapa no ar não pode ser lido: {motivo}\n"
    )
    assert len(servidor.pedidos) == 1


def test_o_prazo_da_comparacao_usa_o_relogio_que_nao_volta(
    site: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    instantes = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: instantes[0])

    def passar() -> None:
        instantes[0] += 30.5

    no_ar = resposta(_mapa_no_ar(site, 0))
    servidor.roteirizar([passar, no_ar], no_ar)
    assert _comparar(site) == 1
    assert capsys.readouterr().err.endswith(": o tempo esgotou\n")
    assert _comparar(site) == 0


def test_o_relatorio_da_comparacao_inteiro() -> None:
    comparacao = Comparacao(214, ("/falhas/CVE-2026-20002/", "/en/flaws/CVE-2026-20002/"))
    assert montar_relatorio_da_comparacao(comparacao).splitlines() == [
        "Páginas de falha no ar: 214",
        "",
        "Deixam de existir: 2",
        "- /falhas/CVE-2026-20002/",
        "- /en/flaws/CVE-2026-20002/",
    ]


# ---------------------------------------------------------------------------
# Conferência no ar
# ---------------------------------------------------------------------------


_SEM_TLS = resposta(status=301, Location="https://falhaviva.ryanmorais.com.br/falhas/")


def _conexao(visita: Visita) -> bytes:
    """
    Monta a resposta HTTP de uma visita.

    Args:
        visita (Visita): A visita.

    Returns:
        bytes: A resposta, como ela viaja.
    """
    return resposta(visita.corpo, visita.status, declarado=None, **visita.cabecalhos)


def _publicar(site: Path, servidor: Servidor, **trocas: list[bytes]) -> list[str]:
    """
    Publica o site gerado no servidor falso, com a visita da espera pelo domínio.

    Args:
        site (Path): A pasta do site gerado.
        servidor (Servidor): O servidor falso.
        **trocas (list[bytes]): As respostas no lugar da certa, pelo nome na raiz do site.

    Returns:
        list[str]: O nome de cada verificação, na ordem.
    """
    certas = {caminho: [_conexao(visita)] for caminho, visita in respostas(site).items()}
    certas |= {f"/{nome}/": conexoes for nome, conexoes in trocas.items()}
    em_ordem = [conexao for conexoes in certas.values() for conexao in conexoes]
    servidor.roteirizar(resposta(), *em_ordem, _SEM_TLS)
    return [*certas, "/falhas/, por http"]


def _conferir(site: Path) -> int:
    """
    Roda o comando de conferência.

    Args:
        site (Path): A pasta do site gerado.

    Returns:
        int: O código de saída.
    """
    return main(["conferir", "--site", str(site)])


def test_confere_e_mostra_cada_verificacao(
    site: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """O comando não usa o token nem a medição do ambiente, e não manda o token ao site."""
    monkeypatch.setenv("GA_MEASUREMENT_ID", "fora da forma")
    nomes = _publicar(site, servidor)
    assert _conferir(site) == 0
    impresso = capsys.readouterr()
    assert impresso.out.splitlines() == [
        "Com problema: 0",
        "",
        f"Verificações: {len(nomes)}",
        *(f"- {nome}: certo" for nome in nomes),
    ]
    assert impresso.err == ""
    caminhos = ["/", *nomes[:-1], "/falhas/"]
    assert [pedido.linha for pedido in servidor.pedidos] == [
        f"GET {caminho} HTTP/1.1" for caminho in caminhos
    ]
    assert {pedido.host for pedido in servidor.pedidos} == {"falhaviva.ryanmorais.com.br"}
    assert [pedido.tls for pedido in servidor.pedidos] == [*[True] * len(nomes), False]
    assert all("authorization" not in pedido.cabecalhos for pedido in servidor.pedidos)


def test_a_conferencia_com_problema_mostra_tudo_e_e_falha(
    site: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    nomes = _publicar(
        site, servidor, falhas=[resposta(status=403)], glossario=[resposta(status=410)]
    )
    assert _conferir(site) == 1
    impresso = capsys.readouterr()
    problemas = {
        "/falhas/": "a resposta foi 403, e não 200",
        "/glossario/": "a resposta foi 410, e não 200",
    }
    assert impresso.out.splitlines() == [
        "Com problema: 2",
        "",
        f"Verificações: {len(nomes)}",
        *(f"- {nome}: {problemas.get(nome, 'certo')}" for nome in nomes),
    ]
    assert impresso.err == (
        "Falha na conferência: conferência do site no ar: "
        f"2 de {len(nomes)} verificações com problema\n"
    )


def test_a_conferencia_usa_a_espera_do_sistema(
    site: Path, servidor: Servidor, esperas: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    certa = _conexao(respostas(site)["/falhas/"])
    _publicar(site, servidor, falhas=[resposta(b"a versao anterior"), certa])
    assert _conferir(site) == 0
    assert esperas == [10.0]
    assert "\n- /falhas/: certo (tentativa 2)\n" in capsys.readouterr().out


def test_os_prazos_da_conferencia_usam_o_relogio_que_nao_volta(
    site: Path,
    servidor: Servidor,
    esperas: list[float],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """O da visita acaba na primeira tentativa de cada domínio, e o do domínio, na segunda."""
    instantes = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: instantes[0])

    def passar() -> None:
        instantes[0] += 150.0

    servidor.repetir([passar, resposta()])
    assert _conferir(site) == 1
    impresso = capsys.readouterr()
    assert impresso.out == ""
    assert impresso.err == (
        "Falha na conferência: conferência do site no ar: "
        "o domínio não respondeu em 300 s: o tempo esgotou\n"
    )
    assert len(servidor.pedidos) == 2
    assert esperas == [15.0]


def test_a_conferencia_sem_site_e_falha_sem_pedido(
    tmp_path: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _conferir(tmp_path) == 1
    impresso = capsys.readouterr()
    assert impresso.out == ""
    assert impresso.err == (
        "Falha na conferência: conferência do site no ar: a pasta não tem um site gerado\n"
    )
    assert servidor.pedidos == []


def test_o_relatorio_da_conferencia_inteiro() -> None:
    verificacoes = (
        Verificacao("/", (), 1),
        Verificacao("/falhas/", (), 3),
        Verificacao("/rss.xml", ("um problema", "outro problema"), 1),
        Verificacao("/_headers", ("um problema",), 19),
    )
    assert montar_relatorio_da_conferencia(verificacoes).splitlines() == [
        "Com problema: 2",
        "",
        "Verificações: 4",
        "- /: certo",
        "- /falhas/: certo (tentativa 3)",
        "- /rss.xml: um problema; outro problema",
        "- /_headers: um problema (tentativa 19)",
    ]
