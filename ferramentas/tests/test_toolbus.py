# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do ToolBus: registro, allowlist, execução, auditoria e sandbox. | sha256:088262a7
"""Testes do ToolBus: registro, allowlist, execução, auditoria e sandbox."""

import csv
import shutil

import pytest
from langchain_core.tools import StructuredTool

from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent
from ferramentas import toolbus
from ferramentas.models import ToolCallLog
from ferramentas.toolbus import (
    ToolBus,
    obter_ferramenta,
)
from ferramentas.visualizacao import gerar_html, normalizar_dados
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture(autouse=True)
def _sandbox_isolada_toolbus(tmp_path, settings):
    """Isola a sandbox em tmp_path (mesma razão de SANDBOX_BASE)."""
    settings.SANDBOX_BASE = tmp_path / "sandbox"
    yield
    shutil.rmtree(tmp_path / "sandbox", ignore_errors=True)


@pytest.fixture
def tenant_dept(db):
    tenant = Tenant.objects.create(name="ToolBus Teste", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Financeiro")
    return tenant, dept


@pytest.fixture
def sessao(tenant_dept, db):
    from django.contrib.auth.models import User

    tenant, dept = tenant_dept
    user = User.objects.create_user(username="ferr", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente Financeiro",
        tool_allowlist=["analise_sql", "file_skill_office"],
    )
    return AgentSession.objects.create(agent_template=agente, employee=emp, status="RUNNING")


def _contexto(sessao):
    return {
        "session": sessao,
        "session_id": str(sessao.id),
        "turn": 1,
        "tenant_id": str(sessao.employee.department.tenant_id),
        "department_id": str(sessao.employee.department_id),
        "employee_id": str(sessao.employee_id),
    }


# -- registro e allowlist ----------------------------------------------------


def test_registro_contem_ferramentas_esperadas():
    nomes = toolbus.nomes_disponiveis()
    assert "analise_sql" in nomes
    assert "gerar_visualizacao" in nomes
    assert "supervisao_departamento" in nomes
    assert "comm_skill" in nomes
    assert "file_skill_office" in nomes
    assert "web_skill" in nomes


def test_allowlist_filtra_ferramentas(sessao):
    bus = ToolBus(_contexto(sessao))
    permitidas = bus.permitidas(["analise_sql"])
    nomes = [t.nome for t in permitidas]
    # HARNESS_TOOLS sempre incluidas + a tool listada
    assert "analise_sql" in nomes
    assert "file_skill_office" in nomes  # harness
    assert "calcular" in nomes  # harness


def test_allowlist_vazia_libera_builtin_mas_nao_mcp(sessao):
    bus = ToolBus(_contexto(sessao))
    permitidas = bus.permitidas([])
    nomes = [t.nome for t in permitidas]
    assert "analise_sql" in nomes
    assert all(t.categoria != "mcp" for t in permitidas)


def test_tools_langchain_gera_structured_tools(sessao):
    bus = ToolBus(_contexto(sessao))
    tools = bus.tools_langchain(["analise_sql", "supervisao_departamento"])
    assert all(isinstance(t, StructuredTool) for t in tools)
    nomes = {t.name for t in tools}
    # HARNESS_TOOLS sempre incluidas + as tools listadas
    assert "analise_sql" in nomes
    assert "supervisao_departamento" in nomes
    assert "file_skill_office" in nomes  # harness


# -- execução -----------------------------------------------------------------


def test_analise_sql_executa_consulta_real(sessao, tmp_path):
    arquivo = tmp_path / "vendas.csv"
    with arquivo.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["mes", "total"])
        writer.writerow(["jan", 10])
        writer.writerow(["fev", 20])
    from ferramentas.duckdb_engine import registrar_arquivo

    tabela = f"vendas_{sessao.id.hex[:6]}"
    contexto = _contexto(sessao)
    registrar_arquivo(caminho=str(arquivo), nome_tabela=tabela, tenant_id=contexto["tenant_id"])
    bus = ToolBus(contexto)
    resultado = bus.executar(
        obter_ferramenta("analise_sql"),
        {"consulta": f"SELECT mes, total FROM {tabela} ORDER BY total DESC"},
    )
    assert resultado["colunas"] == ["mes", "total"]
    assert resultado["linhas"][0]["mes"] == "fev"


def test_analise_sql_bloqueia_escrita(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(obter_ferramenta("analise_sql"), {"consulta": "DROP TABLE financeiro"})
    assert "erro" in resultado
    assert "somente leitura" in resultado["erro"].lower()


def test_gerar_visualizacao_gera_html(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(
        obter_ferramenta("gerar_visualizacao"),
        {
            "dados": [{"mes": "jan", "total": 5}, {"mes": "fev", "total": 8}],
            "coluna_rotulo": "mes",
            "coluna_valor": "total",
            "tipo": "barra",
            "titulo": "Vendas",
        },
    )
    assert "<svg" in resultado["html"]
    assert resultado["registros"] == 2


def test_gerar_visualizacao_sem_dados(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(obter_ferramenta("gerar_visualizacao"), {"dados": []})
    assert "erro" in resultado


def test_visualizacao_normalizacao_e_html():
    dados = normalizar_dados([{"mes": "jan", "total": 5}], "mes", "total")
    assert dados == [{"_rotulo": "jan", "_valor": 5}]
    html = gerar_html(dados, tipo="pizza", titulo="Teste")
    assert "<svg" in html


def test_argumentos_invalidos_sao_rejeitados(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(obter_ferramenta("analise_sql"), {"limite": -1})
    assert "erro" in resultado


def test_file_skill_office_bloqueia_traversal(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(
        obter_ferramenta("file_skill_office"),
        {"acao": "criar", "caminho": "../fora.txt", "conteudo": "x"},
    )
    assert "erro" in resultado


# -- auditoria ----------------------------------------------------------------


def test_execucao_audita_tool_call_log_e_trace(sessao):
    bus = ToolBus(_contexto(sessao))
    resultado = bus.executar(
        obter_ferramenta("file_skill_office"),
        {"acao": "criar", "caminho": "relatorios/teste.txt", "conteudo": "oi"},
    )
    assert resultado["acao"] == "criar"
    log = ToolCallLog.objects.get(session=sessao, tool_name="file_skill_office")
    assert log.status == "done"
    assert log.duration_ms >= 0
    trace = AgentTraceEvent.objects.get(session=sessao, tipo="tool")
    assert trace.detalhe["ferramenta"] == "file_skill_office"


def test_ferramenta_nao_encontrada():
    import pytest as _pytest

    with _pytest.raises(toolbus.FerramentaNaoEncontrada):
        obter_ferramenta("nao_existe")
