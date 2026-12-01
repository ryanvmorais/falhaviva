"""
Um servidor falso, no lugar da conexão, e um relógio que só anda quando o teste manda.

Só a conexão é trocada: o pedido sai pelo ``http.client`` de verdade, e a resposta é lida por ele e
pelos tratadores do abridor real. O roteiro diz o que o servidor faz em cada conexão.
"""

import http.client
import io
import itertools
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

import pytest

# ---------------------------------------------------------------------------
# Roteiro
# ---------------------------------------------------------------------------

# O que acontece numa leitura da conexão: chegam bytes, ela falha, ou o tempo passa antes da
# próxima.
type Passo = bytes | Exception | Callable[[], None]

# O que acontece numa conexão: a resposta, em passos, ou uma falha antes de ela se abrir.
type Conexao = list[Passo] | Exception


def resposta(
    corpo: bytes = b"[]",
    status: int = 200,
    *,
    motivo: str = "motivo",
    declarado: int | None = None,
    **cabecalhos: str,
) -> bytes:
    """
    Monta uma resposta HTTP inteira.

    Args:
        corpo (bytes, optional): O corpo. Padrão: uma lista JSON vazia.
        status (int, optional): O código. Padrão: 200.
        motivo (str, optional): O texto que acompanha o código. Padrão: ``"motivo"``.
        declarado (int | None, optional): O ``Content-Length``, ou ``None`` para o do corpo.
        **cabecalhos (str): Os outros cabeçalhos, com ``_`` no lugar do hífen.

    Returns:
        bytes: A resposta, como ela viaja.
    """
    tamanho = len(corpo) if declarado is None else declarado
    linhas = [
        f"HTTP/1.1 {status} {motivo}",
        f"Content-Length: {tamanho}",
        *(f"{nome.replace('_', '-')}: {valor}" for nome, valor in cabecalhos.items()),
    ]
    return "".join(f"{linha}\r\n" for linha in [*linhas, ""]).encode() + corpo


# ---------------------------------------------------------------------------
# Conexão
# ---------------------------------------------------------------------------


class _Leitura(io.RawIOBase):
    """O lado de leitura da conexão: cada chamada cumpre os passos até chegar algo."""

    def __init__(self, passos: Iterable[Passo], lidos: list[int]) -> None:
        """
        Guarda os passos.

        Args:
            passos (Iterable[Passo]): Os passos da conexão.
            lidos (list[int]): Onde anotar o tamanho de cada leitura.
        """
        self._passos = iter(passos)
        self._resto = b""
        self._lidos = lidos

    def readable(self) -> bool:
        """
        Diz que dá para ler.

        Returns:
            bool: Sempre ``True``.
        """
        return True

    # O typeshed pede qualquer Buffer, e o BufferedReader sempre passa um memoryview.
    def readinto(self, destino: memoryview, /) -> int:  # type: ignore[override]
        """
        Entrega o que chegou, até o tamanho pedido.

        Args:
            destino (memoryview): Onde pôr os bytes.

        Returns:
            int: Quantos bytes chegaram; zero quando a conexão acabou.

        Raises:
            Exception: A que o roteiro mandar.
        """
        while not self._resto:
            passo = next(self._passos, None)
            if passo is None:
                return 0
            if isinstance(passo, Exception):
                raise passo
            if isinstance(passo, bytes):
                self._resto = passo
            else:
                passo()
        parte, self._resto = self._resto[: len(destino)], self._resto[len(destino) :]
        destino[: len(parte)] = parte
        self._lidos.append(len(parte))
        return len(parte)


class _Socket:
    """O pouco de um socket que o ``http.client`` usa."""

    def __init__(self, pedido: Pedido, leitura: _Leitura) -> None:
        """
        Guarda os dois lados da conexão.

        Args:
            pedido (Pedido): Onde anotar o que for enviado.
            leitura (_Leitura): O lado de leitura.
        """
        self._pedido = pedido
        self._leitura = leitura

    def sendall(self, dados: bytes) -> None:
        """
        Anota o que foi enviado.

        Args:
            dados (bytes): Os bytes enviados.
        """
        self._pedido.enviado += dados

    def makefile(self, _: str) -> io.BufferedReader:
        """
        Abre o lado de leitura.

        Args:
            _ (str): O modo, sem uso.

        Returns:
            io.BufferedReader: O arquivo que o ``http.client`` lê.
        """
        return io.BufferedReader(self._leitura)

    def close(self) -> None:
        """Não faz nada: não há conexão a fechar."""


