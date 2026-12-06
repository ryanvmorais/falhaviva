"""
Geração do site: do modelo gravado à pasta.

O site inteiro é montado na memória, como um mapa de caminho para bytes, e conferido antes de
qualquer escrita. Só então a pasta de saída é trocada: uma falha em qualquer ponto a deixa intacta.
"""

import contextlib
import os
import secrets
import shutil
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.modelo import Modelo
from falhaviva.paginas.calendario import data_em_utc
from falhaviva.paginas.conferencia import Conferencia, conferir
from falhaviva.paginas.enderecos import (
    CABECALHOS,
    EXCLUSOES,
    MAPA_DO_SITE,
    ROBOTS,
    SECURITY_TXT,
    Pagina,
    caminho,
    caminho_da_falha,
)
from falhaviva.paginas.erro import montar_erro
from falhaviva.paginas.estaticos import Estaticos, carregar_estaticos
from falhaviva.paginas.falha import montar_falha
from falhaviva.paginas.feed import montar_mapa, montar_robots, montar_rss
from falhaviva.paginas.glossario import montar_glossario
from falhaviva.paginas.hospedagem import (
    montar_cabecalhos,
    montar_exclusoes,
    montar_security_txt,
)
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial
from falhaviva.paginas.interface import (
    Interface,
    carregar_interface,
    idiomas_completos,
    verbetes_que_faltam,
)
from falhaviva.paginas.leitura import ler_modelo
from falhaviva.paginas.lista import montar_lista
from falhaviva.paginas.moldura import Folha, Site, emoldurar

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Só uma pasta com este arquivo, ou vazia, é substituída (ADR-5).
MARCA = ".falhaviva"
_TEXTO_DA_MARCA = (
    "Esta pasta foi gerada pelo FalhaViva. A próxima geração apaga tudo o que está nela.\n"
)

# As páginas que existem uma vez por idioma.
_MONTAGENS: Mapping[Pagina, Callable[[Modelo, Site, Idioma], Folha]] = MappingProxyType(
    {
        Pagina.INICIAL: montar_inicial,
        Pagina.LISTA: montar_lista,
        Pagina.GLOSSARIO: montar_glossario,
        Pagina.ERRO: montar_erro,
    }
)

# O bastante para o nome não existir ao lado da pasta de saída.
_BYTES_DO_TEMPORARIO = 8


# ---------------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Geracao:
    """
    O que uma geração produziu.

    Attributes:
        conferencia (Conferencia): O que foi medido do site.
        faltam (Mapping[Idioma, tuple[str, ...]]): Os verbetes sem texto em cada idioma que não foi
            gerado.
        sobra (str | None): O nome da pasta anterior, quando ela não pôde ser apagada.
    """

    conferencia: Conferencia
    faltam: Mapping[Idioma, tuple[str, ...]]
    sobra: str | None


# ---------------------------------------------------------------------------
# Montagem
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def _apontando(onde: str) -> Iterator[None]:
    """
    Diz qual parte do site não pôde ser montada.

    Args:
        onde (str): O caminho da página ou do arquivo.

    Yields:
        None: A montagem da parte.

    Raises:
        ErroDeColeta: Se um valor do modelo for recusado.
    """
    try:
        yield
    except ValueError:
        # Sem encadear: a exceção original pode repetir o valor recusado.
        raise ErroDeColeta(
            Etapa.MONTAGEM, f"{onde}: um valor do modelo não pode ir à página"
        ) from None


def _montar_folhas(modelo: Modelo, site: Site, idioma: Idioma) -> Iterator[Folha]:
    """
    Monta as páginas de um idioma.

    Args:
        modelo (Modelo): O modelo.
        site (Site): O que é igual em todas as páginas.
        idioma (Idioma): O idioma.

    Yields:
        Folha: Cada página, antes da moldura.

    Raises:
        ErroDeColeta: Se um valor do modelo não puder ir a uma página.
    """
    # As das falhas vêm antes das que as reúnem: a recusa de um valor aponta a falha dele.
    for item in modelo.itens:
        if item.atinge:
            with _apontando(caminho_da_falha(item.cve, idioma)):
                folha = montar_falha(item, modelo, site, idioma)
            yield folha
    for pagina, montar in _MONTAGENS.items():
        with _apontando(caminho(pagina, idioma)):
            folha = montar(modelo, site, idioma)
        yield folha


