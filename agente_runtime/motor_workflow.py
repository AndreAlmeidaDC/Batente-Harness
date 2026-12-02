# TRACE: 008-alta-coesao-baixo-acoplamento | Motor de Workflow YAML — parser e executor de workflows declarativos. | sha256:953a8ddd
"""Motor de Workflow YAML — parser e executor de workflows declarativos.

Converte YAML em grafos LangGraph StateGraph, suportando tipos:
llm, tool, condition, approval, gate, end.

Uso:
    motor = MotorWorkflow()
    resultado = motor.parsear(yaml_str)
    if resultado["valido"]:
        # Usar passos para construir grafo
        pass
"""

import logging
import re
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# Tipos de step válidos
TIPOS_VALIDOS = {"llm", "tool", "condition", "approval", "gate", "end"}

# Schema mínimo de um passo
CAMPOS_POR_TIPO = {
    "llm": {"obrigatorios": ["agente", "prompt"], "opcionais": ["proximo"]},
    "tool": {"obrigatorios": ["ferramenta"], "opcionais": ["args", "proximo"]},
    "condition": {"obrigatorios": ["condicao", "sim", "nao"], "opcionais": []},
    "approval": {"obrigatorios": ["mensagem"], "opcionais": ["proximo"]},
    "gate": {"obrigatorios": ["validacao"], "opcionais": ["proximo"]},
    "end": {"obrigatorios": [], "opcionais": []},
}


class MotorWorkflow:
    """Motor de parsing e execução de workflows YAML.

    Converte definições YAML em estruturas utilizáveis pelo LangGraph.
    """

    def parsear(self, yaml_str: str) -> dict:
        """Parse um YAML de workflow.

        Args:
            yaml_str: String YAML do workflow

        Returns:
            Dict com 'valido' (bool), e 'nome', 'passos', 'entrypoint'
            ou 'erro' se inválido
        """
        try:
            dados = yaml.safe_load(yaml_str)
        except yaml.YAMLError as e:
            return {"valido": False, "erro": f"YAML inválido: {e}"}

        if not isinstance(dados, dict):
            return {"valido": False, "erro": "YAML deve ser um dicionário"}

        # Validar campos obrigatórios
        if "passos" not in dados:
            return {"valido": False, "erro": "Campo 'passos' obrigatório"}

        if "nome" not in dados:
            return {"valido": False, "erro": "Campo 'nome' obrigatório"}

        entrypoint = dados.get("entrypoint")
        if not entrypoint:
            return {"valido": False, "erro": "Campo 'entrypoint' obrigatório"}

        passos = dados["passos"]
        if not isinstance(passos, dict):
            return {"valido": False, "erro": "'passos' deve ser um dicionário"}

        if entrypoint not in passos:
            return {
                "valido": False,
                "erro": f"entrypoint '{entrypoint}' não existe em passos",
            }

        # Validar cada passo
        erros = []
        for nome_passo, config in passos.items():
            erro = self._validar_passo(nome_passo, config)
            if erro:
                erros.append(erro)

        if erros:
            return {"valido": False, "erro": "; ".join(erros)}

        return {
            "valido": True,
            "nome": dados["nome"],
            "descricao": dados.get("descricao", ""),
            "entrypoint": entrypoint,
            "passos": passos,
        }

    def _validar_passo(self, nome: str, config: dict) -> str | None:
        """Valida um passo individual.

        Args:
            nome: Nome do passo
            config: Configuração do passo

        Returns:
            Mensagem de erro ou None se válido
        """
        if not isinstance(config, dict):
            return f"Passo '{nome}' deve ser um dicionário"

        tipo = config.get("tipo")
        if not tipo:
            return f"Passo '{nome}' sem campo 'tipo'"

        if tipo not in TIPOS_VALIDOS:
            return f"Passo '{nome}' com tipo inválido '{tipo}'"

        campos = CAMPOS_POR_TIPO[tipo]
        for campo in campos["obrigatorios"]:
            if campo not in config:
                return f"Passo '{nome}' (tipo {tipo}) sem campo obrigatório '{campo}'"

        return None

    def interpolar(self, texto: str, estado: dict) -> str:
        """Interpola variáveis no formato {{var}}.

        Suporta:
        - {{variavel}} — valor direto
        - {{passo.resultado}} — valor aninhado

        Args:
            texto: Texto com placeholders
            estado: Dict com valores do estado

        Returns:
            Texto com variáveis substituídas
        """
        if not texto or not isinstance(texto, str):
            return texto

        def _substituir(match):
            var = match.group(1).strip()
            valor = self._buscar_valor(var, estado)
            if valor is not None:
                return str(valor)
            return match.group(0)  # Manter original se não encontrar

        return re.sub(r"\{\{(.+?)\}\}", _substituir, texto)

    def _buscar_valor(self, caminho: str, estado: dict) -> Any:
        """Busca valor em estado aninhado.

        Args:
            caminho: Caminho pontilhado (ex: 'passo_1.resultado')
            estado: Dict com valores

        Returns:
            Valor encontrado ou None
        """
        partes = caminho.split(".")
        valor = estado

        for parte in partes:
            if isinstance(valor, dict):
                valor = valor.get(parte)
            else:
                return None

        return valor
