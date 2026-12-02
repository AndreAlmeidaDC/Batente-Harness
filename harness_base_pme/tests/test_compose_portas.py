# TRACE: 008-alta-coesao-baixo-acoplamento | Serviços internos não publicam portas no host (T177). | sha256:53c6ba9b
"""Serviços internos não publicam portas no host (T177).

PostgreSQL, Redis, EpochDB e Phoenix falam só na rede do Compose. O
acesso a partir do host em desenvolvimento vem do overlay explícito
``docker-compose.dev.yml``, com binding em 127.0.0.1 (o EpochDB não tem
porta nem no overlay: dev/teste usa o modo embarcado).
"""

from pathlib import Path

import yaml
from django.conf import settings

SERVICOS_INTERNOS = ("postgres", "redis", "epochdb", "phoenix")
SERVICOS_COM_PORTA_DEV = ("postgres", "redis", "phoenix")


def _ler(nome: str) -> dict:
    """Estrutura de um arquivo Compose."""
    return yaml.safe_load((Path(settings.BASE_DIR) / nome).read_text(encoding="utf-8"))


def test_servicos_internos_nao_publicam_porta_em_producao():
    """Nenhum serviço interno tem `ports` no compose de produção."""
    servicos = _ler("docker-compose.yml")["services"]

    for nome in SERVICOS_INTERNOS:
        assert "ports" not in servicos[nome], f"{nome} publica porta em produção"


def test_aplicacao_continua_publica_8000():
    """O app é a única superfície pública do stack."""
    assert _ler("docker-compose.yml")["services"]["app"]["ports"] == ["8000:8000"]


def test_overlay_de_dev_publica_somente_loopback():
    """O overlay de dev devolve as portas, mas apenas em 127.0.0.1."""
    overlay = _ler("docker-compose.dev.yml")["services"]

    for nome in SERVICOS_COM_PORTA_DEV:
        for porta in overlay[nome]["ports"]:
            assert porta.startswith("127.0.0.1:"), f"{nome}: {porta}"


def test_overlay_de_dev_nao_altera_nada_alem_de_ports():
    """O overlay só adiciona `ports`: nenhuma config de produção é relaxada."""
    overlay = _ler("docker-compose.dev.yml")["services"]

    for nome, corpo in overlay.items():
        assert set(corpo) == {"ports"}, f"{nome} tem chaves além de ports: {set(corpo)}"


def test_overlay_nao_e_carregado_automaticamente():
    """`docker compose up` puro não aplica o overlay (nome não é override padrão)."""
    padrao = Path(settings.BASE_DIR) / "docker-compose.override.yml"
    assert not padrao.exists()
