"""URLs da interface no-code."""

from django.urls import path, include

from . import views
from . import views_billing, views_chat_teste, views_config, views_conhecimento, views_designer, views_equipe, views_governanca, views_painel, views_tools

app_name = "interface_no_code"

urlpatterns = [
    # Onboarding
    path("registro/", views.registro, name="registro"),
    # Operação
    path("", views.home, name="home"),
    path("chat/", views.chat_agente, name="chat_agente"),
    path("chat/nova/", views.nova_sessao, name="nova_sessao"),
    path("chat/<uuid:session_id>/", views.chat_agente, name="chat_agente_sessao"),
    path("inbox/", views.inbox_aprovacao, name="inbox_aprovacao"),
    path("inbox/<uuid:request_id>/<str:acao>/", views.decidir_aprovacao, name="decidir_aprovacao"),
    path("sessao/<uuid:session_id>/", views.relatorio_sessao, name="relatorio_sessao"),
    # Designer
    path("designer/", views.designer, name="designer"),
    path("designer/novo/", views.criar_agente_wizard, name="criar_agente_wizard"),
    path("designer/criar/", views.criar_agente_wizard, name="criar_agente"),
    path("designer/<uuid:template_id>/compilar/", views.compilar_skill, name="compilar_skill"),
    path("designer/<uuid:template_id>/editar/", views_designer.editar_agente, name="editar_agente"),
    path("designer/<uuid:template_id>/auditoria/", views_designer.auditoria_agente, name="auditoria_agente"),
    path("designer/<uuid:template_id>/agendamentos/", views_designer.agendamentos_agente, name="agendamentos_agente"),
    path("designer/<uuid:template_id>/agendamentos/novo/", views_designer.agendamento_novo, name="agendamento_novo"),
    path("designer/<uuid:template_id>/agendamentos/<uuid:agendamento_id>/status/", views_designer.agendamento_status, name="agendamento_status"),
    path("designer/<uuid:template_id>/agendamentos/<uuid:agendamento_id>/executar/", views_designer.agendamento_executar, name="agendamento_executar"),
    path("designer/<uuid:template_id>/<str:acao>/", views_designer.status_agente, name="status_agente"),
    # LLM helpers
    path("api/melhorar-texto/", views.melhorar_texto, name="melhorar_texto"),
    path("api/listar-conhecimento/", views.listar_conhecimento, name="listar_conhecimento"),
    path("api/upload-conhecimento/", views.upload_conhecimento, name="upload_conhecimento"),
    # Chat teste
    path("designer/<uuid:template_id>/chat-teste/", views_chat_teste.chat_teste, name="chat_teste"),
    path("designer/<uuid:template_id>/chat-teste-logs/", views_chat_teste.chat_teste_logs, name="chat_teste_logs"),
    # Configuracoes do tenant: LLM, modelos e BYOK
    path("config/llm/", views_billing.llm_configs, name="llm_configs"),
    path("config/llm/novo/", views_billing.llm_config_form, name="llm_config_novo"),
    path("config/llm/<uuid:config_id>/editar/", views_billing.llm_config_form, name="llm_config_editar"),
    path("config/byok/", views_config.configuracoes_byok, name="configuracoes_byok"),
    path("billing/", views.billing_hub, name="billing_hub"),
    path("billing/llm/", views_billing.llm_configs, name="llm_configs_legacy"),
    path("billing/llm/novo/", views_billing.llm_config_form, name="llm_config_novo_legacy"),
    path("billing/llm/<uuid:config_id>/editar/", views_billing.llm_config_form, name="llm_config_editar_legacy"),
    path("billing/byok/", views_billing.byok, name="byok"),
    path("billing/planos/", views_billing.planos, name="planos"),
    path("billing/faturas/", views_billing.faturas, name="faturas"),
    path("billing/faturas/<uuid:fatura_id>/", views_billing.fatura_detalhe, name="fatura_detalhe"),
    # Governança (Super Admin)
    path("governanca/", views_governanca.governanca, name="governanca"),
    path("governanca/departamentos/", views_governanca.departamentos, name="departamentos"),
    path("governanca/departamentos/novo/", views_governanca.departamento_form, name="departamento_novo"),
    path("governanca/presets/", views_governanca.presets, name="presets"),
    path("governanca/presets/<slug:slug>/ativar/", views_governanca.ativar_preset, name="presets_ativar"),
    path(
        "governanca/departamentos/<uuid:departamento_id>/editar/",
        views_governanca.departamento_form,
        name="departamento_editar",
    ),
    path("governanca/usuarios/", views_governanca.usuarios, name="usuarios"),
    path("governanca/usuarios/novo/", views_governanca.usuario_form, name="usuario_novo"),
    path("governanca/usuarios/<uuid:user_id>/editar/", views_governanca.usuario_form, name="usuario_editar"),
    path("governanca/usuarios/<uuid:user_id>/status/", views_governanca.usuario_status, name="usuario_status"),
    path("governanca/niveis/", views_governanca.niveis, name="niveis"),
    path("governanca/niveis/novo/", views_governanca.nivel_form, name="nivel_novo"),
    path("governanca/niveis/<uuid:nivel_id>/editar/", views_governanca.nivel_form, name="nivel_editar"),
    # Tools REST
    path("tools-rest/", views_tools.tool_rest_lista, name="tool_rest_lista"),
    path("tools-rest/nova/", views_tools.tool_rest_form, name="tool_rest_nova"),
    path("tools-rest/<uuid:tool_id>/editar/", views_tools.tool_rest_form, name="tool_rest_editar"),
    path("tools-rest/<uuid:tool_id>/testar/", views_tools.tool_rest_testar, name="tool_rest_testar"),
    path("tools-rest/<uuid:tool_id>/excluir/", views_tools.tool_rest_excluir, name="tool_rest_excluir"),
    # Configuracoes
    path("config/", views_config.configuracoes, name="configuracoes"),
    path("config/byok/", views_config.configuracoes_byok, name="configuracoes_byok"),
    path("config/departamento/novo/", views_config.configuracoes_departamento, name="configuracoes_departamento_novo"),
    path("config/departamento/<uuid:dept_id>/editar/", views_config.configuracoes_departamento, name="configuracoes_departamento"),
    # Base de conhecimento
    path("conhecimento/", views_conhecimento.documentos, name="conhecimento"),
    path("conhecimento/enviar/", views_conhecimento.enviar_documento, name="conhecimento_enviar"),
    path("conhecimento/<uuid:documento_id>/", views_conhecimento.documento_detalhe, name="conhecimento_detalhe"),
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
    # Sequential UX helper
    path("sequence/", views.sequence, name="sequence"),
    # Painel executivo por departamento/recurso
    path("painel/executivo/", views.painel_executivo, name="painel_executivo"),
]