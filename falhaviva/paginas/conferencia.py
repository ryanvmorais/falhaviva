"""
Conferência do site montado, antes de qualquer gravação.

Cada página é lida de novo, como o navegador a leria, e a primeira que não passa derruba a geração.
A mensagem diz a página e a regra, e nunca repete um valor dela, que pode ter vindo de uma fonte.
"""

import gzip
import posixpath
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
from types import MappingProxyType
from typing import NoReturn, override

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas.enderecos import MAPA_DO_SITE, Pagina, caminho, endereco
from falhaviva.paginas.idiomas import ETIQUETAS, Idioma
from falhaviva.paginas.politica import PROPRIO, diretivas

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_POR_ETIQUETA: Mapping[str, Idioma] = MappingProxyType({e: i for i, e in ETIQUETAS.items()})

# A alternativa para quem não lê nenhum dos idiomas.
_IDIOMA_PADRAO = "x-default"

# O que a política não permite em nenhuma página, ou o que mudaria o efeito dela. As animações do
# SVG trocam o valor de outro atributo, como o destino de um link, sem que ele apareça na marca. O
# `animateTransform` e o `animateMotion` só mexem na transformação e na posição.
_MARCAS_RECUSADAS = frozenset(
    {"style", "base", "form", "iframe", "object", "embed", "set", "animate"}
)

# Além dos de evento. O `ping` e o `referrerpolicy` contariam a outro site de onde a pessoa veio.
_ATRIBUTOS_RECUSADOS = frozenset({"style", "srcdoc", "http-equiv", "ping", "referrerpolicy"})

# O leitor e o navegador leem o conteúdo destas de jeitos diferentes: o leitor, como texto, e o
# navegador, dentro de um SVG ou de um MathML, como marcação; no `<noscript>`, o contrário. O que o
# navegador montasse ali não seria conferido.
_LIDAS_DE_OUTRO_JEITO = frozenset(
    {"textarea", "xmp", "noembed", "noframes", "plaintext", "noscript"}
)

# As marcas do `<head>` das páginas. Qualquer outra o navegador põe no corpo e fecha o `<head>`, e
# um `<title>` dali em diante o leitor leria como texto.
_DO_HEAD = frozenset({"meta", "link", "title", "script"})

# O navegador junta uma segunda destas à primeira, e o leitor ficaria com o que a segunda diz.
_UMA_POR_PAGINA = frozenset({"html", "head", "body"})

# A ligação para outro site abre outra aba, para a pessoa não sair do FalhaViva, e só com o
# `noopener`, que tira da página aberta o acesso à janela de origem. As do próprio site abrem na
# mesma aba.
# Ligação para outro site só em `https`: a conferência das ligações recusa o resto.
_DE_FORA = "https://"
_OUTRA_ABA = "_blank"
_SEM_ACESSO_A_ORIGEM = "noopener"
_PREFIXO_DE_EVENTO = "on"

# Os atributos que levam um endereço, e as marcas em que são aceitos. Numa marca que não está aqui,
# o navegador buscaria um recurso que ninguém conferiu.
_ATRIBUTOS_DE_ENDERECO = frozenset(
    {
        *("href", "xlink:href", "src", "srcset", "imagesrcset", "data", "poster", "background"),
        *("action", "formaction", "manifest"),
    }
)
_ENDERECOS_ACEITOS = frozenset({("a", "href"), ("link", "href"), ("script", "src"), ("img", "src")})

# A diretiva da política que vale para cada recurso. O da `<link>` depende do `rel`, e o do
# `preload`, também do `as`.
_DIRETIVA_DA_MARCA = MappingProxyType({"script": "script-src", "img": "img-src"})
_DIRETIVA_DO_LINK = MappingProxyType(
    {("stylesheet", ""): "style-src", ("icon", ""): "img-src", ("preload", "font"): "font-src"}
)
# As relações que só apontam para uma página ou para o RSS, sem carregar nada.
_LINKS_SEM_RECURSO = frozenset({"canonical", "alternate"})

_TITULO_DE_SECAO = re.compile(r"h([1-6])")

# O que a mensagem não repete do nome de uma marca ou de um atributo.
_FORA_DE_UM_NOME = re.compile(r"[^a-z0-9:-]")

_ENDERECO_NO_CSS = re.compile(r"""url\(\s*["']?([^"')]*)["']?\s*\)""", re.IGNORECASE)
_INICIO_DE_ENDERECO_NO_CSS = "url("
_IMPORT_NO_CSS = "@import"

