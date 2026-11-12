# TRACE: 008-alta-coesao-baixo-acoplamento | Fixtures dos testes de RAG (isolamento do banco de embeddings). | sha256:6af4f6bd
"""Fixtures dos testes de RAG.

Desde a FASE 5 da feature 009 o RAG escreve apenas no EpochDB (embarcado
em ``tmp_path`` nos testes, via fachada): nenhum teste escreve em banco
externo fora do test DB do Django, então não há fixture de isolamento.
"""
