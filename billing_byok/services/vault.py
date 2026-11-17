# TRACE: 008-alta-coesao-baixo-acoplamento | Integração Vault (mock/HashiCorp) | sha256:0d994975
"""Adaptadores de Vault para guarda de chaves de API.

Em desenvolvimento usa o modo mock (arquivo local cifrado via Fernet). O
modo mock **guarda a chave Fernet ao lado do token** — éofuscação de
desenvolvimento, não criptografia de produção. Por isso o mock é recusado
no perfil de produção (T176): qualquer modo desconhecido também falha alto,
em vez de cair silenciosamente no mock.

O modo ``hashicorp`` (produção) usa o adaptador ``VaultHashicorp``: KV v2
via API HTTP da stdlib (sem dependência ``hvac``), com transporte
injetável para testes. Endereço e token vêm de ``VAULT_ADDR``/``VAULT_TOKEN``
e a falta deles falha alto.

A chave em texto claro nunca é registrada em logs, nunca é enviada ao
contexto do agente e nunca entra no filesystem da sandbox.
"""

import json
import logging
import os
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

MODOS_CONHECIDOS = ("mock", "hashicorp")


class VaultBaseError(Exception):
    """Erro base do Vault."""


class VaultIndisponivel(VaultBaseError):
    """Vault indisponível ou sem permissão de acesso."""


class VaultRefInvalida(VaultBaseError):
    """Referência de segredo inválida."""


class VaultAdaptador:
    """Interface comum dos provedores de Vault."""

    def set_secret(self, tenant_id, provider, api_key):
        """Armazena uma chave e devolve a referência de Vault."""
        raise NotImplementedError

    def get_secret(self, vault_ref):
        """Lê uma chave a partir da referência de Vault."""
        raise NotImplementedError

    def rotate_secret(self, vault_ref, new_key):
        """Rotaciona a chave da referência."""
        raise NotImplementedError

    def revoke_secret(self, vault_ref):
        """Revoga a chave da referência."""
        raise NotImplementedError


class VaultMock(VaultAdaptador):
    """Adaptador de desenvolvimento: guarda chaves cifradas em disco local.

    A chave Fernet fica em ``<ref>.meta``, ao lado do token: quem tem acesso
    ao diretório recupera a chave. Serve para desenvolvimento e testes —
    em produção use o adaptador HashiCorp (T176).

    O nome do arquivo troca ``:`` por ``__`` (o Windows recusa ``:`` no
    filesystem, item 1) e a leitura ainda aceita o nome legado para não
    perder chaves salvas em Linux/macOS.
    """

    def _path(self, vault_ref):
        """Caminho do arquivo da referência, seguro no Windows."""
        base = os.path.join(settings.BASE_DIR, ".vault")
        os.makedirs(base, exist_ok=True)
        return os.path.join(base, f"{vault_ref.replace(':', '__')}.key")

    def _path_legado(self, vault_ref):
        """Nome antigo (com ``:``) — somente fallback de leitura/revogação."""
        return os.path.join(settings.BASE_DIR, ".vault", f"{vault_ref}.key")

    def _candidatos(self, vault_ref):
        """Nome novo primeiro, legado depois (chaves salvas antes do fix)."""
        return (self._path(vault_ref), self._path_legado(vault_ref))

    def set_secret(self, tenant_id, provider, api_key):
        from cryptography.fernet import Fernet

        import uuid

        ref = f"{tenant_id}:{provider}:{uuid.uuid4().hex[:12]}"
        key = Fernet.generate_key()
        f = Fernet(key)
        token = f.encrypt(api_key.encode("utf-8"))
        meta_path = self._path(ref) + ".meta"
        with open(self._path(ref), "wb") as fh, open(meta_path, "w") as mh:
            fh.write(token)
            mh.write(key.decode("utf-8"))
        logger.info("Chave guardada no vault mock para %s/%s", tenant_id, provider)
        return ref

    def get_secret(self, vault_ref):
        from cryptography.fernet import Fernet, InvalidToken

        erro_anterior: FileNotFoundError | None = None
        for caminho in self._candidatos(vault_ref):
            try:
                with open(caminho, "rb") as fh, open(caminho + ".meta") as mh:
                    token = fh.read()
                    key = mh.read().encode("utf-8")
            except FileNotFoundError as exc:
                erro_anterior = exc
                continue
            try:
                return Fernet(key).decrypt(token).decode("utf-8")
            except InvalidToken as exc:
                raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from exc
        raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}") from erro_anterior

    def rotate_secret(self, vault_ref, new_key):
        self.set_secret(*vault_ref.split(":")[:2], new_key)

    def revoke_secret(self, vault_ref):
        removidos = 0
        for caminho in self._candidatos(vault_ref):
            for alvo in (caminho, caminho + ".meta"):
                try:
                    os.remove(alvo)
                    removidos += 1
                except FileNotFoundError:
                    continue
        if not removidos:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")


