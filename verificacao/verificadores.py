# TRACE: 008-alta-coesao-baixo-acoplamento | Verificadores de artefatos gerados pelo agente. | sha256:0d9d1955
"""Verificadores de artefatos gerados pelo agente.

Cada verificador recebe o artefato produzido e devolve (ok, detalhes).
São plugáveis via registry, permitindo novos tipos sem mexer no runtime.
"""

import logging

logger = logging.getLogger(__name__)

_VERIFICADORES = {}


class VerificadorBase:
    """Classe base de verificador."""

    tipo = ""

    def verificar(self, artefato):
        """Retorna (status, detalhes)."""
        raise NotImplementedError


def registrar_verificador(verificador):
    """Registra um verificador pelo tipo de artefato.

    Guarda a **instância**, não a classe: `ServicoDeVerificacao` chama
    `verificador.verificar(artefato)`, e chamar o método não vinculado na
    classe levanta TypeError — engolido pelo best-effort do runtime, o que
    fazia a verificação nunca registrar `VerificationResult` (achado na
    validação conjunta da fase 7).
    """
    _VERIFICADORES[verificador.tipo] = verificador()
    return verificador


def obter_verificador(tipo):
    """Retorna a instância do verificador registrado para o tipo."""
    return _VERIFICADORES.get(tipo)


@registrar_verificador
class VerificadorPlanilha(VerificadorBase):
    """Verifica a presença de planilha Office e estrutura básica."""

    tipo = "planilha_office"

    def verificar(self, artefato):
        if not artefato:
            return "fail", {"motivo": "artefato vazio"}
        conteudo = artefato
        if "COLUNA" not in conteudo and "linha" not in conteudo.lower():
            return "fail", {"motivo": "estrutura de planilha ausente"}
        return "pass", {"linhas": conteudo.count("\n") + 1}


@registrar_verificador
class VerificadorLintCodigo(VerificadorBase):
    """Verifica lint básico de código Python gerado."""

    tipo = "lint_python"

    def verificar(self, artefato):
        if not artefato:
            return "fail", {"motivo": "artefato vazio"}
        try:
            compile(artefato, "<agente>", "exec")
            return "pass", {"sintaxe": "ok"}
        except SyntaxError as exc:
            return "fail", {"motivo": "erro de sintaxe", "linha": exc.lineno}


@registrar_verificador
class VerificadorPresencaArquivo(VerificadorBase):
    """Verifica a presença de um arquivo no resultado."""

    tipo = "presenca_arquivo"

    def verificar(self, artefato):
        if not artefato:
            return "fail", {"motivo": "arquivo não gerado"}
        return "pass", {"arquivo": artefato}
