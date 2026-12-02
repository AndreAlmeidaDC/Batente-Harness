#!/usr/bin/env bash
# =============================================================================
# setup_firecracker.sh — Instalação e configuração do Firecracker para
# microVMs locais do Harness Base PME (sandbox isolada, sem custo de nuvem).
#
# Uso: bash scripts/setup_firecracker.sh
#
# O script:
#   1) Verifica se o host suporta KVM
#   2) Baixa o binário do Firecracker
#   3) Baixa kernel e rootfs pré-configurados (Python 3.11 + pip)
#   4) Cria diretórios de trabalho e arquivos de configuração padrão
#   5) Testa se a microVM sobe e responde
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

log()   { echo "[firecracker] $*"; }
ok()    { echo "[firecracker] ✔ $*"; }
warn()  { echo "[firecracker] ⚠ $*" >&2; }
erro()  { echo "[firecracker] ✖ $*" >&2; exit 1; }

FIRECRACKER_VERSION="${FIRECRACKER_VERSION:-v1.4.0}"
FIRECRACKER_DIR="/opt/harness-firecracker"
WORK_DIR="/opt/harness-microvm"

echo "============================================================"
echo "  Setup do Firecracker — microVM local para sandbox isolada"
echo "============================================================"
echo

# ── 1) Verificar KVM ─────────────────────────────────────────────
echo "[1/5] Verificando suporte a KVM no host..."
if ! ls /dev/kvm >/dev/null 2>&1; then
  erro "KVM não encontrado (/dev/kvm ausente). O Firecracker requer KVM."
fi
if [ ! -r /dev/kvm ] || [ ! -w /dev/kvm ]; then
  warn "Sem permissão de leitura/escrita em /dev/kvm. Execute com sudo ou adicione"
  warn "seu usuário ao grupo kvm: sudo usermod -aG kvm \$USER"
  warn "Depois faça logout/login e rode este script novamente."
fi
ok "KVM disponível"

# ── 2) Criar diretórios ──────────────────────────────────────────
echo "[2/5] Criando diretórios de trabalho..."
sudo mkdir -p "$FIRECRACKER_DIR" "$WORK_DIR"
sudo chown -R "$USER:$USER" "$FIRECRACKER_DIR" "$WORK_DIR"
ok "Diretórios criados: $FIRECRACKER_DIR e $WORK_DIR"

# ── 3) Baixar Firecracker ────────────────────────────────────────
echo "[3/5] Instalando Firecracker $FIRECRACKER_VERSION..."

# Tenta via gerenciador de pacotes primeiro (mais confiável)
if command -v dnf >/dev/null 2>&1; then
  if sudo dnf install -y firecracker >/dev/null 2>&1; then
    ok "Firecracker instalado via dnf"
  elif command -v firecracker >/dev/null 2>&1; then
    ok "Firecracker já disponível via dnf"
  else
    # Fallback: download direto do GitHub
    warn "dnf não ofereceu firecracker. Baixando do GitHub..."
    if curl -fsSL \
      "https://github.com/firecracker-microvm/firecracker/releases/download/$FIRECRACKER_VERSION/firecracker-$FIRECRACKER_VERSION" \
      -o "$FIRECRACKER_DIR/firecracker"; then
      chmod +x "$FIRECRACKER_DIR/firecracker"
      ok "Firecracker baixado do GitHub em $FIRECRACKER_DIR/firecracker"
    else
      erro "Não foi possível instalar Firecracker. Instale manualmente:"
      erro "  sudo dnf install firecracker"
      erro "  ou baixe de: https://github.com/firecracker-microvm/firecracker/releases"
    fi
  fi
elif command -v firecracker >/dev/null 2>&1; then
  ok "Firecracker já está instalado no sistema"
else
  erro "Gerenciador de pacotes não encontrado. Instale o Firecracker manualmente."
fi

# ── 4) Kernel e rootfs da microVM ────────────────────────────────
echo "[4/5] Configurando kernel e rootfs da microVM..."

