# TRACE: 008-alta-coesao-baixo-acoplamento | Testes unitários puros dos guardrails da Política de IA. | sha256:03a5e008
# TRACE: politica-ia | Testes unitários dos guardrails da Política de IA | sha256:pendente
"""Testes unitários puros dos guardrails da Política de IA.

Não dependem de banco de dados: exercitam as funções de decisão com
estados simulados.
"""

from agente_runtime.grafo.politica_guardrails import (
    verificar_a2a,
    verificar_dados_sensiveis,
    verificar_plugin,
    verificar_provedor_llm,
    verificar_rede_externa,
    verificar_skill,
    verificar_tool,
)


def _estado(politica: dict | None = None) -> dict:
    return {"politica_ia": politica or {}}


# ── Provedor LLM ─────────────────────────────────────────────────────────


def test_provedor_nao_autorizado_bloqueado():
    estado = _estado({"provedores_permitidos": ["openai"]})
    ok, motivo = verificar_provedor_llm(estado, "ollama")
    assert ok is False
    assert "não está na lista autorizada" in motivo


def test_provedor_autorizado_passa():
    estado = _estado({"provedores_permitidos": ["openai", "ollama"]})
    ok, motivo = verificar_provedor_llm(estado, "ollama")
    assert ok is True
    assert motivo == ""


def test_sem_provedores_fail_closed():
    estado = _estado({"provedores_permitidos": []})
    ok, motivo = verificar_provedor_llm(estado, "openai")
    assert ok is False
    assert "fail-closed" in motivo


def test_sem_politica_fail_closed():
    estado = _estado(None)
    ok, motivo = verificar_provedor_llm(estado, "openai")
    assert ok is False
    assert "fail-closed" in motivo


# ── Tools ────────────────────────────────────────────────────────────────


def test_tool_categoria_nao_permitida_bloqueada():
    estado = _estado({"categorias_tools_permitidas": ["leitura"]})
    ok, motivo = verificar_tool(estado, "busca_web", categoria="escrita")
    assert ok is False
    assert "não está autorizada" in motivo


def test_tool_proibida_prevale_sobre_permissao():
    estado = _estado(
        {
            "categorias_tools_permitidas": ["escrita"],
            "tools_proibidas": ["exclusao_banco"],
        }
    )
    ok, motivo = verificar_tool(estado, "exclusao_banco", categoria="escrita")
    assert ok is False
    assert "proibidas" in motivo


def test_tool_permitida_passa():
    estado = _estado({"categorias_tools_permitidas": ["leitura"]})
    ok, motivo = verificar_tool(estado, "busca_web", categoria="leitura")
    assert ok is True
    assert motivo == ""


def test_sem_categorias_fail_closed():
    estado = _estado({"categorias_tools_permitidas": []})
    ok, motivo = verificar_tool(estado, "qualquer_coisa", categoria="leitura")
    assert ok is False
    assert "fail-closed" in motivo


def test_tool_sem_categoria_fail_closed():
    estado = _estado({"categorias_tools_permitidas": ["leitura"]})
    ok, motivo = verificar_tool(estado, "tool_sem_categoria", categoria=None)
    assert ok is False
    assert "sem categoria" in motivo


def test_tool_nao_nativa_sem_categoria_com_apenas_nativas_permitidas_bloqueada():
    estado = _estado({"tools_nativas_permitidas": ["calcular"]})
    ok, motivo = verificar_tool(estado, "mcp_servidor__tool", categoria=None)
    assert ok is False
    assert "sem categoria" in motivo


def test_tool_nativa_permitida_sem_categoria_passa():
    estado = _estado({"tools_nativas_permitidas": ["calcular"]})
    ok, motivo = verificar_tool(estado, "calcular", categoria=None)
    assert ok is True
    assert motivo == ""


# ── A2A ──────────────────────────────────────────────────────────────────


def test_a2a_desabilitado_bloqueado():
    estado = _estado({"a2a_habilitado": False})
    ok, motivo = verificar_a2a(estado, "http://agente-externo.example.com")
    assert ok is False
    assert "não está habilitado" in motivo


def test_a2a_auth_none_bloqueado():
    estado = _estado({"a2a_habilitado": True, "a2a_autenticacao_obrigatoria": True})
    ok, motivo = verificar_a2a(estado, "http://agente.example.com", auth_type="none")
    assert ok is False
    assert "autenticação" in motivo


