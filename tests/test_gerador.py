"""
Testes da geração do site: a montagem, a pasta de saída e a troca.

Os textos da interface e os arquivos das páginas são os versionados; os modelos são montados à mão.
Cada falha confere a árvore inteira em volta da saída, antes e depois. Isolamento: tudo é gravado no
``tmp_path`` do teste, e só o do determinismo abre outro processo, que também não usa a rede.
"""

import html
import os
import re
import secrets
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NoReturn

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.modelo import Modelo, serializar
from falhaviva.paginas import gerador as modulo
from falhaviva.paginas.conferencia import conferir, eh_pagina
from falhaviva.paginas.estaticos import carregar_estaticos
from falhaviva.paginas.gerador import MARCA, Geracao, gerar, gravar_site, montar_site
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.leitura import ler_modelo
from falhaviva.paginas.politica import politica
from tests.construtores import (
    faixa_do_modelo,
    item_do_modelo,
    item_que_nao_atinge,
    modelo_gravado,
    pacote_do_modelo,
)
from tests.paginas import INTERFACES, montar_modelo, verbete_nos_dois_idiomas

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_RAIZ = Path(__file__).parents[1]

_MEDICAO = "G-A1B2C3D4E5"

_ESTATICOS = carregar_estaticos()

# Uma falha do sistema, com a mensagem que ele daria.
_NEGADO = PermissionError(13, "negado")

# Os campos que a página preenche: o texto da interface só aparece inteiro entre eles.
_CAMPO = re.compile(r"\{[a-z]+\}")

# A ligação para a mesma página em português, o único texto em português de uma página em
# inglês.
_LIGACAO_EM_PT = re.compile(r'<a [^>]*\blang="pt-BR"[^>]*>(?:(?!</a>).)*</a>')

# O que há na saída antes de cada geração.
_ANTERIOR = {MARCA: b"a marca anterior", "velha.html": b"a geracao anterior"}

# Um site qualquer, para os testes da troca.
_NOVO = {"/": b"inicial", "/falhas/": b"lista", "/404.html": b"erro", "/estaticos/a/b.css": b"css"}


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _modelo_com_todos_os_casos() -> Modelo:
    """
    Monta um modelo com um item de cada caso.

    Returns:
        Modelo: O modelo, com o glossário inteiro nos dois idiomas.
    """
    sem_correcao = faixa_do_modelo(corrigida=None)
    muitos = [pacote_do_modelo(nome=f"pacote-{n}") for n in range(6)]
    varias_faixas = [faixa_do_modelo(versoes=f">= {n}.0.0, < {n}.1.0") for n in range(1, 4)]
    casos: list[dict[str, object]] = [
        {},
        {"pacotes": [pacote_do_modelo(faixas=varias_faixas)], "ransomware": True},
        {"pacotes": muitos, "sem_suporte": True},
        {"pacotes": [pacote_do_modelo(faixas=[sem_correcao])], "acao": "sem-correcao"},
        {"pacotes": [], "motivos": ["mapa"], "tecnologias": ["linux"], "acao": "aviso"},
        {"acao": "conter", "tecnologias": ["php", "js"]},
        {"tipos": [], "resumo": {}},
        {"tipos": ["exemplo", "outro", "terceiro", "quarto"]},
    ]
    itens = [
        item_do_modelo(cve=f"CVE-2026-2000{n}", entrada=f"2026-11-{27 - n}", **campos)
        for n, campos in enumerate(casos)
    ]
    da_primeira_semana = item_do_modelo(cve="CVE-2026-20008", entrada="2025-12-01")
    return montar_modelo(
        *itens,
        item_que_nao_atinge(entrada="2026-11-10"),
        da_primeira_semana,
        glossario=[
            verbete_nos_dois_idiomas(codigo)
            for codigo in ("exemplo", "outro", "terceiro", "quarto")
        ],
    )


def _montar(modelo: Modelo, medicao: str | None = None) -> Mapping[str, bytes]:
    """
    Monta o site de um modelo.

    Args:
        modelo (Modelo): O modelo.
        medicao (str | None, optional): O identificador da medição. Padrão: ``None``.

    Returns:
        Mapping[str, bytes]: O conteúdo de cada arquivo, por caminho.
    """
    return montar_site(modelo, INTERFACES, _ESTATICOS, medicao)


