"""
Conferência do site publicado: o que está no ar é o que foi gerado?

Cada endereço é pedido ao domínio real e comparado com o arquivo da pasta, byte a byte. Um envio
leva um tempo para chegar a todo lugar: um corpo diferente pode ser o da versão anterior, e um 404
pode ser uma página nova que ainda não chegou; os dois são pedidos de novo até um prazo, que é um só
para a conferência inteira. O que não é questão de tempo reprova na primeira vez.

Nenhuma mensagem repete o corpo nem um cabeçalho recebido.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from types import MappingProxyType

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas.enderecos import (
    CABECALHOS,
    EXCLUSOES,
    MAPA_DO_SITE,
    ROBOTS,
    SECURITY_TXT,
    Pagina,
    caminho,
    endereco,
)
from falhaviva.paginas.estaticos import carregar_estaticos
from falhaviva.paginas.gerador import MARCA, arquivo_na_pasta
from falhaviva.paginas.hospedagem import NOS_ESTATICOS, em_todas, montar_cabecalhos
from falhaviva.paginas.idiomas import Idioma
from falhaviva.publicacao.comparacao import ler_mapa
from falhaviva.rede import ErroDeVisita, Visita, VisitaSemTLS

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Segundos. Um domínio novo só responde depois de o certificado dele sair.
_PRAZO_DO_DOMINIO = 300.0
_INTERVALO_DO_DOMINIO = 15.0

# Segundos, para todas as verificações juntas.
_PRAZO_DA_PROPAGACAO = 180.0
_INTERVALO_DA_PROPAGACAO = 10.0

# A partir deste código, quem respondeu foi a borda, que ainda não achou o site. Num domínio novo,
# ela o acha num pedido e no seguinte não, por cerca de um minuto.
_PRIMEIRO_ERRO_DO_SERVIDOR = 500

# Onde se espera outra resposta, o site gerado tem o endereço: um 404 é uma página nova que ainda
# não chegou à borda que atendeu. Na primeira publicação com o inglês, uma falha em inglês respondeu
# 404 depois de a inicial em inglês já responder.
_AINDA_NAO_CHEGOU = HTTPStatus.NOT_FOUND

# As respostas que só mandam a outro endereço, sem trocar o método.
_PARA_O_CANONICO = (HTTPStatus.TEMPORARY_REDIRECT, HTTPStatus.PERMANENT_REDIRECT)
_PARA_O_TLS = (HTTPStatus.MOVED_PERMANENTLY, HTTPStatus.PERMANENT_REDIRECT)

# O cache que a hospedagem põe no que não tem regra de cache, em qualquer ordem.
_CACHE = "cache-control"
_REVALIDACAO = frozenset({"max-age=0", "must-revalidate"})

# Dentro da inicial de cada idioma, que é o que decide qual página de erro responde.
_INEXISTENTE = "endereco-que-nao-existe/"

_NENHUM: Mapping[str, str] = MappingProxyType({})


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Verificacao:
    """
    O desfecho de uma verificação.

    Attributes:
        nome (str): O que foi pedido.
        problemas (tuple[str, ...]): O que não passou, na última tentativa; vazio se passou.
        tentativas (int): Quantas vezes foi pedido.
    """

    nome: str
    problemas: tuple[str, ...]
    tentativas: int


@dataclass(frozen=True, slots=True)
class _Julgamento:
    """
    O que se achou de uma resposta.

    Attributes:
        problemas (tuple[str, ...]): O que não passou.
        repete (bool): Se adianta pedir de novo.
    """

    problemas: tuple[str, ...]
    repete: bool = False


@dataclass(frozen=True, slots=True)
class _Pedido:
    """
    Uma verificação a fazer.

    Attributes:
        nome (str): O que é pedido.
        julgar (Callable[[], _Julgamento]): Pede, uma vez, e julga a resposta.
    """

    nome: str
    julgar: Callable[[], _Julgamento]


@dataclass(frozen=True, slots=True)
class _Esperado:
    """
    O que se espera de um endereço que serve um arquivo.

    Attributes:
        corpo (bytes): O conteúdo do arquivo.
        status (HTTPStatus): O código.
        cabecalhos (Mapping[str, str]): O valor de cada cabeçalho conferido, pelo nome.
        revalida (bool): Se quem guarda a resposta tem de perguntar por ela de novo.
        so_o_fim (bool): Se outro texto pode vir antes do corpo.
    """

    corpo: bytes
    status: HTTPStatus = HTTPStatus.OK
    cabecalhos: Mapping[str, str] = _NENHUM
    revalida: bool = False
    so_o_fim: bool = False


# ---------------------------------------------------------------------------
# Julgamento
# ---------------------------------------------------------------------------


def _julgar_codigo(status: int, *aceitos: HTTPStatus) -> _Julgamento:
    """
    Julga o código de uma resposta.

    Args:
        status (int): O código.
        *aceitos (HTTPStatus): Os códigos aceitos.

    Returns:
        _Julgamento: O que não passou.
    """
    if status in aceitos:
        return _Julgamento(())
    codigos = " ou ".join(str(int(aceito)) for aceito in aceitos)
    return _Julgamento(
        (f"a resposta foi {status}, e não {codigos}",),
        repete=status >= _PRIMEIRO_ERRO_DO_SERVIDOR or status == _AINDA_NAO_CHEGOU,
    )


def _julgar_cabecalhos(esperado: _Esperado, visita: Visita) -> Iterator[str]:
    """
    Confere os cabeçalhos de uma resposta.

    Args:
        esperado (_Esperado): O que se espera.
        visita (Visita): A resposta.

    Yields:
        str: Cada problema.
    """
    for nome, valor in esperado.cabecalhos.items():
        recebido = visita.cabecalhos.get(nome.lower())
        if recebido is None:
            yield f"falta o cabeçalho {nome}"
        elif recebido != valor:
            yield f"o cabeçalho {nome} não é o da geração"
    if esperado.revalida:
        diretivas = visita.cabecalhos.get(_CACHE, "").lower().split(",")
        if not _REVALIDACAO.issubset(diretiva.strip() for diretiva in diretivas):
            yield "o cache não obriga a revalidar"


def _julgar_arquivo(esperado: _Esperado, visita: Visita) -> _Julgamento:
    """
    Julga a resposta de um endereço que serve um arquivo.

    Args:
        esperado (_Esperado): O que se espera.
        visita (Visita): A resposta.

    Returns:
        _Julgamento: O que não passou.
    """
    codigo = _julgar_codigo(visita.status, esperado.status)
    if codigo.problemas:
        return codigo
    problemas = tuple(_julgar_cabecalhos(esperado, visita))
    if esperado.so_o_fim:
        confere = visita.corpo.endswith(esperado.corpo)
    else:
        confere = visita.corpo == esperado.corpo
    if confere:
        return _Julgamento(problemas)
    diferenca = f"o corpo não é o gerado: {len(visita.corpo)} bytes, e não {len(esperado.corpo)}"
    # Pode ser a versão anterior, com os cabeçalhos dela: nada aqui é definitivo ainda.
    return _Julgamento((diferenca, *problemas), repete=True)


def _julgar_destino(
    status: int, destino: str | None, aceitos: tuple[HTTPStatus, ...], certos: tuple[str, ...]
) -> _Julgamento:
    """
    Julga um redirecionamento.

    Args:
        status (int): O código da resposta.
        destino (str | None): O ``Location``, ou ``None`` se não veio.
        aceitos (tuple[HTTPStatus, ...]): Os códigos aceitos.
        certos (tuple[str, ...]): As formas aceitas do destino.

    Returns:
        _Julgamento: O que não passou.
    """
    codigo = _julgar_codigo(status, *aceitos)
    if codigo.problemas:
        return codigo
    if destino not in certos:
        return _Julgamento(("o redirecionamento leva a outro endereço",))
    return _Julgamento(())


# ---------------------------------------------------------------------------
# Site gerado
# ---------------------------------------------------------------------------


def _ler(site: Path, do_site: str) -> bytes:
    """
    Lê um arquivo do site gerado.

    Args:
        site (Path): A pasta do site gerado.
        do_site (str): O caminho, a partir da raiz do site.

    Returns:
        bytes: O conteúdo.

    Raises:
        ErroDeColeta: Se não puder ser lido.
    """
    try:
        return arquivo_na_pasta(site, do_site).read_bytes()
    except OSError as erro:
        raise ErroDeColeta(
            Etapa.NO_AR, f"{do_site}: o arquivo gerado não pode ser lido: {erro.strerror}"
        ) from None


def _ler_cabecalhos(site: Path) -> Mapping[str, str]:
    """
    Descobre os cabeçalhos com que o site foi gerado.

    Args:
        site (Path): A pasta do site gerado.

    Returns:
        Mapping[str, str]: O valor de cada cabeçalho de toda resposta, pelo nome.

    Raises:
        ErroDeColeta: Se o arquivo de cabeçalhos não puder ser lido ou for de outra versão.
    """
    gravado = _ler(site, CABECALHOS)
    for medicao in (False, True):
        if gravado == montar_cabecalhos(medicao).encode():
            return em_todas(medicao)
    raise ErroDeColeta(Etapa.NO_AR, f"{CABECALHOS}: o arquivo não é o desta versão do projeto")


def _listar_idiomas(site: Path) -> tuple[Idioma, ...]:
    """
    Lista os idiomas gerados.

    Args:
        site (Path): A pasta do site gerado.

    Returns:
        tuple[Idioma, ...]: Os idiomas.
    """
    return tuple(
        idioma
        for idioma in Idioma
        if arquivo_na_pasta(site, caminho(Pagina.INICIAL, idioma)).is_file()
    )


def _achar_mais_recente(falhas: tuple[str, ...], idioma: Idioma) -> str:
    """
    Acha a página da falha mais recente num idioma.

    Args:
        falhas (tuple[str, ...]): O caminho das páginas de falha, na ordem do mapa, que é a do
            modelo: a entrada mais recente vem antes.
        idioma (Idioma): O idioma.

    Returns:
        str: O caminho.

    Raises:
        ErroDeColeta: Se o mapa não tiver nenhuma no idioma.
    """
    for falha in falhas:
        if falha.startswith(caminho(Pagina.LISTA, idioma)):
            return falha
    raise ErroDeColeta(Etapa.NO_AR, f"o mapa gerado não tem nenhuma página de falha em {idioma}")


# ---------------------------------------------------------------------------
# Lista de verificações
# ---------------------------------------------------------------------------


def _listar_arquivos(site: Path, idiomas: tuple[Idioma, ...]) -> Iterator[tuple[str, _Esperado]]:
    """
    Lista os endereços que servem um arquivo.

    Args:
        site (Path): A pasta do site gerado.
        idiomas (tuple[Idioma, ...]): Os idiomas gerados.

    Yields:
        tuple[str, _Esperado]: O caminho e o que se espera dele.

    Raises:
        ErroDeColeta: Se o site gerado não puder ser lido.
    """
    gerais = _ler_cabecalhos(site)
    falhas = ler_mapa(_ler(site, MAPA_DO_SITE), "gerado", Etapa.NO_AR)
    for idioma in idiomas:
        paginas = [
            *(caminho(p, idioma) for p in (Pagina.INICIAL, Pagina.LISTA, Pagina.GLOSSARIO)),
            _achar_mais_recente(falhas, idioma),
        ]
        for pagina in paginas:
            yield pagina, _Esperado(_ler(site, pagina), cabecalhos=gerais, revalida=True)
        rss = caminho(Pagina.RSS, idioma)
        yield rss, _Esperado(_ler(site, rss), revalida=True)
    for do_site in (MAPA_DO_SITE, SECURITY_TXT):
        yield do_site, _Esperado(_ler(site, do_site), revalida=True)
    # A zona pode pôr um bloco dela na frente do texto.
    yield ROBOTS, _Esperado(_ler(site, ROBOTS), so_o_fim=True)

    estaticos = carregar_estaticos()
    for nome in estaticos.arquivos:
        do_site = estaticos.caminho(nome)
        yield do_site, _Esperado(_ler(site, do_site), cabecalhos={**gerais, **NOS_ESTATICOS})
    for idioma in idiomas:
        erro = _ler(site, caminho(Pagina.ERRO, idioma))
        inexistente = f"{caminho(Pagina.INICIAL, idioma)}{_INEXISTENTE}"
        yield inexistente, _Esperado(erro, HTTPStatus.NOT_FOUND, gerais)


def _listar_pedidos(
    site: Path,
    visitar: Callable[[str], Visita],
    visitar_sem_tls: Callable[[str], VisitaSemTLS],
) -> Iterator[_Pedido]:
    """
    Lista as verificações, na ordem em que são feitas.

    Args:
        site (Path): A pasta do site gerado.
        visitar (Callable[[str], Visita]): Pede um caminho ao site no ar.
        visitar_sem_tls (Callable[[str], VisitaSemTLS]): Pede um caminho por HTTP.

    Yields:
        _Pedido: Cada verificação.

    Raises:
        ErroDeColeta: Se o site gerado não puder ser lido.
    """
    idiomas = _listar_idiomas(site)
    if not idiomas:
        raise ErroDeColeta(Etapa.NO_AR, "a pasta não tem um site gerado")

    # A inicial vem primeiro: a espera pela versão nova acontece nela.
    for do_site, esperado in _listar_arquivos(site, idiomas):

        def julgar(do_site: str = do_site, esperado: _Esperado = esperado) -> _Julgamento:
            """Pede o arquivo e o compara."""
            return _julgar_arquivo(esperado, visitar(do_site))

        yield _Pedido(do_site, julgar)

    for idioma in idiomas:
        canonico = caminho(Pagina.LISTA, idioma)

        def julgar_barra(canonico: str = canonico) -> _Julgamento:
            """Pede a página sem a barra do fim."""
            visita = visitar(canonico.removesuffix("/"))
            destino = visita.cabecalhos.get("location")
            # A hospedagem manda o caminho; o endereço inteiro leva ao mesmo lugar.
            certos = (canonico, endereco(canonico))
            return _julgar_destino(visita.status, destino, _PARA_O_CANONICO, certos)

        yield _Pedido(canonico.removesuffix("/"), julgar_barra)

    for interno in (CABECALHOS, EXCLUSOES, f"/{MARCA}"):

        def julgar_interno(interno: str = interno) -> _Julgamento:
            """Pede um arquivo que a hospedagem não deve servir."""
            return _julgar_codigo(visitar(interno).status, HTTPStatus.NOT_FOUND)

        yield _Pedido(interno, julgar_interno)

    lista = caminho(Pagina.LISTA, idiomas[0])

    def julgar_sem_tls() -> _Julgamento:
        """Pede uma página por HTTP."""
        visita = visitar_sem_tls(lista)
        return _julgar_destino(visita.status, visita.destino, _PARA_O_TLS, (endereco(lista),))

    yield _Pedido(f"{lista}, por http", julgar_sem_tls)


# ---------------------------------------------------------------------------
# Conferência
# ---------------------------------------------------------------------------


def _esperar_o_dominio(
    visitar: Callable[[str], Visita],
    relogio: Callable[[], float],
    esperar: Callable[[float], object],
) -> None:
    """
    Espera o domínio responder.

    Args:
        visitar (Callable[[str], Visita]): Pede um caminho ao site no ar.
        relogio (Callable[[], float]): Os segundos de um relógio que não volta.
        esperar (Callable[[float], object]): Espera os segundos pedidos.

    Raises:
        ErroDeColeta: Se o prazo acabar antes.
    """
    limite = relogio() + _PRAZO_DO_DOMINIO
    while True:
        try:
            status = visitar(caminho(Pagina.INICIAL, Idioma.PT)).status
        except ErroDeVisita as erro:
            motivo = str(erro)
        else:
            if status < _PRIMEIRO_ERRO_DO_SERVIDOR:
                return
            motivo = f"a resposta foi {status}"
        if relogio() + _INTERVALO_DO_DOMINIO > limite:
            raise ErroDeColeta(
                Etapa.NO_AR, f"o domínio não respondeu em {_PRAZO_DO_DOMINIO:.0f} s: {motivo}"
            )
        esperar(_INTERVALO_DO_DOMINIO)


def _verificar(
    pedido: _Pedido,
    limite: float,
    relogio: Callable[[], float],
    esperar: Callable[[float], object],
) -> Verificacao:
    """
    Faz uma verificação, e de novo enquanto adianta e há prazo.

    Args:
        pedido (_Pedido): A verificação.
        limite (float): O instante em que o prazo acaba.
        relogio (Callable[[], float]): Os segundos de um relógio que não volta.
        esperar (Callable[[float], object]): Espera os segundos pedidos.

    Returns:
        Verificacao: O desfecho.
    """
    tentativas = 1
    while True:
        try:
            julgamento = pedido.julgar()
        except ErroDeVisita as erro:
            julgamento = _Julgamento((str(erro),), repete=True)
        if not julgamento.repete or relogio() + _INTERVALO_DA_PROPAGACAO > limite:
            return Verificacao(pedido.nome, julgamento.problemas, tentativas)
        esperar(_INTERVALO_DA_PROPAGACAO)
        tentativas += 1


def conferir_no_ar(
    site: Path,
    visitar: Callable[[str], Visita],
    visitar_sem_tls: Callable[[str], VisitaSemTLS],
    *,
    relogio: Callable[[], float],
    esperar: Callable[[float], object],
) -> tuple[Verificacao, ...]:
    """
    Confere se o que está no ar é o site gerado.

    Args:
        site (Path): A pasta do site gerado.
        visitar (Callable[[str], Visita]): Pede um caminho ao site no ar.
        visitar_sem_tls (Callable[[str], VisitaSemTLS]): Pede um caminho por HTTP.
        relogio (Callable[[], float]): Os segundos de um relógio que não volta.
        esperar (Callable[[float], object]): Espera os segundos pedidos.

    Returns:
        tuple[Verificacao, ...]: O desfecho de cada verificação, na ordem em que foram feitas.

    Raises:
        ErroDeColeta: Se o site gerado não puder ser lido, ou se o domínio não responder.
    """
    # Inteira antes da rede: um arquivo que falta não espera o domínio para ser dito.
    pedidos = tuple(_listar_pedidos(site, visitar, visitar_sem_tls))
    _esperar_o_dominio(visitar, relogio, esperar)
    limite = relogio() + _PRAZO_DA_PROPAGACAO
    return tuple(_verificar(pedido, limite, relogio, esperar) for pedido in pedidos)