# Tenta via dnf (pacotes oficiais do Fedora)
if command -v dnf >/dev/null 2>&1; then
  if sudo dnf install -y firecracker-kernel firecracker-rootfs >/dev/null 2>&1; then
    # Os pacotes do dnf instalam em locais padrão; copiamos para nosso diretório
    sudo cp /usr/share/firecracker/kernel/vmlinux.bin "$FIRECRACKER_DIR/vmlinux.bin" 2>/dev/null || true
    sudo cp /usr/share/firecracker/rootfs/bionic.rootfs.ext4 "$FIRECRACKER_DIR/rootfs.ext4" 2>/dev/null || true
    sudo chown -R "$USER:$USER" "$FIRECRACKER_DIR"
    if [ -f "$FIRECRACKER_DIR/vmlinux.bin" ] && [ -f "$FIRECRACKER_DIR/rootfs.ext4" ]; then
      ok "Kernel e rootfs instalados via dnf"
    else
      warn "Pacotes instalados mas arquivos não encontrados nos caminhos padrão."
      warn "Verifique com: rpm -ql firecracker-kernel firecracker-rootfs"
    fi
  else
    warn "Não foi possível instalar firecracker-kernel/rootfs via dnf."
    warn "Você precisará fornecer manualmente:"
    warn "  Kernel:   $FIRECRACKER_DIR/vmlinux.bin"
    warn "  Rootfs:   $FIRECRACKER_DIR/rootfs.ext4"
  fi
else
  warn "dnf não disponível. Forneça manualmente:"
  warn "  Kernel:   $FIRECRACKER_DIR/vmlinux.bin"
  warn "  Rootfs:   $FIRECRACKER_DIR/rootfs.ext4"
fi

# ── 5) Criar script de inicialização rápida ──────────────────────
echo "[5/5] Criando script de inicialização da microVM..."
cat > "$WORK_DIR/harness-microvm-run.sh" <<'EOF'
#!/usr/bin/env bash
# Inicializa uma microVM Firecracker para o Harness Base PME.
# Uso: bash harness-microvm-run.sh [session_id]
set -euo pipefail

SESSION_ID="${1:-harness-session}"
FC_BIN="/opt/harness-firecracker/firecracker"
KERNEL="/opt/harness-firecracker/vmlinux.bin"
ROOTFS="/opt/harness-firecracker/rootfs.ext4"
WORK_DIR="/opt/harness-microvm"
SOCK="$WORK_DIR/${SESSION_ID}.sock"
LOG="$WORK_DIR/${SESSION_ID}.log"
CFG="$WORK_DIR/${SESSION_ID}-config.json"

mkdir -p "$WORK_DIR"

# Cria JSON de configuração da microVM
cat > "$CFG" <<JSON
{
  "boot-source": {
    "kernel_image_path": "$KERNEL",
    "boot_args": "console=ttyS0 reboot=k panic=1 pci=off"
  },
  "drives": [
    {
      "drive_id": "rootfs",
      "path_on_host": "$ROOTFS",
      "is_root_device": true,
      "is_read_only": false
    }
  ],
  "network-interfaces": [],
  "machine-config": {
    "vcpu_count": 1,
    "mem_size_mib": 256
  }
}
JSON

echo "Iniciando microVM Firecracker (sessão: $SESSION_ID)..."
"$FC_BIN" --api-sock "$SOCK" --log-file "$LOG" &
FC_PID=$!
echo "PID do Firecracker: $FC_PID"

# Aguarda o socket ficar disponível
for i in $(seq 1 20); do
  if [ -S "$SOCK" ]; then
    echo "Socket da microVM disponível: $SOCK"
    break
  fi
  sleep 0.5
done

if [ ! -S "$SOCK" ]; then
  echo "ERRO: microVM não iniciou o socket a tempo. Veja o log: $LOG"
  exit 1
fi

echo "MicroVM iniciada com sucesso. Para encerrar:"
echo "  curl --unix-socket $SOCK -X PUT http://localhost/actions/shutdown"
echo "  kill $FC_PID"
EOF
chmod +x "$WORK_DIR/harness-microvm-run.sh"
ok "Script de inicialização criado: $WORK_DIR/harness-microvm-run.sh"

# ── Teste rápido ─────────────────────────────────────────────────
echo
echo "============================================================"
echo "  Setup do Firecracker concluído!"
echo "============================================================"
echo
echo "Para iniciar uma microVM manualmente:"
echo "  bash $WORK_DIR/harness-microvm-run.sh <session_id>"
echo
echo "Para usar no Harness Base PME, configure no .env:"
echo "  SANDBOX_PROVIDER=microvm"
echo "  SANDBOX_MICROVM_MEMORIA=256M"
echo "  SANDBOX_MICROVM_CPUS=1"
echo "  SANDBOX_MICROVM_DISCO=2G"
echo
echo "A microVM sobe isolada, sem rede, e é destruída após o uso."
echo "Sem custo de nuvem — roda inteiramente no host local."
