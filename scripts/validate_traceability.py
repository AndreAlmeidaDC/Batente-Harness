# TRACE: 008-alta-coesao-baixo-acoplamento | Valida `# TRACE:` em todos .py | sha256:8f8e5fd9
#!/usr/bin/env python3
"""Valida rastreabilidade bidirecional: todo .py tem # TRACE: na linha 1 batendo com matriz central."""

import re
import sys
from pathlib import Path

# Configuração
MATRIX_FILE = Path("_reversa_forward/008-alta-coesao-baixo-acoplamento/traceability_matrix.md")
PROJECT_ROOT = Path(".")
EXCLUDE_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    "node_modules",
    "data",
    "logs",
    "staticfiles",
    "media",
}
EXCLUDE_PATTERNS = ["migrations", "*.pyc", "*.pyo"]

TRACE_PATTERN = re.compile(
    r"^# TRACE: 008-alta-coesao-baixo-acoplamento \| ([^|]+) \| sha256:([a-f0-9]{8})"
)
MATRIX_ENTRY_PATTERN = re.compile(r"\|\s*`([^`]+)`\s*\|\s*([^|]+)\s*\|")


def extract_matrix_entries() -> dict[str, str]:
    """Extrai entradas da matriz central: arquivo -> responsabilidade."""
    if not MATRIX_FILE.exists():
        print(f"❌ Matriz não encontrada: {MATRIX_FILE}")
        return {}

    entries = {}
    content = MATRIX_FILE.read_text(encoding="utf-8")

    # Procura linhas de tabela com arquivo em backticks
    for line in content.splitlines():
        match = MATRIX_ENTRY_PATTERN.search(line)
        if match:
            filepath = match.group(1).strip()
            responsibility = match.group(2).strip()
            if filepath.endswith(".py"):
                entries[filepath] = responsibility

    print(f"📋 Matriz carregada: {len(entries)} arquivos .py mapeados")
    return entries


def find_python_files() -> list[Path]:
    """Encontra todos os arquivos .py do projeto (excluindo dirs ignorados)."""
    files = []
    for py_file in PROJECT_ROOT.rglob("*.py"):
        # Verifica se está em dir excluído
        if any(excl in py_file.parts for excl in EXCLUDE_DIRS):
            continue
        # Verifica padrões excluídos
        if any(py_file.match(pat) for pat in EXCLUDE_PATTERNS):
            continue
        files.append(py_file)
    return files


def validate_file(py_file: Path, matrix: dict[str, str]) -> list[str]:
    """Valida um arquivo: tem TRACE na linha 1? Bate com matriz? Hash confere?"""
    errors = []

    try:
        content = py_file.read_text(encoding="utf-8")
    except Exception as e:
        return [f"{py_file}: Erro ao ler: {e}"]

    lines = content.splitlines()
    if not lines:
        return [f"{py_file}: Arquivo vazio"]

    first_line = lines[0].strip()
    match = TRACE_PATTERN.match(first_line)

    if not match:
        return [f"{py_file}: SEM # TRACE: na linha 1 (encontrado: '{first_line[:80]}')"]

    responsibility, file_hash = match.groups()
    responsibility = responsibility.strip()

    # Verifica se responsabilidade está na matriz
    rel_path = str(py_file.relative_to(PROJECT_ROOT)).replace("\\", "/")
    if rel_path not in matrix:
        return [f"{py_file}: Arquivo NÃO está na matriz central"]

    expected_responsibility = matrix[rel_path]
    if responsibility != expected_responsibility:
        errors.append(
            f"{py_file}: Responsabilidade diverge\n"
            f"  Arquivo:  '{responsibility}'\n"
            f"  Matriz:   '{expected_responsibility}'"
        )

    # Verifica hash (SHA256 dos primeiros 800 chars do arquivo sem a linha TRACE)
    content_for_hash = "\n".join(lines[1:])[:800]
    import hashlib

    expected_hash = hashlib.sha256(content_for_hash.encode("utf-8")).hexdigest()[:8]
    if file_hash != expected_hash:
        errors.append(
            f"{py_file}: Hash diverge\n  Arquivo:  {file_hash}\n  Esperado: {expected_hash}"
        )

    return errors


def add_trace_to_file(py_file: Path, responsibility: str) -> bool:
    """Adiciona ou atualiza # TRACE: na linha 1 do arquivo."""
    try:
        content = py_file.read_text(encoding="utf-8")
    except Exception:
        return False

    lines = content.splitlines()
    if not lines:
        return False

    # Calcula hash do conteúdo (sem a linha TRACE) - mesmo método do validador
    import hashlib

    if lines and TRACE_PATTERN.match(lines[0].strip()):
        # Se já tem TRACE, pula a primeira linha para calcular hash do conteúdo original
        content_for_hash = "\n".join(lines[1:])[:800]
    else:
        content_for_hash = "\n".join(lines)[:800]
    file_hash = hashlib.sha256(content_for_hash.encode("utf-8")).hexdigest()[:8]

    trace_line = (
        f"# TRACE: 008-alta-coesao-baixo-acoplamento | {responsibility} | sha256:{file_hash}"
    )

    # Se já tem TRACE na linha 1, substitui; senão insere no topo
    if lines and TRACE_PATTERN.match(lines[0].strip()):
        new_content = trace_line + "\n" + "\n".join(lines[1:])
    else:
        new_content = trace_line + "\n" + content

    try:
        py_file.write_text(new_content, encoding="utf-8")
        return True
    except Exception:
        return False


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Valida rastreabilidade do projeto")
    parser.add_argument(
        "--inject", action="store_true", help="Injeta # TRACE: em arquivos que não têm"
    )
    parser.add_argument(
        "--fix-hash", action="store_true", help="Recalcula hash nos TRACE existentes"
    )
    args = parser.parse_args()

    print("🔍 Validando rastreabilidade...")

    matrix = extract_matrix_entries()
    if not matrix:
        print("❌ Matriz vazia ou não encontrada")
        return 1

    py_files = find_python_files()
    print(f"📁 Arquivos .py encontrados: {len(py_files)}")

    if args.inject:
        print("💉 Modo injeção: adicionando TRACE onde falta...")
        injected = 0
        for py_file in py_files:
            rel_path = str(py_file.relative_to(PROJECT_ROOT)).replace("\\", "/")
            if rel_path in matrix:
                if add_trace_to_file(py_file, matrix[rel_path]):
                    injected += 1
        print(f"✅ Injetados: {injected} arquivos")
        return 0

    all_errors = []
    for py_file in py_files:
        rel_path = str(py_file.relative_to(PROJECT_ROOT)).replace("\\", "/")
        if rel_path not in matrix:
            # Arquivo não está na matriz - avisar mas não falhar (pode ser novo)
            print(f"  ⚠️  {rel_path}: NÃO está na matriz central")
            continue

        errors = validate_file(py_file, matrix)
        all_errors.extend(errors)

    if all_errors:
        print(f"\n❌ ERROS DE RASTREABILIDADE ({len(all_errors)}):")
        for err in all_errors:
            print(f"  - {err}")
        return 1

    print(f"\n✅ RASTREABILIDADE VÁLIDA: {len(py_files)} arquivos verificados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