def _http_json(
    metodo: str,
    url: str,
    *,
    token: str,
    corpo: dict | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict]:
    """Transporte HTTP puro (stdlib) para a API do Vault.

    Args:
        metodo: verbo HTTP (GET/POST/DELETE).
        url: URL completa do endpoint KV v2.
        token: ``X-Vault-Token`` de autorização.
        corpo: payload JSON (None = sem corpo).
        timeout: timeout em segundos.

    Returns:
        Tupla ``(status_http, corpo_json)`` — inclusive para 4xx/5xx.

    Raises:
        VaultIndisponivel: se a conexão falhar ou a resposta não for JSON.
    """
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    requisicao = urllib.request.Request(url, data=dados, method=metodo)
    requisicao.add_header("X-Vault-Token", token)
    requisicao.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
            bruto, status = resposta.read(), resposta.status
    except urllib.error.HTTPError as exc:
        bruto, status = exc.read(), exc.code
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise VaultIndisponivel(f"Vault inacessível: {exc}") from exc
    texto = bruto.decode("utf-8") if bruto else "{}"
    try:
        return status, json.loads(texto)
    except json.JSONDecodeError as exc:
        raise VaultIndisponivel(f"Resposta não-JSON do Vault (HTTP {status})") from exc


class VaultHashicorp(VaultAdaptador):
    """Adaptador de produção: KV v2 do HashiCorp Vault via API HTTP (T010).

    Caminho do segredo: ``<mount>/data/harness/<tenant>/<provider>/<token>``,
    derivado da referência ``tenant:provider:token``. Revogação apaga o
    ``metadata`` inteiro (todas as versões). A chave em texto claro só viaja
    no corpo da chamada autenticada e nunca é logada.

    O transporte é injetável (DI): testes usam um fake determinístico em
    vez de rede.
    """

    def __init__(
        self,
        *,
        addr: str,
        token: str,
        mount: str = "secret",
        timeout: float = 10.0,
        transporte=None,
    ) -> None:
        self._addr = (addr or "").rstrip("/")
        self._token = token
        self._mount = (mount or "secret").strip("/")
        self._timeout = timeout
        self._transporte = transporte or _http_json

    def _caminho(self, vault_ref: str) -> str:
        """Referência ``tenant:provider:token`` → caminho KV v2 sob ``harness/``."""
        partes = str(vault_ref).split(":")
        if len(partes) != 3 or not all(p.strip() for p in partes):
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")
        return "/".join(("harness", *partes))

    def _url(self, colecao: str, caminho: str) -> str:
        """URL do endpoint (``data`` leitura/gravação, ``metadata`` revogação)."""
        return f"{self._addr}/v1/{self._mount}/{colecao}/{caminho}"

    def _chamar(self, metodo: str, url: str, *, corpo: dict | None = None) -> tuple[int, dict]:
        """Faz a chamada envolvendo erros de transporte em ``VaultIndisponivel``."""
        try:
            return self._transporte(
                metodo,
                url,
                token=self._token,
                corpo=corpo,
                timeout=self._timeout,
            )
        except VaultIndisponivel:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise VaultIndisponivel(f"Vault inacessível: {exc}") from exc

    def set_secret(self, tenant_id, provider, api_key):
        """Grava uma chave nova (referência aleatória) no KV v2."""
        import uuid

        ref = f"{tenant_id}:{provider}:{uuid.uuid4().hex[:12]}"
        status, _ = self._chamar(
            "POST",
            self._url("data", self._caminho(ref)),
            corpo={"data": {"secret": api_key}},
        )
        if status >= 400:
            raise VaultIndisponivel(f"Vault recusou a gravação (HTTP {status})")
        logger.info("Chave guardada no Vault HashiCorp para %s/%s", tenant_id, provider)
        return ref

    def get_secret(self, vault_ref):
        """Lê a chave; 404 vira ``VaultRefInvalida``, demais erros ``VaultIndisponivel``."""
        status, corpo = self._chamar("GET", self._url("data", self._caminho(vault_ref)))
        if status == 404:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")
        if status >= 400:
            raise VaultIndisponivel(f"Vault recusou a leitura (HTTP {status})")
        try:
            return corpo["data"]["data"]["secret"]
        except (KeyError, TypeError) as exc:
            raise VaultIndisponivel("Resposta inesperada do Vault (sem data.data.secret)") from exc

    def rotate_secret(self, vault_ref, new_key):
        """Sobrescreve a chave; checa existência antes para não criar ref órfã."""
        caminho = self._caminho(vault_ref)
        status, _ = self._chamar("GET", self._url("data", caminho))
        if status == 404:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")
        if status >= 400:
            raise VaultIndisponivel(f"Vault recusou a leitura (HTTP {status})")
        status, _ = self._chamar(
            "POST", self._url("data", caminho), corpo={"data": {"secret": new_key}}
        )
        if status >= 400:
            raise VaultIndisponivel(f"Vault recusou a rotação (HTTP {status})")
        logger.info("Chave rotacionada no Vault HashiCorp para a ref %s", vault_ref)

    def revoke_secret(self, vault_ref):
        """Apaga o ``metadata`` da ref (todas as versões); 404 vira ref inválida."""
        status, _ = self._chamar("DELETE", self._url("metadata", self._caminho(vault_ref)))
        if status == 404:
            raise VaultRefInvalida(f"Referência de Vault inválida: {vault_ref}")
        if status >= 400:
            raise VaultIndisponivel(f"Vault recusou a revogação (HTTP {status})")
        logger.info("Chave revogada no Vault HashiCorp para a ref %s", vault_ref)


