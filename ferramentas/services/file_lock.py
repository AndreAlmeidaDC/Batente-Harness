# TRACE: 008-alta-coesao-baixo-acoplamento | Lock exclusivo por caminho de arquivo para prevenir TOCTOU e concorrência. | sha256:fec85273
# TRACE: 008-alta-coesao-baixo-acoplamento | Lock exclusivo por caminho de arquivo (anti-TOCTOU). | sha256:pendente
"""Lock exclusivo por caminho de arquivo para prevenir TOCTOU e concorrência.

Usa ``fcntl.flock`` para adquirir um lock exclusivo no arquivo de destino
antes de aplicar uma mutação. Se outro processo já estiver com o lock, a
operacao aguarda ou falha apos um timeout.
"""

from __future__ import annotations

import fcntl
import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

# Diretorio para arquivos de lock (sob data/, ignorado no Git/imagem)
LOCK_DIR_ENV = "FERRAMENTAS_OS_LOCK_DIR"


def _obter_diretorio_lock() -> Path:
    """Retorna o diretorio onde arquivos de lock sao criados."""
    from django.conf import settings

    return Path(
        getattr(
            settings,
            LOCK_DIR_ENV,
            settings.BASE_DIR / "data" / "locks",
        )
    )


def _caminho_lock(caminho_arquivo: str) -> Path:
    """Gera o caminho do arquivo de lock para um caminho dado."""
    lock_dir = _obter_diretorio_lock()
    lock_dir.mkdir(parents=True, exist_ok=True)

    # Usa um hash do caminho para evitar problemas com caracteres especiais
    import hashlib

    hash_caminho = hashlib.sha256(caminho_arquivo.encode()).hexdigest()[:16]
    nome_arquivo = Path(caminho_arquivo).name or "lock"
    return lock_dir / f"lock_{hash_caminho}_{nome_arquivo}.lock"


@contextmanager
def lock_exclusivo(
    caminho_arquivo: str,
    *,
    timeout: float = 30.0,
    intervalo_poll: float = 0.5,
) -> Iterator[None]:
    """Adquire um lock exclusivo para o caminho de arquivo.

    Args:
        caminho_arquivo: caminho do arquivo a ser protegido.
        timeout: tempo maximo de espera pelo lock em segundos.
        intervalo_poll: intervalo entre tentativas de aquisicao.

    Yields:
        None quando o lock foi adquirido.

    Raises:
        TimeoutError: se nao conseguir adquirir o lock dentro do timeout.
    """
    lock_path = _caminho_lock(caminho_arquivo)
    lock_fd = None
    inicio = time.time()

    try:
        lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)

        while True:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                # Lock adquirido com sucesso
                break
            except BlockingIOError:
                # Outro processo tem o lock
                decorrido = time.time() - inicio
                if decorrido >= timeout:
                    raise TimeoutError(
                        f"Nao foi possivel adquirir lock exclusivo para "
                        f"{caminho_arquivo} apos {timeout}s"
                    ) from None
                time.sleep(intervalo_poll)

        yield

    finally:
        if lock_fd is not None:
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
            except OSError:
                pass


def bloqueio_disponivel(caminho_arquivo: str) -> bool:
    """Verifica se o lock esta disponível (nao está segurado por outro processo)."""
    lock_path = _caminho_lock(caminho_arquivo)
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
            return True
        except BlockingIOError:
            return False
        finally:
            os.close(fd)
    except OSError:
        return False


def limpar_locks_estaleiros() -> int:
    """Remove arquivos de lock estaleiros (mais de 1 hora sem uso).

    Retorna o numero de locks removidos.
    """
    import time as _time

    lock_dir = _obter_diretorio_lock()
    if not lock_dir.exists():
        return 0

    agora = _time.time()
    corte = agora - 3600  # 1 hora
    removidos = 0

    for lock_file in lock_dir.iterdir("*.lock"):
        if not lock_file.is_file():
            continue
        try:
            mtime = lock_file.stat().st_mtime
            if mtime < corte:
                lock_file.unlink()
                removidos += 1
        except OSError:
            pass

    return removidos
