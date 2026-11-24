# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de escrita da categoria os_arquivo (risco alto, requer aprovação). | sha256:8a832e69
# TRACE: 008-alta-coesao-baixo-acoplamento | Tools de escrita da categoria os_arquivo (requer aprovação). | sha256:pendente
"""Tools de escrita da categoria os_arquivo (risco alto, requer aprovação)."""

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
    FileOperationLog,
    OperacaoArquivo,
    PacoteMudancas,
    RaizAutorizada,
)
from ferramentas.services.rate_limit import verificar_rate_limit


def _verificar_rate_limit_contexto(contexto: dict) -> None:
    """Verifica rate limit para o contexto da sessão."""
    tenant_id = contexto.get("tenant_id")
    session_id = contexto.get("session_id")
    if tenant_id and session_id:
        verificar_rate_limit(tenant_id, session_id)


def _calcular_hash_arquivo(caminho: Path) -> str | None:
    """Calcula SHA-256 de um arquivo, ou None se não existir."""
    if not caminho.exists() or not caminho.is_file():
        return None
    sha256 = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            sha256.update(bloco)
    return sha256.hexdigest()


def _criar_operacao_e_log(
    pacote: PacoteMudancas,
    tool_nome: str,
    acao: str,
    caminho_origem: str | None,
    caminho_destino: str | None,
    hash_antes: str | None,
    preview: str,
    risco: str = "medio",
) -> OperacaoArquivo:
    """Cria OperacaoArquivo e FileOperationLog."""
    operacao = OperacaoArquivo.objects.create(
        pacote=pacote,
        tool_nome=tool_nome,
        acao=acao,
        caminho_origem=caminho_origem,
        caminho_destino=caminho_destino,
        hash_antes=hash_antes,
        preview=preview,
        risco=risco,
        requer_aprovacao=True,
        status="pendente",
    )
    FileOperationLog.objects.create(
        tenant=pacote.tenant,
        operacao=operacao,
        path_origem=caminho_origem or "",
        path_destino=caminho_destino or "",
        hash_antes=hash_antes or "",
        operador=f"agente:{pacote.agente_id}",
    )
    return operacao


def criar_pasta(
    caminho: str,
    *,
    contexto: dict,
) -> dict[str, Any]:
    """Cria diretório dentro de raiz autorizada."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )
    if raiz.exists():
        return {"erro": f"Caminho já existe: {caminho}"}

    raiz_autorizada = _obter_raiz_autorizada(contexto)
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "criar_pasta",
            "criar",
            None,
            str(raiz),
            None,
            f"Criar pasta: {caminho}",
            "baixo",
        )

    raiz.mkdir(parents=True, exist_ok=True)
    return {"status": "criado", "caminho": str(raiz), "pacote_id": str(pacote.id)}


def escrever_arquivo(
    caminho: str,
    conteudo: str,
    *,
    contexto: dict,
    modo: str = "criar",
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Cria ou sobrescreve arquivo dentro de raiz autorizada."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    hash_antes = _calcular_hash_arquivo(raiz) if raiz.exists() else None

    raiz_autorizada = _obter_raiz_autorizada(contexto)
    preview = conteudo[:500] + ("..." if len(conteudo) > 500 else "")
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "escrever_arquivo",
            "sobrescrever" if raiz.exists() else "criar",
            str(raiz),
            str(raiz),
            hash_antes,
            preview,
            "alto" if modo == "sobrescrever" else "medio",
        )

    if modo == "sobrescrever" and not raiz.exists():
        return {"erro": f"Arquivo não existe para sobrescrever: {caminho}"}

    raiz.write_text(conteudo, encoding=encoding)
    hash_depois = _calcular_hash_arquivo(raiz)

    # Atualizar hash_depois na operação
    operacao = pacote.operacoes.first()
    if operacao:
        operacao.hash_depois = hash_depois
        operacao.status = "aplicado"
        operacao.executado_em = timezone.now()
        operacao.resultado = {"tamanho": len(conteudo.encode(encoding))}
        operacao.save()

    return {
        "status": "escrito",
        "caminho": str(raiz),
        "tamanho": len(conteudo.encode(encoding)),
        "hash_depois": hash_depois,
        "pacote_id": str(pacote.id),
    }


def editar_arquivo(
    caminho: str,
    operacao: str,
    busca: str,
    substituicao: str,
    *,
    contexto: dict,
    linha: int | None = None,
) -> dict[str, Any]:
    """Edição cirúrgica de arquivo com backup automático."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    hash_antes = _calcular_hash_arquivo(raiz)
    conteudo_original = raiz.read_text(encoding="utf-8")

    # Backup automático antes de editar
    _backup_arquivo(raiz, contexto)

    if operacao == "substituir_texto":
        if busca not in conteudo_original:
            return {"erro": f"Texto não encontrado para substituição: {busca[:50]}"}
        conteudo_novo = conteudo_original.replace(busca, substituicao)
    elif operacao == "substituir_linha" and linha is not None:
        linhas = conteudo_original.splitlines()
        if linha < 1 or linha > len(linhas):
            return {"erro": f"Linha {linha} fora do intervalo (1-{len(linhas)})"}
        linhas[linha - 1] = substituicao
        conteudo_novo = "\n".join(linhas)
    else:
        return {"erro": f"Operação de edição não suportada: {operacao}"}

    preview = f"Edição: {operacao} em {caminho}"
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "editar_arquivo",
            "editar",
            str(raiz),
            str(raiz),
            hash_antes,
            preview,
            "alto",
        )

    raiz.write_text(conteudo_novo, encoding="utf-8")
    hash_depois = _calcular_hash_arquivo(raiz)

    operacao_obj = pacote.operacoes.first()
    if operacao_obj:
        operacao_obj.hash_depois = hash_depois
        operacao_obj.status = "aplicado"
        operacao_obj.executado_em = timezone.now()
        operacao_obj.resultado = {
            "tamanho_antes": len(conteudo_original),
            "tamanho_depois": len(conteudo_novo),
        }
        operacao_obj.save()

    return {
        "status": "editado",
        "caminho": str(raiz),
        "hash_depois": hash_depois,
        "pacote_id": str(pacote.id),
    }


