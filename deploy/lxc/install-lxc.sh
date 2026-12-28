#!/usr/bin/env bash
set -euo pipefail

# Idempotent installer / updater for Plexster Web (PWA) inside a Debian/Ubuntu Proxmox LXC.
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/Stonerrock/plexster/main/deploy/lxc/install-lxc.sh | sudo bash
# Optional env overrides:
#   PLEXSTER_PORT=8080 PLEXSTER_BRANCH=main PLEXSTER_DIR=/opt/plexster PLEXSTER_DATA_DIR=/var/lib/plexster

PLEXSTER_REPO="${PLEXSTER_REPO:-https://github.com/Stonerrock/plexster.git}"
PLEXSTER_BRANCH="${PLEXSTER_BRANCH:-main}"
PLEXSTER_DIR="${PLEXSTER_DIR:-/opt/plexster}"
PLEXSTER_DATA_DIR="${PLEXSTER_DATA_DIR:-/var/lib/plexster}"
PLEXSTER_PORT="${PLEXSTER_PORT:-8080}"
PLEXSTER_USER="plexster"
SERVICE_NAME="plexster-web.service"
SERVICE_PATH="/etc/systemd/system/${SERVICE_NAME}"
ENV_FILE="/etc/default/plexster"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Error: Please run this script as root (e.g. with sudo)." >&2
  exit 1
fi

echo "==> Installing required system packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git curl ca-certificates

if ! id "${PLEXSTER_USER}" >/dev/null 2>&1; then
  echo "==> Creating system user '${PLEXSTER_USER}'..."
  useradd --system --home-dir "${PLEXSTER_DATA_DIR}" --shell /usr/sbin/nologin "${PLEXSTER_USER}"
fi

mkdir -p "${PLEXSTER_DATA_DIR}"
chown -R "${PLEXSTER_USER}:${PLEXSTER_USER}" "${PLEXSTER_DATA_DIR}"

if [[ -d "${PLEXSTER_DIR}/.git" ]]; then
  echo "==> Updating existing installation in ${PLEXSTER_DIR} (branch: ${PLEXSTER_BRANCH})..."
  git -C "${PLEXSTER_DIR}" fetch --all --prune
  git -C "${PLEXSTER_DIR}" checkout "${PLEXSTER_BRANCH}"
  git -C "${PLEXSTER_DIR}" pull --ff-only origin "${PLEXSTER_BRANCH}"
else
  echo "==> Cloning Plexster into ${PLEXSTER_DIR} (branch: ${PLEXSTER_BRANCH})..."
  rm -rf "${PLEXSTER_DIR}"
  git clone --branch "${PLEXSTER_BRANCH}" "${PLEXSTER_REPO}" "${PLEXSTER_DIR}"
fi

chown -R "${PLEXSTER_USER}:${PLEXSTER_USER}" "${PLEXSTER_DIR}"

echo "==> Setting up Python virtual environment..."
if [[ ! -x "${PLEXSTER_DIR}/.venv/bin/python" ]]; then
  su -s /bin/bash "${PLEXSTER_USER}" -c "python3 -m venv '${PLEXSTER_DIR}/.venv'"
fi
su -s /bin/bash "${PLEXSTER_USER}" -c "'${PLEXSTER_DIR}/.venv/bin/pip' install --upgrade pip"
su -s /bin/bash "${PLEXSTER_USER}" -c "'${PLEXSTER_DIR}/.venv/bin/pip' install -r '${PLEXSTER_DIR}/requirements-web.txt'"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "==> Creating default environment file ${ENV_FILE}..."
  cat > "${ENV_FILE}" <<EOF
PLEXSTER_HOST=0.0.0.0
PLEXSTER_PORT=${PLEXSTER_PORT}
PLEXSTER_CONFIG_PATH=${PLEXSTER_DATA_DIR}/config.json
# Optional: restrict web folder browser to a mounted NAS music directory
# PLEXSTER_MUSIC_ROOT=/mnt/music
EOF
fi

echo "==> Installing systemd service ${SERVICE_PATH}..."
cp "${PLEXSTER_DIR}/deploy/lxc/${SERVICE_NAME}" "${SERVICE_PATH}"

sed -i "s|/opt/plexster|${PLEXSTER_DIR}|g" "${SERVICE_PATH}"
sed -i "s|/var/lib/plexster|${PLEXSTER_DATA_DIR}|g" "${SERVICE_PATH}"

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

IP_ADDR="$(hostname -I 2>/dev/null | awk '{print $1}')"
if [[ -z "${IP_ADDR}" ]]; then
  IP_ADDR="<lxc-ip>"
fi

echo ""
echo "=========================================================="
echo " Plexster Web is installed and running!"
echo " Open in browser:  http://${IP_ADDR}:${PLEXSTER_PORT}"
echo " Service status:   systemctl status ${SERVICE_NAME}"
echo " Live logs:        journalctl -u ${SERVICE_NAME} -f"
echo " Config file:      ${PLEXSTER_DATA_DIR}/config.json"
echo " Env overrides:    ${ENV_FILE}"
echo " Update command:   sudo bash ${PLEXSTER_DIR}/deploy/lxc/install-lxc.sh"
echo "=========================================================="
