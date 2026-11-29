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
limitations, including the observed PySpark/Pandas compatibility warning.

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

GitHub Actions runs the existing pytest suites and `pip check` on pushes to
`main` and `feature/**`, and on pull requests targeting `main`. Cloud notebooks
and the complete Azure pipeline are validated separately. Automated dependency
vulnerability scanning and coverage reporting are not currently implemented.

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
