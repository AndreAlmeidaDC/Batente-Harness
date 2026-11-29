# Medição — dedupe

| Métrica | Antes | Depois |
|---------|-------|--------|
| Checagens no set por memória | 2 (`chave` e `chave[:300]`) | 1 (`chave`) |
| Inserções no set por memória | 2 | 1 |
| Falsos dedupes por prefixo | possíveis | eliminados |

Evidência: `memoria_agentica/tests` verde.
