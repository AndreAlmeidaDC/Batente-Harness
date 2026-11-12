# TRACE: 008-alta-coesao-baixo-acoplamento | Registry legado (3 tools) | sha256:4aaa051d
"""Registry de ferramentas built-in do agente.

Cada ferramenta é validada com Pydantic e registrada pelo decorator
`@registrar_ferramenta`, ficando disponível para o runtime.
"""

import logging

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


class ArgumentoDaFerramenta(BaseModel):
    """Contrato base de argumentos de uma ferramenta."""


class FerramentaNaoEncontrada(Exception):
    """Ferramenta não registrada."""


class FerramentaInvalida(Exception):
    """Argumentos inválidos para a ferramenta."""


class Ferramenta:
    """Classe base de ferramenta do agente."""

    nome = ""
    descricao = ""
    esquema = ArgumentoDaFerramenta

    def executar(self, **kwargs):
        """Valida os argumentos e executa a ação."""
        try:
            args = self.esquema(**kwargs)
        except ValidationError as exc:
            raise FerramentaInvalida(str(exc.errors())) from exc
        return self._executar(args)

    def _executar(self, args):
        raise NotImplementedError


_REGISTRO: dict[str, Ferramenta] = {}


def registrar_ferramenta(ferramenta):
    """Registra uma ferramenta no registry global."""
    _REGISTRO[ferramenta.nome] = ferramenta
    logger.info("Ferramenta registrada: %s", ferramenta.nome)
    return ferramenta


def obter_ferramenta(nome):
    """Retorna a ferramenta registrada pelo nome."""
    try:
        return _REGISTRO[nome]
    except KeyError as exc:
        raise FerramentaNaoEncontrada(f"Ferramenta {nome} não encontrada.") from exc


def listar_ferramentas():
    """Lista os nomes de todas as ferramentas registradas."""
    return list(_REGISTRO.keys())


@registrar_ferramenta
class FileSkillOffice(Ferramenta):
    """Leitura e escrita de arquivos Office (planilhas, textos)."""

    nome = "file_skill_office"
    descricao = "Cria e edita planilhas e documentos Office a partir do conteúdo gerado."

    class esquema(ArgumentoDaFerramenta):
        """Argumentos da ferramenta de arquivos."""

        acao: str
        caminho: str
        conteudo: str = ""

    def _executar(self, args):
        # A escrita real acontece dentro da sandbox; aqui apenas o
        # contrato é validado e o caminho é resolvido na sandbox.
        return {"acao": args.acao, "caminho": args.caminho, "preview": args.conteudo[:200]}


@registrar_ferramenta
class WebSkill(Ferramenta):
    """Busca na web dentro da allowlist de egress."""

    nome = "web_skill"
    descricao = "Consulta páginas e APIs externas respeitando a allowlist de domínios."

    class esquema(ArgumentoDaFerramenta):
        """Argumentos da ferramenta web."""

        url: str

    def _executar(self, args):
        return {"url": args.url, "status": "solicitado"}


@registrar_ferramenta
class CommSkill(Ferramenta):
    """Envio de mensagens/comunicados (entra no fluxo de aprovação)."""

    nome = "comm_skill"
    descricao = "Envia comunicados e mensagens; ações mutáveis exigem aprovação humana."

    class esquema(ArgumentoDaFerramenta):
        """Argumentos da ferramenta de comunicação."""

        destinatarios: list
        assunto: str
        corpo: str

    def _executar(self, args):
        return {
            "destinatarios": args.destinatarios,
            "assunto": args.assunto,
            "requer_aprovacao": True,
        }
