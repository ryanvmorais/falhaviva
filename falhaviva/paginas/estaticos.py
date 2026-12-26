"""
Os arquivos que as páginas carregam: estilo, scripts, ícone e fontes, com a licença delas.

E as imagens da prévia de um link, que nenhuma página carrega: quem as busca é o serviço que
mostra a prévia.

Todos ficam numa pasta cujo nome muda quando o conteúdo de qualquer um muda. Um endereço nunca passa
a servir outra coisa, e o navegador pode guardá-lo por muito tempo.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas.idiomas import Idioma

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A pasta tem o nome deste módulo e não tem __init__.py: o import acha o módulo primeiro.
PASTA = Path(__file__).with_name("estaticos")

# Onde a pasta da impressão fica no site.
RAIZ = "/estaticos/"

ESTILO = "estilo.css"
PREPARO = "preparo.js"
PAINEL = "painel.js"
MEDICAO = "medicao.js"
MENU = "menu.js"
ICONE = "icone.svg"
# Uma por idioma: a imagem tem texto.
IMAGENS_DA_PREVIA: Mapping[Idioma, str] = MappingProxyType(
    {Idioma.PT: "previa-pt.png", Idioma.EN: "previa-en.png"}
)
# As medidas dos dois arquivos, que vão às marcas da prévia.
LARGURA_DA_PREVIA = 1280
ALTURA_DA_PREVIA = 640
FONTE_DO_TEXTO = "fontes/archivo.woff2"
FONTE_DO_CODIGO = "fontes/spline-sans-mono.woff2"

# Só o que vai ao ar, escrito um a um: um arquivo esquecido na pasta não é publicado.
ARQUIVOS = (
    ESTILO,
    PREPARO,
    "escolha.js",
    PAINEL,
    "consentimento.js",
    MEDICAO,
    MENU,
    ICONE,
    *IMAGENS_DA_PREVIA.values(),
    FONTE_DO_TEXTO,
    FONTE_DO_CODIGO,
    "fontes/OFL.txt",
)

# 64 bits: só precisa diferir da impressão de uma versão anterior do próprio site.
_TAMANHO_DA_IMPRESSAO = 16


# ---------------------------------------------------------------------------
# Estáticos
# ---------------------------------------------------------------------------


def _impressao(arquivos: Mapping[str, bytes]) -> str:
    """
    Calcula a impressão de um conjunto de arquivos.

    Args:
        arquivos (Mapping[str, bytes]): O conteúdo de cada um, por nome.

    Returns:
        str: A impressão, que não depende da ordem deles.
    """
    soma = hashlib.sha256()
    for nome in sorted(arquivos):
        # O hash de cada um tem tamanho fixo: o fim de um arquivo não se junta ao começo do outro.
        soma.update(hashlib.sha256(arquivos[nome]).digest())
    return soma.hexdigest()[:_TAMANHO_DA_IMPRESSAO]


@dataclass(frozen=True, slots=True)
class Estaticos:
    """
    Os arquivos, e onde cada um fica no site.

    Attributes:
        arquivos (Mapping[str, bytes]): O conteúdo de cada um, pelo nome dentro da pasta.
        impressao (str): A impressão do conjunto.
    """

    arquivos: Mapping[str, bytes]
    impressao: str

    def caminho(self, nome: str) -> str:
        """
        Dá o caminho de um arquivo no site.

        Args:
            nome (str): O nome, um dos de ``ARQUIVOS``.

        Returns:
            str: O caminho, a partir da raiz do site.

        Raises:
            KeyError: Se não houver esse arquivo.
        """
        if nome not in self.arquivos:
            raise KeyError(nome)
        return f"{RAIZ}{self.impressao}/{nome}"


def carregar_estaticos(pasta: Path = PASTA) -> Estaticos:
    """
    Lê os arquivos.

    Args:
        pasta (Path, optional): A pasta deles. Padrão: a do pacote.

    Returns:
        Estaticos: Os arquivos, com a impressão.

    Raises:
        ErroDeColeta: Se um arquivo não puder ser lido.
    """
    arquivos: dict[str, bytes] = {}
    for nome in ARQUIVOS:
        try:
            arquivos[nome] = (pasta / nome).read_bytes()
        except OSError:
            # Sem encadear: a exceção original traz o caminho da máquina.
            raise ErroDeColeta(Etapa.ESTATICOS, f"{nome}: não pode ser lido") from None
    return Estaticos(MappingProxyType(arquivos), _impressao(arquivos))
