# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do provedor Magalu Cloud no RoteadorLLM. | sha256:49e5c854
# TRACE: 012-chaves-cifradas-banco-magalu | Teste de provedor Magalu no roteador (TT-03). | sha256:pendente
"""Testes do provedor Magalu Cloud no RoteadorLLM.

TT-03: Verifica que o roteador resolve corretamente base_url, headers,
chat_url e plan_model para o provedor "magalu" (Magalu Cloud AI Hub).
"""

import pytest

from billing_byok.services.roteador import RoteadorLLM


@pytest.fixture
def roteador():
    return RoteadorLLM()


@pytest.mark.django_db(False)
class TestProvedorMagaluRoteador:
    """Resolução de provedor Magalu Cloud no roteador."""

    def test_base_url_magalu(self, roteador):
        """base_url do Magalu aponta para a API de inferência brasileira."""
        assert roteador._base_url("magalu", None) == "https://api.inferencia.llm.mglu.io/v1"

    def test_headers_magalu_tem_bearer(self, roteador):
        """Headers do Magalu usam Authorization: Bearer <chave>."""
        headers = roteador._headers("magalu", "chave-teste-magalu")
        assert headers["Authorization"] == "Bearer chave-teste-magalu"

    def test_chat_path_magalu(self, roteador):
        """Caminho do chat do Magalu é compatível com OpenAI."""
        assert roteador._chat_path("magalu", None) == "v1/chat/completions"

    def test_plan_model_magalu_retorna_modelo_padrao(self, roteador):
        """plan_model retorna um modelo padrão válido do Magalu."""
        modelo = roteador.plan_model("magalu", None)
        assert modelo is not None
        assert isinstance(modelo, str)
        assert len(modelo) > 0

    def test_magalu_esta_em_provedores_byok(self):
        """Magalu está na lista de provedores BYOK."""
        from billing_byok.services.roteador import PROVEDORES_BYOK

        assert "magalu" in PROVEDORES_BYOK

    def test_magalu_nao_tem_url_customizada_sem_config(self, roteador):
        """Sem config, base_url usa o padrão da Magalu (não None)."""
        url = roteador._base_url("magalu", None)
        assert url is not None
        assert "mglu.io" in url
