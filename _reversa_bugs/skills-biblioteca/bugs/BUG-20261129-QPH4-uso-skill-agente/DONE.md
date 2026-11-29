Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed

O que foi feito:
- skills/tests/test_uso_skill_agente.py: novo arquivo com 5 testes de validacao de uso correto de skills pelos agentes:
  * test_skill_vinculada_aparece_no_system_prompt: leitura - skill vinculada aparece no prompt como "Habilidades (Skills)". VERDE.
  * test_skill_nao_vinculada_nao_aparece_no_prompt: leitura - skill nao vinculada nao aparece. VERDE.
  * test_skill_inativa_nao_aparece_no_prompt: leitura - skill inativa nao aparece. VERDE.
  * test_skill_tools_carregadas_no_toolbus: execucao - tools declaradas na skill estao disponiveis no ToolBus como tools LangChain. VERDE.
  * test_skill_creator_e_unica_skill_sistema: biblioteca - apenas skill-creator como skill de sistema. VERDE.

Verificacao:
- Todos os 5 testes vao verde.
