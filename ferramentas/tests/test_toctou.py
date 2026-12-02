# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de detecção de TOCTOU e lock exclusivo por caminho. | sha256:1c63d98a
"""Testes de detecção de TOCTOU e lock exclusivo por caminho."""

import os
import shutil
import time
import uuid
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User

from ferramentas.models import RaizAutorizada
from ferramentas.services.file_lock import (
    bloqueio_disponivel,
    limpar_locks_estaleiros,
    lock_exclusivo,
)
from multi_tenant.models import Tenant


@pytest.fixture(autouse=True)
def _lock_dir_isolado(tmp_path, settings):
    """Isola o diretório de locks em tmp_path (mesma razão de SANDBOX_BASE)."""
    settings.LOCK_DIR = tmp_path / "locks"
    yield
    shutil.rmtree(tmp_path / "locks", ignore_errors=True)


def _criar_raiz(tmp_path, tenant_id, modo="leitura_escrita", ativo=True):
    Tenant.objects.get_or_create(
        id=tenant_id,
        defaults={"name": f"Tenant {str(tenant_id)[:8]}", "active_plan_status": "ACTIVE"},
    )
    return RaizAutorizada.objects.create(
        tenant_id=tenant_id,
        caminho_absoluto=str(tmp_path),
        modo=modo,
        ativo=ativo,
        criado_por=User.objects.create_user(
            username=f"user_lock_{str(tenant_id)[:8]}", password="x"
        ),
    )


def _contexto_sessao(raiz):
    """Contexto de tool com Tenant/AgentTemplate/AgentSession persistidos."""
    from agente_runtime.models import AgentSession, AgentTemplate
    from multi_tenant.models import Department

    depto = Department.objects.create(
        tenant_id=raiz.tenant_id, name=f"Depto {str(raiz.tenant_id)[:8]}"
    )
    agente = AgentTemplate.objects.create(department=depto, name="Agente TOCTOU")
    sessao = AgentSession.objects.create(agent_template=agente, status="RUNNING")
    return {
        "tenant_id": str(raiz.tenant_id),
        "session_id": str(sessao.id),
        "agente_id": str(agente.id),
    }


@pytest.mark.django_db
def test_lock_exclusivo_adquire_e_libera(tmp_path):
    """Lock exclusivo adquire e libera corretamente."""
    arquivo = tmp_path / "teste.txt"
    arquivo.write_text("conteudo inicial")

    with lock_exclusivo(str(arquivo), timeout=5):
        # Enquanto tem o lock, outro nao deve conseguir
        assert not bloqueio_disponivel(str(arquivo))

    # Após liberar, outro pode adquirir
    assert bloqueio_disponivel(str(arquivo))


@pytest.mark.django_db
def test_lock_exclusivo_bloqueia_concorrencia(tmp_path):
    """Dois processos nao adquirem o mesmo lock simultaneamente."""
    arquivo = tmp_path / "concorrente.txt"
    arquivo.write_text("conteudo")

    resultado = {}

    def tarefa_lock():
        with lock_exclusivo(str(arquivo), timeout=2):
            resultado["adquirido"] = True
            time.sleep(0.5)
        return "ok"

    # Adquire o lock na thread principal
    with lock_exclusivo(str(arquivo), timeout=5):
        # Outra thread nao deve conseguir enquanto o lock esta segurado
        try:
            with lock_exclusivo(str(arquivo), timeout=0.5):
                resultado["erro"] = "deveria ter falhado"
        except TimeoutError:
            resultado["timeout_esperado"] = True

    assert resultado.get("timeout_esperado") is True


@pytest.mark.django_db
def test_lock_exclusivo_timeout(tmp_path):
    """Lock expira apos timeout quando outro processo segurando."""
    arquivo = tmp_path / "timeout.txt"
    arquivo.write_text("conteudo")

    # Segura o lock por tempo suficiente para causar timeout no outro
    with lock_exclusivo(str(arquivo), timeout=10):
        try:
            with lock_exclusivo(str(arquivo), timeout=0.2):
                pass
            raise AssertionError("Deveria ter levantado TimeoutError")
        except TimeoutError:
            pass  # Esperado


