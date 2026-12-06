"""
O modelo de dados que a coleta produz: montagem, serialização e gravação.

O modelo não depende da página, e qualquer apresentação pode lê-lo. As mesmas respostas das fontes,
com o mesmo momento de coleta e os mesmos textos do projeto, dão sempre os mesmos bytes.
"""

import contextlib
import json
import os
import secrets
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from falhaviva.classificacao import Classificacao, Motivo
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.explicacao import Acao, Explicacao
from falhaviva.ghsa import AvisosDaCve, Pacote
from falhaviva.identificador import ordem_da_cve
from falhaviva.kev import COBERTURA_DESDE, CatalogoKev, ItemKev
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import TextosDoVerbete, Verbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A versão do formato do JSON: sobe quando um campo sai, muda de nome ou de sentido.
FORMATO = 1

# Bytes aleatórios no nome do arquivo temporário, para duas gravações não disputarem o mesmo.
_BYTES_DO_TEMPORARIO = 8


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Catalogo:
    """
    De qual catálogo o modelo saiu.

    Attributes:
        versao (str): A versão do catálogo, como a fonte a escreve.
        publicado_em (datetime): A data de publicação, em UTC.
    """

    versao: str
    publicado_em: datetime


@dataclass(frozen=True, slots=True)
class Item:
    """
    Uma vulnerabilidade do período: o que as fontes dizem, a classificação e a explicação.

    Attributes:
        cve (str): O identificador CVE.
        entrada (date): A data em que o item entrou no catálogo.
        fabricante (str): O fabricante ou projeto.
        produto (str): O nome do produto.
        nome (str): O nome da vulnerabilidade, em inglês.
        descricao (str): A descrição da vulnerabilidade, em inglês.
        cwes (tuple[str, ...]): Os identificadores CWE, na ordem da fonte.
        ransomware (bool): Se há uso conhecido em campanha de ransomware.
        links (tuple[str, ...]): Os endereços ``https`` das notas, na ordem da fonte.
        avisos (tuple[str, ...]): O endereço de cada aviso revisado no GHSA.
        motivos (tuple[Motivo, ...]): Por que atinge quem programa; vazio quando não atinge.
        tecnologias (tuple[Tecnologia, ...]): As tecnologias; vazio quando não atinge.
        pacotes (tuple[Pacote, ...]): Os pacotes afetados, por ecossistema e nome.
        tipos (tuple[str, ...]): Os códigos dos verbetes, o principal primeiro.
        resumo (str | None): O resumo em português, ou ``None`` quando não há um que valha.
        acao (Acao | None): A ação que cabe, ou ``None`` quando não atinge quem programa.
        sem_suporte (bool): Se a fonte avisa que o produto pode estar sem suporte.
    """

    cve: str
    entrada: date
    fabricante: str
    produto: str
    nome: str
    descricao: str
    cwes: tuple[str, ...]
    ransomware: bool
    links: tuple[str, ...]
    avisos: tuple[str, ...]
    motivos: tuple[Motivo, ...]
    tecnologias: tuple[Tecnologia, ...]
    pacotes: tuple[Pacote, ...]
    tipos: tuple[str, ...]
    resumo: str | None
    acao: Acao | None
    sem_suporte: bool

    @property
    def atinge(self) -> bool:
        """
        Diz se o item atinge quem programa.

        Returns:
            bool: ``True`` quando há motivo.
        """
        return bool(self.motivos)


@dataclass(frozen=True, slots=True)
class Modelo:
    """
    O resultado de uma coleta.

    Attributes:
        formato (int): A versão do formato do JSON.
        cobertura_desde (date): A data inicial da cobertura, inclusive.
        coletado_em (datetime): O momento da coleta, em UTC.
        catalogo (Catalogo): De qual catálogo o modelo saiu.
        itens (tuple[Item, ...]): Os itens, da entrada mais recente para a mais antiga e, na mesma
            data, em ordem de CVE.
        glossario (tuple[Verbete, ...]): Os verbetes usados por ao menos um item, em ordem de
            código.
    """

    formato: int
    cobertura_desde: date
    coletado_em: datetime
    catalogo: Catalogo
    itens: tuple[Item, ...]
    glossario: tuple[Verbete, ...]


# ---------------------------------------------------------------------------
# Montagem
# ---------------------------------------------------------------------------


def _ordem(item: Item) -> tuple[int, int, int, str]:
    """
    Dá a chave da ordem de um item.

    Args:
        item (Item): O item.

    Returns:
        tuple[int, int, int, str]: A entrada, invertida, o ano e a sequência da CVE como números e
        a CVE, que desempata duas sequências iguais a menos dos zeros à esquerda.
    """
    return -item.entrada.toordinal(), *ordem_da_cve(item.cve)


