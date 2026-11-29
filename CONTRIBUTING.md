# Contributing

Keep contributions focused, readable and appropriate for a Data Engineering
portfolio project. Review the existing implementation before making changes,
reuse established patterns and explain significant technical decisions.

## Project architecture

The project processes Jolpica F1 Grand Prix results through a Medallion
Architecture:

- `adf/`: Azure Data Factory ingestion and orchestration definitions.
- Bronze: raw JSON responses in ADLS Gen2, organized by season and offset.
- `notebooks/`: Bronze validation, Silver transformations, Gold modeling,
  manual end-to-end validation and dashboard snapshot export.
- `src/`: reusable PySpark transformations, data quality checks and separate
  API exploration scripts.
- `sql/`: six analytical views over four Gold dimensions and one fact table.
- `dashboard/`: Streamlit application using a local Parquet snapshot.
- `tests/` and `dashboard/tests/`: local automated tests.

The current MVP covers seasons 2021–2025. Selected-season refresh reduces
Bronze ingestion; Silver and Gold still use full refresh. Snapshot export is
manual. Incremental processing and expanded season support are future work,
not existing capabilities. See [Architecture](docs/architecture.md).

## Local development

Use Python 3.12 and Git. PySpark tests also require Java 17. Reuse an existing
`.venv`, or create and activate one from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On Linux or macOS, activate it with `source .venv/bin/activate`.

Install the existing development and dashboard dependencies:

```text
python -m pip install -r requirements-dev.txt
python -m pip install -r dashboard/requirements.txt
python -c "import sys; print(sys.executable)"
python -m pip check
java -version
```

Dependency changes should have a clear reason and include compatibility checks.
Avoid unrelated upgrades. Dashboard-only use requires just
`dashboard/requirements.txt`; neither the dashboard nor local tests require
Azure credentials.

```text
python -m streamlit run dashboard/app.py
```

