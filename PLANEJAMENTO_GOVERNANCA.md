# Planejamento — Correções de Segurança e Documentação de Governança

## 1. Correções de Código (HSTS + CSP)

| Item | Arquivo | Ação | Status |
|------|---------|------|--------|
| HSTS | `harness_base_pme/settings/_producao.py` | Adicionar `SECURE_HSTS_PRELOAD = True` para permitir submissão à lista de preload de navegadores | Pendente |
| CSP | `harness_base_pme/settings/_producao.py` | Revisar política já existente (já definida); confirmar que `CabecalhoCSPMiddleware` está ativo apenas em produção | Já OK |
| SecurityMiddleware | `harness_base_pme/settings/base.py` | Confirmar posição antes do WhiteNoise (já está na linha 92, antes da 95) | Já OK |

## 2. Documentação de Governança (nova estrutura em `docs/governanca/`)

| Documento | Conteúdo | Legislação |
|-----------|----------|------------|
| `README.md` | Índice da governança, links para todos os documentos, matriz de responsabilidade | Geral |
| `lgpd.md` | Menu de acesso, correção e eliminação de dados do titular (Art. 18); confirmação sobre anonimização e LLM | LGPD 13.709/2018 |
| `pl2338.md` | Avaliação de impacto (DPIA), classificação de risco de agentes, direito à explicação | PL 2338/2023 |
| `iso42001.md` | Política de IA, escopo do SGIA, controles do Anexo A | ISO/IEC 42001:2023 |
| `politica-ia.md` | Política de IA oficial (apresentada na instalação, referenciada pelos agentes) | ISO 42001 / PL 2338 |
| `escopo-sgia.md` | Escopo do Sistema de Gestão de IA (SGIA) | ISO 42001 |
| `gestao-risco.md` | Documento de gestão de risco da IA, linkando todos os controles | ISO 42001 / PL 2338 |

## 3. Funcionalidades LGPD a Implementar (menu do titular)

| Funcionalidade | URL | Descrição |
|----------------|-----|-----------|
| Confirmação de tratamento | `/compresa/confirmar/` | Verificar se dados do tenant são processados |
| Acesso / Exportação | `/compresa/exportar/` | Exportar JSON com todos os dados do titular |
| Correção | `/compresa/corrigir/` | Solicitar correção de dados pessoais |
| Eliminação | `/compresa/eliminar/` | Solicitar eliminação de dados (Art. 15/18) |
| Portabilidade | `/compresa/portabilidade/` | Exportar dados em formato portável |

## 4. Ordem de Execução

1. Aplicar correções de HSTS/CSP no código
2. Criar documentos de governança (LGPD, PL 2338, ISO 42001, Política IA, Escopo SGIA, Gestão de Risco, README)
3. Validar com `ruff check` e testes existentes
4. Gerar relatório final consolidado
