# TRACE: 008-alta-coesao-baixo-acoplamento | URLs da interface no-code. | sha256:5b12312f
"""URLs da interface no-code."""

from django.urls import path
from django.views.generic import RedirectView

from agent_designer import (
    views as designer_views,
)
from agent_designer import (
    views_agendamento,
    views_auditoria,
    views_chat_teste,
)

from . import (
    views,
    views_billing,
    views_config,
    views_conhecimento,
    views_email_config,
    views_equipe,
    views_governanca,
    views_ia,
    views_painel,
    views_tools,
)
from .views import compliance as views_compliance

app_name = "interface_no_code"

urlpatterns = [
    # Onboarding
    path("registro/", views.registro, name="registro"),
    # LGPD — direitos do titular (Art. 18)
    path("compresa/", views_compliance.portal_titular, name="compresa_portal"),
    path("compresa/confirmar/", views_compliance.confirma_tratamento, name="compresa_confirmar"),
    path("compresa/exportar/", views_compliance.exportar_dados_view, name="compresa_exportar"),
    path("compresa/corrigir/", views_compliance.correcao_dados, name="compresa_corrigir"),
    path("compresa/eliminar/", views_compliance.eliminar_dados_view, name="compresa_eliminar"),
    path("compresa/dpia/", views_compliance.gerar_dpia_view, name="compresa_dpia"),
    # Operacao
    path("", views.home, name="home"),
    path("chat/", views.chat_agente, name="chat_agente"),
    path("chat/nova/", views.nova_sessao, name="nova_sessao"),
    path("chat/<uuid:session_id>/", views.chat_agente, name="chat_agente_sessao"),
    path("chat/<uuid:session_id>/encerrar/", views.encerrar_sessao, name="encerrar_sessao"),
    path("chat/<uuid:session_id>/retry/", views.retry_sessao, name="retry_sessao"),
    path("chat/<uuid:session_id>/ajax/", views.chat_status_ajax, name="chat_status_ajax"),
    path("inbox/", views.inbox_aprovacao, name="inbox_aprovacao"),
    path("inbox/<uuid:request_id>/<str:acao>/", views.decidir_aprovacao, name="decidir_aprovacao"),
    path("sessao/<uuid:session_id>/", views.relatorio_sessao, name="relatorio_sessao"),
    path(
        "sessao/<uuid:session_id>/artefatos/<uuid:artifact_id>/download/",
        views.download_artefato_sessao,
        name="download_artefato_sessao",
    ),
    # Designer (delegado a agent_designer)
    path("designer/", designer_views.designer_list, name="designer"),
    path("designer/novo/", designer_views.criar_agente_wizard, name="criar_agente_wizard"),
    path("designer/criar/", designer_views.criar_agente_wizard, name="criar_agente"),
    path(
        "designer/<uuid:template_id>/compilar/",
        designer_views.compilar_skill,
        name="compilar_skill",
    ),
    path("designer/<uuid:template_id>/editar/", designer_views.editar_agente, name="editar_agente"),
    path(
        "designer/<uuid:template_id>/auditoria/",
        views_auditoria.auditoria_agente,
        name="auditoria_agente",
    ),
    path(
        "designer/<uuid:template_id>/agendamentos/",
        views_agendamento.agendamentos_agente,
        name="agendamentos_agente",
    ),
    path(
        "designer/<uuid:template_id>/agendamentos/novo/",
        views_agendamento.agendamento_novo,
        name="agendamento_novo",
    ),
    path(
        "designer/<uuid:template_id>/agendamentos/<uuid:agendamento_id>/status/",
        views_agendamento.agendamento_status,
        name="agendamento_status",
    ),
    path(
        "designer/<uuid:template_id>/agendamentos/<uuid:agendamento_id>/executar/",
        views_agendamento.agendamento_executar,
        name="agendamento_executar",
    ),
    path(
        "designer/<uuid:template_id>/execucoes/<int:execucao_id>/",
        views_agendamento.execucao_detalhe,
        name="execucao_detalhe",
    ),
    # Chat teste — antes do catch-all <str:acao>: "chat-teste" casaria com
    # status_agente (redirect "Acao invalida") e as rotas ficariam inalcançáveis (T166)
    path("designer/<uuid:template_id>/chat-teste/", views_chat_teste.chat_teste, name="chat_teste"),
    path(
        "designer/<uuid:template_id>/chat-teste-logs/",
        views_chat_teste.chat_teste_logs,
        name="chat_teste_logs",
    ),
    path(
        "designer/<uuid:template_id>/<str:acao>/",
        designer_views.status_agente,
        name="status_agente",
    ),
    # LLM helpers
    path("api/melhorar-texto/", views.melhorar_texto, name="melhorar_texto"),
    path("api/listar-conhecimento/", views.listar_conhecimento, name="listar_conhecimento"),
    path("api/upload-conhecimento/", views.upload_conhecimento, name="upload_conhecimento"),
    # Configuracoes LLM (mantem para config BYOK global)
    # Item 4: a única tela BYOK é a de Billing; a rota antiga só redireciona.
    path(
        "config/byok/",
        RedirectView.as_view(pattern_name="interface_no_code:byok", permanent=False),
        name="configuracoes_byok",
    ),
    path("billing/byok/", views_billing.byok, name="byok"),
    path("config/llm/", views_billing.llm_configs, name="llm_configs"),
    path("config/llm/novo/", views_billing.llm_config_form, name="llm_config_novo"),
    path(
        "config/llm/<uuid:config_id>/editar/",
        views_billing.llm_config_form,
        name="llm_config_editar",
    ),
    path("governanca/", views_governanca.governanca, name="governanca"),
    path("governanca/departamentos/", views_governanca.departamentos, name="departamentos"),
    path(
        "governanca/departamentos/novo/",
        views_governanca.departamento_form,
        name="departamento_novo",
    ),
    path("governanca/presets/", views_governanca.presets, name="presets"),
    path(
        "governanca/presets/<slug:slug>/ativar/",
        views_governanca.ativar_preset,
        name="presets_ativar",
    ),
    path(
        "governanca/departamentos/<uuid:departamento_id>/editar/",
        views_governanca.departamento_form,
        name="departamento_editar",
    ),
    path("governanca/usuarios/", views_governanca.usuarios, name="usuarios"),
    path("governanca/usuarios/novo/", views_governanca.usuario_form, name="usuario_novo"),
    path(
        "governanca/usuarios/<uuid:user_id>/editar/",
        views_governanca.usuario_form,
        name="usuario_editar",
    ),
    path(
        "governanca/usuarios/<uuid:user_id>/status/",
        views_governanca.usuario_status,
        name="usuario_status",
    ),
    path("governanca/niveis/", views_governanca.niveis, name="niveis"),
    path("governanca/niveis/novo/", views_governanca.nivel_form, name="nivel_novo"),
    path(
        "governanca/niveis/<uuid:nivel_id>/editar/",
        views_governanca.nivel_form,
        name="nivel_editar",
    ),
    # Tools REST
    path("tools-rest/", views_tools.tool_rest_lista, name="tool_rest_lista"),
    path("tools-rest/nova/", views_tools.tool_rest_form, name="tool_rest_nova"),
    path("tools-rest/<uuid:tool_id>/editar/", views_tools.tool_rest_form, name="tool_rest_editar"),
    path(
        "tools-rest/<uuid:tool_id>/testar/", views_tools.tool_rest_testar, name="tool_rest_testar"
    ),
    path(
        "tools-rest/<uuid:tool_id>/excluir/",
        views_tools.tool_rest_excluir,
        name="tool_rest_excluir",
    ),
    # Configuracoes
    path("config/", views_config.configuracoes, name="configuracoes"),
    path("config/rag/", views_config.configuracoes_rag, name="configuracoes_rag"),
    path(
        "config/departamento/novo/",
        views_config.configuracoes_departamento,
        name="configuracoes_departamento_novo",
    ),
    path(
        "config/departamento/<uuid:dept_id>/editar/",
        views_config.configuracoes_departamento,
        name="configuracoes_departamento",
    ),
    # Base de conhecimento
    path("conhecimento/", views_conhecimento.documentos, name="conhecimento"),
    path("conhecimento/enviar/", views_conhecimento.enviar_documento, name="conhecimento_enviar"),
    path(
        "conhecimento/<uuid:documento_id>/",
        views_conhecimento.documento_detalhe,
        name="conhecimento_detalhe",
    ),
    # Painel / Seguranca
    path("painel/", views_painel.painel_custos, name="painel_custos"),
    path("painel/seguranca/", views_painel.painel_seguranca, name="painel_seguranca"),
    # Orquestracao Original (Legado)
    path("orquestracao/", views.painel_orquestracao, name="painel_orquestracao"),
    # Equipe Digital (PME)
    path("equipe/", views_equipe.equipe_organograma, name="equipe_organograma"),
    path("equipe/contratar/", views_equipe.equipe_contratar, name="equipe_contratar"),
    path("equipe/status/", views_equipe.equipe_status_execucao, name="equipe_status_execucao"),
    path("equipe/mover/", views_equipe.mover_agente, name="mover_agente"),
    # Configuração de email por usuário (IMAP/SMTP para gatilho EMAIL de tarefas)
    path(
        "email-config/",
        views_email_config.lista,
        name="email_config_list",
    ),
    path(
        "email-config/novo/",
        views_email_config.novo,
        name="email_config_novo",
    ),
    path(
        "email-config/<uuid:config_id>/editar/",
        views_email_config.editar,
        name="email_config_editar",
    ),
    path(
        "email-config/<uuid:config_id>/excluir/",
        views_email_config.excluir,
        name="email_config_excluir",
    ),
    # Dashboard de tarefas por departamento (estilo calendário)
    path(
        "painel/tarefas/",
        views_painel.dashboard_tarefas,
        name="dashboard_tarefas",
    ),
    # Sequential UX helper
    path("sequence/", views.sequence, name="sequence"),
    # Painel executivo por departamento/recurso
    path("painel/executivo/", views.painel_executivo, name="painel_executivo"),
    # Política de IA por tenant (canvas único de 10 seções; etapa redireciona)
    path("politica-ia/", views_ia.PoliticaIADetalheView.as_view(), name="politica_ia_detalhe"),
    path(
        "politica-ia/etapa/<str:etapa>/",
        views_ia.PoliticaIAFluxoView.as_view(),
        name="politica_ia_etapa",
    ),
    path(
        "politica-ia/ativacao/<int:etapa>/<str:acao>/",
        views_ia.AtivacaoTrilhaAcaoView.as_view(),
        name="ativacao_trilha_acao",
    ),
    path(
        "politica-ia/validar/",
        views_ia.ValidarPoliticaIAView.as_view(),
        name="politica_ia_validar",
    ),
]
