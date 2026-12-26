"""
Textos da interface, lidos e conferidos, e os idiomas que um modelo permite gerar.

As chaves são declaradas aqui, e o arquivo tem de trazer exatamente elas, nos dois idiomas e com os
mesmos campos: um texto que falta é erro de leitura, e nunca um espaço em branco na página.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Literal, get_args

from falhaviva.campos import Leitor
from falhaviva.erros import Etapa
from falhaviva.modelo import Modelo
from falhaviva.paginas.idiomas import Idioma
from falhaviva.textos import (
    PASTA,
    TextosDoVerbete,
    Verbete,
    abrir,
    conferir_chaves,
    ler_texto,
    ler_toml,
)

# ---------------------------------------------------------------------------
# Chaves
# ---------------------------------------------------------------------------

# O mypy confere cada chamada contra estas listas, e a leitura confere o arquivo contra elas.
type Chave = Literal[
    "tecnologia.php",
    "tecnologia.java",
    "tecnologia.python",
    "tecnologia.js",
    "tecnologia.dotnet",
    "tecnologia.ci",
    "tecnologia.linux",
    "tecnologia.dados",
    "tecnologia.outras",
    "ecossistema.outro",
    "acao.atualizar.versao",
    "acao.atualizar.faixas",
    "acao.conter",
    "acao.sem-correcao.pacote",
    "acao.sem-correcao.pacotes",
    "acao.aviso",
    "acao-curta.atualizar",
    "acao-curta.conter",
    "acao-curta.sem-correcao",
    "acao-curta.aviso",
    "apoio.sem-correcao.pacote",
    "apoio.sem-correcao.pacotes",
    "apoio.aviso",
    "passo.remover",
    "passo.trocar",
    "passo.atualizar",
    "passo.voltar",
    "aviso.abrir",
    "versao.sem-correcao",
    "registro.nome",
    "registro.sem-dados",
    "semana.titulo",
    "semana.vazia",
    "semana.vazia-nas-marcadas",
    "inicio.titulo",
    "inicio.descricao",
    "inicio.chamada",
    "inicio.entraram.nenhuma",
    "inicio.atingem.nenhuma",
    "inicio.unica.atinge",
    "inicio.unica.nao-atinge",
    "inicio.marque",
    "inicio.limpar",
    "inicio.conferido",
    "inicio.coluna",
    "inicio.nota",
    "inicio.guardada",
    "inicio.lista",
    "resposta.todas.nenhuma",
    "resposta.marcadas.nenhuma",
    "resposta.marque",
    "item.entrou",
    "item.tipo",
    "anteriores.uma",
    "anteriores.varias",
    "falha.titulo",
    "falha.descricao",
    "falha.entrada",
    "falha.ransomware",
    "falha.sem-suporte",
    "falha.confira",
    "pacotes.atingidas",
    "pacotes.maliciosas",
    "pacotes.versoes",
    "pacotes.corrigida",
    "pacotes.conferir",
    "pacotes.outro",
    "pacotes.outros",
    "tipo.principal",
    "tipo.tambem",
    "tipo.o-que-e",
    "tipo.o-que-permite",
    "tipo.como-evitar",
    "tipo.glossario",
    "fontes.titulo",
    "fontes.aviso",
    "fontes.nvd",
    "fontes.ghsa",
    "fontes.original",
    "outras.titulo",
    "outras.com-tipo",
    "outras.sem-tipo",
    "lista.titulo",
    "lista.descricao",
    "lista.chamada",
    "lista.abertura.frase",
    "lista.abertura.contagens",
    "lista.mes.inteira",
    "lista.mes.marcadas",
    "lista.mes.curta",
    "lista.atingem.todas",
    "lista.atingem.marcadas",
    "lista.vazia",
    "lista.vazia-nas-marcadas",
    "lista.demais",
    "lista.coluna.produto",
    "lista.coluna.tudo",
    "lista.coluna.fabricante",
    "lista.coluna.entrada",
    "lista.faixa.marcadas",
    "lista.faixa.apoio-das-marcadas",
    "lista.faixa.todas",
    "lista.faixa.apoio-de-todas",
    "lista.faixa.ver-todas",
    "lista.faixa.ver-marcadas",
    "lista.faixa.mudar",
    "glossario.titulo",
    "glossario.descricao",
    "glossario.chamada",
    "glossario.nenhum",
    "glossario.falhas",
    "glossario.cwe",
    "erro.titulo",
    "erro.descricao",
    "erro.sinal",
    "erro.chamada",
    "erro.motivo",
    "erro.quais",
    "erro.semana",
    "erro.kev",
    "menu.principal",
    "menu.rodape",
    "menu.semana",
    "menu.todas",
    "menu.glossario",
    "menu.icone",
    "menu.idioma",
    "parado.desde",
    "parado.motivo",
    "parado.consulte",
    "parado.kev",
    "rodape.sobre.idioma",
    "rodape.sobre.idiomas",
    "rodape.exploradas",
    "rodape.kev",
    "rodape.pacotes",
    "rodape.versao",
    "rodape.conferencia",
    "rodape.projeto",
    "rodape.acompanhe",
    "rodape.outras",
    "rodape.codigo",
    "rodape.newsletter",
    "rodape.tokenometro",
    "rodape.marca",
    "rodape.termos",
    "rodape.vinculo",
    "rodape.licenca",
    "ligacao.nova-aba",
    "previa.imagem",
    "privacidade.politica",
    "privacidade.gerenciar",
    "privacidade.titulo",
    "privacidade.texto",
    "privacidade.saiba",
    "privacidade.recusar",
    "privacidade.aceitar",
    "privacidade.fechar",
]
type ChaveDePlural = Literal[
    "registro.linha",
    "inicio.entraram",
    "inicio.atingem",
    "resposta.todas",
    "resposta.marcadas",
    "resposta.total",
    "glossario.abertura",
    "glossario.quantidade",
]


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------


CHAVES: tuple[str, ...] = get_args(Chave.__value__)
CHAVES_DE_PLURAL: tuple[str, ...] = get_args(ChaveDePlural.__value__)

_ARQUIVO = "interface.toml"

# Teto em caracteres: o maior texto da interface é um parágrafo curto.
_MAXIMO_TEXTO = 400

# As duas formas de um plural, e o campo com a quantidade, que nenhuma delas pode esquecer.
_UM = "um"
_VARIOS = "varios"
_QUANTIDADE = "n"

# O campo com a quantidade, como o script o procura num texto por preencher.
POR_PREENCHER = f"{{{_QUANTIDADE}}}"

# Um campo entre chaves. O que sobra de "{" ou "}" fora dele é erro de digitação.
_CAMPO = re.compile(r"\{([a-z]+)\}")
_CHAVE_SOLTA = re.compile(r"[{}]")

# Os galhos de uma árvore de chaves; a folha é um galho vazio.
type _Arvore = dict[str, _Arvore]

# Com menos palavras, o texto é um rótulo (o nome de uma tecnologia numa coluna estreita), e as duas
# últimas juntas o deixariam sem lugar para quebrar.
_PALAVRAS_DE_UMA_FRASE = 5

# O navegador só muda de linha num espaço comum: trocado pelo que não quebra, o último espaço da
# frase deixa de ser um lugar de quebra, e a última palavra desce junto com a penúltima.
_ANTES_DA_ULTIMA = re.compile(r" (?=\S+\s*\Z)")
_SEM_QUEBRA = "\xa0"


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------


def _campos(texto: str) -> frozenset[str]:
    """
    Dá os campos de um texto.

    Args:
        texto (str): O texto.

    Returns:
        frozenset[str]: Os nomes, sem as chaves em volta.
    """
    return frozenset(_CAMPO.findall(texto))


def sem_palavra_sozinha(texto: str) -> str:
    """
    Junta as duas últimas palavras de uma frase, para a última nunca descer sozinha de linha.

    O ``text-wrap: pretty`` da folha de estilo não mexe em texto de duas linhas, onde a palavra
    sozinha mais aparece. A regra repete a de ``preencher``, em escolha.js, que monta os textos que
    o script troca.

    Args:
        texto (str): O texto, ainda sem escape.

    Returns:
        str: O texto com um espaço que não quebra antes da última palavra; com menos de cinco
            palavras, ou com elas já juntas, como veio.
    """
    if len(texto.split()) < _PALAVRAS_DE_UMA_FRASE:
        return texto
    return _ANTES_DA_ULTIMA.sub(_SEM_QUEBRA, texto, count=1)


@dataclass(frozen=True, slots=True)
class Interface:
    """
    Os textos da interface num idioma.

    Attributes:
        idioma (Idioma): O idioma dos textos.
        textos (Mapping[str, str]): O texto de cada chave, com o plural em ``chave.um`` e
            ``chave.varios``.
    """

    idioma: Idioma
    textos: Mapping[str, str]

    def _preencher(self, chave: str, campos: Mapping[str, str | int]) -> str:
        """
        Preenche os campos de um texto.

        Args:
            chave (str): A chave, já com a forma do plural.
            campos (Mapping[str, str | int]): O valor de cada campo.

        Returns:
            str: O texto. Um valor com ``{…}`` sai como está: só o texto do arquivo tem campos.

        Raises:
            KeyError: Se a chave não existir.
            ValueError: Se os campos dados não forem os do texto.
        """
        texto = self.textos[chave]
        if campos.keys() != _campos(texto):
            raise ValueError(f"{chave}: os campos não são os do texto")
        return _CAMPO.sub(lambda achado: str(campos[achado[1]]), texto)

    def texto(self, chave: Chave, **campos: str | int) -> str:
        """
        Dá o texto de uma chave.

        Args:
            chave (Chave): A chave.
            **campos (str | int): O valor de cada campo do texto.

        Returns:
            str: O texto preenchido, ainda sem escape.

        Raises:
            ValueError: Se os campos dados não forem os do texto.
        """
        return self._preencher(chave, campos)

    def em_volta(self, chave: Chave, campo: str) -> tuple[str, str]:
        """
        Dá o que um texto tem em volta do único campo dele, onde a página põe uma ligação.

        Args:
            chave (Chave): A chave.
            campo (str): O nome do campo.

        Returns:
            tuple[str, str]: O que vem antes e o que vem depois, com os espaços, ainda sem escape.

        Raises:
            ValueError: Se o texto tiver outro campo, ou este mais de uma vez.
        """
        texto = self.textos[chave]
        if _CAMPO.findall(texto) != [campo]:
            raise ValueError(f"{chave}: o campo não é o único do texto")
        antes, _, depois = texto.partition(f"{{{campo}}}")
        return antes, depois

    def plural(self, chave: ChaveDePlural, n: int, **campos: str | int) -> str:
        """
        Dá o texto de uma quantidade.

        Args:
            chave (ChaveDePlural): A chave.
            n (int): A quantidade, que também preenche o campo ``{n}``.
            **campos (str | int): O valor de cada um dos outros campos.

        Returns:
            str: O texto preenchido, ainda sem escape; o singular só com ``n`` igual a 1.

        Raises:
            ValueError: Se os campos dados não forem os do texto.
        """
        forma = _UM if n == 1 else _VARIOS
        return self._preencher(f"{chave}.{forma}", {**campos, _QUANTIDADE: n})

    def formas(self, chave: ChaveDePlural, **campos: str | int) -> tuple[str, str]:
        """
        Dá as duas formas de um plural, com o ``{n}`` por preencher.

        É o que um atributo da página leva para o script, que troca o ``{n}`` pelo número.

        Args:
            chave (ChaveDePlural): A chave.
            **campos (str | int): O valor de cada um dos outros campos.

        Returns:
            tuple[str, str]: O singular e o plural, ainda sem escape.

        Raises:
            ValueError: Se os campos dados não forem os do texto.
        """
        campos = {**campos, _QUANTIDADE: POR_PREENCHER}
        return (
            self._preencher(f"{chave}.{_UM}", campos),
            self._preencher(f"{chave}.{_VARIOS}", campos),
        )


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------


def _montar_arvore(chaves: Iterable[str]) -> _Arvore:
    """
    Dispõe as chaves como as tabelas do arquivo.

    Args:
        chaves (Iterable[str]): As chaves, com pontos.

    Returns:
        _Arvore: As tabelas, uma dentro da outra.
    """
    raiz: _Arvore = {}
    for chave in chaves:
        galho = raiz
        for nome in chave.split("."):
            galho = galho.setdefault(nome, {})
    return raiz


_ARVORE = _montar_arvore(
    [*CHAVES, *(f"{chave}.{forma}" for chave in CHAVES_DE_PLURAL for forma in (_UM, _VARIOS))]
)


def _ler_textos(leitor: Leitor) -> dict[Idioma, str]:
    """
    Lê o texto de uma chave em cada idioma.

    Args:
        leitor (Leitor): O leitor da tabela da chave.

    Returns:
        dict[Idioma, str]: Os textos.

    Raises:
        ErroDeColeta: Se faltar um idioma, sobrar uma chave, um texto não passar na conferência ou
            os campos forem diferentes entre os idiomas.
    """
    conferir_chaves(leitor, frozenset(Idioma))
    textos: dict[Idioma, str] = {}
    for idioma in Idioma:
        texto = ler_texto(leitor, idioma, _MAXIMO_TEXTO)
        if _CHAVE_SOLTA.search(_CAMPO.sub("", texto)):
            leitor.falhar(idioma, "tem { ou } fora de um campo")
        if _campos(texto) != _campos(textos.get(Idioma.PT, texto)):
            leitor.falhar(idioma, f"não tem os mesmos campos de {Idioma.PT}")
        textos[idioma] = texto
    return textos


def _ler_galho(leitor: Leitor, galho: _Arvore, chave: str) -> dict[str, dict[Idioma, str]]:
    """
    Lê as chaves de uma tabela e das que estão dentro dela.

    Args:
        leitor (Leitor): O leitor da tabela.
        galho (_Arvore): As chaves esperadas.
        chave (str): A chave da tabela; vazia na raiz.

    Returns:
        dict[str, dict[Idioma, str]]: Os textos de cada chave.

    Raises:
        ErroDeColeta: Se faltar ou sobrar uma chave, ou se um texto não passar na conferência.
    """
    if not galho:
        return {chave: _ler_textos(leitor)}
    conferir_chaves(leitor, frozenset(galho))
    textos: dict[str, dict[Idioma, str]] = {}
    for nome, dentro in galho.items():
        textos |= _ler_galho(leitor.objeto(nome), dentro, f"{chave}.{nome}".lstrip("."))
    return textos


def ler_interface(corpo: bytes) -> Mapping[Idioma, Interface]:
    """
    Lê e confere os textos da interface.

    Args:
        corpo (bytes): O conteúdo do arquivo.

    Returns:
        Mapping[Idioma, Interface]: Os textos de cada idioma.

    Raises:
        ErroDeColeta: Se o arquivo ou um texto não passar na conferência.
    """
    raiz = ler_toml(corpo, _ARQUIVO, Etapa.INTERFACE)
    textos = _ler_galho(raiz, _ARVORE, "")
    for chave in CHAVES_DE_PLURAL:
        um, varios = (_campos(textos[f"{chave}.{forma}"][Idioma.PT]) for forma in (_UM, _VARIOS))
        if _QUANTIDADE not in um:
            raiz.falhar(chave, f"não tem {{{_QUANTIDADE}}}")
        if um != varios:
            raiz.falhar(chave, f"{_UM} e {_VARIOS} não têm os mesmos campos")
    return MappingProxyType(
        {
            idioma: Interface(
                idioma,
                MappingProxyType({chave: textos[chave][idioma] for chave in textos}),
            )
            for idioma in Idioma
        }
    )


def carregar_interface(pasta: Path = PASTA) -> Mapping[Idioma, Interface]:
    """
    Lê e confere o arquivo dos textos da interface.

    Args:
        pasta (Path, optional): A pasta dos textos. Padrão: a do pacote.

    Returns:
        Mapping[Idioma, Interface]: Os textos de cada idioma.

    Raises:
        ErroDeColeta: Se o arquivo não puder ser lido ou não passar na conferência.
    """
    return ler_interface(abrir(pasta, _ARQUIVO, Etapa.INTERFACE))


# ---------------------------------------------------------------------------
# Idiomas de um modelo
# ---------------------------------------------------------------------------


def textos_do_verbete(verbete: Verbete, idioma: Idioma) -> TextosDoVerbete | None:
    """
    Dá os textos de um verbete num idioma.

    Args:
        verbete (Verbete): O verbete.
        idioma (Idioma): O idioma.

    Returns:
        TextosDoVerbete: Os textos.
        None: Enquanto o verbete não tem esse idioma.
    """
    return verbete.pt if idioma is Idioma.PT else verbete.en


def verbetes_usados(modelo: Modelo) -> tuple[Verbete, ...]:
    """
    Dá os verbetes que ao menos um item usa.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        tuple[Verbete, ...]: Os verbetes, na ordem do modelo.
    """
    usados = {tipo for item in modelo.itens for tipo in item.tipos}
    return tuple(verbete for verbete in modelo.glossario if verbete.codigo in usados)


def verbetes_que_faltam(modelo: Modelo) -> Mapping[Idioma, tuple[str, ...]]:
    """
    Dá o que falta a cada idioma. Os da interface não faltam: a leitura exige os dois.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        Mapping[Idioma, tuple[str, ...]]: Os códigos dos verbetes usados sem texto em cada idioma,
        na ordem do modelo. O idioma a que nada falta, com nenhum, é o que pode ser gerado.
    """
    return MappingProxyType(
        {
            idioma: tuple(
                verbete.codigo
                for verbete in verbetes_usados(modelo)
                if textos_do_verbete(verbete, idioma) is None
            )
            for idioma in Idioma
        }
    )


def idiomas_completos(modelo: Modelo) -> tuple[Idioma, ...]:
    """
    Dá os idiomas em que o site de um modelo pode ser gerado.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        tuple[Idioma, ...]: Os idiomas a que não falta nenhum texto.
    """
    return tuple(idioma for idioma, faltam in verbetes_que_faltam(modelo).items() if not faltam)


def textos_dos_verbetes(modelo: Modelo, idioma: Idioma) -> Mapping[str, TextosDoVerbete]:
    """
    Dá os textos dos verbetes usados, num idioma a que não falta nenhum.

    Args:
        modelo (Modelo): O modelo.
        idioma (Idioma): O idioma.

    Returns:
        Mapping[str, TextosDoVerbete]: Os textos, pelo código do verbete, sem palavra sozinha no
            fim dos três que a página mostra como frase.

    Raises:
        ValueError: Se um verbete usado não tiver texto no idioma.
    """
    textos: dict[str, TextosDoVerbete] = {}
    for verbete in verbetes_usados(modelo):
        do_idioma = textos_do_verbete(verbete, idioma)
        if do_idioma is None:
            raise ValueError(f"{verbete.codigo}: não tem texto em {idioma}")
        textos[verbete.codigo] = replace(
            do_idioma,
            o_que_e=sem_palavra_sozinha(do_idioma.o_que_e),
            o_que_permite=sem_palavra_sozinha(do_idioma.o_que_permite),
            como_evitar=sem_palavra_sozinha(do_idioma.como_evitar),
        )
    return MappingProxyType(textos)