def montar_site(
    modelo: Modelo,
    interfaces: Mapping[Idioma, Interface],
    estaticos: Estaticos,
    medicao: str | None,
) -> Mapping[str, bytes]:
    """
    Monta o site inteiro, nos idiomas a que não falta nenhum texto.

    Args:
        modelo (Modelo): O modelo.
        interfaces (Mapping[Idioma, Interface]): Os textos da interface.
        estaticos (Estaticos): Os arquivos que as páginas carregam.
        medicao (str | None): O identificador da medição; ``None`` sem medição.

    Returns:
        Mapping[str, bytes]: O conteúdo de cada arquivo, pelo caminho a partir da raiz do site.

    Raises:
        ErroDeColeta: Se um valor não puder ir a uma página ou a um arquivo da hospedagem.
    """
    site = Site(
        {idioma: interfaces[idioma] for idioma in idiomas_completos(modelo)},
        data_em_utc(modelo.catalogo.publicado_em),
        modelo.coletado_em,
        estaticos,
        medicao,
    )
    arquivos: dict[str, bytes] = {}
    folhas: list[Folha] = []
    for idioma in site.interfaces:
        for folha in _montar_folhas(modelo, site, idioma):
            folhas.append(folha)
            do_site = folha.caminhos[idioma]
            with _apontando(do_site):
                arquivos[do_site] = str(emoldurar(site, folha)).encode()
        rss = caminho(Pagina.RSS, idioma)
        with _apontando(rss):
            arquivos[rss] = str(montar_rss(modelo, site, idioma)).encode()
    arquivos[MAPA_DO_SITE] = str(montar_mapa(folhas)).encode()
    arquivos[ROBOTS] = montar_robots().encode()
    arquivos[SECURITY_TXT] = montar_security_txt(modelo.coletado_em).encode()
    arquivos[CABECALHOS] = montar_cabecalhos(medicao is not None).encode()
    arquivos[EXCLUSOES] = montar_exclusoes(MARCA).encode()
    for nome, conteudo in estaticos.arquivos.items():
        arquivos[estaticos.caminho(nome)] = conteudo
    return MappingProxyType(arquivos)


# ---------------------------------------------------------------------------
# Gravação
# ---------------------------------------------------------------------------


def conferir_saida(saida: Path) -> None:
    """
    Confere que a pasta de saída pode ser criada ou substituída.

    Args:
        saida (Path): A pasta, com o caminho inteiro.

    Raises:
        ErroDeColeta: Se não puder, ou se o sistema não deixar conferir.
    """
    try:
        if not saida.parent.is_dir():
            raise ErroDeColeta(Etapa.PREPARO, "a pasta em volta da de saída não existe")
        # Trocar um atalho mexeria nele, e não na pasta a que ele leva.
        if saida.is_symlink() or saida.is_junction():
            raise ErroDeColeta(Etapa.PREPARO, "a saída é um atalho para outra pasta")
        if not saida.exists():
            return
        if not saida.is_dir():
            raise ErroDeColeta(Etapa.PREPARO, "a saída não é uma pasta")
        if any(saida.iterdir()) and not (saida / MARCA).is_file():
            raise ErroDeColeta(
                Etapa.PREPARO, f"a pasta de saída tem conteúdo e não tem o arquivo {MARCA}"
            )
    except OSError as erro:
        raise ErroDeColeta(
            Etapa.PREPARO, f"a pasta de saída não pôde ser conferida: {erro.strerror}"
        ) from None


def arquivo_na_pasta(pasta: Path, do_site: str) -> Path:
    """
    Dá o arquivo em que um caminho do site é gravado.

    Args:
        pasta (Path): A pasta do site.
        do_site (str): O caminho, a partir da raiz do site.

    Returns:
        Path: O arquivo.
    """
    arquivo = pasta / do_site.removeprefix("/")
    return arquivo / "index.html" if do_site.endswith("/") else arquivo


def _gravar_em(pasta: Path, site: Mapping[str, bytes]) -> None:
    """
    Grava os arquivos numa pasta nova, com a marca.

    Args:
        pasta (Path): A pasta, que já existe e está vazia.
        site (Mapping[str, bytes]): O conteúdo de cada arquivo, por caminho.

    Raises:
        OSError: Se o sistema não deixar gravar.
    """
    for do_site, conteudo in site.items():
        arquivo = arquivo_na_pasta(pasta, do_site)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(conteudo)
    (pasta / MARCA).write_bytes(_TEXTO_DA_MARCA.encode())


