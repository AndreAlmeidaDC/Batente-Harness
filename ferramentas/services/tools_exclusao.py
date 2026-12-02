# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de exclusão da categoria os_arquivo (risco alto, quarentena, soft-delete). | sha256:efca828f
# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de exclusão da categoria os_arquivo (quarentena, soft-delete 30 dias). | sha256:pendente
"""Tools de exclusão da categoria os_arquivo (risco alto, quarentena, soft-delete)."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ferramentas.caminhos import resolver_caminho
from ferramentas.models import (
    PacoteMudancas,
)
from ferramentas.services.rate_limit import verificar_rate_limit


def _verificar_rate_limit_contexto(contexto: dict) -> None:
    """Verifica rate limit para o contexto da sessão."""
    tenant_id = contexto.get("tenant_id")
    session_id = contexto.get("session_id")
    if tenant_id and session_id:
        verificar_rate_limit(tenant_id, session_id)


def _obter_diretorio_quarentena() -> Path:
    """Retorna o diretório de quarentena configurado."""
    return Path(
        getattr(
            settings,
            "FERRAMENTAS_OS_QUARANTENIA_DIR",
            settings.BASE_DIR / "data" / "quarentena",
        )
    )


def _calcular_hash_arquivo(caminho: Path) -> str | None:
    if not caminho.exists() or not caminho.is_file():
        return None
    sha256 = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            sha256.update(bloco)
    return sha256.hexdigest()


def _mover_para_quarentena(
    arquivo: Path,
    contexto: dict,
    tenant_id: str,
) -> Path:
    """Move um arquivo para a quarentena com timestamp."""
    quarentena_dir = _obter_diretorio_quarentena()
    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    destino = quarentena_dir / timestamp / arquivo.name
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(arquivo), str(destino))
    return destino


def excluir_arquivo(
    caminho: str,
    *,
    contexto: dict,
) -> dict[str, Any]:
    """Move arquivo para quarentena (soft-delete, 30 dias). Nunca apaga de fato."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    hash_antes = _calcular_hash_arquivo(raiz)
    preview = f"Excluir (quarentena): {caminho}"

    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        from ferramentas.models import FileOperationLog, OperacaoArquivo

        operacao = OperacaoArquivo.objects.create(
            pacote=pacote,
            tool_nome="excluir_arquivo",
            acao="excluir",
            caminho_origem=str(raiz),
            caminho_destino=None,
            hash_antes=hash_antes,
            preview=preview,
            risco="alto",
            requer_aprovacao=True,
            status="pendente",
        )
        FileOperationLog.objects.create(
            tenant=contexto["tenant_id"],
            operacao=operacao,
            path_origem=str(raiz),
            path_destino=None,
            hash_antes=hash_antes or "",
            operador=f"agente:{contexto.get('agente_id')}",
        )

    destino_quarentena = _mover_para_quarentena(raiz, contexto, contexto["tenant_id"])

    operacao.hash_depois = hash_antes  # hash preservado na quarentena
    operacao.status = "aplicado"
    operacao.executado_em = timezone.now()
    operacao.resultado = {
        "quarentena": str(destino_quarentena),
        "tipo": "soft_delete",
    }
    operacao.save()

    log = FileOperationLog.objects.filter(operacao=operacao).first()
    if log:
        log.path_destino = str(destino_quarentena)
        log.hash_depois = hash_antes
        log.save()

    return {
        "status": "excluido_quarentena",
        "caminho_original": str(raiz),
        "quarentena": str(destino_quarentena),
        "pacote_id": str(pacote.id),
    }


