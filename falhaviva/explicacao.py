"""
Explicação de cada item que atinge quem programa: tipos, resumo, ação e suporte.

Nada é consultado nem gerado aqui: a explicação sai do item já classificado e dos textos do projeto.
O que não tem texto fica sem texto e vai para o relatório da coleta.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from falhaviva.classificacao import Classificacao
from falhaviva.ghsa import Pacote
from falhaviva.identificador import ordem_do_cwe
from falhaviva.kev import CatalogoKev, ItemKev
from falhaviva.textos import Resumo, Textos, juntar_espacos, tirar_impressao

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O CWE de código malicioso embutido: a fonte diz que o próprio produto foi adulterado.
_CWE_MALICIOSO = "CWE-506"

# O trecho comum às quatro variações da frase com que a fonte avisa que o produto pode estar sem
# suporte (spec 002, "Explicação de um item").
_FRASE_SEM_SUPORTE = "could be end-of-life (EoL)"


# ---------------------------------------------------------------------------
# Dados
# ---------------------------------------------------------------------------


class Acao(StrEnum):
    """
    O que cabe fazer. A ordem dos membros é a ordem em que as condições são conferidas.

    Attributes:
        CONTER (str): Uma versão maliciosa foi publicada: remover a versão, trocar as credenciais
            expostas e só então atualizar.
        ATUALIZAR (str): Há pacote com versão corrigida.
        SEM_CORRECAO (str): Há pacote, e o aviso do GHSA não registra versão corrigida.
        AVISO (str): Não há pacote; as versões corrigidas, se houver, estão no aviso da fonte.
    """

    CONTER = "conter"
    ATUALIZAR = "atualizar"
    SEM_CORRECAO = "sem-correcao"
    AVISO = "aviso"


@dataclass(frozen=True, slots=True)
class Explicacao:
    """
    O que se explica de um item.

    Attributes:
        tipos (tuple[str, ...]): Os códigos dos verbetes, o principal primeiro; vazio sem verbete.
        resumo (str | None): O resumo em português, ou ``None`` quando não há um que valha.
        acao (Acao | None): A ação que cabe, ou ``None`` quando o item não atinge quem programa.
        sem_suporte (bool): Se a fonte avisa que o produto pode estar sem suporte.
    """

    tipos: tuple[str, ...]
    resumo: str | None
    acao: Acao | None
    sem_suporte: bool


@dataclass(frozen=True, slots=True)
class PendenciasDeTexto:
    """
    O que o relatório da coleta aponta a quem mantém os textos.

    Attributes:
        a_explicar (tuple[ItemKev, ...]): Os itens sem resumo, na ordem da fonte.
        a_rever (tuple[ItemKev, ...]): Os itens cuja descrição mudou depois do resumo, na ordem da
            fonte.
        cwes_sem_decisao (tuple[str, ...]): Os CWEs sem verbete nem decisão de ficar sem, em ordem
            numérica.
        resumos_sem_item (tuple[str, ...]): As CVEs com resumo que não estão entre os itens que
            atingem quem programa, em ordem de CVE.
    """

    a_explicar: tuple[ItemKev, ...]
    a_rever: tuple[ItemKev, ...]
    cwes_sem_decisao: tuple[str, ...]
    resumos_sem_item: tuple[str, ...]


# ---------------------------------------------------------------------------
# Explicação
# ---------------------------------------------------------------------------


def _achar_tipos(cwes: Iterable[str], textos: Textos) -> tuple[str, ...]:
    """
    Troca os CWEs de um item pelos códigos dos verbetes.

    Args:
        cwes (Iterable[str]): Os CWEs, na ordem da fonte.
        textos (Textos): Os textos do projeto.

    Returns:
        tuple[str, ...]: Os códigos, na ordem da fonte e sem repetição.
    """
    codigos = {cwe: verbete.codigo for verbete in textos.verbetes for cwe in verbete.cwes}
    return tuple(dict.fromkeys(codigos[cwe] for cwe in cwes if cwe in codigos))


def _vale(resumo: Resumo, item: ItemKev) -> bool:
    """
    Diz se um resumo partiu da descrição que a fonte traz agora.

    Args:
        resumo (Resumo): O resumo da CVE do item.
        item (ItemKev): O item.

    Returns:
        bool: Se a impressão registrada é a da descrição coletada.
    """
    return resumo.descricao == tirar_impressao(item.descricao)


def tem_correcao(pacotes: Iterable[Pacote]) -> bool:
    """
    Diz se há versão corrigida registrada.

    Args:
        pacotes (Iterable[Pacote]): Os pacotes de um item.

    Returns:
        bool: Se alguma faixa de algum pacote tem versão corrigida.
    """
    return any(faixa.corrigida is not None for pacote in pacotes for faixa in pacote.faixas)


def acao_dos_pacotes(pacotes: tuple[Pacote, ...]) -> Acao:
    """
    Dá a ação que cabe quando nenhuma versão maliciosa foi publicada.

    Args:
        pacotes (tuple[Pacote, ...]): Os pacotes do item.

    Returns:
        Acao: A ação.
    """
    if not pacotes:
        return Acao.AVISO
    return Acao.ATUALIZAR if tem_correcao(pacotes) else Acao.SEM_CORRECAO


def _escolher_acao(item: ItemKev, pacotes: tuple[Pacote, ...], resumo: Resumo | None) -> Acao:
    """
    Escolhe a ação: a primeira cuja condição vale.

    Args:
        item (ItemKev): O item.
        pacotes (tuple[Pacote, ...]): Os pacotes dos avisos revisados da CVE.
        resumo (Resumo | None): O resumo registrado para a CVE. A marca dele vale mesmo quando o
            texto é descartado: a mudança de uma frase não torna segura uma versão maliciosa.

    Returns:
        Acao: A ação.
    """
    if _CWE_MALICIOSO in item.cwes or (resumo is not None and resumo.maliciosa):
        return Acao.CONTER
    return acao_dos_pacotes(pacotes)


def explicar(
    item: ItemKev, pacotes: tuple[Pacote, ...], atinge: bool, textos: Textos
) -> Explicacao:
    """
    Explica um item.

    Args:
        item (ItemKev): O item.
        pacotes (tuple[Pacote, ...]): Os pacotes dos avisos revisados da CVE.
        atinge (bool): Se o item atinge quem programa.
        textos (Textos): Os textos do projeto.

    Returns:
        Explicacao: A explicação; vazia quando o item não atinge quem programa.
    """
    if not atinge:
        return Explicacao(tipos=(), resumo=None, acao=None, sem_suporte=False)
    resumo = textos.resumos.get(item.cve)
    return Explicacao(
        tipos=_achar_tipos(item.cwes, textos),
        resumo=resumo.texto if resumo is not None and _vale(resumo, item) else None,
        acao=_escolher_acao(item, pacotes, resumo),
        sem_suporte=_FRASE_SEM_SUPORTE in juntar_espacos(item.descricao),
    )


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------


def levantar_pendencias_de_texto(
    catalogo: CatalogoKev, classificacoes: Mapping[str, Classificacao], textos: Textos
) -> PendenciasDeTexto:
    """
    Reúne o que falta explicar. Nada daqui derruba a coleta.

    Args:
        catalogo (CatalogoKev): O catálogo lido.
        classificacoes (Mapping[str, Classificacao]): A classificação de cada CVE do período.
        textos (Textos): Os textos do projeto.

    Returns:
        PendenciasDeTexto: O que falta explicar, rever e decidir.
    """
    itens = tuple(item for item in catalogo.itens if classificacoes[item.cve].motivos)
    cves = {item.cve for item in itens}
    cwes = {cwe for item in itens for cwe in item.cwes}
    decididos = textos.sem_verbete.union(*(verbete.cwes for verbete in textos.verbetes))
    return PendenciasDeTexto(
        a_explicar=tuple(item for item in itens if item.cve not in textos.resumos),
        a_rever=tuple(
            item
            for item in itens
            if item.cve in textos.resumos and not _vale(textos.resumos[item.cve], item)
        ),
        cwes_sem_decisao=tuple(sorted(cwes - decididos, key=ordem_do_cwe)),
        resumos_sem_item=tuple(cve for cve in textos.resumos if cve not in cves),
    )
