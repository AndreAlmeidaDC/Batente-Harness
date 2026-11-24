# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app memoria_agentica. | sha256:e9550227
# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app memoria_agentica. | sha256:pendente
"""Configuração do app memoria_agentica."""

from django.apps import AppConfig


class MemoriaAgenticaConfig(AppConfig):
    """App de memória agêntica de longo prazo."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "memoria_agentica"
    verbose_name = "Memória Agêntica"

    def ready(self):
        """Registra signals e tarefas de inicialização."""
        import memoria_agentica.signals  # noqa: F401
