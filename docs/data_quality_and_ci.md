# Data Quality and CI

[English](data_quality_and_ci.md) | [Polski](pl/data_quality_and_ci.md)

## 1. Overview

The F1 Azure Data Lakehouse implements data quality controls across ingestion, transformation, dimensional modeling, analytics and dashboard serving.

Automated tests and continuous integration protect reusable business logic against regressions.

Cloud integration validation is performed separately in Azure Databricks.

## 2. Data Quality Architecture

```mermaid
flowchart TD
    A[Source API] --> B[Bronze Validation]
    B --> C[Silver Validation]
    C --> D[Gold Validation]
    D --> E[SQL Analytics Validation]
    E --> F[Snapshot Validation]
    F --> G[Dashboard]

    H[GitHub Actions] --> I[PySpark Tests]
    H --> J[Dashboard Tests]
    I --> K[CI Result]
    J --> K
    H --> L[Ruff]
    H --> M[Pandas guard and pip check]
    H --> N[pip-audit]
    H --> O[Gitleaks merge patches]
    L --> K
    M --> K
    N --> K
    O --> K
```

## 3. Validation by Layer

| Layer | Validation |
|---|---|
| Bronze | Pagination, metadata, season coverage and completeness |
| Silver | Schema, business keys, points and derived metrics |
| Gold | Primary keys, foreign keys and record reconciliation |
| Analytics | View availability, rankings and business metric consistency |
| Snapshot | Schema, metadata, record count and business keys |
| Dashboard | Filters, KPIs, aggregations and chart generation |

Notebook-level validation failures stop dependent processing stages.

H03 SQL assertions enforce existing analytics checks; diagnostic output still needs
interpretation. See [SQL assertions and manual cloud validation](sql_data_quality_assertions.md).

## 4. Reusable Transformation Logic

| Function | Responsibility |
|---|---|
| cast_race_results() | Convert values into appropriate Spark data types |
| normalize_strings() | Trim strings and convert empty strings to NULL |
| deduplicate_records() | Remove exact duplicate records |

Implementation:

- `src/transformations.py`
- `src/data_quality.py`

Conflicting records sharing the same business key are rejected rather than silently removed.

Invalid records detected by shared validation functions raise `DataQualityError`.

## 5. Business Rules

| Rule | Expected behavior |
|---|---|
| Business key uniqueness | Reject duplicate keys |
| Business key completeness | Reject NULL key values |
| Points completeness | Reject NULL points |
| Non-negative points | Reject negative points |
| Fractional points | Preserve valid decimal values |
| Exact duplicates | Remove identical records |
| Non-classified finish | Preserve missing finishing position |
| Positions gained | Require a valid grid and classified finish |
| Referential integrity | Reject unmatched dimension keys |

Silver business key:

`season + round + driver_id`

Gold fact business key:

`race_id + driver_id`

Primary and foreign keys are logical constraints validated by the processing code.

## 6. Automated Test Coverage

The historical MVP baseline contains 57 tests. After H03 review corrections,
69 SQL assertion cases bring the current full test suite to 126 tests; see
[H03 validation](sql_data_quality_assertions.md).
The test count tables below record the original MVP baseline, before SQL tests.

| Test suite | Tests |
|---|---:|
| PySpark transformations and data quality | 21 |
| Dashboard analytics, loading and charts | 36 |
| Total | 57 |

The combined suite passed during local MVP development.

### PySpark Tests

| Category | Tests |
|---|---:|
| Data type conversion | 5 |
| String normalization | 4 |
| Deduplication | 3 |
| Data quality validation | 9 |
| Total | 21 |

### Dashboard Tests

Coverage includes:

- Snapshot loading.
- Required schema validation.
- Metadata consistency.
- Business key validation.
- Driver and circuit filters.
- Last N race selection.
- KPI calculations.
- Empty result handling.
- Non-classified results.
- Circuit and constructor aggregations.
- Plotly chart generation.

## 7. Test Structure