# A única forma em que um script carrega outro. O nome é relativo, e o vizinho está na mesma pasta.
_MODULO_NO_SCRIPT = re.compile(r'^import \{[^{}"]*\} from "\./([a-z]+\.js)";', re.MULTILINE)
_INICIO_DE_MODULO = re.compile(r"\bimport\b|\bfrom\s*[\"'`]")
# As duas palavras que cada um tem no texto.
_PALAVRAS_POR_MODULO = 2

_NO_MAPA = re.compile(r"<loc>([^<]*)</loc>")

# Já são comprimidas: comprimi-las de novo não muda o que viaja pela rede.
_EXTENSAO_DE_FONTE = ".woff2"

# O que a primeira visita transfere, no máximo (RNF-05). Só a página da falha tem o limite menor.
_MAXIMO = 200 * 1024
_MAXIMO_DA_FALHA = 150 * 1024


# ---------------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Conferencia:
    """
    O que a conferência mediu de um site que passou.

    Attributes:
        paginas (Mapping[Idioma, int]): Quantas páginas há em cada idioma gerado.
        mais_pesada (str): O caminho da página mais pesada.
        peso (int): O peso dela, em bytes, com os arquivos que carrega.
    """

    paginas: Mapping[Idioma, int]
    mais_pesada: str
    peso: int


def _falhar(onde: str, mensagem: str) -> NoReturn:
    """
    Derruba a geração.

    Args:
        onde (str): O caminho da página ou do arquivo.
        mensagem (str): A regra que não passou.

    Raises:
        ErroDeColeta: Sempre.
    """
    raise ErroDeColeta(Etapa.CONFERENCIA, f"{onde}: {mensagem}")


def _nome(lido: str) -> str:
    """
    Escreve um nome lido da página numa mensagem.

    Args:
        lido (str): O nome da marca ou do atributo.

    Returns:
        str: O nome, com ``?`` no lugar do que o terminal ou o log leria como comando.
    """
    return _FORA_DE_UM_NOME.sub("?", lido)


# ---------------------------------------------------------------------------
# Leitura de uma página
# ---------------------------------------------------------------------------


