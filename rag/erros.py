"""Excecoes e utilitarios de erro do modulo RAG.

Todas as mensagens de erro sao emitidas em pt-BR para consistencia
com a interface do usuario.
"""


class RagErro(Exception):
    """Excecao base do modulo RAG."""


class ModeloEmbeddingInvalido(RagErro):
    """Modelo de embeddings nao suportado pelo fastembed."""

    def __init__(self, nome_modelo: str, modelos_suportados: list[str] | None = None):
        self.nome_modelo = nome_modelo
        self.modelos_suportados = modelos_suportados or []
        msg = (
            f"Modelo de embeddings nao suportado: '{nome_modelo}'. "
            "Verifique o nome e tente novamente."
        )
        if self.modelos_suportados:
            exemplos = ", ".join(self.modelos_suportados[:5])
            msg += f" Modelos disponiveis incluem: {exemplos}."
        super().__init__(msg)


class ArquivoNaoEncontrado(RagErro):
    """Arquivo de entrada nao encontrado."""

    def __init__(self, caminho: str):
        super().__init__(f"Arquivo nao encontrado: {caminho}")


class BackendVetorialFalhou(RagErro):
    """Falha de infraestrutura do backend vetorial (conexão ou schema).

    Sinaliza que o Postgres/pgvector está inacessível ou que o DDL não
    pôde ser criado (permissão/estado). A mensagem nunca contém senha.
    """

    def __init__(self, detalhe: str = ""):
        msg = "Backend vetorial (Postgres pgvector) indisponivel"
        if detalhe:
            msg = f"{msg}: {detalhe}"
        else:
            msg = f"{msg}."
        super().__init__(msg)


class LeituraArquivoFalhou(RagErro):
    """Falha ao ler/converter o arquivo para texto."""

    def __init__(self, caminho: str, detalhe: str = ""):
        msg = f"Falha ao ler o arquivo: {caminho}"
        if detalhe:
            msg += f" ({detalhe})"
        super().__init__(msg)


class ChunkInvalido(RagErro):
    """Parametros de chunking invalidos."""

    def __init__(self, detalhe: str = ""):
        msg = "Parametros de chunking invalidos"
        if detalhe:
            msg += f": {detalhe}"
        super().__init__(msg)


class IndexacaoFalhou(RagErro):
    """Falha na indexacao do documento."""

    def __init__(self, documento: str, detalhe: str = ""):
        msg = f"Falha ao indexar o documento '{documento}'"
        if detalhe:
            msg = f"{msg}: {detalhe}"
        else:
            msg += ". Verifique o formato do arquivo e tente novamente."
        super().__init__(msg)


class DimensaoEmbeddingIncompativel(RagErro):
    """Modelo gerou vetor com dimensao diferente da exigida pelo indice.

    Evita o erro cryptico do pgvector ("expected N dimensions") com uma
    mensagem pt-BR acionavel: o usuario deve trocar o modelo em
    Configuracoes RAG.
    """

    def __init__(self, esperado: int, obtido: int):
        self.esperado = esperado
        self.obtido = obtido
        msg = (
            f"Dimensao de embedding incompativel: o modelo gerou {obtido} dimensoes, "
            f"mas o indice exige {esperado}. "
            "Configure um modelo compativel em Configuracoes RAG."
        )
        super().__init__(msg)
