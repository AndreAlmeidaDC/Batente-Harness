# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark RAG — ESTADO ANTES (Legacy, sem melhorias). | sha256:d0f7d6db
#!/usr/bin/env python3
"""
Benchmark RAG — ESTADO ANTES (Legacy, sem melhorias).

Simula a configuração ORIGINAL do RAG antes das melhorias:
- Chunking: 5000 chars, 10% overlap (chunks grandes, menos precisão)
- Sem MMR (re-ranking)
- Sem rastreamento de fontes detalhado (apenas source básico)
- Sem instrução de citação no system prompt

Uso:
    .venv/bin/python scripts/benchmark_rag_antes.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from datetime import datetime

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.dev")
django.setup()

from rag.chunks import fatiar_texto
from rag.geracao import PROMPT_SISTEMA as PROMPT_ATUAL

# ── Documento de teste (mesmo do benchmark depois) ─────────────────────
DOCUMENTO_TESTE = """
──────────────────────────────────────────────────────────────────────────
SEÇÃO 1 — POLÍTICA DE REEMBOLSO
──────────────────────────────────────────────────────────────────────────

1. Reembolsos gerais
A política de reembolso permite devoluções em até 30 dias após a compra,
desde que o produto esteja em sua embalagem original e sem sinais de uso.
O reembolso integral é concedido quando o produto apresenta defeito de
fabricação constatado em laudo técnico emitido pelo departamento de
qualidade da empresa.

2. Procedimento de solicitação
Para solicitar reembolso, o cliente deve preencher o formulário
disponível no portal da empresa, anexar o comprovante de compra, o laudo
de defeito (quando aplicável) e uma cópia do documento de identidade.
O prazo de análise é de até 7 dias úteis após o recebimento da solicitação
completa. Solicitações incompletas serão devolvidas ao cliente para
complementação dos dados.

3. Serviços digitais
Reembolsos de serviços digitais (assinaturas, cursos online, downloads
de software, arquivos digitais) não são elegíveis após o primeiro acesso
ou download, exceto em caso de defeito comprovado no serviço que torne o
produto inutilizável. Nesses casos, o cliente deve entrar em contato em
até 48 horas após a identificação do problema.

4. Prazos de pagamento
Após a aprovação do reembolso, o valor é depositado em até 7 dias úteis
na conta bancária indicada pelo cliente. Para pagamentos feitos em
cartão de crédito, o estorno é solicitado junto à operadora e o
crédito aparece na fatura subsequente. Para boletos bancários, o
depósito é feito em conta corrente ou poupança.

5. Contato
Para dúvidas sobre reembolsos, entre em contato pelo telefone
(11) 3333-4444 ou pelo e-mail reembolsos@empresa.com.br. O horário de
atendimento é de segunda a sexta, das 9h às 18h.

──────────────────────────────────────────────────────────────────────────
SEÇÃO 2 — MANUAL DO FUNCIONÁRIO (RH)
──────────────────────────────────────────────────────────────────────────

1. Férias
Todo colaborador tem direito a 30 dias de férias após 12 meses de
trabalho contínuo na mesma empresa. As férias devem ser gozadas em
até 12 meses após a aquisição do direito, conforme estabelecido pela
CLT. O colaborador pode fracionar as férias em até dois períodos, sendo
que um deles não poderá ser inferior a 10 dias corridos.

2. Banco de Horas
O banco de horas permite compensar horas extras trabalhadas em dias
seguintes com redução da jornada. O saldo máximo acumulado é de 40
horas e deve ser compensado em até 6 meses. O não cumprimento desse
prazo resultará no pagamento das horas como horas extras com
adicional de 50%.

3. Licença Médica
O atestado médico deve ser entregue ao departamento de recursos
humanos em até 48 horas após o início do afastamento. A empresa paga
os primeiros 15 dias de afastamento por doença ou acidente. A partir do
16º dia, o benefício é pago pelo INSS. Atestados com data retroativa
não serão aceitos.

4. Vale Transporte
O vale transporte é concedido a todos os colaboradores que utilizam
transporte público para deslocamento entre residência e trabalho.
O desconto no salário é de 6% do valor base, conforme legislação.
O benefício é fornecido em cartão eletrônico e recarregado mensalmente.

5. Adicional Noturno
Trabalho realizado entre 22h e 5h da manhã conta com adicional
noturno de 25% sobre o valor da hora diurna. Para colaboradores em
regime de turno ininterrupto de revezamento, o adicional é devido
sobre todas as horas trabalhadas no período noturno.

──────────────────────────────────────────────────────────────────────────
SEÇÃO 3 — SEGURANÇA DA INFORMAÇÃO
──────────────────────────────────────────────────────────────────────────