class _Leitor(HTMLParser):
    """
    Lê uma página e recusa, já na leitura, o que nenhuma pode ter.

    Attributes:
        caminho (str): O caminho da página.
        etiqueta (str): O idioma dela, como está no ``<html>``.
        titulo (str): O título.
        descricao (str): A descrição.
        remetente (str): O que a página diz do endereço de origem.
        indexar (bool): Se os buscadores podem guardá-la.
        canonicos (list[str]): Os endereços canônicos.
        alternativas (list[tuple[str, str]]): A etiqueta e o endereço de cada alternativa de idioma.
        ids (Counter[str]): Quantas vezes cada ``id`` aparece.
        ligacoes (list[str]): Os endereços das ligações.
        recursos (dict[str, None]): Os caminhos dos arquivos que ela carrega, sem repetir.
        no_main (list[int]): Os níveis dos títulos de dentro do ``<main>``.
        fora_do_main (list[int]): Os dos demais.
        mains (int): Quantos ``<main>`` há.
    """

    def __init__(self, caminho: str) -> None:
        """
        Começa sem nada lido.

        Args:
            caminho (str): O caminho da página.
        """
        super().__init__()
        self.caminho = caminho
        self.etiqueta = ""
        self.titulo = ""
        self.descricao = ""
        self.remetente = ""
        self.indexar = True
        self.canonicos: list[str] = []
        self.alternativas: list[tuple[str, str]] = []
        self.previas: list[str] = []
        self.ids: Counter[str] = Counter()
        self.ligacoes: list[str] = []
        self.recursos: dict[str, None] = {}
        self.no_main: list[int] = []
        self.fora_do_main: list[int] = []
        self.mains = 0
        # A última marca aberta, se nenhuma fechou depois, as que só podem aparecer uma vez e se o
        # <head> e o <main> estão abertos.
        self._lendo = ""
        self._unicas: set[str] = set()
        self._dentro_do_head = False
        self._dentro_do_main = False

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        atributos = {nome: valor or "" for nome, valor in attrs}
        if tag in _LIDAS_DE_OUTRO_JEITO:
            _falhar(self.caminho, f"tem <{tag}>, que o leitor não lê como o navegador")
        self._conferir_marca(tag, [nome for nome, _ in attrs])
        if tag in _UMA_POR_PAGINA:
            if tag in self._unicas:
                _falhar(self.caminho, f"tem mais de um <{tag}>")
            self._unicas.add(tag)
        if tag not in _DO_HEAD:
            self._dentro_do_head = tag == "head"
        if tag == "title" and not self._dentro_do_head:
            _falhar(self.caminho, "tem <title> fora do <head>")
        if "id" in atributos:
            self.ids[atributos["id"]] += 1
        if titulo := _TITULO_DE_SECAO.fullmatch(tag):
            niveis = self.no_main if self._dentro_do_main else self.fora_do_main
            niveis.append(int(titulo[1]))
        match tag:
            case "html":
                self.etiqueta = atributos.get("lang", "")
            case "main":
                self.mains += 1
                self._dentro_do_main = True
            case "meta":
                self._ler_meta(atributos)
            case "link":
                self._ler_link(atributos)
            case "a":
                self._conferir_aba(atributos)
                if "href" in atributos:
                    self.ligacoes.append(atributos["href"])
            case "script" | "img":
                self._carregar(tag, atributos.get("src", ""), _DIRETIVA_DA_MARCA[tag])
        self._lendo = tag

    @override
    def handle_endtag(self, tag: str) -> None:
        self._lendo = ""
        if tag == "main":
            self._dentro_do_main = False

    @override
    def unknown_decl(self, data: str) -> None:
        # Só a seção `<![CDATA[` chega aqui; o resto do `<![` o leitor lê como o navegador.
        _falhar(self.caminho, "tem uma seção <![CDATA[, que o leitor não lê como o navegador")

    @override
    def handle_data(self, data: str) -> None:
        if self._lendo == "script":
            _falhar(self.caminho, "tem script escrito na página")
        if self._lendo == "title":
            self.titulo += data

    def _conferir_marca(self, marca: str, nomes: list[str]) -> None:
        """
        Confere uma marca e os nomes dos atributos dela.

        Args:
            marca (str): A marca.
            nomes (list[str]): Os nomes dos atributos, na ordem.

        Raises:
            ErroDeColeta: Se a política não permitir a marca ou um atributo.
        """
        if marca in _MARCAS_RECUSADAS:
            _falhar(self.caminho, f"tem <{marca}>, que a política não permite")
        # O navegador fica com o primeiro e a leitura, com o último.
        if len(set(nomes)) < len(nomes):
            _falhar(self.caminho, f"tem um atributo repetido em <{_nome(marca)}>")
        for nome in nomes:
            if (
                nome in _ATRIBUTOS_RECUSADOS
                or nome.startswith(_PREFIXO_DE_EVENTO)
                or (nome in _ATRIBUTOS_DE_ENDERECO and (marca, nome) not in _ENDERECOS_ACEITOS)
            ):
                _falhar(
                    self.caminho,
                    f"tem {_nome(nome)} em <{_nome(marca)}>, que a política não permite",
                )

    def _conferir_aba(self, atributos: Mapping[str, str]) -> None:
        """
        Confere em que aba uma ligação abre.

        Args:
            atributos (Mapping[str, str]): Os atributos da ``<a>``.

        Raises:
            ErroDeColeta: Se uma ligação para outro site não abrir outra aba com o ``noopener``, ou
                se uma do próprio site tiver ``target``.
        """
        if atributos.get("href", "").startswith(_DE_FORA):
            if (
                atributos.get("target") != _OUTRA_ABA
                or _SEM_ACESSO_A_ORIGEM not in atributos.get("rel", "").split()
            ):
                _falhar(
                    self.caminho,
                    "tem uma ligação para outro site que não abre outra aba com noopener",
                )
        elif "target" in atributos:
            _falhar(self.caminho, "tem target numa ligação do próprio site")

    def _ler_meta(self, atributos: Mapping[str, str]) -> None:
        """
        Lê o que uma ``<meta>`` diz.

        Args:
            atributos (Mapping[str, str]): Os atributos.
        """
        conteudo = atributos.get("content", "")
        if atributos.get("property") == "og:image":
            self.previas.append(conteudo)
        match atributos.get("name"):
            case "description":
                self.descricao = conteudo
            case "referrer":
                self.remetente = conteudo
            case "robots":
                self.indexar = "noindex" not in conteudo

    def _ler_link(self, atributos: Mapping[str, str]) -> None:
        """
        Lê o que uma ``<link>`` aponta ou carrega.

        Args:
            atributos (Mapping[str, str]): Os atributos.

        Raises:
            ErroDeColeta: Se a relação não for uma das que as páginas usam, ou se a política não
                permitir o recurso.
        """
        relacao, destino = atributos.get("rel", ""), atributos.get("href", "")
        if relacao not in _LINKS_SEM_RECURSO:
            diretiva = _DIRETIVA_DO_LINK.get((relacao, atributos.get("as", "")))
            if diretiva is None:
                _falhar(self.caminho, "tem uma <link> de relação desconhecida")
            self._carregar("link", destino, diretiva)
        elif relacao == "canonical":
            self.canonicos.append(destino)
        elif "hreflang" in atributos:
            self.alternativas.append((atributos["hreflang"], destino))
        else:
            self.ligacoes.append(destino)

    def _carregar(self, marca: str, destino: str, diretiva: str) -> None:
        """
        Anota um arquivo que a página carrega.

        A medição abre a política para os hosts do Google, mas quem busca lá é o script, depois do
        aceite. Escrito na página, o recurso tem de ser do próprio site, com ou sem medição.

        Args:
            marca (str): A marca que o carrega.
            destino (str): O endereço dele.
            diretiva (str): A diretiva da política que vale para ele.

        Raises:
            ErroDeColeta: Se ele for de fora, ou se a política não permitir os do próprio site.
        """
        do_site = destino.startswith("/") and not destino.startswith("//")
        if not do_site or PROPRIO not in diretivas(medicao=False)[diretiva]:
            _falhar(self.caminho, f"tem um recurso em <{marca}>, que a política não permite")
        self.recursos[destino] = None


