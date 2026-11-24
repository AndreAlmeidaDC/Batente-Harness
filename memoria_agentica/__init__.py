# TRACE: 008-alta-coesao-baixo-acoplamento | App de memória agêntica de longo prazo (memoria_agentica). | sha256:eec95186
# TRACE: 008-alta-coesao-baixo-acoplamento | App de memória agêntica de longo prazo. | sha256:pendente
"""App de memória agêntica de longo prazo (memoria_agentica).

Implementa 4 camadas CoALA (Working, Episodic, Semantic, Procedural)
persistidas em EpochDB, com aprendizado via dreaming offline.
"""

default_app_config = "memoria_agentica.apps.MemoriaAgenticaConfig"
