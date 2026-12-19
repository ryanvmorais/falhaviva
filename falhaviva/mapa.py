"""
O mapa curado de fabricantes: o que atinge quem programa, e em qual tecnologia.

O GHSA só conhece o que é publicado num registro de pacotes. O mapa cobre o resto (o PHP, o
WordPress, o kernel Linux) e diz também o que já foi descartado: sem a exclusão, um fabricante novo
se perderia entre os que ninguém decidiu.
"""

import re
from collections.abc import Iterable
from typing import NamedTuple

from falhaviva.kev import Produto
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Qualquer espaço, e não só o comum: o catálogo tem "Commerce and Magento" com o U+202F.
_ESPACO = re.compile(r"\s")


# ---------------------------------------------------------------------------
# Regras
# ---------------------------------------------------------------------------


class Regra(NamedTuple):
    """
    Uma decisão do mapa sobre um fabricante, ou sobre parte dos produtos dele.

    Attributes:
        fabricante (str): O fabricante, como o catálogo KEV o escreve.
        produto (str): O começo do nome do produto; vazio vale para todos.
        tecnologia (Tecnologia | None): A tecnologia, na inclusão; ``None``, na exclusão.
    """

    fabricante: str
    produto: str
    tecnologia: Tecnologia | None


# Um grupo por tecnologia, na ordem delas, e a exclusão no fim; dentro do grupo, em ordem
# alfabética. Entre duas regras que casam, vence a de produto mais longo, não a primeira daqui.
REGRAS: tuple[Regra, ...] = (
    # PHP e CMS
    Regra("Adobe", "Commerce", Tecnologia.PHP),
    Regra("Balbooa", "", Tecnologia.PHP),
    Regra("Craft CMS", "", Tecnologia.PHP),
    Regra("Drupal", "", Tecnologia.PHP),
    Regra("Fuel CMS", "", Tecnologia.PHP),
    Regra("iCagenda", "", Tecnologia.PHP),
    Regra("Joomla!", "", Tecnologia.PHP),
    Regra("Joomlack", "", Tecnologia.PHP),
    Regra("JoomShaper", "", Tecnologia.PHP),
    Regra("Laravel", "", Tecnologia.PHP),
    Regra("Mirasvit", "", Tecnologia.PHP),
    Regra("October CMS", "", Tecnologia.PHP),
    Regra("ownCloud", "", Tecnologia.PHP),
    Regra("PEAR", "", Tecnologia.PHP),
    Regra("PHP", "", Tecnologia.PHP),
    Regra("PHP Group", "", Tecnologia.PHP),
    Regra("PHPUnit", "", Tecnologia.PHP),
    Regra("Roundcube", "", Tecnologia.PHP),
    Regra("ThinkPHP", "", Tecnologia.PHP),
    Regra("TYPO3", "", Tecnologia.PHP),
    Regra("vBulletin", "", Tecnologia.PHP),
    Regra("Widget Factory", "", Tecnologia.PHP),
    Regra("WordPress", "", Tecnologia.PHP),
    Regra("Yiiframework", "", Tecnologia.PHP),
    # Java
    Regra("Adobe", "Experience Manager", Tecnologia.JAVA),
    Regra("Apache", "", Tecnologia.JAVA),
    Regra("dotCMS", "", Tecnologia.JAVA),
    Regra("Liferay", "", Tecnologia.JAVA),
    Regra("Oracle", "ADF Faces", Tecnologia.JAVA),
    Regra("Oracle", "Fusion Middleware", Tecnologia.JAVA),
    Regra("Oracle", "Java", Tecnologia.JAVA),
    Regra("Oracle", "WebLogic", Tecnologia.JAVA),
    Regra("OSGeo", "", Tecnologia.JAVA),
    Regra("Primetek", "", Tecnologia.JAVA),
    Regra("Red Hat", "JBoss", Tecnologia.JAVA),
    Regra("TIBCO", "JasperReports", Tecnologia.JAVA),
    Regra("VMware", "Spring", Tecnologia.JAVA),
    Regra("VMware Tanzu", "", Tecnologia.JAVA),
    Regra("WSO2", "", Tecnologia.JAVA),
    Regra("XStream", "", Tecnologia.JAVA),
    Regra("XWiki", "", Tecnologia.JAVA),
    Regra("ZK Framework", "", Tecnologia.JAVA),
    # Python e IA
    Regra("Apache", "Airflow", Tecnologia.PYTHON),
    Regra("Apache", "Superset", Tecnologia.PYTHON),
    Regra("BerriAI", "", Tecnologia.PYTHON),
    Regra("Google", "Brotli", Tecnologia.PYTHON),
    Regra("GPUStack", "", Tecnologia.PYTHON),
    Regra("IBM", "Langflow", Tecnologia.PYTHON),
    Regra("Kludex", "", Tecnologia.PYTHON),
    Regra("Langflow", "", Tecnologia.PYTHON),
    Regra("Marimo", "", Tecnologia.PYTHON),
    Regra("MLflow", "", Tecnologia.PYTHON),
    Regra("Project MONAI", "", Tecnologia.PYTHON),
    Regra("Ray-Project", "", Tecnologia.PYTHON),
    # JavaScript
    Regra("JQuery", "", Tecnologia.JS),
    Regra("Meta", "React", Tecnologia.JS),
    Regra("n8n", "", Tecnologia.JS),
    Regra("Npm package", "", Tecnologia.JS),
    Regra("Nx", "", Tecnologia.JS),
    Regra("Prettier", "", Tecnologia.JS),
    Regra("React Native Community", "", Tecnologia.JS),
    Regra("Strapi", "", Tecnologia.JS),
    Regra("TanStack", "", Tecnologia.JS),
    Regra("Vite", "", Tecnologia.JS),
    # .NET
    Regra("Ajax.NET Professional", "", Tecnologia.DOTNET),
    Regra("DotNetNuke (DNN)", "", Tecnologia.DOTNET),
    Regra("Idunno", "", Tecnologia.DOTNET),
    Regra("Kentico", "", Tecnologia.DOTNET),
    Regra("Microsoft", ".NET", Tecnologia.DOTNET),
    Regra("Progress", "ASP.NET AJAX", Tecnologia.DOTNET),
    Regra("Progress", "Telerik", Tecnologia.DOTNET),
    Regra("Sitecore", "", Tecnologia.DOTNET),
    Regra("Telerik", "", Tecnologia.DOTNET),
    # Repositórios e CI
    Regra("Aquasecurity", "", Tecnologia.CI),
    Regra("Atlassian", "", Tecnologia.CI),
    Regra("Docker", "", Tecnologia.CI),
    Regra("Git", "", Tecnologia.CI),
    Regra("Gitea", "", Tecnologia.CI),
    Regra("GitLab", "", Tecnologia.CI),
    Regra("Gogs", "", Tecnologia.CI),
    Regra("Grafana Labs", "", Tecnologia.CI),
    Regra("Jenkins", "", Tecnologia.CI),
    Regra("JetBrains", "", Tecnologia.CI),
    Regra("JFrog", "", Tecnologia.CI),
    Regra("Kestra", "", Tecnologia.CI),
    Regra("Perforce", "", Tecnologia.CI),
    Regra("reviewdog", "", Tecnologia.CI),
    Regra("SaltStack", "", Tecnologia.CI),
    Regra("Sonatype", "", Tecnologia.CI),
    Regra("tj-actions", "", Tecnologia.CI),
    # Linux e servidores
    Regra("Apache", "HTTP Server", Tecnologia.LINUX),
    Regra("Artifex", "", Tecnologia.LINUX),
    Regra("Exim", "", Tecnologia.LINUX),
    Regra("FreeType", "", Tecnologia.LINUX),
    Regra("GNU", "", Tecnologia.LINUX),
    Regra("IETF", "HTTP/2", Tecnologia.LINUX),
    Regra("ImageMagick", "", Tecnologia.LINUX),
    Regra("ISC", "", Tecnologia.LINUX),
    Regra("Linux", "", Tecnologia.LINUX),
    Regra("LiteSpeed", "", Tecnologia.LINUX),
    Regra("Microsoft", "HTTP", Tecnologia.LINUX),
    Regra("Microsoft", "Internet Information Services", Tecnologia.LINUX),
    Regra("OpenBSD", "", Tecnologia.LINUX),
    Regra("OpenSSL", "", Tecnologia.LINUX),
    Regra("Oracle", "HTTP Server", Tecnologia.LINUX),
    Regra("ProFTPD", "", Tecnologia.LINUX),
    Regra("Red Hat", "", Tecnologia.LINUX),
    Regra("Samba", "", Tecnologia.LINUX),
    Regra("Sudo", "", Tecnologia.LINUX),
    Regra("Vates", "", Tecnologia.LINUX),
    Regra("Webmin", "", Tecnologia.LINUX),
    Regra("WebPros", "", Tecnologia.LINUX),
    # Bancos de dados
    Regra("Adminer", "", Tecnologia.DADOS),
    Regra("Apache", "CouchDB", Tecnologia.DADOS),
    Regra("Elastic", "", Tecnologia.DADOS),
    Regra("Metabase", "", Tecnologia.DADOS),
    Regra("Microsoft", "SQL Server", Tecnologia.DADOS),
    Regra("MinIO", "", Tecnologia.DADOS),
    Regra("MongoDB", "", Tecnologia.DADOS),
    Regra("phpMyAdmin", "", Tecnologia.DADOS),
    Regra("Redis", "", Tecnologia.DADOS),
    # Outras linguagens
    Regra("Adobe", "ColdFusion", Tecnologia.OUTRAS),
    Regra("Erlang", "", Tecnologia.OUTRAS),
    Regra("Perl", "", Tecnologia.OUTRAS),
    Regra("Rails", "", Tecnologia.OUTRAS),
    Regra("Spreadsheet::ParseExcel", "", Tecnologia.OUTRAS),
    # Exclusão: não atinge quem programa
    Regra("Acronis", "", None),
    Regra("Adobe", "Acrobat", None),
    Regra("Adobe", "Flash Player", None),
    Regra("Adobe", "Reader", None),
    Regra("Ahsay", "", None),
    Regra("Android", "", None),
    Regra("Apple", "", None),
    Regra("Arista", "", None),
    Regra("Array Networks", "", None),
    Regra("ASUS", "", None),
    Regra("Barracuda Networks", "", None),
    Regra("BeyondTrust", "", None),
    Regra("Broadcom", "Brocade", None),
    Regra("Broadcom", "VMware Aria", None),
    Regra("Broadcom", "VMware ESX", None),
    Regra("Broadcom", "VMware vCenter", None),
    Regra("Check Point", "", None),
    Regra("Cisco", "", None),
    Regra("Citrix", "", None),
    Regra("Claris", "", None),
    Regra("Collabora", "", None),
    Regra("ConnectWise", "", None),
    Regra("D-Link", "", None),
    Regra("Daemon", "", None),
    Regra("Danfoss", "", None),
    Regra("DD-WRT", "", None),
    Regra("Dell", "", None),
    Regra("Digiever", "", None),
    Regra("EG Secure Solutions", "", None),
    Regra("F5", "", None),
    Regra("Fortinet", "", None),
    Regra("Gladinet", "", None),
    Regra("Google", "Chrome", None),
    Regra("Google", "Chromium", None),
    Regra("Google", "Dawn", None),
    Regra("Google", "Pixel", None),
    Regra("Google", "Skia", None),
    Regra("Hewlett Packard Enterprise (HPE)", "", None),
    Regra("Hikvision", "", None),
    Regra("IBM", "Aspera", None),
    Regra("Ivanti", "", None),
    Regra("Juniper", "", None),
    Regra("KNX Association", "", None),
    Regra("Lantronix", "", None),
    Regra("Meta Platforms", "WhatsApp", None),
    Regra("Microsoft", "Active Directory", None),
    Regra("Microsoft", "Azure API Management", None),
    Regra("Microsoft", "Configuration Manager", None),
    Regra("Microsoft", "Defender", None),
    Regra("Microsoft", "DirectX", None),
    Regra("Microsoft", "Edge", None),
    Regra("Microsoft", "Excel", None),
    Regra("Microsoft", "Exchange Server", None),
    Regra("Microsoft", "Internet Explorer", None),
    Regra("Microsoft", "Internet Key Exchange", None),
    Regra("Microsoft", "Microsoft", None),
    Regra("Microsoft", "Office", None),
    Regra("Microsoft", "SharePoint", None),
    Regra("Microsoft", "Visual Basic for Applications", None),
    Regra("Microsoft", "Win32k", None),
    Regra("Microsoft", "Windows", None),
    Regra("Microsoft", "Word", None),
    Regra("MikroTik", "", None),
    Regra("Mitel", "", None),
    Regra("Mozilla", "", None),
    Regra("N-able", "", None),
    Regra("NETGEAR", "", None),
    Regra("Notepad++", "", None),
    Regra("Omnissa", "", None),
    Regra("ONLYOFFICE", "", None),
    Regra("OpenPLC", "", None),
    Regra("Openwave Messaging Limited", "", None),
    Regra("Optimizely", "", None),
    Regra("Oracle", "E-Business Suite", None),
    Regra("Oracle", "PeopleSoft", None),
    Regra("Palo Alto Networks", "", None),
    Regra("PaperCut", "", None),
    Regra("Ping Identity", "", None),
    Regra("Plex", "", None),
    Regra("Progress", "Kemp LoadMaster", None),
    Regra("Progress", "LoadMaster", None),
    Regra("Progress", "MOVEit", None),
    Regra("Progress", "WhatsUp Gold", None),
    Regra("PTC", "", None),
    Regra("QNAP", "", None),
    Regra("Qualcomm", "", None),
    Regra("Quest", "", None),
    Regra("RARLAB", "", None),
    Regra("Rejetto", "", None),
    Regra("Rockwell", "", None),
    Regra("Samsung", "", None),
    Regra("Sangoma", "", None),
    Regra("SAP", "", None),
    Regra("Siemens", "", None),
    Regra("Sierra Wireless", "", None),
    Regra("SignalWire", "", None),
    Regra("SimpleHelp", "", None),
    Regra("SmarterTools", "", None),
    Regra("SolarWinds", "", None),
    Regra("Soliton Systems K.K", "", None),
    Regra("SonicWall", "", None),
    Regra("Sophos", "", None),
    Regra("Splunk", "", None),
    Regra("Synacor", "", None),
    Regra("Synology", "", None),
    Regra("TeamT5", "", None),
    Regra("TP-Link", "", None),
    Regra("Trend Micro", "", None),
    Regra("TrueConf", "", None),
    Regra("Ubiquiti", "", None),
    Regra("UnrealIRCd", "", None),
    Regra("Vanderbilt University", "", None),
    Regra("Veeam", "", None),
    Regra("Versa", "", None),
    Regra("VMware", "ESX", None),
    Regra("VMware", "vCenter", None),
    Regra("WatchGuard", "", None),
    Regra("Wing FTP Server", "", None),
    Regra("Zammad GmbH", "", None),
    Regra("Zyxel", "", None),
)