def eh_pagina(do_site: str) -> bool:
    """
    Diz se um caminho do site é de uma página.

    Args:
        do_site (str): O caminho, a partir da raiz do site.

    Returns:
        bool: ``True`` para uma página; ``False`` para o RSS, o mapa e os arquivos carregados.
    """
    return do_site.endswith(("/", ".html"))


def _ler(do_site: str, corpo: bytes) -> _Leitor:
    """
    Lê uma página.

    Args:
        do_site (str): O caminho dela.
        corpo (bytes): O conteúdo.

    Returns:
        _Leitor: O que foi lido.

    Raises:
        ErroDeColeta: Se ela tiver o que nenhuma página pode ter.
    """
    leitor = _Leitor(do_site)
    leitor.feed(corpo.decode())
    leitor.close()
    return leitor


# ---------------------------------------------------------------------------
# Regras de uma página
# ---------------------------------------------------------------------------


def _pula_nivel(niveis: Iterable[int], anterior: int) -> bool:
    """
    Diz se uma sequência de títulos desce mais de um nível de uma vez.

    Args:
        niveis (Iterable[int]): Os níveis, na ordem da página.
        anterior (int): O nível de onde ela parte.

    Returns:
        bool: Se algum título pula.
    """
    for nivel in niveis:
        if nivel > anterior + 1:
            return True
        anterior = nivel
    return False


def _conferir_estrutura(pagina: _Leitor) -> None:
    """
    Confere os títulos, o ``<main>`` e os ``id`` de uma página.

    Args:
        pagina (_Leitor): A página.

    Raises:
        ErroDeColeta: Se uma regra não passar.
    """
    if pagina.mains != 1:
        _falhar(pagina.caminho, "não tem um <main> só")
    if [*pagina.no_main, *pagina.fora_do_main].count(1) != 1:
        _falhar(pagina.caminho, "não tem um <h1> só")
    # Dentro do <main>, o primeiro é o h1. O banner vem antes dele na página, e o título dele é um
    # h2: fora do <main>, a sequência parte do h1.
    if _pula_nivel(pagina.no_main, 0) or _pula_nivel(pagina.fora_do_main, 1):
        _falhar(pagina.caminho, "tem um título que pula nível")
    if any(vezes > 1 for vezes in pagina.ids.values()):
        _falhar(pagina.caminho, "tem um id repetido")