1. Senhas
Senhas de acesso aos sistemas corporativos devem ter no mínimo 8
caracteres, incluindo ao menos uma letra maiúscula, uma letra
minúscula, um número e um caractere especial (!@#$%^&*). Senhas devem
ser alteradas a cada 90 dias e não podem ser reutilizadas nos últimos
5 ciclos. Compartilhamento de senha é passível de advertência formal.

2. Acesso Remoto
O acesso externo aos sistemas da empresa só é permitido via VPN
corporativa com autenticação de dois fatores (2FA). O token de
autenticação é gerado por aplicativo aprovado pelo departamento de TI.
Acesso remoto sem VPN é considerado violação de segurança e será
apurado em procedimento disciplinar.

3. Dados Sensíveis
Dados pessoais de clientes (CPF, RG, endereço, telefone, dados
bancários) nunca devem ser compartilhados por e-mail sem criptografia,
mensageiros instantâneos (WhatsApp, Telegram, Slack) ou armazenados
em computadores pessoais. Todo funcionário que manusear dados
sensíveis deve assinar o termo de confidencialidade e passar por
treinamento anual de LGPD.

4. Backup e Recuperação
Backups diários são realizados às 2h da manhã e armazenados em
repositório criptografado fora da sede. Testes de restauração são
feitos mensalmente. Em caso de perda de dados, o prazo de recuperação
é de até 4 horas para dados críticos e 24 horas para dados não
críticos.

5. Incidentes de Segurança
Qualquer suspeita de vazamento de dados, acesso não autorizado ou
infecção por malware deve ser reportada imediatamente ao DPO (Encarregado
de Proteção de Dados) e ao departamento de TI. O prazo para
comunicação à ANPD, quando aplicável, é de até 72 horas após a
confirmação do incidente.

──────────────────────────────────────────────────────────────────────────
SEÇÃO 4 — COMPLIANCE LGPD
──────────────────────────────────────────────────────────────────────────

1. Direitos do Titular
O titular dos dados pessoais tem direito a: confirmação da existência
de tratamento, acesso aos dados, correção de dados incompletos,
atualizados ou inexatos, anonimização, bloqueio ou eliminação de dados
desnecessários, excessivos ou tratados em desconformidade, portabilidade
dos dados a outro fornecedor de serviço ou produto, e eliminação dos
dados pessoais tratados com o consentimento do titular.

2. Encarregado (DPO)
A empresa designou um Encarregado de Proteção de Dados (DPO) responsável
por aceitar reclamações e comunicações dos titulares, fornecer
esclarecimentos e adotar providências, orientar os funcionários e
prestadores de serviços, e executar as outras atribuições determinadas
pela norma. O contato do DPO é: dpo@empresa.com.br.

3. Relatórios de Impacto
Relatórios de impacto à proteção de dados pessoais (DPIA) são elaborados
anualmente e sempre que houver mudança significativa no processamento
de dados. Os relatórios são mantidos por 5 anos e disponibilizados à
ANPD quando solicitado.

4. Treinamento
Todos os funcionários passam por treinamento de boas práticas de
proteção de dados no momento da admissão e treinamento de
atualização anual. O treinamento aborda: princípios da LGPD, direitos
do titular, procedimentos de segurança, e canais de comunicação de
incidentes.

5. Registros de Atividades
A empresa mantém registro de todas as operações de tratamento de dados
pessoais, incluindo: finalidade, categorias de dados, categorias de
titulares, compartilhamento com terceiros, prazos de eliminação e
medidas de segurança. Os registros são atualizados sempre que houver
mudança no processo de tratamento.
"""

CONSULTAS_TESTE = [
    "Qual é a política de reembolso?",
    "Como solicitar reembolso de serviço digital?",
    "Quais são os prazos de pagamento de reembolso?",
    "Quantos dias de férias o colaborador tem direito?",
    "Qual o saldo máximo do banco de horas?",
    "Como funciona o vale transporte?",
    "Quais são as regras de senha da empresa?",
    "É permitido acessar sistemas externos sem VPN?",
    "O que fazer com dados pessoais de clientes?",
    "Qual o prazo para entregar atestado médico?",
    "Quais são os direitos do titular de dados pessoais?",
    "Qual é o contato do DPO?",
    "O que acontece com dados pessoais compartilhados por WhatsApp?",
    "Qual o prazo de recuperação de dados críticos após perda?",
    "Quantas horas de banco de horas podem ser acumuladas?",
]

CONFIG_LEGACY = {
    "tamanho": 5000,
    "overlap": 10,
    "overlap_tipo": "percentual",
    "modo": "caracteres",
}

CONSULTAS_POR_DOC = 15  # número de consultas a simular


def criar_chunks_legado(texto: str, config: dict) -> list[dict]:
    """Cria chunks com configuração legacy (sem metadados enriquecidos)."""
    chunks = fatiar_texto(
        texto,
        tamanho=config["tamanho"],
        overlap=config["overlap"],
        overlap_tipo=config["overlap_tipo"],
        modo=config["modo"],
    )
    return [
        {
            "texto": c.texto,
            "documento": c.documento or "Doc",
            "pagina": c.pagina,
            "secao": c.secao,
            "score": 0.9 - i * 0.05,
        }
        for i, c in enumerate(chunks)
    ]


def simular_busca_legado(consulta: str, chunks: list[dict], top_k: int = 20) -> list[dict]:
    """Simula busca vetorial simples (top-k por score, sem MMR)."""
    consulta_lower = consulta.lower()
    resultados = []
    for c in chunks:
        # Similaridade simples por sobreposição de palavras
        palavras_consulta = set(consulta_lower.split())
        palavras_chunk = set(c["texto"].lower().split())
        intersecao = len(palavras_consulta & palavras_chunk)
        uniao = len(palavras_consulta | palavras_chunk)
        sim = intersecao / uniao if uniao > 0 else 0
        c_copia = dict(c)
        c_copia["score"] = sim
        resultados.append(c_copia)
    resultados.sort(key=lambda x: x.get("score", 0), reverse=True)
    return resultados[:top_k]


def executar_benchmark_antes() -> dict:
    """Executa o benchmark do estado ANTES (legacy)."""

    print("=" * 78)
    print("BENCHMARK RAG — ESTADO ANTES (Legacy, sem melhorias)")
    print(f"Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("=" * 78)

    # ── Chunking Legacy ─────────────────────────────────────────────────
    print("\n[1] CHUNKING — Configuração Legacy")
    print("-" * 78)

    chunks_legado = criar_chunks_legado(DOCUMENTO_TESTE, CONFIG_LEGACY)
    chars_legado = sum(len(c["texto"]) for c in chunks_legado)

    print(f"{'Configuração':<30} | {'Chunks':>8} | {'Chars médios':>14} | {'Total chars':>14}")
    print("-" * 78)
    print(
        f"{'Legacy (5000 chars, 10% overlap)':<30} | "
        f"{len(chunks_legado):>8} | {chars_legado / len(chunks_legado) if chunks_legado else 0:>14.0f} | "
        f"{chars_legado:>14}"
    )

    # ── Busca Simples (sem MMR) ────────────────────────────────────────
    print("\n[2] BUSCA VETORIAL — Sem MMR (top-k puro)")
    print("-" * 78)

    metricas: list[dict] = []
    for consulta in CONSULTAS_TESTE[:CONSULTAS_POR_DOC]:
        inicio = time.perf_counter()
        busca = simular_busca_legado(consulta, chunks_legado, top_k=20)
        duracao_ms = int((time.perf_counter() - inicio) * 1000)

        # Top-8 (mesmo número que o MMR usa depois)
        top8 = busca[:8]
        chars = sum(len(c["texto"]) for c in top8)

        metricas.append(
            {
                "consulta": consulta,
                "chunks_recuperados": len(busca),
                "chunks_contexto": len(top8),
                "chars_contexto": chars,
                "latencia_ms": duracao_ms,
                "fontes_rastreadas": 0,  # Legacy não rastreia fontes detalhadas
                "diversidade": len(set(c["texto"][:50] for c in top8)),
            }
        )

    n = len(metricas)
    media_chars = sum(m["chars_contexto"] for m in metricas) / n
    media_diversidade = sum(m["diversidade"] for m in metricas) / n
    media_latencia = sum(m["latencia_ms"] for m in metricas) / n

    print(f"\n{'Métrica':<40} | {'Valor':>20}")
    print("-" * 78)
    print(f"{'Total de consultas':<40} | {n:>20}")
    print(f"{'Chunks por documento':<40} | {len(chunks_legado):>20}")
    print(f"{'Chars médios por chunk':<40} | {chars_legado / len(chunks_legado):>20.0f}")
    print(f"{'Chars médios no contexto':<40} | {media_chars:>20.0f}")
    print(f"{'Diversidade média (textos únicos)':<40} | {media_diversidade:>20.1f}")
    print(f"{'Latência média busca (ms)':<40} | {media_latencia:>20.1f}")
    print(f"{'Fontes rastreadas':<40} | {'Não (apenas source básico)':>20}")
    print(f"{'Prompt com instrução de citação':<40} | {'NÃO':>20}")

    resumo = {
        "rotulo": "ANTES (Legacy)",
        "data_hora": datetime.now().isoformat(),
        "chunking": {
            "chunks": len(chunks_legado),
            "chars_medio": chars_legado / len(chunks_legado) if chunks_legado else 0,
            "chars_total": chars_legado,
        },
        "busca": {
            "consultas": n,
            "media_chars_contexto": round(media_chars, 0),
            "media_diversidade": round(media_diversidade, 1),
            "media_latencia_ms": round(media_latencia, 1),
        },
        "contexto": {
            "chunks_no_contexto": 8,
            "caracteres_no_contexto": round(media_chars, 0),
            "fontes_rastreadas": 0,
        },
        "prompt_sistema_tem_citacao": False,
        "detalhes_consultas": metricas,
    }

    print("\n" + "=" * 78)
    print("RESUMO — ESTADO ANTES (Legacy)")
    print("=" * 78)

    with open("/tmp/opencode/benchmark_antes.json", "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)
    print(f"\n[OK] Resultado salvo em: /tmp/opencode/benchmark_antes.json")

    print("=" * 78)
    return resumo


if __name__ == "__main__":
    executar_benchmark_antes()