def _montar_item(
    item: ItemKev, avisos: AvisosDaCve, classificacao: Classificacao, explicacao: Explicacao
) -> Item:
    """
    Reúne o que se sabe de um item.

    Args:
        item (ItemKev): O item do catálogo.
        avisos (AvisosDaCve): O que o GHSA diz da CVE.
        classificacao (Classificacao): O que se decidiu dele.
        explicacao (Explicacao): O que se explica dele.

    Returns:
        Item: O item do modelo.
    """
    return Item(
        cve=item.cve,
        entrada=item.entrada,
        fabricante=item.fabricante,
        produto=item.produto,
        nome=item.nome,
        descricao=item.descricao,
        cwes=item.cwes,
        ransomware=item.ransomware,
        links=item.links,
        avisos=avisos.avisos,
        motivos=classificacao.motivos,
        tecnologias=classificacao.tecnologias,
        pacotes=avisos.pacotes,
        tipos=explicacao.tipos,
        resumo=explicacao.resumo,
        acao=explicacao.acao,
        sem_suporte=explicacao.sem_suporte,
    )


def _montar_glossario(itens: Iterable[Item], verbetes: Iterable[Verbete]) -> tuple[Verbete, ...]:
    """
    Escolhe os verbetes que os itens usam.

    Args:
        itens (Iterable[Item]): Os itens do modelo.
        verbetes (Iterable[Verbete]): Os verbetes do projeto.

    Returns:
        tuple[Verbete, ...]: Os usados, em ordem de código.

    Raises:
        KeyError: Se um item usar um verbete que não está entre os do projeto.
    """
    por_codigo = {verbete.codigo: verbete for verbete in verbetes}
    usados = {codigo for item in itens for codigo in item.tipos}
    return tuple(por_codigo[codigo] for codigo in sorted(usados))


def montar_modelo(
    catalogo: CatalogoKev,
    avisos: Mapping[str, AvisosDaCve],
    classificacoes: Mapping[str, Classificacao],
    explicacoes: Mapping[str, Explicacao],
    verbetes: Iterable[Verbete],
    coletado_em: datetime,
) -> Modelo:
    """
    Monta o modelo de uma coleta.

    Args:
        catalogo (CatalogoKev): O catálogo lido.
        avisos (Mapping[str, AvisosDaCve]): O que o GHSA diz de cada CVE do período.
        classificacoes (Mapping[str, Classificacao]): A classificação de cada CVE do período.
        explicacoes (Mapping[str, Explicacao]): A explicação de cada CVE do período.
        verbetes (Iterable[Verbete]): Os verbetes do projeto, de que os tipos saíram.
        coletado_em (datetime): O momento da coleta, com fuso.

    Returns:
        Modelo: O modelo, na ordem fixa.

    Raises:
        KeyError: Se faltar a resposta do GHSA, a classificação ou a explicação de uma CVE, ou o
            verbete de um tipo.
        ValueError: Se o momento da coleta não tiver fuso.
    """
    # Sem fuso, o astimezone suporia o da máquina, e o modelo sairia com outra hora.
    if coletado_em.utcoffset() is None:
        raise ValueError("o momento da coleta não tem fuso")
    itens = [
        _montar_item(item, avisos[item.cve], classificacoes[item.cve], explicacoes[item.cve])
        for item in catalogo.itens
    ]
    return Modelo(
        formato=FORMATO,
        cobertura_desde=COBERTURA_DESDE,
        coletado_em=coletado_em.astimezone(UTC),
        catalogo=Catalogo(catalogo.versao, catalogo.publicado_em),
        itens=tuple(sorted(itens, key=_ordem)),
        glossario=_montar_glossario(itens, verbetes),
    )


# ---------------------------------------------------------------------------
# Serialização
# ---------------------------------------------------------------------------


def momento_em_texto(momento: datetime) -> str:
    """
    Escreve um momento na forma do modelo.

    Args:
        momento (datetime): O momento, em UTC.

    Returns:
        str: O momento com milissegundos e ``Z``, a forma que o ``Date`` do JavaScript também usa.
    """
    return f"{momento.replace(tzinfo=None).isoformat(timespec='milliseconds')}Z"


def _pacote_em_json(pacote: Pacote) -> dict[str, object]:
    """
    Converte um pacote para os tipos do JSON.

    Args:
        pacote (Pacote): O pacote.

    Returns:
        dict[str, object]: O objeto, com os campos na ordem do arquivo.
    """
    return {
        "ecossistema": pacote.ecossistema,
        "nome": pacote.nome,
        "faixas": [
            {"versoes": faixa.versoes, "corrigida": faixa.corrigida} for faixa in pacote.faixas
        ],
    }


