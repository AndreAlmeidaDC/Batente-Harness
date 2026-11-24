# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de observabilidade: callback roteador | sha256:8c02726b
from __future__ import annotations

from django.test import TestCase

from observabilidade.callback_roteador import CallbackRoteador, _extrair_raciocinio


class TesteExtrairRaciocinio(TestCase):
    def testa_deepseek(self):
        r = {"reasoning_content": "Vou analisar..."}
        self.assertEqual(_extrair_raciocinio(r), "Vou analisar...")

    def testa_claude_thinking(self):
        r = {"thinking": "Primeiro..."}
        self.assertEqual(_extrair_raciocinio(r), "Primeiro...")

    def testa_anthropic_array(self):
        r = {
            "content": [{"type": "thinking", "thinking": "Racioc"}, {"type": "text", "text": "Oi"}]
        }
        self.assertEqual(_extrair_raciocinio(r), "Racioc")

    def testa_vazio(self):
        self.assertEqual(_extrair_raciocinio({"content": "Oi"}), "")

    def testa_none(self):
        self.assertEqual(_extrair_raciocinio(None), "")

    def testa_string(self):
        self.assertEqual(_extrair_raciocinio("nao"), "")


class TesteCallbackRoteador(TestCase):
    def testa_antes_da_chamada(self):
        cb = CallbackRoteador()
        m = cb.antes_da_chamada("t1", [{"role": "user", "content": "oi"}], 4096)
        self.assertEqual(m["tenant_id"], "t1")
        self.assertEqual(m["qtd_mensagens"], 1)
        self.assertIn("inicio", m)

    def testa_depois_da_chamada(self):
        cb = CallbackRoteador()
        m = cb.antes_da_chamada("t1", [], 4096)
        r = {
            "content": "Resp",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
        }
        d = cb.depois_da_chamada(m, r, provider="deepseek", modelo="ds-chat")
        self.assertEqual(d["prompt_tokens"], 100)
        self.assertEqual(d["provider"], "deepseek")
        self.assertEqual(d["resposta"], "Resp")
        self.assertIn("duracao_ms", d)

    def testa_com_reasoning(self):
        cb = CallbackRoteador()
        m = cb.antes_da_chamada("t1", [], 4096)
        r = {
            "content": "R",
            "reasoning_content": "Pensando...",
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }
        d = cb.depois_da_chamada(m, r)
        self.assertEqual(d["raciocinio"], "Pensando...")

    def testa_sem_usage(self):
        cb = CallbackRoteador()
        m = cb.antes_da_chamada("t1", [], 4096)
        d = cb.depois_da_chamada(m, {})
        self.assertEqual(d["prompt_tokens"], 0)
