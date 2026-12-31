#!/usr/bin/env bash
set -euo pipefail

python - <<'PY'
import json
import os
from pathlib import Path

path = Path(os.environ["AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE"])
path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
if not path.exists():
    with open(path, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        json.dump({"admin": os.environ["AIRFLOW_PASSWORD"]}, stream)
PY

airflow db migrate
airflow pools set lakehouse_write 1 'Serializes Lakehouse writers in local development'

requirements=/workspace/infra/airflow/client-requirements.txt
client=/opt/airflow/logs/.client
fingerprint="$(sha256sum "$requirements" | cut -d ' ' -f 1)"
if [[ ! -f "$client/.requirements" || "$(cat "$client/.requirements")" != "$fingerprint" ]]; then
    python -m venv --clear "$client"
    "$client/bin/python" -m pip install --disable-pip-version-check -r "$requirements"
    "$client/bin/python" -m pip check
    "$client/bin/python" -c 'import sys; from pyspark.sql.connect.session import SparkSession; import pydantic; assert sys.version_info[:2] == (3, 14)'
    printf '%s\n' "$fingerprint" > "$client/.requirements"
fi