def copiar_arquivo(
    origem: str,
    destino: str,
    *,
    contexto: dict,
    sobrescrever: bool = False,
) -> dict[str, Any]:
    """Copia arquivo dentro de raiz autorizada."""
    _verificar_rate_limit_contexto(contexto)
    raiz_origem = resolver_caminho(
        origem, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    raiz_destino = resolver_caminho(
        destino, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )

    if not raiz_origem.is_file():
        return {"erro": f"Arquivo de origem não encontrado: {origem}"}
    if raiz_destino.exists() and not sobrescrever:
        return {"erro": f"Destino já existe: {destino}"}

    hash_antes_origem = _calcular_hash_arquivo(raiz_origem)
    hash_antes_destino = _calcular_hash_arquivo(raiz_destino) if raiz_destino.exists() else None

    preview = f"Copiar {origem} → {destino}"
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "copiar_arquivo",
            "copiar",
            str(raiz_origem),
            str(raiz_destino),
            hash_antes_origem,
            preview,
            "medio",
        )

    raiz_destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(raiz_origem), str(raiz_destino))
    hash_depois = _calcular_hash_arquivo(raiz_destino)

    operacao_obj = pacote.operacoes.first()
    if operacao_obj:
        operacao_obj.hash_depois = hash_depois
        operacao_obj.status = "aplicado"
        operacao_obj.executado_em = timezone.now()
        operacao_obj.resultado = {
            "tamanho": raiz_origem.stat().st_size,
        }
        operacao_obj.save()

    return {
        "status": "copiado",
        "origem": str(raiz_origem),
        "destino": str(raiz_destino),
        "hash_depois": hash_depois,
        "pacote_id": str(pacote.id),
    }


