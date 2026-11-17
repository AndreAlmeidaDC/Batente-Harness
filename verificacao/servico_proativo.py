# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de verificação proativa de sessões de agente. | sha256:edf49d52
# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de verificação proativa (Claude Code/Codex style) | sha256:placeholder
"""Serviço de verificação proativa de sessões de agente.

Inspirado no comportamento do Claude Code e Codex: em vez de esperar o
usuário pedir para verificar, o sistema monitora sessões ativas e dispara
verificações de qualidade, PII, custo e compliance automaticamente.

Funciona em duas frentes:
1. **Proativa (fora da sessão)**: task Celery periódica que varre sessões
   em execução e registra `VerificationResult` com feedback quando algo está
   errado.
2. **Reativa (dentro do loop ReAct)**: chamada entre turnos para validar o
   artefato antes de finalizar, com ciclo de correção limitado (máx. 3) e
   feedback progressivo a cada falha.
"""

from __future__ import annotations

import logging
from typing import Any

from verificacao.models import VerificationResult
from verificacao.verificadores import obter_verificador

logger = logging.getLogger(__name__)

LIMITE_CORRECOES = 3

# Feedback progressivo por ciclo de correção
FEEDBACK_POR_CICLO = {
    1: "Erro detectado: {motivo}. Corrija e tente novamente.",
    2: "Erro persistente: {motivo}. Sugestão: revise a estrutura e os requisitos antes de reenviar.",
    3: "Erro esgotado após 3 tentativas: {motivo}. Escalando para aprovação humana ou encerrando com falha.",
}


