# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de resolver_caminho contra RaizAutorizada: caminho válido, traversal, symlink, isolamento. | sha256:7c8467db
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de resolver_caminho contra RaizAutorizada. | sha256:pendente
"""Testes de resolver_caminho contra RaizAutorizada: caminho válido, traversal, symlink, isolamento."""

import pytest
from django.contrib.auth.models import User

from ferramentas.models import RaizAutorizada


def _criar_raiz(tmp_path, tenant_id, modo="leitura_escrita", ativo=True):
    return RaizAutorizada.objects.create(
        tenant_id=tenant_id,
        caminho_absoluto=str(tmp_path),
        modo=modo,
        ativo=ativo,
        criado_por=User.objects.create_user(username=f"user_{tenant_id[:8]}", password="x"),
    )


@pytest.mark.django_db
def test_resolver_caminho_valido(tmp_path):
    """Caminho relativo dentro da raiz autorizada deve ser resolvido."""
    raiz = _criar_raiz(tmp_path, "tenant-a")
    from ferramentas.caminhos import resolver_caminho

    alvo = resolver_caminho("arquivo.txt", {"tenant_id": str(raiz.tenant_id)})
    assert alvo == tmp_path / "arquivo.txt"
    assert alvo.is_relative_to(tmp_path)


@pytest.mark.django_db
def test_resolver_caminho_traversal_bloqueado(tmp_path):
    """Caminho com ../ deve ser bloqueado (CaminhoBloqueado)."""
    raiz = _criar_raiz(tmp_path, "tenant-a")
    from ferramentas.caminhos import CaminhoBloqueado, resolver_caminho

    with pytest.raises(CaminhoBloqueado):
        resolver_caminho("../../etc/passwd", {"tenant_id": str(raiz.tenant_id)})


@pytest.mark.django_db
def test_resolver_caminho_caminho_absoluto_fora_da_raiz_bloqueado(tmp_path):
    """Caminho absoluto fora da raiz deve ser bloqueado."""
    raiz = _criar_raiz(tmp_path, "tenant-a")
    from ferramentas.caminhos import CaminhoBloqueado, resolver_caminho

    with pytest.raises(CaminhoBloqueado):
        resolver_caminho("/etc/passwd", {"tenant_id": str(raiz.tenant_id)})


@pytest.mark.django_db
def test_resolver_caminho_isolamento_multi_tenant(tmp_path):
    """Tenant A não deve resolver caminhos na raiz do tenant B."""
    raiz_a = _criar_raiz(tmp_path, "tenant-a")
    from ferramentas.caminhos import CaminhoBloqueado, resolver_caminho

    # Tentativa de tenant A usar caminho da raiz do tenant B (outro tenant_id)
    with pytest.raises(CaminhoBloqueado):
        resolver_caminho(
            "arquivo.txt",
            {"tenant_id": "tenant-b-inexistente"},
        )

    # Mesmo com tmp_path existente, tenant B não tem raiz autorizada
    assert not RaizAutorizada.objects.filter(tenant_id="tenant-b-inexistente", ativo=True).exists()


@pytest.mark.django_db
def test_resolver_caminho_raiz_inativa_bloqueado(tmp_path):
    """Raiz inativa deve ser bloqueada."""
    raiz = _criar_raiz(tmp_path, "tenant-a", ativo=False)
    from ferramentas.caminhos import CaminhoBloqueado, resolver_caminho

    with pytest.raises(CaminhoBloqueado):
        resolver_caminho("arquivo.txt", {"tenant_id": str(raiz.tenant_id)})


@pytest.mark.django_db
def test_resolver_caminho_symlink_raiz_bloqueado(tmp_path):
    """Se a própria raiz for symlink apontando fora, deve ser ignorada/bloqueada."""
    raiz = _criar_raiz(tmp_path, "tenant-a")
    # Cria um symlink fora da raiz apontando para dentro dela (simulando raiz como symlink)
    alvo_fora = tmp_path / "fora"
    alvo_fora.mkdir(exist_ok=True)
    symlink_raiz = tmp_path / "link_raiz"
    symlink_raiz.symlink_to(alvo_fora)

    from ferramentas.caminhos import CaminhoBloqueado, resolver_caminho

    # O link_raiz não é uma raiz autorizada (não está no banco), então deve ser bloqueado
    with pytest.raises(CaminhoBloqueado):
        resolver_caminho("qualquer_coisa", {"tenant_id": str(raiz.tenant_id)})