```text
tests/
├── conftest.py
├── test_transformations.py
├── test_data_quality.py
└── test_sql_assertions.py

dashboard/tests/
├── conftest.py
├── test_analytics.py
├── test_data_loader.py
└── test_charts.py
```

The tests use controlled fixtures and do not require live Azure services.

## 8. Running Tests Locally

Prerequisites:

- Python 3.12
- Java 17
- Python virtual environment

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -r dashboard/requirements.txt
```

Check dependency consistency:

```bash
python -m pip check
```

Run the complete test suite:

```bash
python -m pytest -q
```

Current full test suite after H03 review corrections:

```text
126 passed
```

Run individual test suites:

```bash
python -m pytest tests -v
python -m pytest dashboard/tests -v
```

A historical PySpark warning with Pandas >=3.0 led to the approved Pandas 2.3.3 pin. Compatibility details and current validation are described below.

## 9. CI

[Workflow](../.github/workflows/ci.yml) runs on pushes to `main`, `feature/**`,
`fix/**`, `chore/**`, `refactor/**`, `docs/**` and pull requests targeting `main`.
Concurrency cancels obsolete development-branch and PR runs. The expression
`${{ github.ref != 'refs/heads/main' }}` preserves running `main` CI. The default
queue still allows only one pending run per group, so a newer pending run can
replace an older one; dispatch order is not guaranteed. Branch and PR merge
checks remain separate because they validate different revisions. There are no
path filters that skip documentation or security changes. See
[GitHub concurrency semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency).

| Check | Purpose | Scope |
|---|---|---|
| pytest | Verify behavior and data contracts | All tests in `tests/` and `dashboard/tests/`, including snapshot integration tests |
| Ruff | Static Python correctness checks | `src/`, `tests/`, `dashboard/`; `E4`, `E7`, `E9`, `F` |
| pip check | Check installed dependency metadata consistency | Combined development and dashboard environment |
| Pandas guard | Fail on an unsupported major version before pytest | Installed Pandas major must be 2; unrelated warnings remain unchanged |
| pip-audit | Find known dependency vulnerabilities | Root, development and dashboard requirements, with resolved transitive dependencies |
| Gitleaks | Detect potential committed secrets | Reachable Git patches, with separate diffs against each merge parent |

Python 3.12 and Temurin Java 17 are preserved. Jobs use read-only `contents`
permissions, do not persist checkout credentials and have 5–15 minute timeouts.
All three requirements files contribute to the pip cache key. Linting and
security checks run independently of pytest so a failure cannot hide their
results. None of these jobs deploys Azure infrastructure.

Ruff uses its default correctness rules, with no blanket rule ignores and no
`--fix`. Notebooks remain outside the initial lint scope; secret scanning still
includes them. Existing lint findings must be reviewed separately before source
changes. Tool installation uses a shared YAML-anchored Python extractor, with
`requirements-dev.txt` as the only source of version pins. It handles LF/CRLF,
leading/trailing whitespace and inline comments; missing, duplicate (including
normalized names) or unsupported declarations fail explicitly. Exactly one
numeric `==` pin is required. Local tests mock installation and cover 17 cases.
[YAML anchors are supported by GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#yaml-anchors-and-aliases).

The audit takes `requirements-dev.txt` and `dashboard/requirements.txt` once
each. The development file already includes the root `requirements.txt`, so
all three scopes are covered without supplying the root file twice.

pip-audit uses the public PyPI advisory service and resolves requirements rather
than using `--no-deps`. `--strict` fails if package information cannot be
collected. A reported advisory is a vulnerability finding; network, resolver or
missing advisory-data errors are incomplete audits, not clean results. There
are no ignored vulnerability IDs or current exceptions. Record any future
exception with its advisory ID, affected version, rationale, mitigation, owner
and review date. `pip check` does not scan for vulnerabilities. Audit results
can change as advisories and unpinned transitive dependencies change. The Linux
CI resolution does not cover every Windows-only dependency; also audit the
prepared local environment when relevant.

Gitleaks CLI is MIT licensed and needs no paid license or additional token for
this personal public repository. CI downloads the fixed Linux x64 release and
verifies its SHA-256 before execution. `fetch-depth: 0` retrieves history;
`--log-opts="--all --diff-merges=separate"` selects commits reachable from local
references and emits separate diffs against each merge parent. This includes
patch changes made directly in merge commits, which plain `git log -p` normally
omits. It was verified with installed Gitleaks 8.30.1 and 11 existing merge
commits emitting per-parent changes. See [Git merge-diff documentation](https://git-scm.com/docs/git-log#Documentation/git-log.txt---diff-mergesltformatgt)
and [Gitleaks 8.30.1 Git source](https://github.com/gitleaks/gitleaks/blob/v8.30.1/sources/git.go).

Reachable commit counts and Gitleaks' reported scanned count are different
metrics: patch parsing can omit commits without scannable changes. Merge
patches may repeat content from parents. This is not a scan of every Git object,
reflog-only/unreachable commits or all binary content; local refs can differ
from GitHub's fetched refs. Output is fully redacted, inline allow comments are
ignored, and no secret-valued report is uploaded. Default rules, narrow local
dependency/cache exclusions, failure exit codes and the 300-second timeout remain.
A local working-directory scan separately ran `gitleaks dir` on each file from
`git ls-files --cached --others --exclude-standard`: it covers current contents
of tracked and non-ignored untracked files, excluding ignored environments and
local credential files. This does not claim coverage of ignored working files.
History mode does not inspect uncommitted changes. Before a commit, the owner
can separately scan staged changes with `gitleaks git . --staged --redact=100
--no-banner --ignore-gitleaks-allow --timeout 300`. Never share secret values.

[Dependabot](../.github/dependabot.yml) checks root Python, dashboard Python and
GitHub Actions weekly on Mondays. Minor/patch Python updates are grouped and
open version-update PRs are limited to 3, 3 and 2 respectively. Major Python
updates remain separate. There is no automatic merging. Dependabot does not
update the standalone Gitleaks download: its version and digest require manual
review together.

The root pip entry excludes `dashboard/**`; the separate `/dashboard` entry
continues to monitor dashboard requirements. Root `requirements.txt` and
`requirements-dev.txt` remain included. The Python fetcher discovers requirements
in immediate subdirectories, so the previous entries overlapped. In the referenced
matcher, a pattern ending in `/**` matches both its base directory and descendants;
adding `dashboard/` is redundant. The root Pandas ignore is defensive if root
dependencies later introduce Pandas; it does not replace the path exclusion.
See [GitHub exclude-paths](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#exclude-paths-),
[Python discovery and final filtering](https://github.com/dependabot/dependabot-core/blob/198c21e0dba3c3e4961167abd15d240b2dc4cf68/python/lib/dependabot/python/shared_file_fetcher.rb)
and [path matching](https://github.com/dependabot/dependabot-core/blob/198c21e0dba3c3e4961167abd15d240b2dc4cf68/common/lib/dependabot/file_filtering.rb).
These references explain the configuration; remote job logs must confirm its
behavior after merge. Local YAML validation is not a Dependabot execution.

Pandas has a temporary `ignore` rule in both pip entries for
`version-update:semver-major`. Both `exclude-paths` and `ignore.update-types`
apply to version updates; these options do not themselves disable security
updates. Pandas minor and patch version updates remain eligible. A security
update requiring Pandas 3.x may still be proposed if security updates are enabled
and a suitable fix exists. The CI Pandas compatibility guard remains active and
rejects Pandas 3.x; such a proposal requires explicit owner review. Remove the
restriction and revise the guard together only after PySpark supports Pandas 3.x,
the complete tests and dashboard checks pass, and the owner approves.
This source review does not verify whether repository security alerts or automatic
security updates are enabled. See [Dependabot ignore options](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#ignore--)
and [version-update filtering semantics](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/manage-your-dependency-security/controlling-dependencies-updated).

### Post-merge Dependabot verification

The owner should check remote runs after merge. Use configuration and job logs
for scope evidence; use candidate-selection logs and PR diffs when suitable
updates exist:

1. Confirm successful configuration parsing, with no validation errors.
2. Confirm the root pip task monitors `requirements.txt` and `requirements-dev.txt`.
3. Confirm the root pip version-update task excludes `dashboard/requirements.txt`.
4. Confirm the separate `/dashboard` task monitors `dashboard/requirements.txt`.
5. Confirm the Pandas major-version ignore is loaded in both pip tasks; when a
   major candidate exists, confirm it is filtered from version updates.
6. Confirm Pandas minor/patch version updates remain eligible; verify candidate
   selection or a PR when a suitable update exists.
7. Confirm the GitHub Actions task still scans workflow dependencies; inspect
   update selection or a PR when a suitable action update exists.
8. Confirm the resulting PR passes CI security checks, including the Pandas guard,
   `pip check`, dependency audit and Gitleaks; inspect pytest and Ruff results too.

The absence of a new PR alone does not prove correct behavior. Without suitable
candidates, record update-selection and PR checks as unverified. Local checks do
not establish successful remote Dependabot or CI execution.

### Versions and sources

Versions and full action SHAs were checked against official release/tag metadata
on 2026-11-29:

| Tool | Selected version | Authoritative source |
|---|---|---|
| actions/checkout | 7.0.1 | [Release](https://github.com/actions/checkout/releases/tag/v7.0.1) |
| actions/setup-python | 7.1.0 | [Release](https://github.com/actions/setup-python/releases/tag/v7.1.0) |
| actions/setup-java | 6.3.0 | [Release](https://github.com/actions/setup-java/releases/tag/v6.3.0) |
| Ruff | 0.17.6 | [PyPI](https://pypi.org/project/ruff/0.17.6/), [configuration](https://docs.astral.sh/ruff/configuration/) |
| pip-audit | 2.10.1 | [PyPI](https://pypi.org/project/pip-audit/2.10.1/), [usage and limitations](https://github.com/pypa/pip-audit) |
| Gitleaks CLI | 8.30.1 | [Release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), [CLI and license](https://github.com/gitleaks/gitleaks) |

The selected actions use Node 24; hosted Ubuntu runners supply the required
runtime (runner 2.327.1 or newer). These action runtime changes do not change
the project's Python or Java version. Action SHAs and the Gitleaks asset digest
are recorded directly in the workflow.

### Pandas compatibility decision

The owner approved and the project now uses this exact change:
`dashboard/requirements.txt`: `pandas==3.1.1` → `pandas==2.3.3`.

- [Pandas 2.3.3 metadata](https://pypi.org/pypi/pandas/2.3.3/json) supports Python
  >=3.9 and provides CPython 3.12 Windows/Linux wheels. NumPy must be >=1.26
  on Python 3.12; metadata also requires python-dateutil, pytz and tzdata.
- PySpark 4.3.0 requires Pandas >=2.2.0 and PyArrow >=18.0.0 for SQL/Pandas
  integration. Its installed version check warns for Pandas >=3.0.0, recommending
  <3.0.0. See [Spark installation requirements](https://spark.apache.org/docs/4.3.0/api/python/getting_started/install.html).
- Streamlit 1.67.0 metadata allows `pandas>=1.5.3,<4` and
  `pyarrow>=12.0.0,<27,!=25.0.0`; Pandas 2.3.3 and PyArrow 26.0.1 fit.
- Plotly 7.2.0 has no mandatory Pandas pin; PyArrow 26.0.1 has no mandatory
  Pandas pin. Pandas 2.3.3's optional PyArrow requirement is >=10.0.1.
- Dashboard loading, filtering, grouping, date conversion, charts and CSV
  export use APIs available in Pandas 2.3.3. Metadata compatibility is not a
  runtime guarantee: changing Pandas major versions may affect dtypes, strings
  and serialization. For future dependency changes, rerun the full test suite,
  `pip check` and the audit, then check Streamlit filters, KPIs, charts, tables, snapshot
  loading and CSV export. Do not regenerate the snapshot without a reason.

No warning suppression is introduced. Other runtime pins are unchanged.
Installing Pandas 2.3.3 also adds its required `pytz` dependency. Passing CI does not establish
that all secrets or vulnerabilities have been found. Local validation cannot
prove a successful GitHub Actions run.

### Local validation after the compatibility change

Verified on Windows with Python 3.12.10, Java 17 and Pandas 2.3.3 on 2026-11-29:

| Check | Actual result |
|---|---|
| `python -B -m pip check` | No broken requirements found |
| Ruff 0.17.6, `check --no-cache src tests dashboard` | All checks passed; no source rewrites or rule exclusions added |
| pip-audit 2.10.1, `--strict --progress-spinner off -r requirements-dev.txt -r dashboard/requirements.txt` | No known vulnerabilities found; transitive dependencies resolved |
| pip-audit 2.10.1, installed environment with `--strict` | No known vulnerabilities found; no skipped-package entries in JSON |
| `python -B -m pytest -p no:cacheprovider -q` | 57 passed in 51.94 seconds, no warnings |
| Gitleaks 8.30.1, `git --log-opts="--all --diff-merges=separate"` | 63 commits reachable from local refs; Gitleaks reported 61 scanned; no leaks found |
| Gitleaks 8.30.1, working-directory file scans | 95 tracked/non-ignored untracked files scanned; no leaks found |
| Pandas guard and pin extraction | Real Pandas 2.3.3, 6 version cases and 17 extraction cases passed; no packages installed |
| Streamlit AppTest and in-memory CSV check | 6 KPIs, 5 charts, driver/circuit/last-N filters and 2,278-row snapshot/CSV round trip passed |

The earlier PySpark/Pandas warning did not recur; it was not suppressed.
The Pandas 2.3.3 pin and installed packages were unchanged during this final
review. The earlier approved installation added its required `pytz==2026.6`.
PySpark, Streamlit, Plotly and PyArrow remain unchanged.
AppTest emitted a bare-mode `missing ScriptRunContext` log warning, without
application exceptions. A sandbox-only temporary-directory cleanup error in
the first AppTest attempt did not recur outside the sandbox. This is automated
UI validation, not a manual browser inspection or a GitHub Actions result.
These audit results describe the advisory data available at execution time;
no vulnerability exceptions were introduced.

## 10. Cloud Integration Validation

### H03 completed manual validation — owner-reported

The owner supplied completed manual H03 results, recorded on 2026-11-30.
The agent did not access Azure or execute cloud tests. Cloud Spark reported
`4.2.0 0000000000000000000000000000000000000000`, while local PySpark is 4.3.0;
the exact Databricks Runtime release and temporary/production environment parity
are not established by this string.

| H03 phase | Owner-reported result | Measured duration |
|---|---|---|
| SQL-only production notebook | All cells, 17 assertions and six views succeeded; counts/11540.50 points and six Silver/Gold Delta versions unchanged | Not recorded |
| Isolated native SQL Job | Positive Task/Job succeeded and sentinel ran; negative Task/Job failed with the expected assertion and sentinel did not run | Positive 21 s; negative 23 s |
| Isolated unpublished ADF Debug pipeline | Positive Pipeline/Activity/Job/Task succeeded; negative all failed as expected, with correlated Job/Task evidence and no sentinel | Positive pipeline 42 s; negative activity execution 32 s |
| Published production `pl_f1_end_to_end`, input `[2025]` | All four ADF activities and four Databricks tasks succeeded; all 17 assertions and six views passed | Pipeline 7 min 26 s; Job 4 min 24 s; analytics 1 min 17 s |

The negative scenarios passed because the intended failure occurred:
`[USER_RAISED_EXCEPTION] DQ_SQL_COORDINATES: violations=2 SQLSTATE: P0001`.
The full ADF Error message was not supplied; the actual Databricks exception,
ADF output/statuses and owner-confirmed run correlation support the report.
Do not infer that ADF displayed the complete SQL exception.

Only Bronze extraction for 2025 was requested; Silver/Gold rebuilt the complete
existing dataset. This end-to-end run intentionally wrote data; its post-run
Delta versions were not supplied. Final counts were Silver/fact/base analytics
2278 each, drivers 35, constructors 12, circuits 28 and races 114, with 11540.50
points and zero duplicate race/driver keys. These are historical observations,
not new universal rules or a performance benchmark.

The owner removed temporary test resources, retained backups and preserved
production resources. Saved Delta versions are recovery references, not copies
of data. See the [complete H03 evidence and limitations](sql_data_quality_assertions.md#owner-reported-cloud-validation)
and reusable validation/rollback procedures. GitHub CI for the final H03 PR
and repository integration remain pending; rollback was not executed.

### Original MVP historical validation

The original validated historical dataset produced the following results.

| Metric | Value |
|---|---:|
| Bronze JSON files | 25 |
| Silver records | 2,278 |
| Gold fact records | 2,278 |
| Classified results | 2,007 |
| DNF | 288 |
| DNS | 14 |
| DSQ | 11 |
| Wins | 114 |
| Podiums | 342 |
| Duplicate business keys | 0 |
| Orphan foreign keys | 0 |
| Analytical views | 6 |

DNF and classification flags are not mutually exclusive.

### Points Reconciliation

| Layer | Total race points |
|---|---:|
| Silver | 11,540.50 |
| Gold | 11,540.50 |
| Analytics | 11,540.50 |

The reconciliation covers Grand Prix race points only.

## 11. Idempotency

Silver and Gold transformations use Delta overwrite mode.

Content-level idempotency was validated for the historical dataset using Delta Lake Time Travel.

Validation included:

- Schema comparison.
- Record count comparison.
- Business key uniqueness.
- Bidirectional exceptAll comparison.

Repeated processing of unchanged historical input produced equivalent table contents in the tested execution sequence.

This does not guarantee idempotency for every future source change or concurrent execution scenario.

## 12. End-to-End Validation

| Scenario | Documented result |
|---|---|
| Full historical load | PASS |
| Selected season refresh | PASS |
| Invalid parameter rejection | PASS |
| Record count validation | PASS |
| Business key uniqueness | PASS |
| Delta content consistency | PASS |
| Bronze storage validation | PASS |
| Analytics view validation | PASS |
| Points reconciliation | PASS |

See [End-to-End Pipeline](end_to_end_pipeline.md) for execution evidence.

## 13. Security and Cost

- No Azure credentials required for local tests.
- No live cloud resources required for CI.
- Read-only GitHub Actions permissions.
- Controlled test fixtures.
- Manual cloud integration testing.
- No automated infrastructure deployment.

## 14. Limitations

- CI does not execute the full Azure pipeline.
- H03 cloud results are owner-reported; exact temporary/production runtime parity and the full ADF Error message were not supplied.
- Final H03 Pull Request GitHub CI is pending. View publication is not atomic and failure does not automatically roll back committed writes or view replacements.
- Cross-table transactional rollback is not implemented.
- Concurrent pipeline execution has not been fully tested.
- Automated coverage reporting is outside the current MVP.
- Pandas compatibility requires continued monitoring.

## 15. Future Improvements

- Broader cloud negative scenarios beyond H03's representative coordinate assertion, subject to owner approval.
- Additional malformed input scenarios.
- Expanded dimensional model tests.
- Automated test coverage reporting.
- Dependency compatibility checks.
- Controlled deployment automation.

## 16. Related Documentation

- [Solution Architecture](architecture.md)
- [SQL Business Analytics](sql_business_analytics.md)
- [End-to-End Pipeline](end_to_end_pipeline.md)
- [Setup and Reproducibility](setup.md)
- [Dashboard Documentation](../dashboard/README.md)