def excluir_pasta_vazia(
    caminho: str,
    *,
    contexto: dict,
) -> dict[str, Any]:
    """Remove pasta apenas se estiver vazia."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )
    if not raiz.is_dir():
        return {"erro": f"Caminho não é um diretório: {caminho}"}

    try:
        entradas = list(raiz.iterdir())
    except PermissionError:
        return {"erro": f"Não foi possível listar diretório: {caminho}"}

    if entradas:
        return {
            "erro": f"Pasta não vazia ({len(entradas)} itens). Use excluir_arquivo para cada item primeiro."
        }

    preview = f"Excluir pasta vazia: {caminho}"
    with transaction.atomic():
        from ferramentas.models import FileOperationLog, OperacaoArquivo

        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        operacao = OperacaoArquivo.objects.create(
            pacote=pacote,
            tool_nome="excluir_pasta_vazia",
            acao="excluir",
            caminho_origem=str(raiz),
            caminho_destino=None,
            hash_antes=None,
            preview=preview,
            risco="medio",
            requer_aprovacao=True,
            status="pendente",
        )
        FileOperationLog.objects.create(
            tenant=contexto["tenant_id"],
            operacao=operacao,
            path_origem=str(raiz),
            path_destino=None,
            hash_antes="",
            operador=f"agente:{contexto.get('agente_id')}",
        )

    raiz.rmdir()

    operacao.hash_depois = None
    operacao.status = "aplicado"
    operacao.executado_em = timezone.now()
    operacao.resultado = {"tipo": "pasta_vazia_removida"}
    operacao.save()

    return {
        "status": "pasta_removida",
        "caminho": str(raiz),
        "pacote_id": str(pacote.id),
    }


def restaurar_da_quarentena(
    caminho_quarentena: str,
    *,
    contexto: dict,
    destino: str | None = None,
) -> dict[str, Any]:
    """Restaura arquivo da quarentena para seu local original ou destino especificado."""
    _verificar_rate_limit_contexto(contexto)
    quarentena_dir = _obter_diretorio_quarentena()
    caminho_q = Path(caminho_quarentena)

    if not caminho_q.exists():
        # Tentar resolver relativo ao diretório de quarentena
        caminho_q = quarentena_dir / caminho_quarentena

    if not caminho_q.exists() or not caminho_q.is_file():
        return {"erro": f"Arquivo não encontrado na quarentena: {caminho_quarentena}"}

    # Determinar destino
    if destino:
        raiz_destino = resolver_caminho(
            destino, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
        )
    else:
        # Tentar restaurar para o local original (nome do arquivo na raiz da quarentena é o nome original)
        # A estrutura da quarentena é: <timestamp>/<nome_arquivo>
        nome_original = caminho_q.name
        # Tentar encontrar a raiz autorizada do tenant para restaurar
        from ferramentas.models import RaizAutorizada

        try:
            raiz_autorizada = RaizAutorizada.objects.filter(
                tenant_id=contexto["tenant_id"], ativo=True
            ).first()
        except Exception:
            raiz_autorizada = None

        if raiz_autorizada:
            raiz_destino = Path(raiz_autorizada.caminho_absoluto) / nome_original
        else:
            return {
                "erro": "Não foi possível determinar destino de restauração. Informe o parâmetro 'destino'."
            }

    if raiz_destino.exists():
        return {"erro": f"Destino já existe: {destino or str(raiz_destino)}"}

    preview = f"Restaurar da quarentena: {caminho_q.name} → {raiz_destino}"
    with transaction.atomic():
        from ferramentas.models import FileOperationLog, OperacaoArquivo

        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        operacao = OperacaoArquivo.objects.create(
            pacote=pacote,
            tool_nome="restaurar_da_quarentena",
            acao="copiar",
            caminho_origem=str(caminho_q),
            caminho_destino=str(raiz_destino),
            hash_antes=None,
            preview=preview,
            risco="medio",
            requer_aprovacao=True,
            status="pendente",
        )
        FileOperationLog.objects.create(
            tenant=contexto["tenant_id"],
            operacao=operacao,
            path_origem=str(caminho_q),
            path_destino=str(raiz_destino),
            hash_antes="",
            operador=f"agente:{contexto.get('agente_id')}",
        )

    raiz_destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(caminho_q), str(raiz_destino))

    operacao.hash_depois = _calcular_hash_arquivo(raiz_destino)
    operacao.status = "aplicado"
    operacao.executado_em = timezone.now()
    operacao.resultado = {"restaurado_de": str(caminho_q)}
    operacao.save()

    log = FileOperationLog.objects.filter(operacao=operacao).first()
    if log:
        log.hash_depois = operacao.hash_depois
        log.save()

    return {
        "status": "restaurado",
        "caminho_original": str(caminho_q),
        "caminho_destino": str(raiz_destino),
        "pacote_id": str(pacote.id),
    }