class ServicoVerificacaoProativa:
    """Executa verificações proativas e reativas com ciclo de correção limitado."""

    def __init__(self, limite_correcoes: int = LIMITE_CORRECOES):
        self.limite = limite_correcoes

    # ------------------------------------------------------------------
    # Verificação proativa (fora da sessão — varredura periódica)
    # ------------------------------------------------------------------

    def varrer_sessoes_ativas(self) -> dict[str, int]:
        """Varre sessões RUNNING/WAITING_FOR_APPROVAL e dispara verificações proativas.

        Retorna contadores de sessões varridas e verificações disparadas.
        """
        from agente_runtime.models import AgentSession

        sessoes = AgentSession.objects.filter(
            status__in=["RUNNING", "WAITING_FOR_APPROVAL"]
        ).select_related("agent_template")

        varridas = 0
        disparadas = 0
        for sessao in sessoes:
            varridas += 1
            try:
                disparadas += self._verificar_sessao(sessao)
            except Exception:  # noqa: BLE001
                logger.exception("[S:%s] Falha na varredura proativa", str(sessao.id)[:8])
        return {"sessoes_varridas": varridas, "verificacoes_disparadas": disparadas}

    def _verificar_sessao(self, sessao) -> int:
        """Executa verificações configuradas no template de uma sessão ativa."""
        confs = self._confs_verificacao(sessao.agent_template)
        if not confs:
            return 0

        servico = ServicoDeVerificacaoInterna(limite_correcoes=self.limite)
        ultima_ai = self._ultima_ai_final(sessao)
        if ultima_ai is None:
            return 0

        conteudo = str(getattr(ultima_ai, "content", ""))
        custo_acumulado = float(sessao.accumulated_cost or 0)
        limite_orcamento = float(sessao.budget_limit or 0)

        cont = 0
        for conf in confs:
            tipo = str(conf.get("tipo") or "")
            ref = str(conf.get("artefato_ref") or conf.get("descricao") or tipo)

            # Monta artefato conforme o tipo de verificador
            artefato = conteudo
            if tipo == "custo_proximo_limite":
                artefato = {"custo": custo_acumulado, "limite": limite_orcamento}
            elif tipo == "compliance_tenant":
                artefato = {
                    "tenant_id": str(sessao.agent_template.department.tenant_id),
                    "acao": conf.get("acao", ""),
                    "plano_ativo": True,  # pode ser refinado com dados reais do tenant
                }

            verificador = obter_verificador(tipo)
            if verificador is None:
                continue

            try:
                status, detalhes = verificador.verificar(artefato)
            except Exception:  # noqa: BLE001
                logger.exception("[S:%s] Verificador %s falhou", str(sessao.id)[:8], tipo)
                continue

            if status != "fail":
                continue

            # Registra falha e injeta feedback para correção
            ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
            VerificationResult.objects.create(
                session=sessao,
                turn=sessao.current_turn,
                artifact_type=tipo,
                artifact_ref=ref,
                status="fail",
                details=detalhes or {},
                correction_cycles=ciclos,
            )
            cont += 1

            # Injeta feedback progressivo no state_data para o próximo turno
            self._injetar_feedback(sessao, tipo, detalhes, ciclos)

        return cont

    # ------------------------------------------------------------------
    # Verificação reativa (dentro do loop ReAct — ciclo de 3)
    # ------------------------------------------------------------------

    def verificar_artefato(
        self, sessao, turn: int, tipo: str, artefato_ref: str, artefato: Any
    ) -> tuple[str, dict]:
        """Executa um verificador e gerencia o ciclo de correção.

        Returns:
            (status, detalhes) — status é "pass" ou "fail".
        """
        verificador = obter_verificador(tipo)
        if verificador is None:
            return "pass", {}

        ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
        status, detalhes = verificador.verificar(artefato)

        VerificationResult.objects.create(
            session=sessao,
            turn=turn,
            artifact_type=tipo,
            artifact_ref=artefato_ref,
            status=status,
            details=detalhes or {},
            correction_cycles=ciclos,
        )

        if status == "fail":
            self._injetar_feedback(sessao, tipo, detalhes, ciculos := ciclos + 1)

        return status, detalhes

    def pode_corrigir(self, sessao, tipo: str) -> bool:
        """True se ainda há ciclos de correção disponíveis para o tipo."""
        ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
        return ciclos < self.limite

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    def _injetar_feedback(self, sessao, tipo: str, detalhes: dict, ciclo: int) -> None:
        """Insere feedback de falha no state_data para o próximo turno do agente."""
        motivo = (
            (detalhes or {}).get("motivo", "motivo desconhecido")
            if isinstance(detalhes, dict)
            else str(detalhes)
        )
        template = FEEDBACK_POR_CICLO.get(min(ciclo, 3), FEEDBACK_POR_CICLO[3])
        feedback = template.format(motivo=motivo)

        state = dict(sessao.state_data or {})
        correcoes = dict(state.get("correction_cycles", {}))
        correcoes[tipo] = ciclo
        state["correction_cycles"] = correcoes

        # Insere uma mensagem de sistema com o feedback para o LLM processar
        mensagens = list(state.get("messages", []))
        from langchain_core.messages import HumanMessage

        mensagens.append(
            HumanMessage(
                content=(
                    "## Feedback de verificação automática\n"
                    f"{feedback}\n\n"
                    "Revise o artefato e corrija antes de entregar novamente."
                )
            )
        )
        state["messages"] = mensagens
        state["status"] = "RUNNING"
        sessao.state_data = state
        sessao.save(update_fields=["state_data"])

        logger.warning(
            "[S:%s] Feedback injetado para correção ciclo %d/%d (tipo=%s)",
            str(sessao.id)[:8],
            ciclo,
            self.limite,
            tipo,
        )

    def _confs_verificacao(self, template) -> list[dict]:
        """Extrai configurações de verificação do template (mesma lógica do runtime)."""
        gates = getattr(template, "gates_config", None)
        if isinstance(gates, dict):
            conf = gates.get("verificacao")
            if isinstance(conf, dict) and conf.get("tipo"):
                return [conf]
        spec = getattr(template, "spec_json", None)
        if isinstance(spec, dict):
            verificadores = spec.get("verificadores")
            if isinstance(verificadores, list):
                return [v for v in verificadores if isinstance(v, dict) and v.get("tipo")]
        return []

    def _ultima_ai_final(self, sessao):
        """Última mensagem final do assistente (sem tool_calls pendentes)."""
        mensagens = sessao.state_data.get("messages", []) if sessao.state_data else []
        for m in reversed(mensagens):
            if isinstance(m, dict):
                if m.get("role") == "assistant" and m.get("content") and not m.get("tool_calls"):
                    return m
            else:
                from langchain_core.messages import AIMessage

                if (
                    getattr(m, "type", "") == "ai"
                    and getattr(m, "content", "")
                    and not getattr(m, "tool_calls", None)
                ):
                    return m
        return None


class ServicoDeVerificacaoInterna:
    """Wrapper interno para reuso da lógica de VerificationResult."""

    def __init__(self, limite_correcoes: int = LIMITE_CORRECOES):
        self.limite = limite_correcoes

    def verificar(self, sessao, turn: int, tipo: str, artefato_ref: str, artefato: Any):
        verificador = obter_verificador(tipo)
        if verificador is None:
            return "pass", {}

        ciclos = sessao.state_data.get("correction_cycles", {}).get(tipo, 0)
        status, detalhes = verificador.verificar(artefato)

        VerificationResult.objects.create(
            session=sessao,
            turn=turn,
            artifact_type=tipo,
            artifact_ref=artefato_ref,
            status=status,
            details=detalhes or {},
            correction_cycles=ciclos,
        )
        return status, detalhes