See [Setup](docs/setup.md) for detailed instructions and known environment
limitations. Pandas is pinned to 2.3.3 to address the PySpark warning for
Pandas >=3.0; see [compatibility details](docs/data_quality_and_ci.md#pandas-compatibility-decision).

## Automated tests

Run the relevant suite after implementation and the complete suite before
requesting review when the environment supports it:

```text
python -m pytest tests -v
python -m pytest dashboard/tests -v
python -m pytest -q
```

For reviews where generated files are unnecessary, use
`python -B -m pytest -p no:cacheprovider` to suppress bytecode and pytest cache
writes. Report commands, results, warnings and checks that could not run.
Distinguish your results from historical results or another reviewer's report.

Add regression tests for meaningful behavior changes using controlled fixtures
and mocked HTTP where needed. Tests must not depend on live cloud services.
Do not import exploration scripts as test helpers: they currently perform HTTP
requests at module import time.

GitHub Actions runs on pushes to `main`, `feature/**`, `fix/**`, `chore/**`,
`refactor/**` and `docs/**`, and on pull requests targeting `main`. Stale development
branch and PR runs are cancelled; running `main` CI is preserved. The default
concurrency queue can still replace an older pending run and does not guarantee
dispatch order. PR merge validation remains separate from branch validation.
The checks have different purposes:

- **pytest:** the complete local suite, including snapshot integration tests.
- **Ruff:** static correctness checks (`E4`, `E7`, `E9`, `F`) in `src/`, `tests/`
  and `dashboard/`; no automatic fixes or notebook execution.
- **pip check:** installed dependency metadata consistency, not vulnerabilities.
- **Pandas guard:** rejects an installed Pandas major version other than 2 before
  pytest, without turning unrelated warnings into errors.
- **pip-audit:** known vulnerabilities in root, development and dashboard
  requirements, including resolved transitive dependencies. `--strict` makes
  failures to collect package/advisory information fail the check; an unavailable
  audit is not a clean result. Do not silently ignore findings or apply fixes.
- **Gitleaks:** redacted scanning of Git patches reachable from fetched references,
  with separate diffs against each merge parent. The CLI needs no paid license
  or Azure secrets. This does not cover every object stored in Git.

With the development environment prepared, run:

```text
python -B -m ruff check --no-cache src tests dashboard
python -B -m pip_audit --strict --progress-spinner off -r requirements-dev.txt -r dashboard/requirements.txt
gitleaks git . --log-opts="--all --diff-merges=separate" --redact=100 --no-banner --ignore-gitleaks-allow --timeout 300
```

Git history scanning does not inspect uncommitted edits. Before committing,
scan staged changes with `gitleaks git . --staged --redact=100 --no-banner
--ignore-gitleaks-allow --timeout 300`. Review findings without sharing secret
values. Exclusions cover only local dependency/cache directories; project
source, requirements and notebooks remain in scope.

Dependabot proposes weekly root Python, dashboard Python and GitHub Actions
updates with grouped minor/patch Python updates and limited open PRs. It does
not merge them. Major updates require owner review. The approved Pandas pin
is `pandas==2.3.3`. Pandas major update proposals are temporarily ignored;
minor/patch updates and auditing remain enabled. A security fix requiring a new
major needs owner investigation, not an ignored advisory. Remove this restriction
and adjust the CI guard only after PySpark support, all tests and dashboard
compatibility have been verified and the owner approves.
The standalone Gitleaks binary and its SHA-256
need manual updates; Dependabot does not manage this download.

Cloud notebooks and the Azure pipeline are validated separately. Coverage
reporting is not implemented. Passing these checks does not prove that the
repository or its dependencies are free of vulnerabilities. See
[Data Quality and CI](docs/data_quality_and_ci.md) for versions, limitations
and the Pandas compatibility decision. `requirements-dev.txt` includes the
root `requirements.txt`; do not pass the root file again to the same audit.
Ruff and pip-audit installation steps share one YAML-anchored Python extractor.
It accepts LF/CRLF, whitespace and inline comments, but requires exactly one
numeric `==` pin per tool in `requirements-dev.txt`; missing, duplicate or
unsupported declarations fail explicitly before installation.

## Coding and data quality

- **Python:** use descriptive snake_case names, type hints for new or changed
  functions, concise docstrings and meaningful exceptions. Keep dashboard
  loading, analytics, presentation and charts separate.
- **PySpark:** prefer built-in expressions and explicit schemas. Reuse shared
  transformations; avoid unnecessary UDFs, repeated actions and unbounded
  driver collection. Cache only when justified and release cached data.
- **SQL:** use clear aliases, explicit columns, correct aggregation grain,
  guarded division and deliberate NULL handling. Preserve notebook cell
  markers and avoid unrelated notebook output changes.
- **Keys:** Silver uses `(season, round, driver_id)`; Gold facts use
  `(race_id, driver_id)`. Reject missing and conflicting duplicate keys.
  Remove exact duplicates without silently selecting conflicting values.
- **F1 rules:** preserve fractional points and race-specific constructor
  assignments. Keep raw position separate from classified finish. Grid zero
  is not a normal starting position; positions gained require a positive grid
  and a classified finish. Classification and DNF can overlap; handle DNS and
  DSQ explicitly and test changes to status mappings.
- **Validation:** check required and optional fields deliberately, schema,
  completeness, foreign keys and points reconciliation. Separate historical
  baseline counts from invariants valid for new data. Test idempotency with
  unchanged input separately from legitimate source corrections.

Grand Prix points exclude sprints and must not be presented as official
championship standings. Some existing SQL checks only return `FAILED` text;
they require manual inspection and do not automatically fail the Job. Improving
failure enforcement is future work. See [Data Quality](docs/data_quality_and_ci.md).

## Branches, commits and pull requests

Use descriptive English branch names such as `feature/driver-comparison`,
`fix/snapshot-validation` or `docs/development-guide`. Commit messages should
describe the actual change, for example `docs: add contribution guidelines`.
Keep unrelated changes separate and preserve established feature identifiers
from the project's GitHub issues.

Pull request titles and descriptions should be in English. Describe the
problem, resulting behavior, scope, test evidence and remaining limitations.
Include manual validation and rollback instructions when cloud behavior changes.
Before requesting review, inspect the complete diff for unrelated edits,
generated artifacts, credentials and documentation inconsistencies.

Code review should assess correctness, data contracts, maintainability,
regression coverage, security and the effect on existing datasets. The project
owner reviews and approves changes before merge; do not assume automated
branch protection is configured.

## Security and manual Azure validation

Never commit passwords, tokens, SAS values, storage keys, client secrets or
secret-bearing connection strings. Keep credentials outside version control
and use the project's Managed Identity and scoped access patterns. Review
notebook outputs and screenshots before sharing them. Preserve source
attribution and the distinction between code and dataset licenses.

ADF exports can contain legitimate environment-specific resource identifiers;
they are not automatically portable deployment templates. Preserve those
identifiers unless a change explicitly requires replacing them. Portable
templates must document their placeholders and required substitutions.

The project owner manually manages Azure, ADF, Databricks and ADLS Gen2
deployment and execution. Coordinate cloud changes with the owner; a local
test run does not authorize publishing configuration or triggering workloads.

For cloud-affecting contributions, provide detailed manual instructions in
Polish covering prerequisites, affected resources, deployment order, expected
results, negative tests, cost implications and rollback. Record prior
configuration revisions and relevant Delta versions before writes. Validate
keys, counts, foreign keys and points after deployment, and inspect SQL check
results explicitly. Separate Delta table writes do not provide atomic rollback
of the complete model.

Automated cloud deployment is outside the current implementation. Follow
[Setup](docs/setup.md) and [End-to-End Pipeline](docs/end_to_end_pipeline.md)
for the existing manual process. Budget alerts do not stop spending.

## Documentation

Use English for code, comments, commit messages and GitHub content. Update
English and Polish documentation counterparts when behavior changes, keeping
UTF-8 encoding and working relative links. Clearly distinguish measured
historical results, current verification and proposed improvements. Preserve
existing factual disclosures about development assistance without adding
unnecessary branding or automated co-author signatures.