def _arvore(pasta: Path) -> dict[str, bytes | None]:
    """
    Lê tudo o que há numa pasta.

    Args:
        pasta (Path): A pasta.

    Returns:
        dict[str, bytes | None]: O conteúdo de cada arquivo, pelo caminho dentro dela; ``None`` nas
        pastas.
    """
    return {
        caminho.relative_to(pasta).as_posix(): caminho.read_bytes() if caminho.is_file() else None
        for caminho in pasta.rglob("*")
    }


def _arquivos(pasta: Path) -> dict[str, bytes]:
    """
    Lê os arquivos de uma pasta.

    Args:
        pasta (Path): A pasta.

    Returns:
        dict[str, bytes]: O conteúdo de cada um, pelo caminho dentro dela.
    """
    return {nome: corpo for nome, corpo in _arvore(pasta).items() if corpo is not None}


@pytest.fixture
def saida(tmp_path: Path) -> Path:
    """
    Põe uma geração anterior na pasta de saída.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: A pasta de saída.
    """
    pasta = tmp_path / "site"
    pasta.mkdir()
    for nome, corpo in _ANTERIOR.items():
        (pasta / nome).write_bytes(corpo)
    return pasta


@pytest.fixture
def arquivo(tmp_path: Path) -> Path:
    """
    Grava o modelo com todos os casos.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: O arquivo.
    """
    caminho = tmp_path / "modelo.json"
    caminho.write_bytes(serializar(_modelo_com_todos_os_casos()))
    return caminho


def _falhar(*_: object, **__: object) -> NoReturn:
    """
    Falha como o sistema falharia.

    Args:
        *_ (object): Os argumentos da chamada, sem uso.
        **__ (object): Os argumentos nomeados da chamada, sem uso.

    Raises:
        PermissionError: Sempre.
    """
    raise _NEGADO


def _falha(acao: Callable[[], object], etapa: Etapa) -> str:
    """
    Roda o que tem de falhar numa etapa.

    Args:
        acao (Callable[[], object]): O que roda.
        etapa (Etapa): A etapa esperada.

    Returns:
        str: A mensagem, sem a etapa.
    """
    with pytest.raises(ErroDeColeta) as erro:
        acao()
    assert erro.value.etapa is etapa
    assert erro.value.__suppress_context__ or erro.value.__context__ is None
    return erro.value.mensagem


def _textos_em_portugues(modelo: Modelo) -> tuple[set[str], set[str]]:
    """
    Junta os textos em português que um modelo e a interface põem nas páginas.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        tuple[set[str], set[str]]: Os do modelo (os dos verbetes e os resumos), inteiros, e os
        pedaços com mais de 12 caracteres, entre os campos, dos textos da interface que diferem do
        inglês da mesma chave.
    """
    do_modelo = {item.resumo for item in modelo.itens if item.resumo is not None}
    for verbete in modelo.glossario:
        pt = verbete.pt
        do_modelo |= {pt.nome, pt.o_que_e, pt.o_que_permite, pt.como_evitar}
    em_en = INTERFACES[Idioma.EN].textos
    da_interface = {
        pedaco
        for chave, texto in INTERFACES[Idioma.PT].textos.items()
        for pedaco in map(str.strip, _CAMPO.split(texto))
        if len(pedaco) > 12 and pedaco not in em_en[chave]
    }
    return do_modelo, da_interface


# ---------------------------------------------------------------------------
# Montagem
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("medicao", [None, _MEDICAO])
def test_o_site_dos_dois_idiomas_passa_na_conferencia(medicao: str | None) -> None:
    site = _montar(_modelo_com_todos_os_casos(), medicao)
    cves = [f"CVE-2026-2000{n}" for n in range(9)]
    em_pt = ["/", "/404.html", "/falhas/", "/glossario/", *(f"/falhas/{cve}/" for cve in cves)]
    em_en = ["/en/", "/en/404.html", "/en/flaws/", "/en/glossary/"]
    em_en += [f"/en/flaws/{cve}/" for cve in cves]
    assert sorted(filter(eh_pagina, site)) == sorted(em_pt + em_en)
    assert sorted(set(site) - {*em_pt, *em_en}) == sorted(
        [
            "/rss.xml",
            "/en/rss.xml",
            "/sitemap.xml",
            "/robots.txt",
            "/.well-known/security.txt",
            "/_headers",
            "/.assetsignore",
            *(_ESTATICOS.caminho(nome) for nome in _ESTATICOS.arquivos),
        ]
    )
    assert dict(conferir(site).paginas) == {Idioma.PT: 13, Idioma.EN: 13}