def _conferir_busca(pagina: _Leitor, do_erro: bool) -> None:
    """
    Confere o que uma página diz aos buscadores e o que ela conta a outros sites.

    Args:
        pagina (_Leitor): A página.
        do_erro (bool): Se é a de erro, a única que não é indexada.

    Raises:
        ErroDeColeta: Se uma regra não passar.
    """
    if not pagina.titulo.strip():
        _falhar(pagina.caminho, "não tem título")
    if not pagina.descricao.strip():
        _falhar(pagina.caminho, "não tem descrição")
    if pagina.remetente != "no-referrer":
        _falhar(pagina.caminho, "envia o endereço de origem")
    if pagina.indexar is do_erro:
        _falhar(pagina.caminho, "só a página de erro pede para não ser indexada")
    if pagina.canonicos != ([] if do_erro else [endereco(pagina.caminho)]):
        _falhar(pagina.caminho, "o endereço canônico não é o dela")


def _conferir_previa(pagina: _Leitor, do_erro: bool, site: Mapping[str, bytes]) -> None:
    """
    Confere a imagem que aparece quando alguém compartilha o endereço de uma página.

    A página não a carrega, e por isso a conferência dos recursos não a vê.

    Args:
        pagina (_Leitor): A página.
        do_erro (bool): Se é a de erro, a única sem imagem.
        site (Mapping[str, bytes]): O site inteiro.

    Raises:
        ErroDeColeta: Se faltar ou sobrar uma imagem, ou se ela não for um arquivo do site.
    """
    if len(pagina.previas) != (0 if do_erro else 1):
        _falhar(pagina.caminho, "não tem o número certo de imagens na prévia")
    raiz = endereco("/")
    for previa in pagina.previas:
        if not previa.startswith(raiz) or f"/{previa.removeprefix(raiz)}" not in site:
            _falhar(pagina.caminho, "a imagem da prévia não é um arquivo do site")


def _conferir_ligacoes(
    pagina: _Leitor, paginas: Mapping[str, _Leitor], site: Mapping[str, bytes]
) -> None:
    """
    Confere que cada ligação e cada recurso de uma página existem.

    Args:
        pagina (_Leitor): A página.
        paginas (Mapping[str, _Leitor]): Todas as páginas, por caminho.
        site (Mapping[str, bytes]): O site inteiro.

    Raises:
        ErroDeColeta: Se uma ligação não existir ou não for ``https``, ou se faltar um recurso.
    """
    for ligacao in pagina.ligacoes:
        # O endereço de fora já foi conferido na leitura do modelo; aqui, basta não ser outra coisa.
        if ligacao.startswith("https://"):
            continue
        do_site, cerquilha, ancora = ligacao.partition("#")
        do_site = do_site or pagina.caminho
        if do_site not in site:
            _falhar(pagina.caminho, "tem uma ligação que não existe")
        if cerquilha and (do_site not in paginas or ancora not in paginas[do_site].ids):
            _falhar(pagina.caminho, "tem uma ligação para uma âncora que não existe")
    if any(recurso not in site for recurso in pagina.recursos):
        _falhar(pagina.caminho, "carrega um arquivo que não existe")


# ---------------------------------------------------------------------------
# Regras do conjunto
# ---------------------------------------------------------------------------


def _conferir_idiomas(paginas: Mapping[str, _Leitor]) -> Mapping[Idioma, int]:
    """
    Confere o idioma, os títulos e as alternativas de todas as páginas.

    Args:
        paginas (Mapping[str, _Leitor]): As páginas, por caminho.

    Returns:
        Mapping[Idioma, int]: Quantas há em cada idioma, na ordem dos idiomas.

    Raises:
        ErroDeColeta: Se uma regra não passar.
    """
    titulos: set[tuple[str, str]] = set()
    for pagina in paginas.values():
        if pagina.etiqueta not in _POR_ETIQUETA:
            _falhar(pagina.caminho, "não diz o idioma")
        if (pagina.etiqueta, pagina.titulo) in titulos:
            _falhar(pagina.caminho, "tem o título de outra página do mesmo idioma")
        titulos.add((pagina.etiqueta, pagina.titulo))

    por_etiqueta = Counter(pagina.etiqueta for pagina in paginas.values())
    por_endereco = {endereco(pagina.caminho): pagina for pagina in paginas.values()}
    for pagina in paginas.values():
        # Um idioma só, ou a página de erro: não há outra versão a apontar.
        sem_alternativa = len(por_etiqueta) == 1 or not pagina.indexar
        esperadas = [] if sem_alternativa else sorted([*por_etiqueta, _IDIOMA_PADRAO])
        if sorted(etiqueta for etiqueta, _ in pagina.alternativas) != esperadas:
            _falhar(pagina.caminho, "não tem uma alternativa por idioma")
        if sem_alternativa:
            continue
        destinos = dict(pagina.alternativas)
        if (
            destinos[pagina.etiqueta] != endereco(pagina.caminho)
            or destinos[_IDIOMA_PADRAO] != destinos.get(ETIQUETAS[Idioma.PT])
            # A outra aponta para as mesmas, e portanto de volta.
            or any(
                destino not in por_endereco or dict(por_endereco[destino].alternativas) != destinos
                for destino in destinos.values()
            )
        ):
            _falhar(pagina.caminho, "tem uma alternativa de idioma que não volta")
    return MappingProxyType(
        {
            idioma: por_etiqueta[etiqueta]
            for idioma, etiqueta in ETIQUETAS.items()
            if etiqueta in por_etiqueta
        }
    )


