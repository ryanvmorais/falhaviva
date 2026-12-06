"""
Testes da conferência do site no ar.

Cada teste parte do site publicado como deve estar, que passa, e muda uma resposta só. Isolamento: o
site é gerado uma vez e só lido, as visitas são as de um site falso, e o relógio só anda
quando alguém espera; a ida até o servidor falso é testada no comando.
"""

import shutil
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas.estaticos import carregar_estaticos
from falhaviva.paginas.gerador import gravar_site, montar_site
from falhaviva.publicacao.no_ar import Verificacao, conferir_no_ar
from falhaviva.rede import ErroDeVisita, Visita, VisitaSemTLS
from tests.construtores import item_do_modelo, verbete
from tests.paginas import INTERFACES, montar_modelo
from tests.publicado import (
    ESTATICOS,
    GERAIS,
    INEXISTENTE_EN,
    INEXISTENTE_PT,
    INTERNOS,
    MAIS_RECENTE,
    PAGINAS_EN,
    PAGINAS_PT,
    REVALIDA,
    respostas,
)
from tests.servidor import Relogio

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O nome da verificação por HTTP, que repete um endereço, e para onde ela tem de levar.
_SEM_TLS = "/falhas/, por http"
_DESTINO_SEM_TLS = "https://falhaviva.ryanmorais.com.br/falhas/"

# Os endereços por tipo.
_RSS = ("/rss.xml", "/en/rss.xml")
_SOLTOS = ("/sitemap.xml", "/.well-known/security.txt")
_PAGINAS = (*PAGINAS_PT, *PAGINAS_EN)
_INEXISTENTES = (INEXISTENTE_PT, INEXISTENTE_EN)

# O que cada conferência alcança.
_COM_CABECALHOS = (*_PAGINAS, *ESTATICOS, *_INEXISTENTES)
_QUE_REVALIDAM = (*_PAGINAS, *_RSS, *_SOLTOS)
_COM_200 = (*_QUE_REVALIDAM, "/robots.txt", *ESTATICOS)
_COM_CORPO = (*_COM_200, *_INEXISTENTES)

# A ordem inteira, com os dois idiomas.
_ORDEM = (
    *(*PAGINAS_PT, "/rss.xml"),
    *(*PAGINAS_EN, "/en/rss.xml"),
    *(*_SOLTOS, "/robots.txt"),
    *(*ESTATICOS, *_INEXISTENTES),
    *("/falhas", "/en/flaws"),
    *INTERNOS,
)

# Os que esperam outra resposta que o 404: o site gerado os tem.
_SEM_404 = tuple(nome for nome in _ORDEM if nome not in (*_INEXISTENTES, *INTERNOS))

# Quantas vezes um mesmo endereço é pedido até o prazo acabar: uma, e uma a cada 10 s de 180.
_TENTATIVAS = 19


# ---------------------------------------------------------------------------
# Site falso
# ---------------------------------------------------------------------------


class _NoAr:
    """
    Um site no ar, com uma resposta por endereço ou uma fila delas.

    Attributes:
        pedidos (list[str]): O caminho de cada visita, na ordem.
        sem_tls (list[str]): O caminho de cada visita por HTTP.
        redirecionamento (VisitaSemTLS | ErroDeVisita): O que a visita por HTTP recebe.
        relogio (Relogio): O relógio da conferência.
        demora (float): Quantos segundos cada visita leva.
    """

    def __init__(self, certas: Mapping[str, Visita]) -> None:
        """
        Guarda as respostas certas.

        Args:
            certas (Mapping[str, Visita]): A resposta de cada endereço.
        """
        self.pedidos: list[str] = []
        self.sem_tls: list[str] = []
        self.redirecionamento: VisitaSemTLS | ErroDeVisita = VisitaSemTLS(301, _DESTINO_SEM_TLS)
        self.relogio = Relogio()
        self.demora = 0.0
        self._certas = certas
        self._filas: dict[str, list[Visita | ErroDeVisita]] = {}

    def trocar(self, caminho: str, *em_fila: Visita | ErroDeVisita, e_depois: bool = False) -> None:
        """
        Troca o que um endereço responde. A última da fila vale daí em diante.

        Args:
            caminho (str): O endereço.
            *em_fila (Visita | ErroDeVisita): Uma por visita.
            e_depois (bool, optional): Se, acabada a fila, a resposta volta a ser a certa.
        """
        self._filas[caminho] = [*em_fila, *([self._certas[caminho]] if e_depois else [])]

    def mudar(self, caminho: str, *, e_depois: bool = False, **campos: object) -> None:
        """
        Muda um campo da resposta certa de um endereço.

        Args:
            caminho (str): O endereço.
            e_depois (bool, optional): Se, depois da primeira, a resposta volta a ser a certa.
            **campos (object): Os campos.
        """
        # O mypy não confere um replace com os campos num dicionário.
        mudada = replace(self._certas[caminho], **campos)  # type: ignore[arg-type]
        self.trocar(caminho, mudada, e_depois=e_depois)

    def certa(self, caminho: str) -> Visita:
        """
        Dá a resposta certa de um endereço.

        Args:
            caminho (str): O endereço.

        Returns:
            Visita: A resposta.
        """
        return self._certas[caminho]

    def visitar(self, caminho: str) -> Visita:
        """
        Anota o pedido e responde. Um endereço sem resposta falha o teste.

        Args:
            caminho (str): O caminho pedido.

        Returns:
            Visita: A resposta.

        Raises:
            ErroDeVisita: Se for o que o endereço responde.
        """
        self.pedidos.append(caminho)
        self.relogio.andar(self.demora)
        fila = self._filas.get(caminho, [self._certas[caminho]])
        resposta = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(resposta, ErroDeVisita):
            raise resposta
        return resposta

    def visitar_sem_tls(self, caminho: str) -> VisitaSemTLS:
        """
        Anota o pedido e responde.

        Args:
            caminho (str): O caminho pedido.

        Returns:
            VisitaSemTLS: A resposta.

        Raises:
            ErroDeVisita: Se for o que o site responde.
        """
        self.sem_tls.append(caminho)
        if isinstance(self.redirecionamento, ErroDeVisita):
            raise self.redirecionamento
        return self.redirecionamento

    def conferir(self, site: Path) -> tuple[Verificacao, ...]:
        """
        Confere o site.

        Args:
            site (Path): A pasta do site gerado.

        Returns:
            tuple[Verificacao, ...]: As verificações.
        """
        return conferir_no_ar(
            site,
            self.visitar,
            self.visitar_sem_tls,
            relogio=self.relogio,
            esperar=self.relogio.esperar,
        )