# ---------------------------------------------------------------------------
# Servidor
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class Pedido:
    """
    Um pedido que chegou ao servidor.

    Attributes:
        host (str): O host da conexão.
        porta (int): A porta da conexão.
        limite (object): O limite de tempo de cada operação da conexão.
        tls (bool): Se a conexão é a HTTPS.
        enviado (bytes): O pedido, como viajou.
        lidos (list[int]): O tamanho de cada leitura da resposta, com os cabeçalhos.
    """

    host: str
    porta: int
    limite: object
    tls: bool
    enviado: bytes = b""
    lidos: list[int] = field(default_factory=list)

    @property
    def linha(self) -> str:
        """
        Dá a linha do pedido.

        Returns:
            str: O método, o caminho e a versão do HTTP.
        """
        return self.enviado.decode().split("\r\n")[0]

    @property
    def cabecalhos(self) -> dict[str, str]:
        """
        Dá os cabeçalhos do pedido.

        Returns:
            dict[str, str]: O valor de cada cabeçalho, com o nome em minúsculas.
        """
        linhas = self.enviado.decode().split("\r\n\r\n")[0].split("\r\n")[1:]
        pares = (linha.split(": ", 1) for linha in linhas)
        return {nome.lower(): valor for nome, valor in pares}


class Servidor:
    """
    Responde às conexões na ordem do roteiro e anota os pedidos.

    Attributes:
        pedidos (list[Pedido]): Os pedidos que chegaram, na ordem.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Toma o lugar da conexão, com e sem TLS. Sem roteiro, qualquer pedido falha o teste.

        Args:
            monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.
        """
        self.pedidos: list[Pedido] = []
        self._roteiro: Iterator[Conexao] = iter(())

        def conectar(conexao: http.client.HTTPConnection) -> None:
            """Toma o lugar do ``connect`` e cumpre a próxima conexão do roteiro."""
            tls = isinstance(conexao, http.client.HTTPSConnection)
            pedido = Pedido(conexao.host, conexao.port, conexao.timeout, tls)
            self.pedidos.append(pedido)
            passos = next(self._roteiro, None)
            if passos is None:
                pytest.fail("o servidor falso recebeu um pedido fora do roteiro")
            if isinstance(passos, Exception):
                raise passos
            conexao.sock = _Socket(pedido, _Leitura(passos, pedido.lidos))

        monkeypatch.setattr(http.client.HTTPConnection, "connect", conectar)
        monkeypatch.setattr(http.client.HTTPSConnection, "connect", conectar)

    def roteirizar(self, *conexoes: Conexao | bytes) -> None:
        """
        Diz o que acontece em cada conexão.

        Args:
            *conexoes (Conexao | bytes): Uma por conexão; bytes são a resposta de uma vez só.
        """
        self._roteiro = iter([[c] if isinstance(c, bytes) else c for c in conexoes])

    def repetir(self, conexao: Conexao | bytes) -> None:
        """
        Faz o mesmo em toda conexão.

        Args:
            conexao (Conexao | bytes): O que acontece em cada uma.
        """
        self._roteiro = itertools.repeat([conexao] if isinstance(conexao, bytes) else conexao)


# ---------------------------------------------------------------------------
# Relógio
# ---------------------------------------------------------------------------


class Relogio:
    """
    Um relógio que só anda quando alguém espera ou quando o teste manda.

    Attributes:
        esperas (list[float]): Os segundos de cada espera pedida.
    """

    def __init__(self) -> None:
        """Começa num instante qualquer, que não é zero."""
        self.esperas: list[float] = []
        self._instante = 1_000.0

    def __call__(self) -> float:
        """
        Dá o instante atual.

        Returns:
            float: Os segundos do relógio.
        """
        return self._instante

    def esperar(self, segundos: float) -> None:
        """
        Anota a espera e anda.

        Args:
            segundos (float): Os segundos pedidos.
        """
        self.esperas.append(segundos)
        self.andar(segundos)

    def andar(self, segundos: float) -> None:
        """
        Faz o tempo passar.

        Args:
            segundos (float): Quanto.
        """
        self._instante += segundos
