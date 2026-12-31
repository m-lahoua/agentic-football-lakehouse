# agentic-football-lakehouse
An agentic data engineering platform for football analytics, integrating OpenLigaDB and OpenFootball through a Medallion Lakehouse architecture, intelligent agents, and performance and cost optimization.

The four project modules share the [contract reference](docs/contracts.md) and [synthetic fixture set](tests/fixtures/README.md).

## Verify locally after pulling or before merging

Run these commands from the repository root. You need Python 3.14, Docker Compose, and Node.js with npm.

### Set up Python and start Compose

On Windows PowerShell, create `.venv` once and activate it in each new terminal. Run the dependency install again after pulling so the environment matches `requirements.txt`.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r .\requirements.txt
pip check
python -m tools.init_dev_env
docker compose config --quiet
docker compose up -d
docker compose ps
```

`init_dev_env` reuses an existing `.env`. Keep `.env`, `.local/lakehouse/`, and the Docker volumes when recreating containers so credentials and data persist.

### Run all checks

If your Bundesliga samples are in Downloads, set these variables before running pytest. The verifier also recognizes the [repository-relative sample paths](tests/fixtures/README.md).

```powershell
$env:BUNDESLIGA_JSON_PATH = "$env:USERPROFILE\Downloads\bundesliga_sample.json"
$env:BUNDESLIGA_CSV_PATH = "$env:USERPROFILE\Downloads\bundesliga_sample.csv"
```

When Spark, PostgreSQL, and the three Airflow services show as healthy, run the following in the same terminal. The two initialization containers are expected to exit successfully.

```powershell
$env:RUN_INFRA_TESTS = "1"
python -m pytest -p no:cacheprovider tests -q -rs
python -m tools.load_test_data
python -m tools.smoke_infrastructure --airflow

npm.cmd install --prefix .local/contract-tools --no-save typescript@5.7.2
$env:TYPESCRIPT_PACKAGE_PATH = (Resolve-Path .local/contract-tools/node_modules/typescript).Path
node tools/check_contract_examples.cjs
```

Expect **27 pytest passes** with both samples, or **26 passes and one sample test skipped** when the samples are absent. The loader verifies 17 synthetic tables in a scratch namespace. The smoke run verifies both PostgreSQL databases, Delta operations, the Spark Python worker, and the Airflow DAG. It reports that Spark Connect returned `42`. The TypeScript checker verifies 11 fixture files.

On Bash, use `python3.14 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt`, and `npm` in place of the corresponding PowerShell commands. Set variables with `export`, such as `export RUN_INFRA_TESTS=1` and `export TYPESCRIPT_PACKAGE_PATH="$PWD/.local/contract-tools/node_modules/typescript"`.