def _gravar(pasta: Path, medicao: str | None = None, **campos: object) -> Path:
    """
    Gera um site com duas falhas.

    Args:
        pasta (Path): Onde pôr a pasta do site.
        medicao (str | None, optional): O identificador da medição. Padrão: ``None``.
        **campos (object): Os campos da raiz do modelo a trocar.

    Returns:
        Path: A pasta do site.
    """
    # A mais recente tem o menor número: nem a ordem da CVE nem a da pasta a dariam por acaso.
    itens = [
        item_do_modelo(cve="CVE-2026-20002", entrada="2026-11-20"),
        item_do_modelo(cve=MAIS_RECENTE, entrada="2026-11-27"),
        item_do_modelo(cve="CVE-2025-20003", entrada="2026-11-13"),
    ]
    # Como a coleta grava: da entrada mais recente à mais antiga.
    itens.sort(key=lambda item: str(item["entrada"]), reverse=True)
    modelo = montar_modelo(*itens, **campos)
    site = pasta / "site"
    assert gravar_site(montar_site(modelo, INTERFACES, carregar_estaticos(), medicao), site) is None
    return site


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """
    Gera um site nos dois idiomas, sem medição, uma vez: a conferência só lê a pasta.

    Args:
        tmp_path_factory (pytest.TempPathFactory): Cria a pasta, que é de todos os testes.

    Returns:
        Path: A pasta do site, que nenhum teste muda.
    """
    return _gravar(tmp_path_factory.mktemp("gerado"))


@pytest.fixture
def copia(site: Path, tmp_path: Path) -> Path:
    """
    Copia o site gerado, para o teste que mexe nele.

    Args:
        site (Path): A pasta do site gerado.
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: A pasta da cópia.
    """
    return shutil.copytree(site, tmp_path / "copia")


@pytest.fixture
def no_ar(site: Path) -> _NoAr:
    """
    Publica o site gerado, como deve estar.

    Args:
        site (Path): A pasta do site gerado.

    Returns:
        _NoAr: O site no ar.
    """
    return _NoAr(respostas(site, ingles=True))


def _certo(nomes: Iterable[str]) -> dict[str, Verificacao]:
    """
    Dá as verificações que passam na primeira vez.

    Args:
        nomes (Iterable[str]): O nome de cada uma.

    Returns:
        dict[str, Verificacao]: A verificação, pelo nome, na ordem dada.
    """
    return {nome: Verificacao(nome, (), 1) for nome in nomes}


def _so(nome: str, *problemas: str, tentativas: int = 1) -> tuple[Verificacao, ...]:
    """
    Dá as verificações dos dois idiomas, em que só uma não é a que passa na primeira vez.

    Args:
        nome (str): O nome da diferente.
        *problemas (str): Os problemas dela.
        tentativas (int, optional): Quantas vezes ela foi pedida. Padrão: 1.

    Returns:
        tuple[Verificacao, ...]: As verificações, na ordem.
    """
    todas = _certo((*_ORDEM, _SEM_TLS))
    assert nome in todas
    return tuple((todas | {nome: Verificacao(nome, problemas, tentativas)}).values())


# ---------------------------------------------------------------------------
# Site certo
# ---------------------------------------------------------------------------


def test_o_site_certo_passa_em_tudo(site: Path, no_ar: _NoAr) -> None:
    """A primeira visita é a da espera pelo domínio."""
    assert no_ar.conferir(site) == tuple(_certo((*_ORDEM, _SEM_TLS)).values())
    assert no_ar.pedidos == ["/", *_ORDEM]
    assert no_ar.sem_tls == ["/falhas/"]
    assert no_ar.relogio.esperas == []


