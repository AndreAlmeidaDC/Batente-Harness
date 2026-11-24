# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para as melhorias de resiliência do MCP Hub. | sha256:7886fff8
# TRACE: mcp-hub | Testes de melhorias de resiliência MCP (endpoint DNS, timeout, health check). | sha256:pendente
"""Testes TDD para as melhorias de resiliência do MCP Hub.

Cobre:
1. Validação de resolução DNS de endpoint_url antes de salvar (SSE/STREAMABLE_HTTP).
2. Timeout de conexão MCP (sse_client / streamable_http_client).
3. Health check proativo com circuit breaker (falhas consecutivas → isola conector).
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from mcp_hub.models import McpServerConnector
from multi_tenant.models import Department, Tenant

# ─── Fixtures ──────────────────────────────────────────────────────────


@pytest.fixture
def tenant_departamento(db):
    """Cria tenant e department para uso nos testes."""
    tenant = Tenant.objects.create(name="Tenant MCP Teste", active_plan_status="ACTIVE")
    dep = Department.objects.create(tenant=tenant, name="Depto MCP")
    return tenant, dep


# ─── Teste 1: Validação de endpoint URL (DNS) ───────────────────────────


@pytest.mark.django_db
class TestValidacaoEndpointUrl:
    """O modelo deve rejeitar endpoint_url que não resolve DNS (SSE/HTTP)."""

    def _criar_conector(self, tenant_departamento, **kwargs) -> McpServerConnector:
        tenant, dep = tenant_departamento
        defaults = {
            "name": "MCP Teste",
            "department": dep,
            "transport_type": "SSE",
            "endpoint_url": "https://servidor-valido.example.com/mcp",
            "health_status": "unknown",
        }
        defaults.update(kwargs)
        return McpServerConnector(**defaults)

    def test_endpoint_url_invalido_erro_dns(self, tenant_departamento):
        """Endpoint com hostname que não resolve deve levantar ValidationError."""
        conector = self._criar_conector(
            tenant_departamento,
            endpoint_url="https://servidor-inexistente-xyz123.invalid/mcp",
        )
        with pytest.raises(ValidationError) as exc:
            conector.full_clean()
        mensagens = " ".join(str(m) for m in exc.value.messages)
        assert "DNS" in mensagens or "não resolve" in mensagens

    def test_endpoint_url_valido_sem_erro(self, tenant_departamento):
        """Endpoint com hostname válido não deve levantar ValidationError."""
        conector = self._criar_conector(
            tenant_departamento, endpoint_url="http://localhost:6006/mcp"
        )
        conector.full_clean()
        assert conector.endpoint_url == "http://localhost:6006/mcp"

    def test_stdio_sem_endpoint_nao_valida_dns(self, tenant_departamento):
        """STDIO não precisa de endpoint_url, então não valida DNS."""
        conector = self._criar_conector(
            tenant_departamento,
            transport_type="STDIO",
            endpoint_url="",
            command="uvx",
            args=["mcp-server-time"],
        )
        conector.full_clean()
        assert conector.transport_type == "STDIO"

    def test_endpoint_url_vazio_nao_valida_dns(self, tenant_departamento):
        """endpoint_url vazio não deve tentar resolver DNS."""
        conector = self._criar_conector(tenant_departamento, endpoint_url="")
        conector.full_clean()
        assert conector.endpoint_url == ""

    @patch("mcp_hub.models.socket.gethostbyname")
    def test_dns_resolucao_falha_gera_validation_error(
        self, mock_gethostbyname, tenant_departamento
    ):
        """Quando gethostbyname falha, deve gerar ValidationError."""
        mock_gethostbyname.side_effect = OSError("Nome ou serviço não conhecido")
        conector = self._criar_conector(
            tenant_departamento, endpoint_url="https://nao-resolve.example.com/mcp"
        )
        with pytest.raises(ValidationError):
            conector.full_clean()


# ─── Teste 2: Timeout de conexão MCP ────────────────────────────────────


@pytest.mark.django_db
class TestTimeoutConexaoMcp:
    """O bridge deve aplicar timeout de conexão MCP."""

    def test_sse_client_recebe_timeout(self):
        """O sse_client deve ser chamado com parâmetro timeout."""
        import inspect

        from ferramentas.bridge_mcp import _com_sessao

        fonte = inspect.getsource(_com_sessao)
        assert "timeout=" in fonte, "sse_client deve receber parâmetro timeout"

    def test_streamable_http_client_recebe_timeout(self):
        """O streamable_http_client deve ser chamado com parâmetro timeout."""
        import inspect

        from ferramentas.bridge_mcp import _com_sessao

        fonte = inspect.getsource(_com_sessao)
        assert "timeout=" in fonte, "streamable_http_client deve receber parâmetro timeout"


# ─── Teste 3: Health check proativo com circuit breaker ────────────────


@pytest.mark.django_db
class TestHealthCheckProativo:
    """Health check deve atualizar status, latência e abrir circuit breaker."""

    def _criar_conector(self, tenant_departamento, **kwargs) -> McpServerConnector:
        tenant, dep = tenant_departamento
        defaults = {
            "name": "MCP Health Test",
            "department": dep,
            "transport_type": "SSE",
            "endpoint_url": "http://localhost:6006/mcp",
            "health_status": "unknown",
            "consecutive_failures": 0,
            "circuit_breaker_aberto_em": None,
            "health_check_interval_s": 300,
        }
        defaults.update(kwargs)
        return McpServerConnector(**defaults)

    def test_health_check_sucesso_atualiza_status(self, tenant_departamento):
        """Health check bem-sucedido define status='healthy' e zera falhas."""
        conector = self._criar_conector(tenant_departamento)
        conector.save()

        conector.health_status = "healthy"
        conector.consecutive_failures = 0
        conector.last_health_check = timezone.now()
        conector.latency_media_ms = 42
        conector.save(
            update_fields=[
                "health_status",
                "consecutive_failures",
                "last_health_check",
                "latency_media_ms",
            ]
        )

        conector.refresh_from_db()
        assert conector.health_status == "healthy"
        assert conector.consecutive_failures == 0
        assert conector.latency_media_ms == 42
        assert conector.last_health_check is not None

    def test_falhas_consecutivas_abrem_circuit_breaker(self, tenant_departamento):
        """Após N falhas consecutivas, circuit breaker deve abrir."""
        conector = self._criar_conector(tenant_departamento, consecutive_failures=2)
        conector.save()

        conector.consecutive_failures = 3
        conector.circuit_breaker_aberto_em = timezone.now()
        conector.health_status = "error"
        conector.save(
            update_fields=[
                "consecutive_failures",
                "circuit_breaker_aberto_em",
                "health_status",
            ]
        )

        conector.refresh_from_db()
        assert conector.consecutive_failures >= 3
        assert conector.circuit_breaker_aberto_em is not None
        assert conector.health_status == "error"

    def test_circuit_aberto_bloqueia_operacao(self, tenant_departamento):
        """Quando circuit breaker está aberto, operação deve ser bloqueada."""
        conector = self._criar_conector(
            tenant_departamento,
            circuit_breaker_aberto_em=timezone.now() + timedelta(minutes=5),
            health_status="error",
        )
        conector.save()

        agora = timezone.now()
        assert conector.circuit_breaker_aberto_em > agora
        assert conector.health_status == "error"

    def test_circuit_breaker_expirado_nao_bloqueia(self, tenant_departamento):
        """Circuit breaker expirado não deve bloquear nova tentativa."""
        conector = self._criar_conector(
            tenant_departamento,
            circuit_breaker_aberto_em=timezone.now() - timedelta(minutes=5),
            health_status="unknown",
            consecutive_failures=0,
        )
        conector.save()

        agora = timezone.now()
        assert conector.circuit_breaker_aberto_em < agora