def _item_em_json(item: Item) -> dict[str, object]:
    """
    Converte um item para os tipos do JSON.

    Args:
        item (Item): O item.

    Returns:
        dict[str, object]: O objeto, com os campos na ordem do arquivo.
    """
    return {
        "cve": item.cve,
        "entrada": item.entrada.isoformat(),
        "fabricante": item.fabricante,
        "produto": item.produto,
        "nome": item.nome,
        "descricao": item.descricao,
        "cwes": item.cwes,
        "ransomware": item.ransomware,
        "links": item.links,
        "avisos": item.avisos,
        "atinge": item.atinge,
        "motivos": item.motivos,
        "tecnologias": item.tecnologias,
        "pacotes": [_pacote_em_json(pacote) for pacote in item.pacotes],
        "tipos": item.tipos,
        # O idioma é uma chave: outro entra ao lado, sem mudar o formato (spec 002, ADR-6).
        "resumo": {} if item.resumo is None else {"pt": item.resumo},
        "acao": item.acao,
        "sem_suporte": item.sem_suporte,
    }


def _textos_em_json(textos: TextosDoVerbete) -> dict[str, object]:
    """
    Converte os textos de um verbete num idioma para os tipos do JSON.

    Args:
        textos (TextosDoVerbete): Os textos.

    Returns:
        dict[str, object]: O objeto, com os campos na ordem do arquivo.
    """
    return {
        "nome": textos.nome,
        "o_que_e": textos.o_que_e,
        "o_que_permite": textos.o_que_permite,
        "como_evitar": textos.como_evitar,
    }


def _verbete_em_json(verbete: Verbete) -> dict[str, object]:
    """
    Converte um verbete para os tipos do JSON.

    Args:
        verbete (Verbete): O verbete.

    Returns:
        dict[str, object]: O objeto, com os campos na ordem do arquivo.
    """
    objeto: dict[str, object] = {
        "codigo": verbete.codigo,
        "cwes": verbete.cwes,
        "pt": _textos_em_json(verbete.pt),
    }
    # O idioma que falta não deixa rastro no arquivo.
    if verbete.en is not None:
        objeto["en"] = _textos_em_json(verbete.en)
    return objeto


def serializar(modelo: Modelo) -> bytes:
    r"""
    Converte o modelo para os bytes do arquivo.

    Args:
        modelo (Modelo): O modelo.

    Returns:
        bytes: O JSON em UTF-8, com ``\n``, recuo de 2 e nova linha no fim.
    """
    raiz = {
        "formato": modelo.formato,
        "cobertura_desde": modelo.cobertura_desde.isoformat(),
        "coletado_em": momento_em_texto(modelo.coletado_em),
        "catalogo": {
            "versao": modelo.catalogo.versao,
            "publicado_em": momento_em_texto(modelo.catalogo.publicado_em),
        },
        "itens": [_item_em_json(item) for item in modelo.itens],
        "glossario": [_verbete_em_json(verbete) for verbete in modelo.glossario],
    }
    return f"{json.dumps(raiz, ensure_ascii=False, indent=2)}\n".encode()


# ---------------------------------------------------------------------------
# Gravação
# ---------------------------------------------------------------------------


def gravar(modelo: Modelo, destino: Path) -> None:
    """
    Grava o modelo, inteiro ou nada.

    O conteúdo vai para um arquivo temporário da mesma pasta, que só no fim toma o lugar do destino.
    Uma falha em qualquer ponto deixa intacto o arquivo que já existia e não deixa o temporário.

    Args:
        modelo (Modelo): O modelo.
        destino (Path): O caminho do arquivo. A pasta dele precisa existir.

    Raises:
        ErroDeColeta: Se o sistema não deixar gravar.
    """
    conteudo = serializar(modelo)
    # À mão, e não pelo módulo tempfile: o arquivo dele só o dono pode ler, e a troca mantém isso.
    temporario = destino.parent / f".{destino.name}.{secrets.token_hex(_BYTES_DO_TEMPORARIO)}.tmp"
    try:
        # Um nome que já existe é recusado aqui, fora da limpeza: o arquivo seria de outro.
        temporario.touch(exist_ok=False)
        try:
            temporario.write_bytes(conteudo)
            os.replace(temporario, destino)
        finally:
            # Depois da troca não há o que apagar; numa falha, um erro aqui não esconde o primeiro.
            with contextlib.suppress(OSError):
                temporario.unlink(missing_ok=True)
    except OSError as erro:
        raise ErroDeColeta(
            Etapa.GRAVACAO, f"o arquivo de saída não foi gravado: {erro.strerror}"
        ) from None
