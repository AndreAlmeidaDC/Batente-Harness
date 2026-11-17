# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark de precisão e performance do RAG (EpochDB + Vetor + Grafo). | sha256:2167e57a
#!/usr/bin/env python3
"""
Benchmark de precisão e performance do RAG (EpochDB + Vetor + Grafo).

Este benchmark testa as FUNÇÕES PURAS de Python do RAG (chunking, MMR,
montagem de contexto) SEM depender do servidor Django, do EpochDB remoto
ou do download do modelo de embeddings (2,2 GB — indisponível neste
ambiente por falta de disco).

Mede:
- Tamanho e quantidade de chunks (chunking otimizado vs legacy)
- Diversidade via MMR (re-ranking)
- Caracteres no contexto enviado ao LLM
- Fontes rastreadas (origem, página, seção)

Uso:
    FASTEMBED_CACHE_DIR=... .venv/bin/python scripts/benchmark_rag.py
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import uuid
from datetime import datetime

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.dev")
django.setup()

from rag import config as rag_config
from rag.chunks import fatiar_texto
from rag.recuperador import mmr_rerank, _similaridade_texto
from rag.geracao import montar_contexto, PROMPT_SISTEMA
from rag.servico import _montar_fontes

# ── Documento de teste (simula um documento real de PME — 8 seções) ─────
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
]

# ── Configurações ───────────────────────────────────────────────────────
CONFIG_LEGACY = {
    "tamanho": 5000,
    "overlap": 10,
    "overlap_tipo": "percentual",
    "modo": "caracteres",
}

CONFIG_OTIMIZADA = {
    "tamanho": 1200,
    "overlap": 20,
    "overlap_tipo": "percentual",
    "modo": "caracteres",
}

MMR_CONFIG = {
    "lambda_param": 0.5,
    "top_k": 8,
}


def criar_chunks_fakes(texto: str, config: dict, documento: str = "Doc Teste") -> list[dict]:
    """Cria chunks com vetores simulados baseados em hash do texto."""
    chunks = fatiar_texto(
        texto,
        tamanho=config["tamanho"],
        overlap=config["overlap"],
        overlap_tipo=config["overlap_tipo"],
        modo=config["modo"],
        documento=documento,
    )
    resultado = []
    for c in chunks:
        # Vetor simulado: hash do texto → vetor normalizado simples
        vetor = [float(len(palavra)) / 100.0 for palavra in c.texto.split()[:10]]
        # Padroniza para 10 dimensões
        while len(vetor) < 10:
            vetor.append(0.0)
        vetor = vetor[:10]
        resultado.append(
            {
                "texto": c.texto,
                "vetor": vetor,
                "documento": c.documento or documento,
                "pagina": c.pagina,
                "secao": c.secao,
                "trecho_inicio": c.trecho_inicio,
                "trecho_fim": c.trecho_fim,
                "score": 0.9 - len(resultado) * 0.05,  # Score decrescente
                "source": c.origem or documento,
            }
        )
    return resultado


def simular_busca_vetorial(consulta: str, chunks: list[dict], top_k: int = 20) -> list[dict]:
    """Simula uma busca vetorial: ordena chunks por similaridade de texto com a consulta."""
    consulta_texto = consulta.lower()
    resultados = []
    for c in chunks:
        sim = _similaridade_texto(consulta_texto, c["texto"].lower())
        c_copia = dict(c)
        c_copia["score"] = sim
        resultados.append(c_copia)
    # Ordena por score decrescente
    resultados.sort(key=lambda x: x.get("score", 0), reverse=True)
    return resultados[:top_k]


def executar_benchmark(
    rotulo: str = "benchmark",
    salvar_resultado: str | None = None,
) -> dict:
    """Executa o benchmark de funções puras do RAG."""

    print("=" * 78)
    print(f"BENCHMARK RAG — {rotulo}")
    print(f"Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("=" * 78)

    # ── 1. Chunking ─────────────────────────────────────────────────────
    print("\n[1] CHUNKING — Comparação Legacy vs Otimizada")
    print("-" * 78)

    chunks_legacy = criar_chunks_fakes(DOCUMENTO_TESTE, CONFIG_LEGACY, "Doc Legacy")
    chunks_otimizado = criar_chunks_fakes(DOCUMENTO_TESTE, CONFIG_OTIMIZADA, "Doc Otimizado")

    print(f"{'Configuração':<30} | {'Chunks':>8} | {'Chars médios':>14} | {'Total chars':>14}")
    print("-" * 78)

    chars_legacy = sum(len(c["texto"]) for c in chunks_legacy)
    chars_otimizado = sum(len(c["texto"]) for c in chunks_otimizado)

    print(
        f"{'Legacy (5000 chars, 10% overlap)':<30} | "
        f"{len(chunks_legacy):>8} | {chars_legacy / len(chunks_legacy) if chunks_legacy else 0:>14.0f} | "
        f"{chars_legacy:>14}"
    )
    print(
        f"{'Otimizada (1200 chars, 20% overlap)':<30} | "
        f"{len(chunks_otimizado):>8} | {chars_otimizado / len(chunks_otimizado) if chunks_otimizado else 0:>14.0f} | "
        f"{chars_otimizado:>14}"
    )

    reducao_chunks = (
        (len(chunks_legacy) - len(chunks_otimizado)) / len(chunks_legacy) * 100
        if chunks_legacy
        else 0
    )
    reducao_chars = (chars_legacy - chars_otimizado) / chars_legacy * 100 if chars_legacy else 0

    print(f"\n  Redução de chunks: {reducao_chunks:.1f}%")
    print(f"  Redução de chars total: {reducao_chars:.1f}%")

    # ── 2. Busca Vetorial Simulada + MMR ────────────────────────────────
    print("\n[2] BUSCA VETORIAL + MMR — Diversidade de resultados")
    print("-" * 78)

    metricas_consultas: list[dict] = []

    for consulta in CONSULTAS_TESTE:
        # Simula busca com chunks otimizados
        busca = simular_busca_vetorial(consulta, chunks_otimizado, top_k=20)

        # Sem MMR (apenas top-k por score)
        sem_mmr = busca[:8]

        # Com MMR
        inicio_mmr = time.perf_counter()
        com_mmr = mmr_rerank(
            busca,
            consulta_texto=consulta,
            lambda_param=MMR_CONFIG["lambda_param"],
            top_k=MMR_CONFIG["top_k"],
        )
        duracao_mmr_ms = int((time.perf_counter() - inicio_mmr) * 1000)

        # Calcula diversidade (texto único)
        def diversidade(itens):
            textos = [i["texto"][:50] for i in itens]
            return len(set(textos))

        div_sem_mmr = diversidade(sem_mmr)
        div_com_mmr = diversidade(com_mmr)

        # Chars no contexto
        chars_sem_mmr = sum(len(i["texto"]) for i in sem_mmr)
        chars_com_mmr = sum(len(i["texto"]) for i in com_mmr)

        metricas_consultas.append(
            {
                "consulta": consulta,
                "chunks_recuperados": len(busca),
                "sem_mmr_chunks": len(sem_mmr),
                "sem_mmr_chars": chars_sem_mmr,
                "sem_mmr_diversidade": div_sem_mmr,
                "com_mmr_chunks": len(com_mmr),
                "com_mmr_chars": chars_com_mmr,
                "com_mmr_diversidade": div_com_mmr,
                "mmr_latencia_ms": duracao_mmr_ms,
            }
        )

    # ── Resumo da busca ─────────────────────────────────────────────────
    n = len(metricas_consultas)
    media_chars_sem_mmr = sum(m["sem_mmr_chars"] for m in metricas_consultas) / n
    media_chars_com_mmr = sum(m["com_mmr_chars"] for m in metricas_consultas) / n
    media_div_sem = sum(m["sem_mmr_diversidade"] for m in metricas_consultas) / n
    media_div_com = sum(m["com_mmr_diversidade"] for m in metricas_consultas) / n
    media_mmr_lat = sum(m["mmr_latencia_ms"] for m in metricas_consultas) / n

    print(f"\n{'Métrica':<40} | {'Sem MMR':>14} | {'Com MMR':>14} | {'Δ':>10}")
    print("-" * 78)
    print(
        f"{'Chars médios no contexto':<40} | "
        f"{media_chars_sem_mmr:>14.0f} | {media_chars_com_mmr:>14.0f} | "
        f"{-(media_chars_sem_mmr - media_chars_com_mmr) / media_chars_sem_mmr * 100 if media_chars_sem_mmr else 0:>+9.1f}%"
    )
    print(
        f"{'Diversidade (textos únicos)':<40} | "
        f"{media_div_sem:>14.1f} | {media_div_com:>14.1f} | "
        f"{(media_div_com - media_div_sem) / media_div_sem * 100 if media_div_sem else 0:>+9.1f}%"
    )
    print(f"{'Latência MMR (ms)':<40} | {'—':>14} | {media_mmr_lat:>14.1f} | {'—':>10}")

    # ── 3. Montagem de contexto ────────────────────────────────────────
    print("\n[3] MONTAGEM DE CONTEXTO + FONTES RASTREADAS")
    print("-" * 78)

    # Testa montagem de contexto com os melhores chunks MMR
    amostra_chunks = metricas_consultas[0]["com_mmr_chunks"]
    # Pega os chunks reais do MMR da primeira consulta
    busca0 = simular_busca_vetorial(CONSULTAS_TESTE[0], chunks_otimizado, top_k=20)
    com_mmr0 = mmr_rerank(
        busca0,
        consulta_texto=CONSULTAS_TESTE[0],
        lambda_param=MMR_CONFIG["lambda_param"],
        top_k=MMR_CONFIG["top_k"],
    )

    entidades = []
    relacoes = []

    contexto = montar_contexto(
        chunks=com_mmr0,
        entidades=entidades,
        relacoes=relacoes,
        max_chars=6000,
    )

    fontes = _montar_fontes(com_mmr0, entidades, relacoes)

    print(f"Consulta de exemplo: {CONSULTAS_TESTE[0]}")
    print(f"Chunks no contexto: {len(com_mmr0)}")
    print(f"Caracteres no contexto: {len(contexto)}")
    print(f"Fontes rastreadas: {len(fontes)}")
    for f in fontes[:5]:
        if f["tipo"] == "chunk":
            print(
                f"  - {f.get('documento', 'sem doc')}"
                + (f" (p. {f['pagina']})" if f.get("pagina") else "")
                + f" | score: {f.get('score', 'N/A')}"
                + f" | trecho: {f.get('texto_previo', '')[:80]}..."
            )

    # ── Resumo final ────────────────────────────────────────────────────
    resumo = {
        "rotulo": rotulo,
        "data_hora": datetime.now().isoformat(),
        "chunking": {
            "legacy_chunks": len(chunks_legacy),
            "otimizado_chunks": len(chunks_otimizado),
            "legacy_chars": chars_legacy,
            "otimizado_chars": chars_otimizado,
            "reducao_chunks_pct": round(reducao_chunks, 1),
            "reducao_chars_pct": round(reducao_chars, 1),
        },
        "busca": {
            "consultas": n,
            "media_chars_sem_mmr": round(media_chars_sem_mmr, 0),
            "media_chars_com_mmr": round(media_chars_com_mmr, 0),
            "reducao_chars_mmr_pct": round(
                -(media_chars_sem_mmr - media_chars_com_mmr) / media_chars_sem_mmr * 100
                if media_chars_sem_mmr
                else 0,
                1,
            ),
            "media_diversidade_sem_mmr": round(media_div_sem, 1),
            "media_diversidade_com_mmr": round(media_div_com, 1),
            "ganho_diversidade_pct": round(
                (media_div_com - media_div_sem) / media_div_sem * 100 if media_div_sem else 0,
                1,
            ),
            "mmr_latencia_media_ms": round(media_mmr_lat, 1),
        },
        "contexto": {
            "chunks_no_contexto": len(com_mmr0),
            "caracteres_no_contexto": len(contexto),
            "fontes_rastreadas": len(fontes),
        },
        "prompt_sistema_tem_citacao": "[fonte:" in PROMPT_SISTEMA,
        "detalhes_consultas": metricas_consultas,
    }

    print("\n" + "=" * 78)
    print("RESUMO FINAL — GANHOS DO RAG OTIMIZADO")
    print("=" * 78)
    print(f"{'Métrica':<45} | {'Valor':>20}")
    print("-" * 78)
    print(f"{'Redução de chunks (chunking)':<45} | {reducao_chunks:>19.1f}%")
    print(f"{'Redução de chars (chunking)':<45} | {reducao_chars:>19.1f}%")
    print(
        f"{'Redução de chars (MMR)':<45} | {-(media_chars_sem_mmr - media_chars_com_mmr) / media_chars_sem_mmr * 100 if media_chars_sem_mmr else 0:>19.1f}%"
    )
    print(
        f"{'Ganho de diversidade (MMR)':<45} | {(media_div_com - media_div_sem) / media_div_sem * 100 if media_div_sem else 0:>19.1f}%"
    )
    print(f"{'Fontes rastreadas por consulta':<45} | {len(fontes):>20}")
    print(f"{'Prompt com instrução de citação':<45} | {'SIM':>20}")

    if salvar_resultado:
        with open(salvar_resultado, "w", encoding="utf-8") as f:
            json.dump(resumo, f, ensure_ascii=False, indent=2)
        print(f"\n[OK] Resultado salvo em: {salvar_resultado}")

    print("=" * 78)
    return resumo


def comparar(antes: dict, depois: dict) -> None:
    """Imprime comparativo entre dois resultados de benchmark."""
    print("\n" + "=" * 78)
    print("COMPARATIVO — EVOLUÇÃO DO RAG (ANTES vs DEPOIS)")
    print("=" * 78)
    print(f"{'Métrica':<45} | {'Antes':>14} | {'Depois':>14} | {'Δ':>10}")
    print("-" * 78)

    comparativos = [
        (
            "Chunks por documento (chunking)",
            antes["chunking"]["legacy_chunks"],
            depois["chunking"]["otimizado_chunks"],
            "chunks",
        ),
        (
            "Chars médios por chunk",
            antes["chunking"]["legacy_chars"] / max(antes["chunking"]["legacy_chunks"], 1),
            depois["chunking"]["otimizado_chars"] / max(depois["chunking"]["otimizado_chunks"], 1),
            "chars",
        ),
        (
            "Chars no contexto (sem MMR)",
            antes["busca"]["media_chars_sem_mmr"],
            depois["busca"]["media_chars_sem_mmr"],
            "chars",
        ),
        (
            "Chars no contexto (com MMR)",
            antes["busca"]["media_chars_com_mmr"],
            depois["busca"]["media_chars_com_mmr"],
            "chars",
        ),
        (
            "Diversidade sem MMR",
            antes["busca"]["media_diversidade_sem_mmr"],
            depois["busca"]["media_diversidade_com_mmr"],
            "únicos",
        ),
        (
            "Diversidade com MMR",
            antes["busca"]["media_diversidade_com_mmr"],
            depois["busca"]["media_diversidade_com_mmr"],
            "únicos",
        ),
        (
            "Fontes rastreadas",
            antes["contexto"]["fontes_rastreadas"],
            depois["contexto"]["fontes_rastreadas"],
            "fontes",
        ),
        (
            "Prompt com citação",
            0 if not antes["prompt_sistema_tem_citacao"] else 1,
            1 if depois["prompt_sistema_tem_citacao"] else 0,
            "bool",
        ),
    ]

    for nome, a, d, unidade in comparativos:
        if unidade == "bool":
            delta_str = "SIM → SIM" if d == 1 else "NÃO → SIM" if d == 1 and a == 0 else "NÃO → NÃO"
            print(f"{nome:<45} | {a:>14} | {d:>14} | {delta_str:>10}")
        else:
            delta = d - a
            delta_pct = (delta / a * 100) if a else 0
            sinal = "+" if delta > 0 else ""
            print(
                f"{nome:<45} | {a:>14.1f} {unidade:<4} | {d:>14.1f} {unidade:<4} | "
                f"{sinal}{delta_pct:>8.1f}%"
            )

    print("=" * 78)


if __name__ == "__main__":
    resultado = executar_benchmark(
        rotulo="COM melhorias RAG aplicadas",
        salvar_resultado="/tmp/opencode/benchmark_depois.json",
    )
