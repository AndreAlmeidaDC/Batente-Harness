# TRACE: 008-alta-coesao-baixo-acoplamento | Adaptador HashiCorp Vault (KV v2) com transporte fake (T010). | sha256:1f3ee396
"""Adaptador HashiCorp Vault (KV v2) com transporte fake (T010).

Cobre o ciclo completo sem rede: gravação no caminho derivado da
referência, leitura, rotação (com checagem de existência), revogação via
``metadata``, mapeamento de status HTTP para ``VaultRefInvalida``/
``VaultIndisponivel``, ref malformada, portão de configuração e o
princípio de que a chave nunca aparece em log.
"""

import logging
import urllib.error

import pytest
from django.test import override_settings

from billing_byok.services.vault import (
    VaultHashicorp,
    VaultIndisponivel,
    VaultRefInvalida,
    obter_adaptador_vault,
)

ADDR = "https://vault.exemplo.com:8200"
TENANT = "11111111-1111-1111-1111-111111111111"
PROVIDER = "openai"
REF = f"{TENANT}:{PROVIDER}:abc123def456"
CAMINHO = f"harness/{TENANT}/{PROVIDER}/abc123def456"
URL_METADATA = f"{ADDR}/v1/secret/metadata/{CAMINHO}"


class TransporteFalso:
    """Transporte determinístico: registra chamadas e devolve respostas programadas.

    Programação: lista de ``(metodo, url_termina_com, status, corpo)`` na
    ordem das chamadas; sem programa, devolve ``(200, {})``.
    """

    def __init__(self, programa=None):
        self.chamadas = []
        self._programa = list(programa or [])

    def __call__(self, metodo, url, *, token, corpo=None, timeout=10.0):
        self.chamadas.append(
            {
                "metodo": metodo,
                "url": url,
                "token": token,
                "corpo": corpo,
                "timeout": timeout,
            }
        )
        if self._programa:
            prog_metodo, prog_fim, status, resposta = self._programa.pop(0)
            assert prog_metodo == metodo, f"esperado {prog_metodo}, veio {metodo}"
            assert url.endswith(prog_fim), f"esperado sufixo {prog_fim}, veio {url}"
            return status, resposta
        return 200, {}


def _adaptador(transporte):
    return VaultHashicorp(addr=ADDR, token="hvac-token", transporte=transporte)


def test_set_secret_grava_no_caminho_derivado_da_ref():
    transporte = TransporteFalso()
    ref = _adaptador(transporte).set_secret(TENANT, PROVIDER, "chave-secreta")

    sufixo = ref.rsplit(":", 1)[1]
    assert ref.startswith(f"{TENANT}:{PROVIDER}:") and len(sufixo) == 12
    chamada = transporte.chamadas[0]
    assert chamada["metodo"] == "POST"
    assert chamada["url"] == f"{ADDR}/v1/secret/data/harness/{TENANT}/{PROVIDER}/{sufixo}"
    assert chamada["token"] == "hvac-token"
    assert chamada["corpo"] == {"data": {"secret": "chave-secreta"}}


def test_get_secret_roundtrip():
    transporte = TransporteFalso(
        programa=[("GET", f"/data/{CAMINHO}", 200, {"data": {"data": {"secret": "abc"}}})]
    )
    assert _adaptador(transporte).get_secret(REF) == "abc"


def test_get_secret_404_vira_ref_invalida():
    transporte = TransporteFalso(programa=[("GET", f"/data/{CAMINHO}", 404, {})])
    with pytest.raises(VaultRefInvalida, match="inválida"):
        _adaptador(transporte).get_secret(REF)


def test_get_secret_500_vira_indisponivel():
    transporte = TransporteFalso(programa=[("GET", f"/data/{CAMINHO}", 500, {})])
    with pytest.raises(VaultIndisponivel, match="HTTP 500"):
        _adaptador(transporte).get_secret(REF)


def test_get_secret_resposta_inesperada_vira_indisponivel():
    transporte = TransporteFalso(programa=[("GET", f"/data/{CAMINHO}", 200, {})])
    with pytest.raises(VaultIndisponivel, match="inesperada"):
        _adaptador(transporte).get_secret(REF)


def test_erro_de_rede_vira_indisponivel():
    def transportes_quebrado(metodo, url, **_kwargs):
        raise urllib.error.URLError("connection refused")

    with pytest.raises(VaultIndisponivel, match="inacessível"):
        _adaptador(transportes_quebrado).get_secret(REF)


def test_rotate_checa_existencia_depois_sobrescreve():
    transporte = TransporteFalso(
        programa=[
            ("GET", f"/data/{CAMINHO}", 200, {"data": {"data": {"secret": "antiga"}}}),
            ("POST", f"/data/{CAMINHO}", 200, {}),
        ]
    )
    _adaptador(transporte).rotate_secret(REF, "chave-nova")

    assert [c["metodo"] for c in transporte.chamadas] == ["GET", "POST"]
    assert transporte.chamadas[1]["corpo"] == {"data": {"secret": "chave-nova"}}


def test_rotate_de_ref_inexistente_falha_sem_gravar():
    transporte = TransporteFalso(programa=[("GET", f"/data/{CAMINHO}", 404, {})])
    with pytest.raises(VaultRefInvalida):
        _adaptador(transporte).rotate_secret(REF, "chave-nova")
    assert len(transporte.chamadas) == 1


def test_revoke_deleta_metadata_completa():
    transporte = TransporteFalso(programa=[("DELETE", f"/metadata/{CAMINHO}", 204, {})])
    _adaptador(transporte).revoke_secret(REF)
    assert transporte.chamadas[0]["url"] == URL_METADATA


def test_revoke_404_vira_ref_invalida():
    transporte = TransporteFalso(programa=[("DELETE", f"/metadata/{CAMINHO}", 404, {})])
    with pytest.raises(VaultRefInvalida):
        _adaptador(transporte).revoke_secret(REF)


def test_ref_malformada_falha_antes_do_transportador():
    transporte = TransporteFalso()
    with pytest.raises(VaultRefInvalida, match="inválida"):
        _adaptador(transporte).get_secret("sem-separadores")
    assert transporte.chamadas == []


def test_chave_nunca_aparece_em_log(caplog):
    transporte = TransporteFalso()
    with caplog.at_level(logging.INFO):
        _adaptador(transporte).set_secret(TENANT, PROVIDER, "chave-super-secreta-123")
    assert "chave-super-secreta-123" not in caplog.text


@override_settings(VAULT_MODE="hashicorp", VAULT_ADDR="", VAULT_TOKEN="")
def test_portao_hashicorp_sem_config_falha_alto():
    with pytest.raises(VaultIndisponivel, match="VAULT_ADDR"):
        obter_adaptador_vault()


@override_settings(
    VAULT_MODE="hashicorp",
    VAULT_ADDR=ADDR,
    VAULT_TOKEN="hvac-token",
    VAULT_MOUNT="kv",
)
def test_portao_hashicorp_com_config_retorna_adaptador():
    adaptador = obter_adaptador_vault()
    assert isinstance(adaptador, VaultHashicorp)
    assert adaptador._mount == "kv"
