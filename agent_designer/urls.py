# TRACE: 008-alta-coesao-baixo-acoplamento | URLs do agent_designer — criação, edição e gerenciamento de agentes. | sha256:bfced5eb
"""URLs do agent_designer — criação, edição e gerenciamento de agentes."""

from django.urls import path

from . import views, views_agendamento, views_auditoria, views_chat_teste

app_name = "agent_designer"

urlpatterns = [
    # Listagem
    path("", views.designer_list, name="designer_list"),
    # Criação
    path("novo/", views.criar_agente_wizard, name="criar_agente_wizard"),
    path("criar/", views.criar_agente_wizard, name="criar_agente"),
    # Edição
    path("<uuid:template_id>/editar/", views.editar_agente, name="editar_agente"),
    path("<uuid:template_id>/compilar/", views.compilar_skill, name="compilar_skill"),
    # Agendamentos
    path(
        "<uuid:template_id>/agendamentos/",
        views_agendamento.agendamentos_agente,
        name="agendamentos_agente",
    ),
    path(
        "<uuid:template_id>/agendamentos/novo/",
        views_agendamento.agendamento_novo,
        name="agendamento_novo",
    ),
    path(
        "<uuid:template_id>/agendamentos/<uuid:agendamento_id>/status/",
        views_agendamento.agendamento_status,
        name="agendamento_status",
    ),
    path(
        "<uuid:template_id>/agendamentos/<uuid:agendamento_id>/executar/",
        views_agendamento.agendamento_executar,
        name="agendamento_executar",
    ),
    path(
        "<uuid:template_id>/agendamentos/<uuid:agendamento_id>/webhook/",
        views_agendamento.webhook_gatilho,
        name="agendamento_webhook",
    ),
    # Auditoria
    path(
        "<uuid:template_id>/auditoria/", views_auditoria.auditoria_agente, name="auditoria_agente"
    ),
    # Chat teste
    path("<uuid:template_id>/chat-teste/", views_chat_teste.chat_teste, name="chat_teste"),
    path(
        "<uuid:template_id>/chat-teste-logs/",
        views_chat_teste.chat_teste_logs,
        name="chat_teste_logs",
    ),
    # Catch-all de ciclo de vida por último (T166: <str:acao> engolia as
    # rotas acima — "chat-teste", "agendamentos" e "auditoria" casavam com ele)
    path("<uuid:template_id>/<str:acao>/", views.status_agente, name="status_agente"),
]