def test_cada_caminho_tem_a_pagina_dele() -> None:
    site = _montar(_modelo_com_todos_os_casos())
    marcas = {
        "/": b'<link rel="canonical" href="https://falhaviva.ryanmorais.com.br/">',
        "/en/flaws/": b'rel="canonical" href="https://falhaviva.ryanmorais.com.br/en/flaws/">',
        "/falhas/CVE-2026-20003/": b"CVE-2026-20003</span></h1>",
        "/en/404.html": b'<meta name="robots" content="noindex">',
        "/rss.xml": b"<language>pt-BR</language>",
        "/en/rss.xml": b"<language>en</language>",
        "/sitemap.xml": b"<loc>https://falhaviva.ryanmorais.com.br/en/flaws/CVE-2026-20003/</loc>",
        "/robots.txt": b"Sitemap: https://falhaviva.ryanmorais.com.br/sitemap.xml",
        "/.well-known/security.txt": b"Contact: https://github.com/",
        "/_headers": b"  Content-Security-Policy: ",
        "/.assetsignore": b"/.falhaviva\n",
        _ESTATICOS.caminho("estilo.css"): _ESTATICOS.arquivos["estilo.css"],
    }
    assert [onde for onde, marca in marcas.items() if marca not in site[onde]] == []


def test_a_data_dos_dados_e_a_da_publicacao_do_catalogo() -> None:
    modelo = montar_modelo(
        catalogo={"versao": "2026.11.27", "publicado_em": "2026-11-28T01:00:00.000Z"}
    )
    assert b"28 de novembro de 2026" in _montar(modelo)["/"]


def test_o_aviso_esta_em_toda_pagina_no_idioma_dela() -> None:
    """Com a data da coleta, e não a da publicação do catálogo."""
    site = _montar(montar_modelo(coletado_em="2026-12-02T23:59:59.999Z"))
    paginas = list(filter(eh_pagina, site))
    assert len(paginas) == 10
    assert {"/404.html", "/en/404.html"} <= set(paginas)
    em_pt = "Sem atualização desde 2 de dezembro de 2026.".encode()
    em_en = b"Not updated since December 2, 2026."
    for onde in paginas:
        o_dela, o_outro = (em_en, em_pt) if onde.startswith("/en/") else (em_pt, em_en)
        assert site[onde].count(o_dela) == 1
        assert o_outro not in site[onde]
        assert site[onde].count(b'data-coleta="2026-12-02T23:59:59.999Z"') == 1


def test_o_site_sem_nenhuma_falha_passa_na_conferencia() -> None:
    for itens in ([item_que_nao_atinge()], []):
        modelo = montar_modelo(itens=itens)
        assert dict(conferir(_montar(modelo)).paginas) == {Idioma.PT: 4, Idioma.EN: 4}


def test_o_idioma_incompleto_nao_e_gerado_nem_citado() -> None:
    def citam(site: Mapping[str, bytes]) -> set[str]:
        marcas = [b"/en/", b"English", b'hreflang="en"', "e em inglês".encode()]
        estaticos = {_ESTATICOS.caminho(nome) for nome in _ESTATICOS.arquivos}
        return {
            onde
            for onde, corpo in site.items()
            if onde not in estaticos and any(marca in corpo for marca in marcas)
        }

    # O verbete do modelo_gravado() só tem o português.
    incompleto = _montar(ler_modelo(modelo_gravado()))
    assert dict(conferir(incompleto).paginas) == {Idioma.PT: 5}
    assert not any(onde.startswith("/en/") for onde in incompleto)
    assert citam(incompleto) == set()

    completo = _montar(montar_modelo())
    assert dict(conferir(completo).paginas) == {Idioma.PT: 5, Idioma.EN: 5}
    assert citam(completo) >= set(filter(eh_pagina, incompleto))


