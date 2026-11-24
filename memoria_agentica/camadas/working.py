# TRACE: 008-alta-coesao-baixo-acoplamento | Working Memory (Camada 1) — memória volátil de turno. | sha256:e7a675b2
# TRACE: 008-alta-coesao-baixo-acoplamento | Working Memory (Camada 1). | sha256:pendente
"""Working Memory (Camada 1) — memória volátil de turno.

Conteúdo vivo fica no state_data da AgentSession e espelhado no cache Django.
Ao final da sessão, o excedente é compactado para Episodic Memory.
"""

from __future__ import annotations

from ..services.working_memory import WorkingMemory as _WorkingMemory


class WorkingMemory:
    """Interface de Working Memory para o sistema de memória agêntica."""

    def __init__(self, sessao_id: str):
        self._wm = _WorkingMemory(sessao_id=sessao_id)

    def montar_prompt(self) -> str:
        """Monta string de memória para injetar no system prompt."""
        notas = self._wm.obter_notas(limite=5)
        skills = self._wm.obter_skills(limite=5)

        partes = []
        if notas:
            partes.append("## Memória de Sessão (Working)")
            for nota in notas:
                conteudo = nota.get("conteudo", "") or nota.get("text", "")
                partes.append(f"- {conteudo[:200]}")
        if skills:
            partes.append("## Skills de Sessão (Procedural)")
            for skill in skills:
                nome = skill.get("nome", "") or skill.get("skill_name", "")
                descricao = skill.get("descricao", "") or skill.get("description", "")
                partes.append(f"- {nome}: {descricao[:200]}")

        return "\n".join(partes) if partes else ""

    def compactar(self) -> list[str]:
        """Extrai memórias excedentes para Episodic Memory.

        Retorna IDs das memórias promovidas.
        """
        # Implementação delegada ao serviço de Episodic via fachada

        # A compactação real é feita no contexto da sessão com serviço completo
        return []

    def promover_nota(self, nota: dict) -> None:
        """Promove nota de confiança ≥ 0.8 para Working Memory."""
        self._wm.adicionar_nota(nota)

    def limpar(self) -> None:
        """Limpa a working memory da sessão."""
        self._wm.limpar()
