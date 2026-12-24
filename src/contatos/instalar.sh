#!/usr/bin/env bash
# Contatos do Pomar OS (o Contatos do macOS). Idempotente.
#   /usr/local/bin/macbook-contatos                                 o app (abre .vcf: importa)
#   /usr/local/share/pomar/contatos/contatos_dados.py               os dados (também lidos pelo Correio para completar endereços)
#   /usr/local/share/pomar/contatos/amostras.py                     agenda de exemplo (nomes fictícios), só para capturas
#   /usr/local/share/applications/macbook-contatos.desktop          MimeType text/vcard e text/x-vcard
#   /usr/local/share/icons/hicolor/scalable/apps/macbook-contatos.svg   o ícone (desenho próprio)
# Os dados de cada usuário ficam em ~/.local/share/pomar/contatos (não são apagados ao remover).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
LIB=/usr/local/share/pomar/contatos
if [ "${1:-}" = --remover ]; then
  rm -rf /usr/local/bin/macbook-contatos "$LIB" "$APPS/macbook-contatos.desktop" "$ICO/macbook-contatos.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "contatos: removido (os dados dos usuários ficam)"; exit 0
fi
install -Dm755 "$AQUI/contatos.py" /usr/local/bin/macbook-contatos
install -Dm644 "$AQUI/contatos_dados.py" "$LIB/contatos_dados.py"
install -Dm644 "$AQUI/amostras.py" "$LIB/amostras.py"
install -Dm644 "$AQUI/macbook-contatos.desktop" "$APPS/macbook-contatos.desktop"
install -Dm644 "$AQUI/macbook-contatos.svg" "$ICO/macbook-contatos.svg"
python3 -m py_compile /usr/local/bin/macbook-contatos "$LIB/contatos_dados.py" "$LIB/amostras.py"
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "contatos: instalado"
