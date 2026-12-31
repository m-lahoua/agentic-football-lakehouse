"""Create local development credentials once, without printing their values."""
from base64 import urlsafe_b64encode
import os
from pathlib import Path
from secrets import token_bytes, token_hex

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    for name in ("raw", "bronze", "silver", "gold", "quarantine", "test", ".warehouse"):
        (ROOT / ".local/lakehouse" / name).mkdir(parents=True, exist_ok=True)

    defaults = {
        "DEV_UID": str(os.getuid() if hasattr(os, "getuid") and os.getuid() else 50000),
        "POSTGRES_PASSWORD": token_hex(24),
        "AIRFLOW_DB_PASSWORD": token_hex(24),
        "LAKEHOUSE_DB_PASSWORD": token_hex(24),
        "AIRFLOW_PASSWORD": token_hex(24),
        "AIRFLOW_JWT_SECRET": token_hex(32),
        "AIRFLOW_FERNET_KEY": urlsafe_b64encode(token_bytes(32)).decode("ascii"),
    }
    try:
        with open(ROOT / ".env", "x", encoding="ascii",
                  opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            stream.writelines(f"{key}={value}\n" for key, value in defaults.items())
    except FileExistsError:
        print("Using the existing .env.")
    else:
        print("Created local .env. Airflow's admin password is stored there.")


if __name__ == "__main__":
    main()