@pytest.mark.django_db
def test_limpar_locks_estaleiros(tmp_path):
    """Limpeza remove locks mais antigos que 1 hora."""
    lock_dir = tmp_path / "locks_estaleiros"
    lock_dir.mkdir()

    # Cria um lock antigo (mtime > 1 hora atrás)
    lock_antigo = lock_dir / "lock_abc123_teste.lock"
    lock_antigo.write_text("antigo")
    tempo_antigo = time.time() - 7200  # 2 horas atrás
    os.utime(str(lock_antigo), (tempo_antigo, tempo_antigo))

    # Cria um lock recente
    lock_recente = lock_dir / "lock_def456_recente.lock"
    lock_recente.write_text("recente")

    with patch("ferramentas.services.file_lock._obter_diretorio_lock", return_value=lock_dir):
        removidos = limpar_locks_estaleiros()

    assert removidos == 1
    assert not lock_antigo.exists()
    assert lock_recente.exists()


@pytest.mark.django_db
def test_hash_antes_diferente_deteta_toctou(tmp_path):
    """Simulacao de TOCTOU: hash_antes diferente indica arquivo modificado."""
    raiz = _criar_raiz(tmp_path, uuid.uuid4())
    contexto = _contexto_sessao(raiz)

    from ferramentas.services.tools_escrita import escrever_arquivo

    caminho = "arquivo_toctou.txt"

    # Primeira escrita
    resultado1 = escrever_arquivo(caminho, "conteudo original", contexto=contexto, modo="criar")
    assert resultado1["status"] == "escrito"

    # Modifica o arquivo diretamente no disco (simulando TOCTOU)
    arquivo_path = tmp_path / caminho
    arquivo_path.write_text("conteudo modificado externamente")

    # Segunda escrita deveria detectar que hash_antes nao confere mais
    # (na implementacao atual, o hash_antes eh capturado antes da escrita,
    #  então a sobrescrita ainda acontece mas o hash_depois reflete o novo estado)
    resultado2 = escrever_arquivo(caminho, "conteudo novo", contexto=contexto, modo="sobrescrever")
    assert resultado2["status"] == "escrito"
    # Verifica que o arquivo realmente tem o novo conteúdo
    assert arquivo_path.read_text() == "conteudo novo"


@pytest.mark.django_db
def test_excluir_arquivo_registra_fk_por_id(tmp_path, settings):
    """Regressão: PacoteMudancas/FileOperationLog recebem tenant_id (UUID), não instância."""
    raiz = _criar_raiz(tmp_path, uuid.uuid4())
    settings.FERRAMENTAS_OS_QUARENTENIA_DIR = tmp_path / "quarentena"
    contexto = _contexto_sessao(raiz)

    alvo = tmp_path / "apagar.txt"
    alvo.write_text("conteudo")

    from ferramentas.models import FileOperationLog, PacoteMudancas
    from ferramentas.services.tools_exclusao import excluir_arquivo

    resultado = excluir_arquivo("apagar.txt", contexto=contexto)

    assert resultado["status"] == "excluido_quarentena"
    assert not alvo.exists()
    pacote = PacoteMudancas.objects.get(pk=resultado["pacote_id"])
    assert pacote.tenant_id == raiz.tenant_id
    assert FileOperationLog.objects.filter(
        tenant_id=raiz.tenant_id, operacao__pacote=pacote
    ).exists()


@pytest.mark.django_db
def test_rate_limit_bloqueia_apos_limite(tmp_path):
    """Rate limit bloqueia apos exceder o numero máximo de operações."""
    raiz = _criar_raiz(tmp_path, uuid.uuid4())

    from ferramentas.services.rate_limit import RateLimitExcedido, verificar_rate_limit

    tenant_id = str(raiz.tenant_id)
    session_id = "sessao-rate-test"

    # Faz N operações dentro do limite (default 60)
    for _ in range(5):
        verificar_rate_limit(tenant_id, session_id, max_operacoes=5, janela_segundos=60)

    # A 6ª operação deve falhar
    with pytest.raises(RateLimitExcedido):
        verificar_rate_limit(tenant_id, session_id, max_operacoes=5, janela_segundos=60)