def _conferir_mapa(paginas: Mapping[str, _Leitor], mapa: bytes) -> None:
    """
    Confere que o mapa do site lista todas as páginas, menos as de erro, e mais nenhuma.

    Args:
        paginas (Mapping[str, _Leitor]): As páginas, por caminho.
        mapa (bytes): O mapa.

    Raises:
        ErroDeColeta: Se faltar, sobrar ou se repetir uma página.
    """
    listadas = sorted(_NO_MAPA.findall(mapa.decode()))
    if listadas != sorted(endereco(p.caminho) for p in paginas.values() if p.indexar):
        _falhar(MAPA_DO_SITE, "não lista as páginas do site, uma vez cada")


def _conferir_estilos(site: Mapping[str, bytes]) -> Mapping[str, tuple[str, ...]]:
    """
    Confere o que as folhas de estilo carregam.

    Args:
        site (Mapping[str, bytes]): O site inteiro.

    Returns:
        Mapping[str, tuple[str, ...]]: Os caminhos dos arquivos que cada folha carrega.

    Raises:
        ErroDeColeta: Se uma importar outra, ou se carregar o que não é um arquivo do site.
    """
    carregados: dict[str, tuple[str, ...]] = {}
    for folha, corpo in site.items():
        if not folha.endswith(".css"):
            continue
        texto = corpo.decode()
        enderecos = _ENDERECO_NO_CSS.findall(texto)
        # Um endereço numa forma que a leitura não conhece passaria sem ser visto.
        if len(enderecos) != texto.lower().count(_INICIO_DE_ENDERECO_NO_CSS):
            _falhar(folha, "tem um endereço fora da forma")
        if _IMPORT_NO_CSS in texto.lower():
            _falhar(folha, "importa outra folha")
        # O endereço na folha é relativo a ela. Um de fora ou um `data:` não dá em nenhum arquivo.
        carregados[folha] = tuple(
            posixpath.normpath(posixpath.join(posixpath.dirname(folha), relativo))
            for relativo in enderecos
        )
        if any(arquivo not in site for arquivo in carregados[folha]):
            _falhar(folha, "carrega o que não é um arquivo do site")
    return carregados


def _conferir_scripts(site: Mapping[str, bytes]) -> Mapping[str, tuple[str, ...]]:
    """
    Confere os módulos que os scripts carregam.

    Args:
        site (Mapping[str, bytes]): O site inteiro.

    Returns:
        Mapping[str, tuple[str, ...]]: Os caminhos dos módulos que cada script carrega.

    Raises:
        ErroDeColeta: Se um módulo não existir, ou se for carregado em outra forma.
    """
    carregados: dict[str, tuple[str, ...]] = {}
    for script, corpo in site.items():
        if not script.endswith(".js"):
            continue
        texto = corpo.decode()
        nomes = _MODULO_NO_SCRIPT.findall(texto)
        # Um módulo numa forma que a leitura não conhece passaria sem ser visto.
        if len(nomes) * _PALAVRAS_POR_MODULO != len(_INICIO_DE_MODULO.findall(texto)):
            _falhar(script, "carrega um módulo fora da forma")
        carregados[script] = tuple(posixpath.join(posixpath.dirname(script), x) for x in nomes)
        if any(modulo not in site for modulo in carregados[script]):
            _falhar(script, "carrega um módulo que não existe")
    return carregados


# ---------------------------------------------------------------------------
# Peso
# ---------------------------------------------------------------------------


