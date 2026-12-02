#!/usr/bin/env bash
# Obtiene las versiones de los modelos usadas por la demo y la CI.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p modelos

preparar() {
  local nombre="$1" url="$2" commit="$3" carpeta="$4" xml="$5" hash="$6"
  local referencia="modelos/referencias-$nombre"
  if [[ ! -e "modelos/$nombre" && ! -L "modelos/$nombre" ]]; then
    if [[ ! -d "$referencia/.git" ]]; then
      git init --quiet "$referencia"
    fi
    git -C "$referencia" sparse-checkout set "$carpeta"
    git -C "$referencia" fetch --quiet --depth=1 "$url" "$commit"
    git -C "$referencia" checkout --quiet --detach FETCH_HEAD
    ln -s "referencias-$nombre/$carpeta" "modelos/$nombre"
  fi
  printf '%s  %s\n' "$hash" "modelos/$nombre/$xml" | sha256sum --check
  test -d "modelos/$nombre/assets"
}

preparar so101 https://github.com/david2526IA/g15-so101-teleoperacion-gestual-agarre-deposito.git \
  5c07f68f5694929a3a23b8f287f98a8ee6c2e68a Diseno_R02/referencia so101_new_calib.xml \
  d75253eb568e8a7214db9c631ab7bed4217f608a26f7276ebe9a7636cac82580
preparar openarm https://github.com/enactic/openarm_mujoco.git \
  396c88d87fc7eb485e4497ac043c4d95f526139e v2 openarm_bimanual.xml \
  ac1aff0da95b7817902da71a2ebdc139bad562e7a89fdad19ce63601782325ea