def _exigir_modo_suportado(modo: str) -> None:
    """Recusa modo desconhecido em vez de cair silenciosamente no mock.

    Modo vazio (string '') é permitido: indica que o Vault não está
    configurado e as chaves devem ser lidas direto do .env.
    """
    if modo and modo not in MODOS_CONHECIDOS:
        raise VaultIndisponivel(
            f"VAULT_MODE desconhecido: {modo!r}. Valores aceitos: {', '.join(MODOS_CONHECIDOS)}."
        )


def _em_producao() -> bool:
    """Perfil de produção (delegado a `harness_base_pme.ambiente`)."""
    from harness_base_pme.ambiente import em_producao

    return em_producao()


def _recusar_mock_em_producao(modo: str) -> None:
    """Impede o modo mock no perfil de produção (T176)."""
    if modo == "mock" and _em_producao():
        raise VaultIndisponivel(
            "VAULT_MODE=mock é exclusivo de desenvolvimento: a chave Fernet é gravada "
            "ao lado do token em .vault/. Em produção configure VAULT_MODE=hashicorp "
            "com VAULT_ADDR/VAULT_TOKEN — segredos de tenant não podem ser guardados "
            "neste modo."
        )


def obter_adaptador_vault() -> VaultAdaptador | None:
    """Retorna o adaptador de Vault conforme a configuração do ambiente.

    Retorna ``None`` quando ``VAULT_MODE`` está vazio ou não configurado,
    indicando que as chaves devem ser lidas diretamente do .env
    (variáveis de ambiente específicas de cada provedor).

    Raises:
        VaultIndisponivel: se for ``mock`` no perfil de produção, ou se for
            ``hashicorp`` sem ``VAULT_ADDR``/``VAULT_TOKEN`` configurados.
    """
    modo = str(getattr(settings, "VAULT_MODE", "mock") or "").strip().lower()
    _exigir_modo_suportado(modo)
    _recusar_mock_em_producao(modo)
    if not modo:
        # VAULT_MODE vazio: sem Vault, usar .env diretamente.
        return None
    if modo == "hashicorp":
        addr = str(getattr(settings, "VAULT_ADDR", "") or "").strip()
        token = str(getattr(settings, "VAULT_TOKEN", "") or "").strip()
        if not addr or not token:
            raise VaultIndisponivel(
                "VAULT_MODE=hashicorp exige VAULT_ADDR e VAULT_TOKEN configurados "
                "(env/settings). O adaptador HashiCorp falha alto sem endereço/token."
            )
        mount = str(getattr(settings, "VAULT_MOUNT", "secret") or "secret")
        return VaultHashicorp(addr=addr, token=token, mount=mount)
    return VaultMock()