def test_a2a_endpoint_nao_permitido_bloqueado():
    estado = _estado(
        {
            "a2a_habilitado": True,
            "a2a_autenticacao_obrigatoria": False,
            "a2a_endpoints_permitidos": ["agente-interno.example.com"],
        }
    )
    ok, motivo = verificar_a2a(estado, "http://agente-malicioso.example.com")
    assert ok is False
    assert "não está na lista" in motivo


def test_a2a_valido_passa():
    estado = _estado(
        {
            "a2a_habilitado": True,
            "a2a_autenticacao_obrigatoria": False,
            "a2a_endpoints_permitidos": ["agente-externo.example.com"],
        }
    )
    ok, motivo = verificar_a2a(
        estado, "http://agente-externo.example.com/task", auth_type="api_key"
    )
    assert ok is True
    assert motivo == ""


# ── Plugins ──────────────────────────────────────────────────────────────


def test_plugin_desabilitado_bloqueado():
    estado = _estado({"plugin_habilitado": False})
    ok, motivo = verificar_plugin(estado, "baixo", [], tem_checksum=True)
    assert ok is False
    assert "não estão habilitados" in motivo


def test_plugin_classificacao_acima_maxima_bloqueado():
    estado = _estado(
        {
            "plugin_habilitado": True,
            "plugin_classificacao_maxima": "medio",
        }
    )
    ok, motivo = verificar_plugin(estado, "critico", [], tem_checksum=True)
    assert ok is False
    assert "acima do máximo" in motivo


def test_plugin_sem_checksum_bloqueado():
    estado = _estado(
        {
            "plugin_habilitado": True,
            "plugin_classificacao_maxima": "critico",
            "plugin_checksum_obrigatorio": True,
        }
    )
    ok, motivo = verificar_plugin(estado, "baixo", [], tem_checksum=False)
    assert ok is False
    assert "Checksum" in motivo


def test_plugin_permissao_nao_permitida_bloqueada():
    estado = _estado(
        {
            "plugin_habilitado": True,
            "plugin_classificacao_maxima": "critico",
            "plugin_checksum_obrigatorio": False,
            "plugin_permissoes_permitidas": ["sandbox:execute"],
        }
    )
    ok, motivo = verificar_plugin(estado, "baixo", ["network:egress"], tem_checksum=True)
    assert ok is False
    assert "não está autorizada" in motivo


def test_plugin_valido_passa():
    estado = _estado(
        {
            "plugin_habilitado": True,
            "plugin_classificacao_maxima": "critico",
            "plugin_checksum_obrigatorio": False,
            "plugin_permissoes_permitidas": ["sandbox:execute", "network:egress"],
        }
    )
    ok, motivo = verificar_plugin(estado, "baixo", ["sandbox:execute"], tem_checksum=True)
    assert ok is True
    assert motivo == ""


def test_plugin_classificacao_desconhecida_fail_closed():
    estado = _estado({"plugin_habilitado": True, "plugin_classificacao_maxima": "critico"})
    ok, motivo = verificar_plugin(estado, "desconhecida", [], tem_checksum=True)
    assert ok is False
    assert "desconhecida" in motivo


def test_plugin_maximo_invalido_cai_para_menor_privilegio():
    estado = _estado({"plugin_habilitado": True, "plugin_classificacao_maxima": "invalida"})
    ok, motivo = verificar_plugin(estado, "medio", [], tem_checksum=True)
    assert ok is False
    assert "acima do máximo" in motivo


# ── Skills ───────────────────────────────────────────────────────────────


def test_skill_desabilitada_bloqueada():
    estado = _estado({"skill_habilitada": False})
    ok, motivo = verificar_skill(estado, "", [], is_system=True)
    assert ok is False
    assert "não estão habilitadas" in motivo


def test_skill_padrao_perigoso_bloqueado():
    estado = _estado({"skill_habilitada": True, "skill_scan_estatico_obrigatorio": True})
    ok, motivo = verificar_skill(estado, "import os; os.system('rm -rf /')", [], is_system=True)
    assert ok is False
    assert "padrão perigo" in motivo


def test_skill_dependencia_nao_aprovada_bloqueada():
    estado = _estado(
        {
            "skill_habilitada": True,
            "skill_scan_estatico_obrigatorio": False,
            "skill_dependencias_aprovadas": ["pandas"],
        }
    )
    ok, motivo = verificar_skill(estado, "codigo seguro", ["requests"], is_system=True)
    assert ok is False
    assert "não está na lista aprovada" in motivo