def test_o_idioma_que_nao_foi_gerado_nao_e_pedido(tmp_path: Path) -> None:
    site = _gravar(tmp_path, glossario=[verbete(), verbete(codigo="outro")])
    assert not (site / "en").exists()
    no_ar = _NoAr(respostas(site))
    ordem = [nome for nome in _ORDEM if not nome.startswith("/en/")]
    assert no_ar.conferir(site) == tuple(_certo((*ordem, _SEM_TLS)).values())
    assert no_ar.pedidos == ["/", *ordem]


def test_os_cabecalhos_sao_os_da_geracao_com_medicao(tmp_path: Path) -> None:
    """Uma política de outra geração não passa, nem a mais aberta nem a mais fechada."""
    site = _gravar(tmp_path, "G-A1B2C3D4E5")
    com, sem = (respostas(site, ingles=True, medicao=medicao) for medicao in (True, False))
    assert _NoAr(com).conferir(site) == tuple(_certo((*_ORDEM, _SEM_TLS)).values())
    com_problema = [v.nome for v in _NoAr(sem).conferir(site) if v.problemas]
    assert com_problema == [nome for nome in _ORDEM if nome in _COM_CABECALHOS]


# ---------------------------------------------------------------------------
# Código da resposta
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [204, 301, 307, 410, 499])
@pytest.mark.parametrize("caminho", _COM_200)
def test_o_codigo_errado_reprova_na_hora(
    caminho: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    """O corpo e os cabeçalhos são os certos. Na inicial, o domínio já respondeu."""
    no_ar.trocar(caminho, replace(no_ar.certa(caminho), status=status))
    if caminho == "/":
        errada = replace(no_ar.certa(caminho), status=status)
        no_ar.trocar(caminho, no_ar.certa(caminho), errada)
    assert no_ar.conferir(site) == _so(caminho, f"a resposta foi {status}, e não 200")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize("status", [200, 301, 307, 410, 499])
@pytest.mark.parametrize("caminho", _INEXISTENTES)
def test_o_endereco_que_nao_existe_so_passa_com_404(
    caminho: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    no_ar.mudar(caminho, status=status)
    assert no_ar.conferir(site) == _so(caminho, f"a resposta foi {status}, e não 404")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize("status", [200, 301, 307, 403, 499])
@pytest.mark.parametrize("caminho", INTERNOS)
def test_o_arquivo_interno_so_passa_com_404(
    caminho: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    no_ar.mudar(caminho, status=status)
    assert no_ar.conferir(site) == _so(caminho, f"a resposta foi {status}, e não 404")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize("status", [500, 503, 522])
@pytest.mark.parametrize("caminho", _ORDEM)
def test_o_erro_do_servidor_e_pedido_de_novo(
    caminho: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    """Num domínio novo, a borda acha o site num pedido e no seguinte não."""
    falha = Visita(status, {}, b"")
    # Na inicial, a primeira visita é a da espera pelo domínio, que já respondeu.
    antes = [no_ar.certa(caminho)] if caminho == "/" else []
    no_ar.trocar(caminho, *antes, falha, falha, e_depois=True)
    assert no_ar.conferir(site) == _so(caminho, tentativas=3)
    assert no_ar.relogio.esperas == [10.0, 10.0]


@pytest.mark.parametrize(
    ("caminho", "esperado"),
    [
        ("/falhas/", "200"),
        (_INEXISTENTES[0], "404"),
        ("/falhas", "307 ou 308"),
        ("/_headers", "404"),
    ],
)
def test_o_erro_do_servidor_que_nao_passa_reprova_no_fim_do_prazo(
    caminho: str, esperado: str, site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar(caminho, Visita(500, {}, b""))
    assert no_ar.conferir(site) == _so(
        caminho, f"a resposta foi 500, e não {esperado}", tentativas=_TENTATIVAS
    )
    assert no_ar.relogio.esperas == [10.0] * (_TENTATIVAS - 1)


@pytest.mark.parametrize("caminho", _SEM_404)
def test_o_404_do_que_o_site_tem_e_pedido_de_novo(caminho: str, site: Path, no_ar: _NoAr) -> None:
    """Uma página nova responde 404 até a versão nova chegar à borda que atendeu."""
    falha = Visita(404, {}, b"")
    # Na inicial, a primeira visita é a da espera pelo domínio, que já respondeu.
    antes = [no_ar.certa(caminho)] if caminho == "/" else []
    no_ar.trocar(caminho, *antes, falha, falha, e_depois=True)
    assert no_ar.conferir(site) == _so(caminho, tentativas=3)
    assert no_ar.relogio.esperas == [10.0, 10.0]


@pytest.mark.parametrize(
    ("caminho", "esperado"),
    [("/falhas/", "200"), ("/en/rss.xml", "200"), ("/falhas", "307 ou 308")],
)
def test_o_404_que_nao_passa_reprova_no_fim_do_prazo(
    caminho: str, esperado: str, site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar(caminho, Visita(404, {}, b""))
    assert no_ar.conferir(site) == _so(
        caminho, f"a resposta foi 404, e não {esperado}", tentativas=_TENTATIVAS
    )
    assert no_ar.relogio.esperas == [10.0] * (_TENTATIVAS - 1)


def test_o_erro_do_servidor_com_o_corpo_certo_tambem_e_erro(site: Path, no_ar: _NoAr) -> None:
    no_ar.mudar("/falhas/", status=500)
    assert no_ar.conferir(site) == _so(
        "/falhas/", "a resposta foi 500, e não 200", tentativas=_TENTATIVAS
    )


# ---------------------------------------------------------------------------
# Cabeçalhos
# ---------------------------------------------------------------------------


def _trocar_cabecalho(no_ar: _NoAr, caminho: str, nome: str, valor: str | None) -> None:
    """
    Troca ou tira um cabeçalho da resposta de um endereço.

    Args:
        no_ar (_NoAr): O site no ar.
        caminho (str): O endereço.
        nome (str): O nome do cabeçalho.
        valor (str | None): O valor; ``None`` tira o cabeçalho.
    """
    cabecalhos = dict(no_ar.certa(caminho).cabecalhos)
    # O controle: o cabeçalho está lá na resposta certa.
    del cabecalhos[nome.lower()]
    if valor is not None:
        cabecalhos[nome.lower()] = valor
    no_ar.mudar(caminho, cabecalhos=cabecalhos)


@pytest.mark.parametrize("caminho", _COM_CABECALHOS)
@pytest.mark.parametrize("nome", GERAIS)
def test_o_cabecalho_que_falta_reprova_na_hora(
    nome: str, caminho: str, site: Path, no_ar: _NoAr
) -> None:
    _trocar_cabecalho(no_ar, caminho, nome, None)
    assert no_ar.conferir(site) == _so(caminho, f"falta o cabeçalho {nome}")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize(
    "mudar",
    [
        pytest.param(lambda valor: "", id="vazio"),
        pytest.param(lambda valor: f"{valor}, {valor}", id="repetido"),
        pytest.param(lambda valor: f"{valor};", id="sobra"),
        pytest.param(lambda valor: valor[:-1], id="cortado"),
    ],
)
@pytest.mark.parametrize("nome", GERAIS)
def test_o_cabecalho_diferente_reprova_na_hora(
    nome: str, mudar: Callable[[str], str], site: Path, no_ar: _NoAr
) -> None:
    _trocar_cabecalho(no_ar, "/falhas/", nome, mudar(GERAIS[nome]))
    assert no_ar.conferir(site) == _so("/falhas/", f"o cabeçalho {nome} não é o da geração")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize("caminho", ESTATICOS)
@pytest.mark.parametrize(
    ("valor", "problema"),
    [
        pytest.param(None, "falta o cabeçalho Cache-Control", id="ausente"),
        pytest.param(REVALIDA, "o cabeçalho Cache-Control não é o da geração", id="o-das-paginas"),
    ],
)
def test_o_estatico_sem_o_cache_longo_reprova(
    valor: str | None, problema: str, caminho: str, site: Path, no_ar: _NoAr
) -> None:
    _trocar_cabecalho(no_ar, caminho, "Cache-Control", valor)
    assert no_ar.conferir(site) == _so(caminho, problema)


@pytest.mark.parametrize("caminho", _QUE_REVALIDAM)
@pytest.mark.parametrize(
    "valor",
    [
        pytest.param(None, id="ausente"),
        pytest.param("public, max-age=31536000, immutable", id="longo"),
        pytest.param("public, max-age=0", id="sem-revalidar"),
        pytest.param("public, must-revalidate", id="sem-prazo"),
        pytest.param("public, max-age=01, must-revalidate", id="prazo-que-comeca-igual"),
    ],
)
def test_o_cache_que_nao_revalida_reprova_na_hora(
    valor: str | None, caminho: str, site: Path, no_ar: _NoAr
) -> None:
    _trocar_cabecalho(no_ar, caminho, "Cache-Control", valor)
    assert no_ar.conferir(site) == _so(caminho, "o cache não obriga a revalidar")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize(
    "valor",
    [
        "max-age=0,must-revalidate",
        "must-revalidate, max-age=0",
        "Public, Max-Age=0, MUST-REVALIDATE",
    ],
)
def test_a_revalidacao_vale_em_qualquer_forma(valor: str, site: Path, no_ar: _NoAr) -> None:
    _trocar_cabecalho(no_ar, "/rss.xml", "Cache-Control", valor)
    assert no_ar.conferir(site) == _so("/rss.xml")


def test_cada_problema_da_resposta_e_dito(site: Path, no_ar: _NoAr) -> None:
    no_ar.mudar("/falhas/", cabecalhos={})
    assert no_ar.conferir(site) == _so(
        "/falhas/",
        *(f"falta o cabeçalho {nome}" for nome in GERAIS),
        "o cache não obriga a revalidar",
    )


# ---------------------------------------------------------------------------
# Corpo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("caminho", _COM_CORPO)
def test_o_corpo_diferente_e_pedido_de_novo(caminho: str, site: Path, no_ar: _NoAr) -> None:
    """Na inicial, a primeira visita é a da espera pelo domínio, que não lê o corpo."""
    velha = replace(no_ar.certa(caminho), corpo=b"a versao anterior")
    no_ar.trocar(caminho, *[velha] * (2 if caminho == "/" else 1), e_depois=True)
    assert no_ar.conferir(site) == _so(caminho, tentativas=2)
    assert no_ar.relogio.esperas == [10.0]


@pytest.mark.parametrize("caminho", _COM_CORPO)
def test_o_corpo_que_nunca_e_o_gerado_reprova_no_fim_do_prazo(
    caminho: str, site: Path, no_ar: _NoAr
) -> None:
    no_ar.mudar(caminho, corpo=b"outro")
    assert no_ar.conferir(site) == _so(
        caminho,
        f"o corpo não é o gerado: 5 bytes, e não {len(no_ar.certa(caminho).corpo)}",
        tentativas=_TENTATIVAS,
    )
    assert no_ar.relogio.esperas == [10.0] * (_TENTATIVAS - 1)


@pytest.mark.parametrize(
    "mudar",
    [
        pytest.param(lambda corpo: b"", id="vazio"),
        pytest.param(lambda corpo: corpo + b"\n", id="sobra"),
        pytest.param(lambda corpo: b"\n" + corpo, id="outro-comeco"),
        pytest.param(lambda corpo: corpo[:-1], id="cortado"),
        pytest.param(lambda corpo: corpo[:-1] + b"\r", id="mesmo-tamanho"),
    ],
)
def test_um_byte_de_diferenca_reprova(
    mudar: Callable[[bytes], bytes], site: Path, no_ar: _NoAr
) -> None:
    certo = no_ar.certa("/falhas/").corpo
    mudado = mudar(certo)
    no_ar.mudar("/falhas/", corpo=mudado)
    problema = f"o corpo não é o gerado: {len(mudado)} bytes, e não {len(certo)}"
    assert no_ar.conferir(site) == _so("/falhas/", problema, tentativas=_TENTATIVAS)


def test_o_robots_pode_ter_um_bloco_na_frente(site: Path, no_ar: _NoAr) -> None:
    no_ar.mudar("/robots.txt", corpo=b"# Da zona\n\n" + no_ar.certa("/robots.txt").corpo)
    assert no_ar.conferir(site) == _so("/robots.txt")


def test_o_robots_nao_pode_ter_nada_depois(site: Path, no_ar: _NoAr) -> None:
    certo = no_ar.certa("/robots.txt").corpo
    no_ar.mudar("/robots.txt", corpo=certo + b"Disallow: /\n")
    problema = f"o corpo não é o gerado: {len(certo) + 12} bytes, e não {len(certo)}"
    assert no_ar.conferir(site) == _so("/robots.txt", problema, tentativas=_TENTATIVAS)


def test_os_cabecalhos_da_versao_anterior_nao_reprovam(site: Path, no_ar: _NoAr) -> None:
    """Só os da resposta que tem o corpo gerado contam."""
    no_ar.mudar("/falhas/", corpo=b"a versao anterior", cabecalhos={}, e_depois=True)
    assert no_ar.conferir(site) == _so("/falhas/", tentativas=2)


def test_o_cabecalho_errado_depois_do_corpo_certo_reprova_na_hora(site: Path, no_ar: _NoAr) -> None:
    certa = no_ar.certa("/falhas/")
    sem_cabecalhos = replace(certa, cabecalhos={"cache-control": REVALIDA})
    no_ar.trocar("/falhas/", replace(certa, corpo=b"velho"), sem_cabecalhos)
    assert no_ar.conferir(site) == _so(
        "/falhas/", *(f"falta o cabeçalho {nome}" for nome in GERAIS), tentativas=2
    )
    assert no_ar.relogio.esperas == [10.0]


def test_o_corpo_e_os_cabecalhos_errados_sao_ditos_juntos(site: Path, no_ar: _NoAr) -> None:
    no_ar.mudar("/rss.xml", corpo=b"outro", cabecalhos={})
    assert no_ar.conferir(site) == _so(
        "/rss.xml",
        f"o corpo não é o gerado: 5 bytes, e não {len(no_ar.certa('/rss.xml').corpo)}",
        "o cache não obriga a revalidar",
        tentativas=_TENTATIVAS,
    )


# ---------------------------------------------------------------------------
# Prazo
# ---------------------------------------------------------------------------


def test_o_prazo_e_um_so_para_todas(site: Path, no_ar: _NoAr) -> None:
    """A segunda página errada não tem mais nenhuma espera, e as certas continuam a passar."""
    no_ar.mudar("/falhas/", corpo=b"outro")
    no_ar.mudar("/rss.xml", corpo=b"outro")
    desfechos = {v.nome: v for v in no_ar.conferir(site)}
    assert desfechos["/falhas/"].tentativas == _TENTATIVAS
    assert desfechos["/rss.xml"].tentativas == 1
    assert [v.nome for v in desfechos.values() if v.problemas] == ["/falhas/", "/rss.xml"]
    assert list(desfechos) == [*_ORDEM, _SEM_TLS]


def test_o_que_uma_nao_gasta_fica_para_a_outra(site: Path, no_ar: _NoAr) -> None:
    no_ar.mudar("/falhas/", corpo=b"velho", e_depois=True)
    no_ar.mudar("/rss.xml", corpo=b"outro")
    desfechos = {v.nome: v.tentativas for v in no_ar.conferir(site)}
    assert (desfechos["/falhas/"], desfechos["/rss.xml"]) == (2, _TENTATIVAS - 1)


def test_a_demora_das_visitas_conta_no_prazo(site: Path, no_ar: _NoAr) -> None:
    """Cada volta leva 30 s, 20 da visita e 10 da espera: a sexta acaba no prazo exato."""
    no_ar.demora = 20.0
    no_ar.mudar("/", corpo=b"outro")
    desfechos = {v.nome: v.tentativas for v in no_ar.conferir(site)}
    assert desfechos["/"] == 7
    assert no_ar.relogio.esperas == [10.0] * 6


# ---------------------------------------------------------------------------
# Visita que falha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("caminho", ["/falhas/", "/falhas", "/_headers"])
def test_a_visita_que_falha_e_feita_de_novo(caminho: str, site: Path, no_ar: _NoAr) -> None:
    no_ar.trocar(caminho, ErroDeVisita("o tempo esgotou"), e_depois=True)
    assert no_ar.conferir(site) == _so(caminho, tentativas=2)
    assert no_ar.relogio.esperas == [10.0]


@pytest.mark.parametrize("caminho", ["/falhas/", "/falhas", "/_headers"])
def test_a_visita_que_sempre_falha_reprova(caminho: str, site: Path, no_ar: _NoAr) -> None:
    no_ar.trocar(caminho, ErroDeVisita("o tempo esgotou"))
    assert no_ar.conferir(site) == _so(caminho, "o tempo esgotou", tentativas=_TENTATIVAS)


# ---------------------------------------------------------------------------
# Barra do fim
# ---------------------------------------------------------------------------


_LISTAS = [
    pytest.param("/falhas", "/falhas/", id="pt"),
    pytest.param("/en/flaws", "/en/flaws/", id="en"),
]


@pytest.mark.parametrize("status", [307, 308])
@pytest.mark.parametrize("comeco", ["", "https://falhaviva.ryanmorais.com.br"])
@pytest.mark.parametrize(("caminho", "canonico"), _LISTAS)
def test_a_pagina_sem_a_barra_leva_a_canonica(
    caminho: str, canonico: str, comeco: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar(caminho, Visita(status, {"location": f"{comeco}{canonico}"}, b""))
    assert no_ar.conferir(site) == _so(caminho)
    assert caminho in no_ar.pedidos


@pytest.mark.parametrize("status", [200, 301, 302, 303, 410, 499])
@pytest.mark.parametrize(("caminho", "canonico"), _LISTAS)
def test_a_pagina_sem_a_barra_com_outro_codigo_reprova(
    caminho: str, canonico: str, status: int, site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar(caminho, Visita(status, {"location": canonico}, b""))
    assert no_ar.conferir(site) == _so(caminho, f"a resposta foi {status}, e não 307 ou 308")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize(
    "cabecalhos",
    [
        pytest.param({}, id="nenhum"),
        pytest.param({"location": ""}, id="vazio"),
        pytest.param({"location": "/"}, id="inicial"),
        # Um laço: o endereço sem a barra manda para ele mesmo.
        pytest.param({"location": "/falhas"}, id="o-mesmo"),
        pytest.param(
            {"location": "https://falhaviva.ryanmorais.com.br/falhas"}, id="o-mesmo-inteiro"
        ),
        pytest.param({"location": "/glossario/"}, id="outra-pagina"),
        pytest.param({"location": "//falhas/"}, id="outro-dominio"),
        pytest.param({"location": "https://exemplo.com/falhas/"}, id="outro-dominio-inteiro"),
        pytest.param({"location": "http://falhaviva.ryanmorais.com.br/falhas/"}, id="http"),
        pytest.param({"location": "/falhas/?a=1"}, id="consulta"),
    ],
)
def test_a_pagina_sem_a_barra_que_leva_a_outro_lugar_reprova(
    cabecalhos: dict[str, str], site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar("/falhas", Visita(307, cabecalhos, b""))
    assert no_ar.conferir(site) == _so("/falhas", "o redirecionamento leva a outro endereço")
    assert no_ar.relogio.esperas == []


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [301, 308])
def test_o_http_leva_ao_mesmo_endereco_em_https(status: int, site: Path, no_ar: _NoAr) -> None:
    no_ar.redirecionamento = VisitaSemTLS(status, _DESTINO_SEM_TLS)
    assert no_ar.conferir(site) == _so(_SEM_TLS)
    assert no_ar.sem_tls == ["/falhas/"]


@pytest.mark.parametrize("status", [404, 522])
def test_o_404_ou_o_erro_do_servidor_por_http_reprova_no_fim_do_prazo(
    status: int, site: Path, no_ar: _NoAr
) -> None:
    no_ar.redirecionamento = VisitaSemTLS(status, None)
    assert no_ar.conferir(site) == _so(
        _SEM_TLS, f"a resposta foi {status}, e não 301 ou 308", tentativas=_TENTATIVAS
    )
    assert no_ar.sem_tls == ["/falhas/"] * _TENTATIVAS


@pytest.mark.parametrize("status", [200, 302, 307, 410, 499])
def test_o_http_com_outro_codigo_reprova(status: int, site: Path, no_ar: _NoAr) -> None:
    no_ar.redirecionamento = VisitaSemTLS(status, _DESTINO_SEM_TLS)
    assert no_ar.conferir(site) == _so(_SEM_TLS, f"a resposta foi {status}, e não 301 ou 308")
    assert no_ar.relogio.esperas == []


@pytest.mark.parametrize(
    "destino",
    [
        pytest.param(None, id="nenhum"),
        pytest.param("/falhas/", id="caminho"),
        pytest.param("http://falhaviva.ryanmorais.com.br/falhas/", id="http"),
        pytest.param("https://falhaviva.ryanmorais.com.br/", id="inicial"),
        pytest.param("https://exemplo.com/falhas/", id="outro-dominio"),
    ],
)
def test_o_http_que_leva_a_outro_lugar_reprova(
    destino: str | None, site: Path, no_ar: _NoAr
) -> None:
    no_ar.redirecionamento = VisitaSemTLS(301, destino)
    assert no_ar.conferir(site) == _so(_SEM_TLS, "o redirecionamento leva a outro endereço")
    assert no_ar.relogio.esperas == []


def test_a_visita_por_http_que_falha_reprova_no_fim_do_prazo(site: Path, no_ar: _NoAr) -> None:
    no_ar.redirecionamento = ErroDeVisita("a conexão foi interrompida")
    assert no_ar.conferir(site) == _so(
        _SEM_TLS, "a conexão foi interrompida", tentativas=_TENTATIVAS
    )


# ---------------------------------------------------------------------------
# Espera pelo domínio
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ainda_nao",
    [
        pytest.param(ErroDeVisita("a conexão foi interrompida"), id="conexao"),
        pytest.param(Visita(500, {}, b""), id="500"),
        pytest.param(Visita(530, {}, b""), id="530"),
    ],
)
def test_o_dominio_que_so_responde_na_terceira(
    ainda_nao: Visita | ErroDeVisita, site: Path, no_ar: _NoAr
) -> None:
    no_ar.trocar("/", ainda_nao, ainda_nao, e_depois=True)
    assert no_ar.conferir(site) == _so("/")
    assert no_ar.pedidos[:5] == ["/", "/", "/", "/", "/falhas/"]
    assert no_ar.relogio.esperas == [15.0, 15.0]


@pytest.mark.parametrize(("status", "tentativas"), [(404, _TENTATIVAS), (499, 1)])
def test_o_erro_que_nao_e_do_servidor_ja_e_resposta(
    status: int, tentativas: int, site: Path, no_ar: _NoAr
) -> None:
    """O domínio já respondeu: nenhuma espera de 15 s, e o 404 é pedido de novo a cada 10 s."""
    no_ar.trocar("/", Visita(status, {}, b""))
    assert no_ar.conferir(site) == _so(
        "/", f"a resposta foi {status}, e não 200", tentativas=tentativas
    )
    assert no_ar.relogio.esperas == [10.0] * (tentativas - 1)


@pytest.mark.parametrize(
    ("resposta", "motivo"),
    [
        pytest.param(ErroDeVisita("o tempo esgotou"), "o tempo esgotou", id="visita"),
        pytest.param(Visita(522, {}, b""), "a resposta foi 522", id="resposta"),
    ],
)
def test_o_dominio_que_nunca_responde_e_falha(
    resposta: Visita | ErroDeVisita, motivo: str, site: Path, no_ar: _NoAr
) -> None:
    """Uma visita, e mais uma a cada 15 s de 300. Nada mais é pedido."""
    no_ar.trocar("/", resposta)
    with pytest.raises(ErroDeColeta) as falha:
        no_ar.conferir(site)
    assert falha.value.etapa is Etapa.NO_AR
    assert falha.value.mensagem == f"o domínio não respondeu em 300 s: {motivo}"
    assert no_ar.pedidos == ["/"] * 21
    assert no_ar.sem_tls == []
    assert no_ar.relogio.esperas == [15.0] * 20


def test_a_espera_pelo_dominio_nao_gasta_o_outro_prazo(site: Path, no_ar: _NoAr) -> None:
    no_ar.trocar("/", *[ErroDeVisita("o tempo esgotou")] * 20, e_depois=True)
    no_ar.mudar("/falhas/", corpo=b"outro")
    desfechos = {v.nome: v.tentativas for v in no_ar.conferir(site)}
    assert desfechos["/falhas/"] == _TENTATIVAS


# ---------------------------------------------------------------------------
# Site gerado que não serve
# ---------------------------------------------------------------------------


def _recusar(site: Path, no_ar: _NoAr) -> str:
    """
    Confere e espera a falha, antes de qualquer visita.

    Args:
        site (Path): A pasta do site gerado.
        no_ar (_NoAr): O site no ar.

    Returns:
        str: A mensagem, sem a etapa.
    """
    with pytest.raises(ErroDeColeta) as falha:
        no_ar.conferir(site)
    assert falha.value.etapa is Etapa.NO_AR
    assert (no_ar.pedidos, no_ar.sem_tls) == ([], [])
    return falha.value.mensagem


def test_a_pasta_sem_site_e_recusada(tmp_path: Path, no_ar: _NoAr) -> None:
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    assert _recusar(vazia, no_ar) == "a pasta não tem um site gerado"
    assert _recusar(tmp_path / "ausente", no_ar) == "a pasta não tem um site gerado"


@pytest.mark.parametrize(
    "caminho",
    [
        *("/falhas/", "/glossario/", f"/falhas/{MAIS_RECENTE}/", "/rss.xml", "/404.html"),
        *("/en/flaws/", "/en/rss.xml", "/en/404.html"),
        *("/sitemap.xml", "/.well-known/security.txt", "/robots.txt", "/_headers"),
        *ESTATICOS,
    ],
)
def test_o_arquivo_gerado_que_falta_e_recusado(caminho: str, copia: Path, no_ar: _NoAr) -> None:
    arquivo = copia / caminho.removeprefix("/")
    (arquivo / "index.html" if caminho.endswith("/") else arquivo).unlink()
    assert _recusar(copia, no_ar) == (
        f"{caminho}: o arquivo gerado não pode ser lido: No such file or directory"
    )


@pytest.mark.parametrize("sobra", [b"\n", b"  X-Outro: valor\n"])
def test_os_cabecalhos_de_outra_versao_sao_recusados(
    sobra: bytes, copia: Path, no_ar: _NoAr
) -> None:
    arquivo = copia / "_headers"
    arquivo.write_bytes(arquivo.read_bytes() + sobra)
    mensagem = _recusar(copia, no_ar)
    assert mensagem == "/_headers: o arquivo não é o desta versão do projeto"


@pytest.mark.parametrize(
    ("mudar", "motivo"),
    [
        pytest.param(
            lambda mapa: mapa.removesuffix(b"</urlset>\n"),
            "o mapa gerado não está inteiro",
            id="cortado",
        ),
        pytest.param(
            lambda mapa: mapa.replace(b"/CVE-", b"/cve-"),
            "o mapa gerado não tem nenhuma página de falha",
            id="sem-falha",
        ),
        pytest.param(
            lambda mapa: mapa.replace(b"/en/flaws/CVE-", b"/en/flaws/cve-"),
            "o mapa gerado não tem nenhuma página de falha em en",
            id="sem-falha-num-idioma",
        ),
    ],
)
def test_o_mapa_gerado_que_nao_serve_e_recusado(
    mudar: Callable[[bytes], bytes], motivo: str, copia: Path, no_ar: _NoAr
) -> None:
    mapa = copia / "sitemap.xml"
    mapa.write_bytes(mudar(mapa.read_bytes()))
    assert _recusar(copia, no_ar) == motivo


def test_so_o_ingles_tambem_e_conferido(copia: Path, no_ar: _NoAr) -> None:
    """A lista por HTTP é a do primeiro idioma gerado."""
    (copia / "index.html").unlink()
    no_ar.redirecionamento = VisitaSemTLS(301, "https://falhaviva.ryanmorais.com.br/en/flaws/")
    nomes = [verificacao.nome for verificacao in no_ar.conferir(copia)]
    assert nomes[:2] == ["/en/", "/en/flaws/"]
    assert nomes[-1] == "/en/flaws/, por http"
    assert no_ar.sem_tls == ["/en/flaws/"]


# ---------------------------------------------------------------------------
# O que a mensagem não repete
# ---------------------------------------------------------------------------


def test_nada_do_que_o_site_mandou_aparece_nos_problemas(site: Path, no_ar: _NoAr) -> None:
    hostil = "::error::texto"
    cabecalhos = dict.fromkeys([*(n.lower() for n in GERAIS), "cache-control", "location"], hostil)
    for caminho in _COM_CORPO:
        no_ar.mudar(caminho, corpo=hostil.encode(), cabecalhos=cabecalhos)
    no_ar.trocar("/falhas", Visita(307, cabecalhos, hostil.encode()))
    no_ar.redirecionamento = VisitaSemTLS(301, hostil)
    com_problema = [v for v in no_ar.conferir(site) if v.problemas]
    # O controle: tudo o que foi trocado foi acusado.
    assert {v.nome for v in com_problema} == {*_COM_CORPO, "/falhas", _SEM_TLS}
    assert "error" not in str(com_problema)
