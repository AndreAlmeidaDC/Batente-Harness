# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do comando ''epochdb_server'': validação de config e ciclo de vida. | sha256:4899097d
"""Testes do comando ``epochdb_server``: validação de config e ciclo de vida."""

from __future__ import annotations

import io
from http.server import ThreadingHTTPServer

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

import rag.management.commands.epochdb_server as comando_epochdb_server


def test_comando_sem_embed_url_falha_alto(tmp_path):
    """B2 é obrigatório: sem destino de embeddings o serviço não sobe."""
    with override_settings(RAG_EMBED_URL="", EPOCHDB_STORAGE_DIR=str(tmp_path)):
        with pytest.raises(CommandError, match="RAG_EMBED_URL"):
            call_command("epochdb_server", "--port", "0")


def test_comando_sem_diretorio_de_armazenamento_falha_alto(tmp_path):
    with override_settings(RAG_EMBED_URL="http://app:8000", EPOCHDB_STORAGE_DIR=""):
        with pytest.raises(CommandError, match="EPOCHDB_STORAGE_DIR"):
            call_command("epochdb_server", "--port", "0")


def test_comando_sobe_e_encerra_com_graciedade(monkeypatch, tmp_path):
    """Monta registro + servidor, entra no serve_forever e fecha o socket."""
    chamadas = {"serve": 0}
    monkeypatch.setattr(
        ThreadingHTTPServer, "serve_forever", lambda self, *args, **kwargs: chamadas.update(serve=1)
    )
    monkeypatch.setattr(comando_epochdb_server.signal, "signal", lambda *args, **kwargs: None)

    saida = io.StringIO()
    with override_settings(RAG_EMBED_URL="http://app:8000", EPOCHDB_STORAGE_DIR=str(tmp_path)):
        call_command("epochdb_server", "--host", "127.0.0.1", "--port", "0", stdout=saida)

    assert chamadas["serve"] == 1
    assert "EpochDB multi-tenant" in saida.getvalue()