def test_a_pagina_em_ingles_nao_mostra_texto_do_portugues() -> None:
    """Fora a ligação para a página em português, que é marcada com o idioma dela."""
    modelo = _modelo_com_todos_os_casos()
    site = _montar(modelo)
    do_modelo, da_interface = _textos_em_portugues(modelo)
    # O espaço que não quebra (desvio 63) vale como espaço: o texto continua o mesmo.
    paginas = {
        onde: html.unescape(site[onde].decode()).replace("\xa0", " ")
        for onde in filter(eh_pagina, site)
    }
    em_pt = [corpo for onde, corpo in paginas.items() if not onde.startswith("/en/")]
    em_en = {onde: corpo for onde, corpo in paginas.items() if onde.startswith("/en/")}

    # Controle: a busca acha nas páginas em português todo texto do modelo e boa parte dos da
    # interface; os outros são de casos que o modelo de teste não tem.
    def nas_em_pt(textos: set[str]) -> set[str]:
        """Dá os textos que aparecem em alguma página em português."""
        return {texto for texto in textos if any(texto in corpo for corpo in em_pt)}

    assert nas_em_pt(do_modelo) == do_modelo
    assert len(do_modelo) == 17
    assert len(nas_em_pt(da_interface)) > 60

    ligacoes = 0
    achados = []
    for onde, corpo in em_en.items():
        sem_a_ligacao, quantas = _LIGACAO_EM_PT.subn("", corpo)
        ligacoes += quantas
        achados += [(onde, texto) for texto in do_modelo | da_interface if texto in sem_a_ligacao]
    assert achados == []
    assert ligacoes == len(em_en) == 13


def test_a_medicao_esta_em_todas_as_paginas_ou_em_nenhuma() -> None:
    marcas = [b"data-medicao", b"data-abre-banner", b"/medicao.js", _MEDICAO.encode()]
    com = _montar(montar_modelo(), _MEDICAO)
    sem = _montar(montar_modelo())
    paginas = list(filter(eh_pagina, sem))
    assert len(paginas) == 10
    for onde in paginas:
        assert all(marca in com[onde] for marca in marcas)
        assert not any(marca in sem[onde] for marca in marcas)


@pytest.mark.parametrize("medicao", [None, _MEDICAO])
def test_os_cabecalhos_levam_a_politica_da_geracao(medicao: str | None) -> None:
    com_medicao = medicao is not None
    linha = f"  Content-Security-Policy: {politica(com_medicao)}\n"
    outra = f"  Content-Security-Policy: {politica(not com_medicao)}\n"
    cabecalhos = _montar(montar_modelo(), medicao)["/_headers"].decode()
    assert linha in cabecalhos
    assert outra not in cabecalhos


def test_a_validade_do_relato_parte_da_coleta() -> None:
    """E não do relógio nem da publicação do catálogo."""
    modelo = montar_modelo(coletado_em="2026-12-02T23:59:59.999Z")
    assert b"Expires: 2027-03-02T23:59:59.999Z\n" in _montar(modelo)["/.well-known/security.txt"]


def test_as_exclusoes_tem_a_marca_que_a_gravacao_poe(arquivo: Path, saida: Path) -> None:
    gerar(arquivo, saida, None)
    excluidos = (saida / ".assetsignore").read_text("utf-8").split()
    assert excluidos == [f"/{MARCA}"]
    assert (saida / MARCA).is_file()


def test_o_texto_hostil_e_escapado_em_todo_o_site() -> None:
    produto = "<script>alert(\"1\")</script> & 'x'"
    site = _montar(montar_modelo(item_do_modelo(produto=produto)))
    escapado = html.escape(produto).encode()
    com_o_texto = {onde for onde, corpo in site.items() if escapado in corpo}
    assert com_o_texto >= {"/", "/falhas/", "/falhas/CVE-2026-10001/", "/rss.xml", "/en/rss.xml"}
    assert [onde for onde, corpo in site.items() if b"<script>" in corpo] == []
    conferir(site)


@pytest.mark.parametrize(
    ("item", "onde"),
    [
        (item_do_modelo(produto="a￾"), "/falhas/CVE-2026-10001/"),
        (item_que_nao_atinge(produto="a￾"), "/falhas/"),
    ],
    ids=["que atinge", "que não atinge"],
)
def test_o_valor_recusado_aponta_a_pagina(item: dict[str, object], onde: str) -> None:
    modelo = montar_modelo(item)
    mensagem = _falha(lambda: _montar(modelo), Etapa.MONTAGEM)
    assert mensagem == f"{onde}: um valor do modelo não pode ir à página"


