# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da verificação de artefato registrada e visível (T149). | sha256:456cdd9e
"""Testes da verificação de artefato registrada e visível (T149).

Cobertura:
- ``_confs_verificacao`` (forma legada dict vs ``spec_json.verificadores``)
- ``_verificar_artifacto`` (pass/fail, verificador desconhecido, best-effort)
- Visibilidade da falha: step no live_status + ``AgentTraceEvent``
- ``_persistir`` executa a verificação antes do save (step persiste)

Nenhum teste roda nesta etapa — validação conjunta ao final.
"""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage

from agente_runtime.grafo.react_loop_helpers import (
    _confs_verificacao,
    _persistir,
    _verificar_artifacto,
)
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent
from multi_tenant.models import Department, Tenant
from verificacao.models import VerificationResult


@pytest.fixture
def cenario(db):
    tenant = Tenant.objects.create(name="PME Verificação")
    depto = Department.objects.create(tenant=tenant, name="Qualidade")
    template = AgentTemplate.objects.create(
        department=depto,
        name="Agente Verificação",
        life_status="ATIVO",
        gates_config={},
        spec_json={},
    )
    sessao = AgentSession.objects.create(agent_template=template, max_turns=3, status="RUNNING")
    return {"tenant": tenant, "depto": depto, "template": template, "sessao": sessao}


def _ai(conteudo: str) -> AIMessage:
    return AIMessage(content=conteudo, id="ai-final")


class TestConfsVerificacao:
    """Resolução da configuração: legado dict tem prioridade sobre spec."""

    def test_sem_config_retorna_vazio(self, cenario):
        assert _confs_verificacao(cenario["template"]) == []

    def test_forma_legada_dict(self, cenario):
        cenario["template"].gates_config = {
            "verificacao": {"tipo": "lint_python", "descricao": "código gerado"}
        }
        confs = _confs_verificacao(cenario["template"])
        assert len(confs) == 1 and confs[0]["tipo"] == "lint_python"

    def test_caminho_real_spec_json_com_gates_lista(self, cenario):
        cenario["template"].gates_config = [{"nome": "gate", "tipo": "aprovacao"}]
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]
        }
        confs = _confs_verificacao(cenario["template"])
        assert confs == [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]

    def test_legada_tem_prioridade_sobre_spec(self, cenario):
        cenario["template"].gates_config = {"verificacao": {"tipo": "lint_python"}}
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "presenca_arquivo", "artefato_ref": "x"}]
        }
        confs = _confs_verificacao(cenario["template"])
        assert len(confs) == 1 and confs[0]["tipo"] == "lint_python"

    def test_verificador_sem_tipo_e_filtrado(self, cenario):
        cenario["template"].spec_json = {"verificadores": [{"artefato_ref": "x"}, {"tipo": ""}]}
        assert _confs_verificacao(cenario["template"]) == []


class TestVerificarArtifacto:
    """Execução das verificações com registro e visibilidade da falha."""

    def test_pass_registra_verification_result(self, cenario):
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]
        }
        sessao = cenario["sessao"]
        _verificar_artifacto(sessao, _ai("print('ok')"))
        resultado = VerificationResult.objects.get(session=sessao)
        assert resultado.status == "pass"
        assert resultado.artifact_type == "lint_python"
        assert not AgentTraceEvent.objects.filter(tipo="verificacao").exists()

    def test_fail_registra_e_fica_visivel(self, cenario):
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]
        }
        sessao = cenario["sessao"]
        live = {"phase": "idle", "steps": []}
        _verificar_artifacto(sessao, _ai("def (:  # sintaxe quebrada"), live=live)
        resultado = VerificationResult.objects.get(session=sessao)
        assert resultado.status == "fail"
        passos = [s for s in live["steps"] if s["type"] == "verificacao"]
        assert len(passos) == 1 and passos[0]["result"] == "fail"
        evento = AgentTraceEvent.objects.get(tipo="verificacao")
        assert evento.no == "lint_python"

    def test_verificador_desconhecido_nao_quebra(self, cenario):
        cenario["template"].spec_json = {"verificadores": [{"tipo": "schema"}]}
        _verificar_artifacto(cenario["sessao"], _ai("qualquer resposta"))
        assert not VerificationResult.objects.exists()

    def test_sem_config_nao_registra_nada(self, cenario):
        live = {"phase": "idle", "steps": []}
        _verificar_artifacto(cenario["sessao"], _ai("def (:"), live=live)
        assert not VerificationResult.objects.exists()
        assert live["steps"] == []

    def test_sem_resposta_final_nao_faz_nada(self, cenario):
        cenario["template"].spec_json = {"verificadores": [{"tipo": "lint_python"}]}
        _verificar_artifacto(cenario["sessao"], None)
        assert not VerificationResult.objects.exists()

    def test_live_none_mantem_best_effort(self, cenario):
        cenario["template"].spec_json = {"verificadores": [{"tipo": "lint_python"}]}
        _verificar_artifacto(cenario["sessao"], _ai("def (:"), live=None)
        assert VerificationResult.objects.filter(status="fail").exists()

    def test_excecao_no_verificador_nao_propaga(self, cenario, monkeypatch):
        from verificacao.servico import ServicoDeVerificacao

        def _explodir(self, sessao, turn, tipo, artefato_ref, artefato):
            raise RuntimeError("verificador quebrado")

        monkeypatch.setattr(ServicoDeVerificacao, "verificar", _explodir)
        cenario["template"].spec_json = {"verificadores": [{"tipo": "lint_python"}]}
        _verificar_artifacto(cenario["sessao"], _ai("resposta"), live=None)


class TestPersistExecutaVerificacao:
    """``_persistir`` roda a verificação antes do save (step fica visível)."""

    def test_fail_sobe_para_state_data(self, cenario):
        cenario["template"].gates_config = [{"nome": "gate", "tipo": "aprovacao"}]
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]
        }
        cenario["template"].save(update_fields=["gates_config", "spec_json"])
        sessao = cenario["sessao"]
        resultado = {
            "status": "COMPLETED",
            "messages": [_ai("def (:")],
            "current_turn": 1,
            "accumulated_cost": 0.01,
            "live_status": {"phase": "idle", "steps": []},
            "session_id": str(sessao.id),
            "tenant_id": str(cenario["tenant"].id),
        }
        _persistir(None, sessao, resultado)

        sessao.refresh_from_db()
        assert sessao.status == "COMPLETED"
        assert VerificationResult.objects.filter(session=sessao, status="fail").exists()
        passos = [
            s for s in sessao.state_data["live_status"]["steps"] if s["type"] == "verificacao"
        ]
        assert len(passos) == 1 and passos[0]["result"] == "fail"

    def test_pass_nao_gera_step_de_falha(self, cenario):
        cenario["template"].spec_json = {
            "verificadores": [{"tipo": "lint_python", "artefato_ref": "codigo.py"}]
        }
        cenario["template"].save(update_fields=["spec_json"])
        sessao = cenario["sessao"]
        resultado = {
            "status": "COMPLETED",
            "messages": [_ai("print('ok')")],
            "current_turn": 1,
            "accumulated_cost": 0.0,
            "live_status": {"phase": "idle", "steps": []},
            "session_id": str(sessao.id),
        }
        _persistir(None, sessao, resultado)

        sessao.refresh_from_db()
        assert sessao.status == "COMPLETED"
        assert VerificationResult.objects.filter(session=sessao, status="pass").exists()
        assert not AgentTraceEvent.objects.filter(tipo="verificacao").exists()