# ---------------------------------------------------------------------------
# Escolha
# ---------------------------------------------------------------------------


def normalizar(texto: str) -> str:
    """
    Deixa um nome na forma em que as regras são comparadas.

    Serve só para comparar; o texto que vai ao modelo é o da fonte.

    Args:
        texto (str): O nome, como a fonte ou a regra o escreve.

    Returns:
        str: O nome sem diferença de maiúsculas e com todo espaço trocado pelo comum.
    """
    return _ESPACO.sub(" ", texto).casefold()


def casa(regra: Regra, produto: Produto) -> bool:
    """
    Diz se uma regra vale para um produto do catálogo.

    Args:
        regra (Regra): A regra.
        produto (Produto): O fabricante e o produto, com o texto da fonte.

    Returns:
        bool: Se o fabricante é o da regra e o nome do produto começa pelo texto dela.
    """
    if normalizar(regra.fabricante) != normalizar(produto.fabricante):
        return False
    return normalizar(produto.produto).startswith(normalizar(regra.produto))


def escolher_regra(produto: Produto, regras: Iterable[Regra] = REGRAS) -> Regra | None:
    """
    Escolhe a regra que decide um produto: a mais específica das que casam (spec 001, ADR-4).

    Args:
        produto (Produto): O fabricante e o produto, com o texto da fonte.
        regras (Iterable[Regra], optional): As regras. Padrão: ``REGRAS``.

    Returns:
        Regra: A regra de produto mais longo, seja de inclusão ou de exclusão.
        None: Quando nenhuma casa.
    """
    return max(
        (regra for regra in regras if casa(regra, produto)),
        key=lambda regra: len(regra.produto),
        default=None,
    )
