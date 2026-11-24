# TRACE: 008-alta-coesao-baixo-acoplamento | Detecção de dados pessoais sensíveis (PII) conforme LGPD Art. 11. | sha256:9c801f02
"""Detecção de dados pessoais sensíveis (PII) conforme LGPD Art. 11.

Este módulo é intencionalmente independente do restante do projeto: pode ser
usado tanto no pré-LLM (sanitização antes de enviar para provedor externo)
quanto na anonimização pós-fato de logs e auditoria.

Não depende de modelos do Django nem de serviços externos: recebe apenas
texto e retorna os achados com posição, tipo e sugestão de máscara.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class DadoSensível:
    """Um dado pessoal detectado no texto."""

    tipo: str  # cpf, cnpj, rg, telefone, email, endereco, nome, senha, cartao_credito
    valor: str  # trecho original detectado
    inicio: int  # índice inicial no texto
    fim: int  # índice final (exclusivo)
    mascara: str  # sugestão de substituição


class PIIDetector:
    """Detecta dados pessoais sensíveis em texto livre."""

    # CPF: 11 dígitos, opcionalmente com pontos e traço
    _cpf = re.compile(r"(?<!\d)(\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)")

    # CNPJ: 14 dígitos, opcionalmente com ponto, barra e traço
    _cnpj = re.compile(r"(?<!\d)(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})(?!\d)")

    # RG: padrões comuns (XX.XXX.XXX-X ou XXXXXXXX)
    _rg = re.compile(r"(?<!\w)(\d{2}\.?\d{3}\.?\d{3}-?[\dXx])(?!\w)")

    # Telefone: fixo ou celular com DDD
    _telefone = re.compile(r"(?<!\d)(\(?\d{2}\)?[\s\-]?\d{4,5}[\s\-]?\d{4})(?!\d)")

    # E-mail
    _email = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

    # Senha: palavras-chave seguidas de : ou = e valor
    _senha = re.compile(
        r"(senha|password|pwd|token|chave|api[_\-]?key)[\s:=\-]+([^\s,;]+)",
        re.IGNORECASE,
    )

    # Cartão de crédito: 13 a 19 dígitos (Luhn não validado aqui)
    _cartao = re.compile(r"(?<!\d)(\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{3,6})(?!\d)")

    # Máscaras por tipo
    _MASCARAS = {
        "cpf": "***.***.***-XX",
        "cnpj": "**.***.***/****-XX",
        "rg": "XX.XXX.XXX-X",
        "telefone": "(XX) XXXX-XXXX",
        "email": "***@***.***",
        "endereco": "[ENDEREÇO REMOVIDO]",
        "nome": "[NOME REMOVIDO]",
        "senha": "[SENHA REMOVIDA]",
        "cartao_credito": "****-****-****-XXXX",
    }

    def __init__(self, tipos_ativos: Iterable[str] | None = None) -> None:
        """Inicializa o detetor com os tipos de dado a serem buscados.

        Args:
            tipos_ativos: sequência de tipos a detectar. Se None, detecta todos.
        """
        todos = {
            "cpf",
            "cnpj",
            "rg",
            "telefone",
            "email",
            "endereco",
            "nome",
            "senha",
            "cartao_credito",
        }
        self._tipos = set(tipos_ativos) if tipos_ativos else todos

    def detectar(self, texto: str) -> list[DadoSensível]:
        """Retorna todos os dados sensíveis encontrados no texto.

        Args:
            texto: texto a ser analisado.

        Returns:
            Lista de achados ordenada por posição inicial.
        """
        if not texto:
            return []

        achados: list[DadoSensível] = []

        if "cpf" in self._tipos:
            for m in self._cpf.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="cpf",
                        valor=m.group(1),
                        inicio=m.start(1),
                        fim=m.end(1),
                        mascara=self._MASCARAS["cpf"],
                    )
                )

        if "cnpj" in self._tipos:
            for m in self._cnpj.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="cnpj",
                        valor=m.group(1),
                        inicio=m.start(1),
                        fim=m.end(1),
                        mascara=self._MASCARAS["cnpj"],
                    )
                )

        if "rg" in self._tipos:
            for m in self._rg.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="rg",
                        valor=m.group(1),
                        inicio=m.start(1),
                        fim=m.end(1),
                        mascara=self._MASCARAS["rg"],
                    )
                )

        if "telefone" in self._tipos:
            for m in self._telefone.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="telefone",
                        valor=m.group(1),
                        inicio=m.start(1),
                        fim=m.end(1),
                        mascara=self._MASCARAS["telefone"],
                    )
                )

        if "email" in self._tipos:
            for m in self._email.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="email",
                        valor=m.group(0),
                        inicio=m.start(0),
                        fim=m.end(0),
                        mascara=self._MASCARAS["email"],
                    )
                )

        if "senha" in self._tipos:
            for m in self._senha.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="senha",
                        valor=m.group(0),
                        inicio=m.start(0),
                        fim=m.end(0),
                        mascara=self._MASCARAS["senha"],
                    )
                )

        if "cartao_credito" in self._tipos:
            for m in self._cartao.finditer(texto):
                achados.append(
                    DadoSensível(
                        tipo="cartao_credito",
                        valor=m.group(1),
                        inicio=m.start(1),
                        fim=m.end(1),
                        mascara=self._MASCARAS["cartao_credito"],
                    )
                )

        # Ordena por posição inicial para facilitar substituição da direita
        # para a esquerda sem deslocar índices.
        achados.sort(key=lambda a: a.inicio)
        return achados

    def tem_pii(self, texto: str) -> bool:
        """Retorna True se houver qualquer dado sensível no texto."""
        return bool(self.detectar(texto))


# Instância padrão para uso direto
detector_padrao = PIIDetector()