@pytest.mark.parametrize(
    ("funcao", "onde"),
    [("montar_rss", "/rss.xml"), ("emoldurar", "/falhas/CVE-2026-10001/")],
)
def test_o_valor_recusado_nao_aparece_na_mensagem(
    funcao: str, onde: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def recusar(*_: object) -> NoReturn:
        raise ValueError("o valor")

    monkeypatch.setattr(modulo, funcao, recusar)
    mensagem = _falha(lambda: _montar(montar_modelo()), Etapa.MONTAGEM)
    assert mensagem == f"{onde}: um valor do modelo não pode ir à página"


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------


def test_gera_o_site_inteiro_no_lugar_do_anterior(arquivo: Path, saida: Path) -> None:
    site = _montar(_modelo_com_todos_os_casos(), _MEDICAO)
    esperados = {
        f"{onde}index.html".removeprefix("/") if onde.endswith("/") else onde.removeprefix("/"): (
            corpo
        )
        for onde, corpo in site.items()
    }
    assert gerar(arquivo, saida, _MEDICAO) == Geracao(conferir(site), {}, None)
    gravados = _arquivos(saida)
    assert gravados.pop(MARCA).decode().startswith("Esta pasta foi gerada pelo FalhaViva.")
    assert gravados == esperados
    # Nada sobra ao lado: nem a pasta temporária, nem a anterior.
    assert sorted(caminho.name for caminho in saida.parent.iterdir()) == ["modelo.json", "site"]


def test_diz_o_que_falta_ao_idioma_que_nao_foi_gerado(tmp_path: Path) -> None:
    arquivo = tmp_path / "modelo.json"
    arquivo.write_bytes(modelo_gravado())
    geracao = gerar(arquivo, tmp_path / "site", None)
    assert dict(geracao.faltam) == {Idioma.EN: ("exemplo",)}
    assert dict(geracao.conferencia.paginas) == {Idioma.PT: 5}


def test_a_mesma_entrada_da_os_mesmos_bytes_em_outro_processo(
    arquivo: Path, tmp_path: Path
) -> None:
    geradas: list[dict[str, bytes]] = []
    for semente in ("1", "2"):
        pasta = tmp_path / f"site-{semente}"
        # A semente muda a ordem dos conjuntos de texto, que num processo só é sempre a mesma.
        subprocess.run(  # noqa: S603 - o próprio Python, com argumentos do teste
            [sys.executable, "-m", "falhaviva", "gerar", "--modelo", arquivo, "--saida", pasta],
            cwd=_RAIZ,
            env=os.environ | {"PYTHONHASHSEED": semente, "GA_MEASUREMENT_ID": ""},
            check=True,
            capture_output=True,
            timeout=60,
        )
        geradas.append(_arquivos(pasta))
    assert len(geradas[0]) > len(_ESTATICOS.arquivos)
    assert geradas[0] == geradas[1]


@pytest.mark.parametrize("relativo", ["site", "outra/../site", "./site/", "site/outra/.."])
def test_o_caminho_relativo_parte_da_pasta_atual(
    relativo: str, arquivo: Path, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(saida.parent)
    gerar(Path(arquivo.name), Path(relativo), None)
    assert "index.html" in _arquivos(saida)


@pytest.mark.parametrize(
    ("funcao", "etapa"),
    [
        ("ler_modelo", Etapa.MODELO),
        ("carregar_interface", Etapa.INTERFACE),
        ("carregar_estaticos", Etapa.ESTATICOS),
        ("montar_site", Etapa.MONTAGEM),
        ("conferir", Etapa.CONFERENCIA),
    ],
)
def test_a_falha_de_uma_etapa_deixa_a_saida_intacta(
    funcao: str, etapa: Etapa, arquivo: Path, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(*_: object) -> NoReturn:
        raise ErroDeColeta(etapa, "a falha")

    monkeypatch.setattr(modulo, funcao, falhar)
    antes = _arvore(saida.parent)
    assert _falha(lambda: gerar(arquivo, saida, None), etapa) == "a falha"
    assert _arvore(saida.parent) == antes


def test_o_modelo_que_nao_pode_ser_lido_e_falha(saida: Path) -> None:
    antes = _arvore(saida.parent)
    mensagem = _falha(lambda: gerar(saida.parent / "nada.json", saida, None), Etapa.MODELO)
    assert mensagem == "o arquivo do modelo não pode ser lido: No such file or directory"
    assert _arvore(saida.parent) == antes


def test_o_modelo_dentro_da_saida_e_recusado(arquivo: Path, saida: Path) -> None:
    dentro = saida / "pasta" / "modelo.json"
    dentro.parent.mkdir()
    shutil.copy(arquivo, dentro)
    antes = _arvore(saida.parent)
    mensagem = _falha(lambda: gerar(dentro, saida, None), Etapa.PREPARO)
    assert mensagem == "o modelo está dentro da pasta de saída"
    assert _arvore(saida.parent) == antes


def test_a_saida_e_conferida_antes_do_modelo(tmp_path: Path) -> None:
    mensagem = _falha(lambda: gerar(tmp_path / "nada", tmp_path / "x" / "y", None), Etapa.PREPARO)
    assert mensagem == "a pasta em volta da de saída não existe"


# ---------------------------------------------------------------------------
# Pasta de saída
# ---------------------------------------------------------------------------


def _gravar(saida: Path) -> str | None:
    """
    Grava o site de teste.

    Args:
        saida (Path): A pasta de saída.

    Returns:
        str: O nome da pasta que sobrou.
        None: Se não sobrou nenhuma.
    """
    return gravar_site(_NOVO, saida)


def _esta_o_novo(pasta: Path) -> bool:
    """
    Diz se uma pasta tem o site de teste, com a marca, e mais nada.

    Args:
        pasta (Path): A pasta.

    Returns:
        bool: Se é assim.
    """
    gravados = _arquivos(pasta)
    return gravados.pop(MARCA, b"") != _ANTERIOR[MARCA] and gravados == {
        "index.html": b"inicial",
        "falhas/index.html": b"lista",
        "404.html": b"erro",
        "estaticos/a/b.css": b"css",
    }


def test_a_pasta_ausente_e_criada(tmp_path: Path) -> None:
    assert _gravar(tmp_path / "site") is None
    assert _esta_o_novo(tmp_path / "site")
    assert [caminho.name for caminho in tmp_path.iterdir()] == ["site"]


def test_a_pasta_vazia_e_substituida(tmp_path: Path) -> None:
    (tmp_path / "site").mkdir()
    assert _gravar(tmp_path / "site") is None
    assert _esta_o_novo(tmp_path / "site")
    assert [caminho.name for caminho in tmp_path.iterdir()] == ["site"]


def test_a_pasta_marcada_e_substituida_e_outra_vez(saida: Path) -> None:
    for _ in range(2):
        assert _gravar(saida) is None
        assert _esta_o_novo(saida)
        assert [caminho.name for caminho in saida.parent.iterdir()] == ["site"]


@pytest.mark.parametrize("marca", ["nenhuma", "pasta", "outro nome"])
def test_a_pasta_alheia_e_recusada_e_fica_intacta(marca: str, saida: Path) -> None:
    (saida / MARCA).unlink()
    if marca == "pasta":
        (saida / MARCA).mkdir()
    if marca == "outro nome":
        (saida / f"{MARCA}.txt").touch()
    antes = _arvore(saida.parent)
    mensagem = _falha(lambda: _gravar(saida), Etapa.PREPARO)
    assert mensagem == f"a pasta de saída tem conteúdo e não tem o arquivo {MARCA}"
    assert _arvore(saida.parent) == antes


def test_o_arquivo_no_lugar_da_pasta_e_recusado(tmp_path: Path) -> None:
    (tmp_path / "site").write_bytes(b"um arquivo")
    assert _falha(lambda: _gravar(tmp_path / "site"), Etapa.PREPARO) == "a saída não é uma pasta"
    assert _arvore(tmp_path) == {"site": b"um arquivo"}


def test_a_pasta_em_volta_tem_de_existir(tmp_path: Path) -> None:
    mensagem = _falha(lambda: _gravar(tmp_path / "nada" / "site"), Etapa.PREPARO)
    assert mensagem == "a pasta em volta da de saída não existe"
    assert _arvore(tmp_path) == {}


# O atalho é fingido: criar um de verdade pede permissão no Windows.
@pytest.mark.parametrize("pergunta", ["is_symlink", "is_junction"])
def test_o_atalho_e_recusado(pergunta: str, saida: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    antes = _arvore(saida.parent)
    with monkeypatch.context() as troca:
        troca.setattr(Path, pergunta, lambda caminho: caminho == saida)
        mensagem = _falha(lambda: _gravar(saida), Etapa.PREPARO)
    assert mensagem == "a saída é um atalho para outra pasta"
    assert _arvore(saida.parent) == antes


def test_a_pasta_que_nao_pode_ser_conferida_e_falha(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = _arvore(saida.parent)
    with monkeypatch.context() as troca:
        troca.setattr(Path, "iterdir", _falhar)
        mensagem = _falha(lambda: _gravar(saida), Etapa.PREPARO)
    assert mensagem == "a pasta de saída não pôde ser conferida: negado"
    assert _arvore(saida.parent) == antes


# ---------------------------------------------------------------------------
# Troca
# ---------------------------------------------------------------------------


def _quebrar_rename(*falham: int, erro: BaseException = _NEGADO) -> Callable[[Path, Path], None]:
    """
    Monta uma renomeação que falha em algumas das chamadas.

    Args:
        *falham (int): Quais, a partir de 1.
        erro (BaseException, optional): O que é levantado. Padrão: a falta de permissão.

    Returns:
        Callable[[Path, Path], None]: A renomeação; as outras chamadas são de verdade.
    """
    de_verdade = os.rename
    chamadas = 0

    def renomear(antes: Path, depois: Path) -> None:
        nonlocal chamadas
        chamadas += 1
        if chamadas in falham:
            raise erro
        de_verdade(antes, depois)

    return renomear


@pytest.mark.parametrize("metodo", ["mkdir", "write_bytes"])
def test_a_falha_ao_gravar_deixa_a_saida_intacta(
    metodo: str, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = _arvore(saida.parent)
    with monkeypatch.context() as troca:
        troca.setattr(Path, metodo, _falhar)
        mensagem = _falha(lambda: _gravar(saida), Etapa.SITE)
    assert mensagem == "o site não foi gravado: negado"
    assert _arvore(saida.parent) == antes


@pytest.mark.parametrize("qual", [1, 2], ids=["ao tirar a anterior", "ao por a nova"])
def test_a_falha_na_troca_devolve_a_anterior(
    qual: int, saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = _arvore(saida.parent)
    with monkeypatch.context() as troca:
        troca.setattr(os, "rename", _quebrar_rename(qual))
        mensagem = _falha(lambda: _gravar(saida), Etapa.SITE)
    assert mensagem == "o site não foi gravado: negado"
    assert _arvore(saida.parent) == antes


def test_a_falha_na_troca_sem_anterior_nao_deixa_nada(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "rename", _quebrar_rename(1))
    assert _falha(lambda: _gravar(tmp_path / "site"), Etapa.SITE) == (
        "o site não foi gravado: negado"
    )
    assert _arvore(tmp_path) == {}


def test_a_interrupcao_na_troca_devolve_a_anterior(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = _arvore(saida.parent)
    monkeypatch.setattr(os, "rename", _quebrar_rename(2, erro=KeyboardInterrupt()))
    with pytest.raises(KeyboardInterrupt):
        _gravar(saida)
    assert _arvore(saida.parent) == antes


def test_a_anterior_que_nao_volta_e_apontada(saida: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "rename", _quebrar_rename(2, 3))
    mensagem = _falha(lambda: _gravar(saida), Etapa.SITE)
    # A pasta temporária saiu, e a anterior está inteira, com o nome que a mensagem diz.
    (sobra,) = saida.parent.iterdir()
    assert mensagem == f"a troca falhou, e a pasta anterior ficou em {sobra.name}"
    assert (sobra.name.startswith(".site."), sobra.name.endswith(".anterior")) == (True, True)
    assert _arquivos(sobra) == _ANTERIOR


def test_a_anterior_que_nao_pode_ser_apagada_e_dita(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "rmtree", lambda *_, **__: None)
    nome = _gravar(saida)
    assert nome is not None
    assert _esta_o_novo(saida)
    assert sorted(caminho.name for caminho in saida.parent.iterdir()) == [nome, "site"]
    assert _arquivos(saida.parent / nome) == _ANTERIOR


def test_a_pasta_temporaria_de_outro_fica_como_estava(
    saida: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(secrets, "token_hex", lambda tamanho: "a" * tamanho)
    de_outro = saida.with_name(".site.aaaaaaaa.tmp")
    de_outro.mkdir()
    (de_outro / "dele").touch()
    antes = _arvore(saida.parent)
    assert _falha(lambda: _gravar(saida), Etapa.SITE).startswith("o site não foi gravado: ")
    assert _arvore(saida.parent) == antes