def _com_o_que_carregam(
    recursos: Iterable[str], carregados: Mapping[str, tuple[str, ...]]
) -> set[str]:
    """
    Junta aos recursos de uma página o que eles carregam, e o que isso carrega.

    Args:
        recursos (Iterable[str]): Os caminhos dos recursos.
        carregados (Mapping[str, tuple[str, ...]]): O que cada folha e cada script carrega.

    Returns:
        set[str]: Os caminhos, uma vez cada.
    """
    juntos: set[str] = set()
    a_ver = list(recursos)
    while a_ver:
        recurso = a_ver.pop()
        if recurso not in juntos:
            juntos.add(recurso)
            a_ver += carregados.get(recurso, ())
    return juntos


def _tamanho(do_site: str, corpo: bytes) -> int:
    """
    Mede o que um arquivo ocupa na rede.

    Args:
        do_site (str): O caminho dele.
        corpo (bytes): O conteúdo.

    Returns:
        int: Os bytes, comprimidos com gzip; os de uma fonte, como estão.
    """
    return len(corpo) if do_site.endswith(_EXTENSAO_DE_FONTE) else len(gzip.compress(corpo))


def _eh_da_falha(do_site: str) -> bool:
    """
    Diz se uma página é a de uma falha.

    Args:
        do_site (str): O caminho dela.

    Returns:
        bool: ``True`` só para as que ficam dentro da lista completa.
    """
    listas = [caminho(Pagina.LISTA, idioma) for idioma in Idioma]
    return do_site not in listas and do_site.startswith(tuple(listas))


def _conferir_peso(
    paginas: Mapping[str, _Leitor],
    site: Mapping[str, bytes],
    carregados: Mapping[str, tuple[str, ...]],
) -> tuple[str, int]:
    """
    Mede cada página com os arquivos que ela carrega.

    Args:
        paginas (Mapping[str, _Leitor]): As páginas, por caminho.
        site (Mapping[str, bytes]): O site inteiro.
        carregados (Mapping[str, tuple[str, ...]]): O que cada folha e cada script carrega.

    Returns:
        tuple[str, int]: O caminho e o peso da página mais pesada; no empate, da primeira.

    Raises:
        ErroDeColeta: Se uma passar do limite.
    """
    # Uma vez cada: os arquivos carregados são os mesmos em todas as páginas.
    tamanhos = {do_site: _tamanho(do_site, corpo) for do_site, corpo in site.items()}
    pesos: dict[str, int] = {}
    for pagina in paginas.values():
        # Uma fonte pedida na cabeça e na folha viaja uma vez só.
        arquivos_da_pagina = {pagina.caminho, *_com_o_que_carregam(pagina.recursos, carregados)}
        peso = sum(tamanhos[arquivo] for arquivo in arquivos_da_pagina)
        maximo = _MAXIMO_DA_FALHA if _eh_da_falha(pagina.caminho) else _MAXIMO
        if peso > maximo:
            _falhar(pagina.caminho, f"pesa {peso} bytes, e o limite é {maximo}")
        pesos[pagina.caminho] = peso
    mais_pesada = max(pesos, key=lambda do_site: pesos[do_site])
    return mais_pesada, pesos[mais_pesada]


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------


def conferir(site: Mapping[str, bytes]) -> Conferencia:
    """
    Confere um site montado.

    Args:
        site (Mapping[str, bytes]): O conteúdo de cada arquivo, pelo caminho a partir da raiz.

    Returns:
        Conferencia: O que foi medido.

    Raises:
        ErroDeColeta: Se o site não tiver nenhuma página, ou se uma regra não passar.
    """
    paginas = {
        do_site: _ler(do_site, corpo) for do_site, corpo in site.items() if eh_pagina(do_site)
    }
    if not paginas:
        raise ErroDeColeta(Etapa.CONFERENCIA, "o site não tem nenhuma página")
    carregados = {**_conferir_estilos(site), **_conferir_scripts(site)}
    de_erro = {caminho(Pagina.ERRO, idioma) for idioma in Idioma}
    for pagina in paginas.values():
        _conferir_estrutura(pagina)
        _conferir_busca(pagina, pagina.caminho in de_erro)
        _conferir_previa(pagina, pagina.caminho in de_erro, site)
        _conferir_ligacoes(pagina, paginas, site)
    por_idioma = _conferir_idiomas(paginas)
    _conferir_mapa(paginas, site.get(MAPA_DO_SITE, b""))
    mais_pesada, peso = _conferir_peso(paginas, site, carregados)
    return Conferencia(por_idioma, mais_pesada, peso)