def test_skill_valida_passa():
    estado = _estado(
        {
            "skill_habilitada": True,
            "skill_scan_estatico_obrigatorio": False,
            "skill_dependencias_aprovadas": ["pandas", "requests"],
        }
    )
    ok, motivo = verificar_skill(estado, "codigo seguro", ["pandas"], is_system=True)
    assert ok is True
    assert motivo == ""


# ── Dados sensíveis ─────────────────────────────────────────────────────


def test_dados_sensiveis_externo_bloqueado():
    estado = _estado({"dados_sensiveis_externo_permitido": False})
    ok, motivo = verificar_dados_sensiveis(
        estado, contem_dados_sensiveis=True, provedor_externo=True
    )
    assert ok is False
    assert "não está permitido" in motivo


def test_dados_sensiveis_sem_provedor_externo_passa():
    estado = _estado({"dados_sensiveis_externo_permitido": False})
    ok, motivo = verificar_dados_sensiveis(
        estado, contem_dados_sensiveis=True, provedor_externo=False
    )
    assert ok is True


# ── Rede externa ─────────────────────────────────────────────────────────


def test_rede_externa_nao_permitida_bloqueada():
    estado = _estado({"rede_externa_permitida": False})
    ok, motivo = verificar_rede_externa(estado)
    assert ok is False
    assert "não está permitida" in motivo


def test_rede_externa_permitida_passa():
    estado = _estado({"rede_externa_permitida": True})
    ok, motivo = verificar_rede_externa(estado)
    assert ok is True


# ── Fail-closed das listas vazias + normalização ────────────────────────


def test_a2a_sem_dominios_fail_closed():
    """A2A habilitado sem domínios explícitos não delega para lugar nenhum."""
    estado = _estado({"a2a_habilitado": True, "a2a_endpoints_permitidos": []})
    ok, motivo = verificar_a2a(estado, "http://agente.example.com")
    assert ok is False
    assert "Nenhum domínio" in motivo


def test_a2a_porta_ignorada_na_comparacao():
    """Porta não é critério de política: localhost:9999 casa com 'localhost'."""
    estado = _estado(
        {
            "a2a_habilitado": True,
            "a2a_autenticacao_obrigatoria": False,
            "a2a_endpoints_permitidos": ["localhost"],
        }
    )
    ok, motivo = verificar_a2a(estado, "http://localhost:9999/a2a")
    assert ok is True, motivo


def test_skill_dependencias_sem_aprovadas_fail_closed():
    """Lista aprovada vazia não aprova nenhuma dependência."""
    estado = _estado({"skill_habilitada": True, "skill_dependencias_aprovadas": []})
    ok, motivo = verificar_skill(estado, "codigo seguro", ["pandas"], is_system=True)
    assert ok is False
    assert "não está na lista aprovada" in motivo


def test_skill_dependencia_com_versao_casa_com_aprovada():
    """Exigência com versão ('numpy>=1.0') casa com o nome aprovado ('numpy')."""
    estado = _estado(
        {
            "skill_habilitada": True,
            "skill_dependencias_aprovadas": ["numpy"],
        }
    )
    ok, motivo = verificar_skill(estado, "codigo seguro", ["numpy>=1.0"], is_system=True)
    assert ok is True, motivo


def test_skill_apenas_sistema_bloqueia_padrao_perigoso_do_tenant():
    """skill_apenas_sistema_sensivel aplica o scan para skills do tenant."""
    estado = _estado(
        {
            "skill_habilitada": True,
            "skill_scan_estatico_obrigatorio": False,
            "skill_apenas_sistema_sensivel": True,
        }
    )
    ok, motivo = verificar_skill(estado, "import os; os.system('id')", [], is_system=False)
    assert ok is False
    assert "skills do sistema" in motivo


def test_skill_apenas_sistema_permite_skill_de_sistema():
    """Skills do sistema passam mesmo com o scan estático desligado."""
    estado = _estado(
        {
            "skill_habilitada": True,
            "skill_scan_estatico_obrigatorio": False,
            "skill_apenas_sistema_sensivel": True,
        }
    )
    ok, motivo = verificar_skill(estado, "import os; os.system('id')", [], is_system=True)
    assert ok is True, motivo