def mover_arquivo(
    origem: str,
    destino: str,
    *,
    contexto: dict,
    sobrescrever: bool = False,
) -> dict[str, Any]:
    """Move/renomeia arquivo dentro de raiz autorizada."""
    _verificar_rate_limit_contexto(contexto)
    raiz_origem = resolver_caminho(
        origem, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    raiz_destino = resolver_caminho(
        destino, contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )

    if not raiz_origem.is_file():
        return {"erro": f"Arquivo de origem não encontrado: {origem}"}
    if raiz_destino.exists() and not sobrescrever:
        return {"erro": f"Destino já existe: {destino}"}

    hash_antes_origem = _calcular_hash_arquivo(raiz_origem)
    hash_antes_destino = _calcular_hash_arquivo(raiz_destino) if raiz_destino.exists() else None

    preview = f"Mover {origem} → {destino}"
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "mover_arquivo",
            "mover",
            str(raiz_origem),
            str(raiz_destino),
            hash_antes_origem,
            preview,
            "alto",
        )

    raiz_destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(raiz_origem), str(raiz_destino))
    hash_depois = _calcular_hash_arquivo(raiz_destino)

    operacao_obj = pacote.operacoes.first()
    if operacao_obj:
        operacao_obj.hash_depois = hash_depois
        operacao_obj.status = "aplicado"
        operacao_obj.executado_em = timezone.now()
        operacao_obj.resultado = {
            "tamanho": raiz_destino.stat().st_size if raiz_destino.exists() else 0
        }
        operacao_obj.save()

    return {
        "status": "movido",
        "origem": str(raiz_origem),
        "destino": str(raiz_destino),
        "hash_depois": hash_depois,
        "pacote_id": str(pacote.id),
    }


def renomear_arquivo(
    caminho: str,
    novo_nome: str,
    *,
    contexto: dict,
) -> dict[str, Any]:
    """Renomeia arquivo in-place dentro de raiz autorizada."""
    _verificar_rate_limit_contexto(contexto)
    raiz = resolver_caminho(
        caminho, contexto, operacao_requer_escrita=True, verificar_tamanho_max=True
    )
    if not raiz.is_file():
        return {"erro": f"Arquivo não encontrado: {caminho}"}

    destino = raiz.parent / novo_nome
    raiz_destino = resolver_caminho(
        str(destino), contexto, operacao_requer_escrita=True, verificar_tamanho_max=False
    )

    if raiz_destino.exists():
        return {"erro": f"Destino já existe: {novo_nome}"}

    hash_antes = _calcular_hash_arquivo(raiz)
    preview = f"Renomear {caminho} → {novo_nome}"
    with transaction.atomic():
        pacote = PacoteMudancas.objects.create(
            tenant=contexto["tenant_id"],
            department=contexto.get("department_id"),
            agente_id=contexto.get("agente_id"),
            session_id=contexto.get("session_id"),
            status="pronto",
            hash_pacote="",
        )
        _criar_operacao_e_log(
            pacote,
            "renomear_arquivo",
            "renomear",
            str(raiz),
            str(raiz_destino),
            hash_antes,
            preview,
            "medio",
        )

    raiz.rename(raiz_destino)
    hash_depois = _calcular_hash_arquivo(raiz_destino)

    operacao_obj = pacote.operacoes.first()
    if operacao_obj:
        operacao_obj.hash_depois = hash_depois
        operacao_obj.status = "aplicado"
        operacao_obj.executado_em = timezone.now()
        operacao_obj.resultado = {"novo_nome": novo_nome}
        operacao_obj.save()

    return {
        "status": "renomeado",
        "caminho_antigo": str(raiz),
        "caminho_novo": str(raiz_destino),
        "hash_depois": hash_depois,
        "pacote_id": str(pacote.id),
    }


def _obter_raiz_autorizada(contexto: dict) -> RaizAutorizada | None:
    """Retorna a RaizAutorizada para o contexto, se existir."""
    try:
        return (
            RaizAutorizada.objects.filter(tenant_id=contexto["tenant_id"], ativo=True)
            .select_related("department")
            .first()
        )
    except Exception:
        return None


def _backup_arquivo(caminho: Path, contexto: dict) -> None:
    """Cria backup automático do arquivo antes de edição."""
    quarentena_dir = Path(
        getattr(
            settings,
            "FERRAMENTAS_OS_QUARANTENIA_DIR",
            settings.BASE_DIR / "data" / "quarentena",
        )
    )
    backup_dir = quarentena_dir / "_backup"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"{caminho.name}_{timestamp}.bak"
    shutil.copy2(str(caminho), str(backup_path))
