# TRACE: 008-alta-coesao-baixo-acoplamento | Excecoes e utilitarios de erro do modulo RAG. | sha256:d5fe4ee2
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

    Evita o erro de dimensao incompativel com uma mensagem pt-BR
    acionavel: o usuario deve trocar o modelo em Configuracoes RAG.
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


class ProcessamentoExternoNegado(RagErro):
    """Politica corporativa negou envio de conteudo a provedor externo (RF-11).

    Levantada ANTES de qualquer chamada de rede/vault: a negativa e
    fail-closed e a mensagem nunca contem conteudo nem segredo.
    """

    def __init__(self, *, provedor: str, modelo: str, motivo: str):
        self.provedor = provedor
        self.modelo = modelo
        self.motivo = motivo
        super().__init__(
            "Politica corporativa negou o processamento externo "
            f"(provedor={provedor}, motivo={motivo})."
        )


class ModeloSemSegredo(RagErro):
    """Provedor externo autorizado, mas sem chave de API no app/vault."""

    def __init__(self, provedor: str):
        self.provedor = provedor
        super().__init__(
            f"Chave de API ausente para o provedor {provedor}. Configure em Configuracoes RAG."
        )
