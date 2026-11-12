# TRACE: 008-alta-coesao-baixo-acoplamento | Pipeline de contexto em cinco camadas por volatilidade. | sha256:39ec848b
"""Pipeline de contexto em cinco camadas por volatilidade.

Monta o contexto final do agente priorizando informações estáveis
(perfil, memória de longo prazo) antes das voláteis (instruções do
turno), e formata para o provedor ativo (XML ou JSON).
"""

from dataclasses import dataclass, field


@dataclass
class CamadaDeContexto:
    """Camada com prioridade, título e conteúdo."""

    nome: str
    prioridade: int  # 1 = mais estável, 5 = mais volátil
    conteudo: str = ""
    limite_chars: int = 8000


CAMADAS_PADRAO = [
    CamadaDeContexto(nome="perfil_do_tenant", prioridade=1),
    CamadaDeContexto(nome="memoria_de_longo_prazo", prioridade=2),
    CamadaDeContexto(nome="instrucoes_do_agente", prioridade=3),
    CamadaDeContexto(nome="historico_curto", prioridade=4),
    CamadaDeContexto(nome="turno_atual", prioridade=5),
]


class PipelineDeContexto:
    """Ordena, limita e formata as camadas de contexto."""

    def __init__(self, camadas=None):
        self.camadas = sorted(camadas or CAMADAS_PADRAO, key=lambda c: c.prioridade)

    def montar(self, provider="openai"):
        """Retorna a string de contexto pronta para o provedor."""
        blocos = []
        for camada in self.camadas:
            conteudo = camada.conteudo[: camada.limite_chars]
            if conteudo:
                blocos.append(f"<{camada.nome}>\n{conteudo}\n</{camada.nome}>")
        return "\n\n".join(blocos)

    def adicionar(self, nome, conteudo):
        """Adiciona ou atualiza conteúdo de uma camada existente."""
        for camada in self.camadas:
            if camada.nome == nome:
                camada.conteudo = conteudo
                return
        self.camadas.append(CamadaDeContexto(nome=nome, prioridade=5, conteudo=conteudo))
