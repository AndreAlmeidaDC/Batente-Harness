# TRACE: 008-alta-coesao-baixo-acoplamento | Verificadores de artefatos gerados pelo agente. | sha256:9eac07e6
"""Verificadores de artefatos gerados pelo agente.

Cada verificador recebe o artefato produzido e devolve (ok, detalhes).
São plugáveis via registry, permitindo novos tipos sem mexer no runtime.
"""

import logging
import re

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


@registrar_verificador
class VerificadorQualidadeResposta(VerificadorBase):
    """Verifica se a resposta do agente é coerente com a solicitação (heurística).

    Não chama LLM (evita custo infinito): usa heurísticas de tamanho, presença
    de lugar-comum de erro e estrutura mínima. Pode ser estendido para LLM-as-judge.
    """

    tipo = "qualidade_resposta"

    def verificar(self, artefato):
        if not artefato:
            return "fail", {"motivo": "resposta vazia"}
        texto = str(artefato).strip()
        if len(texto) < 10:
            return "fail", {"motivo": "resposta muito curta (< 10 chars)"}
        # Detecta placeholders de erro comuns do LLM
        placeholders = [
            "não sei como",
            "não consigo",
            "desculpe, não",
            "não tenho informações",
            "erro ao gerar",
        ]
        lower = texto.lower()
        for ph in placeholders:
            if ph in lower:
                return "fail", {"motivo": f"resposta indica incapacidade: '{ph}'"}
        return "pass", {"chars": len(texto)}


@registrar_verificador
class VerificadorPII(VerificadorBase):
    """Detecta dados pessoais sensíveis (PII) no artefato (LGPD/PL 2338)."""

    tipo = "pii_detectado"

    PADROES = {
        "cpf": r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
        "cnpj": r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b",
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "telefone": r"\b\(?\d{2}\)?\s?\d{4,5}-?\d{4}\b",
        "cartao": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
    }

    def verificar(self, artefato):
        if not artefato:
            return "pass", {}
        texto = str(artefato)
        encontrados = []
        for nome, padrao in self.PADROES.items():
            matches = re.findall(padrao, texto)
            if matches:
                encontrados.append(f"{nome}: {len(matches)} ocorrência(s)")
        if encontrados:
            return "fail", {"motivo": "PII detectado", "detalhes": encontrados}
        return "pass", {}


@registrar_verificador
class VerificadorCustoProximoLimite(VerificadorBase):
    """Verifica se o custo acumulado da sessão está próximo do limite."""

    tipo = "custo_proximo_limite"

    def verificar(self, artefato):
        # artefato é esperado como dict com 'custo' e 'limite'
        if not isinstance(artefato, dict):
            return "pass", {}
        custo = float(artefato.get("custo", 0) or 0)
        limite = float(artefato.get("limite", 0) or 0)
        if limite <= 0:
            return "pass", {}
        if custo / limite >= 0.9:
            return "fail", {
                "motivo": f"custo ${custo:.4f} atingiu 90% do limite ${limite:.2f}",
                "custo": custo,
                "limite": limite,
            }
        return "pass", {"custo": custo, "limite": limite}


@registrar_verificador
class VerificadorComplianceTenant(VerificadorBase):
    """Verifica se o tenant tem permissão para ações de rede/sandbox."""

    tipo = "compliance_tenant"

    def verificar(self, artefato):
        if not isinstance(artefato, dict):
            return "pass", {}
        tenant_id = artefato.get("tenant_id")
        acao = artefato.get("acao", "")
        if not tenant_id:
            return "pass", {}
        # Heurística: ações de rede/sandbox exigem tenant ativo com plano pago
        acoes_restritas = {"network:egress", "sandbox:execute", "fs:write"}
        if acao in acoes_restritas:
            plano_ativo = artefato.get("plano_ativo", False)
            if not plano_ativo:
                return "fail", {
                    "motivo": f"tenant não autorizado para ação '{acao}' (plano inativo/sem BYOK)"
                }
        return "pass", {}