def _trocar(nova: Path, saida: Path, anterior: Path) -> None:
    """
    Põe a pasta nova no lugar da de saída.

    Args:
        nova (Path): A pasta nova.
        saida (Path): A pasta de saída.
        anterior (Path): O nome que a pasta de saída recebe, se existir.

    Raises:
        OSError: Se o sistema não deixar; a pasta de saída volta para o lugar.
        ErroDeColeta: Se o sistema também não a deixar voltar.
    """
    if not saida.exists():
        os.rename(nova, saida)
        return
    os.rename(saida, anterior)
    try:
        os.rename(nova, saida)
    except BaseException:
        # Também numa interrupção: sem isto, não haveria pasta de saída.
        try:
            os.rename(anterior, saida)
        except OSError:
            raise ErroDeColeta(
                Etapa.SITE, f"a troca falhou, e a pasta anterior ficou em {anterior.name}"
            ) from None
        raise


def gravar_site(site: Mapping[str, bytes], saida: Path) -> str | None:
    """
    Grava o site, inteiro ou nada.

    Ele vai para uma pasta temporária ao lado da de saída, que só no fim toma o lugar dela.

    Args:
        site (Mapping[str, bytes]): O conteúdo de cada arquivo, por caminho.
        saida (Path): A pasta de saída, com o caminho inteiro.

    Returns:
        str: O nome da pasta anterior, se ela não pôde ser apagada depois da troca.
        None: Se não sobrou nada.

    Raises:
        ErroDeColeta: Se a pasta de saída não puder ser substituída, ou se o sistema não deixar
            gravar; o que estava nela fica como estava.
    """
    # De novo: ela pode ter mudado enquanto o site era montado.
    conferir_saida(saida)
    prefixo = f".{saida.name}.{secrets.token_hex(_BYTES_DO_TEMPORARIO)}"
    nova = saida.with_name(f"{prefixo}.tmp")
    anterior = saida.with_name(f"{prefixo}.anterior")
    try:
        # Um nome que já existe é recusado aqui, fora da limpeza: a pasta seria de outro.
        nova.mkdir()
        try:
            _gravar_em(nova, site)
            _trocar(nova, saida, anterior)
        finally:
            # Depois da troca não há o que apagar; numa falha, um erro aqui não esconde o primeiro.
            shutil.rmtree(nova, ignore_errors=True)
    except OSError as erro:
        raise ErroDeColeta(Etapa.SITE, f"o site não foi gravado: {erro.strerror}") from None
    # A troca já valeu: o que não puder ser apagado é dito, e não vira falha.
    shutil.rmtree(anterior, ignore_errors=True)
    return anterior.name if anterior.exists() else None


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------


def gerar(arquivo_do_modelo: Path, saida: Path, medicao: str | None) -> Geracao:
    """
    Gera o site de um modelo gravado.

    Args:
        arquivo_do_modelo (Path): O arquivo do modelo.
        saida (Path): A pasta de saída.
        medicao (str | None): O identificador da medição, já conferido; ``None`` sem medição.

    Returns:
        Geracao: O que foi gerado, já gravado.

    Raises:
        ErroDeColeta: Se uma etapa falhar; o que estava na pasta de saída fica como estava.
    """
    # Inteiro: de um caminho como "." não dá para tirar o nome nem a pasta em volta.
    saida = Path(os.path.abspath(saida))
    conferir_saida(saida)
    # A troca apagaria o modelo junto com a pasta anterior.
    if arquivo_do_modelo.resolve().is_relative_to(saida.resolve()):
        raise ErroDeColeta(Etapa.PREPARO, "o modelo está dentro da pasta de saída")
    try:
        corpo = arquivo_do_modelo.read_bytes()
    except OSError as erro:
        raise ErroDeColeta(
            Etapa.MODELO, f"o arquivo do modelo não pode ser lido: {erro.strerror}"
        ) from None
    modelo = ler_modelo(corpo)
    site = montar_site(modelo, carregar_interface(), carregar_estaticos(), medicao)
    conferencia = conferir(site)
    sobra = gravar_site(site, saida)
    faltam = {idioma: codigos for idioma, codigos in verbetes_que_faltam(modelo).items() if codigos}
    return Geracao(conferencia, MappingProxyType(faltam), sobra)
