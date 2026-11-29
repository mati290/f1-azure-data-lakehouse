# H03 — SQL data quality assertions

[English](sql_data_quality_assertions.md) | [Polski](pl/sql_data_quality_assertions.md)

## Scope and confirmed findings

Review baseline: `de0e9525042f62512b7580add2e2bb64b45eb598`, Issue #37.
The only SQL source is [04_sql_business_analytics.sql](../sql/04_sql_business_analytics.sql),
a Databricks SQL notebook export. Its 16 validation queries previously returned
`PASSED` or `FAILED`. Returning a string is a successful query, even when the
string says `FAILED`. None raised an execution error for a data violation.

The coordinate check is actually PySpark in
[03_silver_to_gold.py](../notebooks/03_silver_to_gold.py), lines 384–398 at the
baseline. `NOT BETWEEN` produces UNKNOWN for NULL, and a filter retains only
TRUE. Silver casts coordinates to DOUBLE but does not require them. The owner
explicitly chose to **allow missing coordinates and validate supplied values**.
Thus skipping NULL is permitted behavior, not a confirmed business-rule defect.
The notebook remains unchanged. The new SQL coordinate assertion makes this
policy explicit and also reports the number of rows with missing coordinates.

Confirmed owner policy: latitude and longitude are optional; missing values are
counted, never replaced with zero or invented coordinates. A future circuit map
may exclude circuits without complete valid coordinates. Future work: align
Gold's implicit nullable-coordinate filter with the explicit SQL contract and
add missing-coordinate diagnostics there. Gold currently filters invalid supplied
values but does not explicitly document/report missing coordinates. This
consistency issue remains outside H03 corrections; notebook 03 is not changed.

No classifications, points calculations, keys, deduplication, seasons,
pagination, dependencies, CI protections or dashboard behavior change.

<a id="owner-reported-cloud-validation"></a>

## Completed manual cloud validation — owner report

The repository owner supplied the following completed H03 validation results,
recorded here on 2026-11-30. These are owner-reported manual results, not cloud
operations or independent Azure verification performed by the agent. Execution
dates were not supplied. New H03 evidence is documented with text, tables and
the observed error message; existing screenshots, references and diagrams are
preserved without adding screenshots.

Implementation, independent review corrections F-H03-01 through F-H03-06 and
manual cloud validation are complete. Repository integration and the final
Pull Request's GitHub CI remain pending. This does not close Issue #37 or imply
a merged Pull Request. Local automated coverage is 57 original tests plus
69 SQL regression tests, 126 in total; current local execution is recorded
separately from these cloud results and earlier local runs.

### Environment, backups and deployment

The owner confirmed that existing Azure resources, Bronze/Silver/Gold
containers, Unity Catalog objects, the production Databricks Job, ADF pipelines
and Linked Services exist. The reported cloud `version()` result was:

```text
4.2.0 0000000000000000000000000000000000000000
```

Cloud `assert_true()` executed successfully. Local PySpark is 4.3.0, so the
local and cloud Spark versions differ. This Spark string does not establish an
exact Databricks Runtime release or environment version. Exact environment
parity between temporary and production Jobs was not independently established.

The owner retained these local backups outside the repository:

- `04_sql_business_analytics_before_H03.sql`
- `job_f1_lakehouse_before_H03.json`
- `adf_f1_dev_before_H03.zip`
- `analytics_views_before_H03.sql`
- `delta_versions_before_H03.csv`

Saved Delta version numbers are recovery references, not physical copies of
historical data. Recovery still depends on available retained data/history.
Backup contents, private workspace paths, URLs and raw run identifiers are not
published here. The updated SQL notebook was manually imported at the existing
production notebook path. The original was retained as
`04_sql_business_analytics_before_H03`. Production Job configuration was not
intentionally changed.

### Positive SQL-only production validation

The owner executed the updated production SQL notebook against existing data.
All cells, including the final cell, completed successfully; all 17 assertions
passed and all six analytics views were created. No SQL execution errors were
reported. Table counts remained unchanged and total points remained 11540.50.
All six Silver/Gold Delta table versions remained unchanged during this
SQL-only deployment. Notebook duration was not recorded. This is distinct from
the subsequent end-to-end run, which intentionally performed data writes.

### Isolated native SQL and ADF connector controls

The native test used a temporary SQL notebook and a single-task temporary Job:
synthetic TEMP VIEW, the actual production coordinate assertion with only its
source relation replaced, then a sentinel SQL cell.

| Native SQL Job control | Positive | Negative |
|---|---|---|
| Synthetic records | 4 | 2, both invalid; one also has a missing coordinate |
| Missing / invalid coordinates | 1 / 0 | 1 / 2 |
| Assertion | NULL, success | Expected SQL exception in cell 2; cell 1 succeeded |
| Sentinel | Executed | Did not execute |
| Task / Job | Succeeded / Succeeded | Failed / Failed |
| Duration | 21 seconds | 23 seconds |
| Scenario verdict | Passed | Passed: expected failure occurred |

Exact observed Databricks error:

```text
[USER_RAISED_EXCEPTION] DQ_SQL_COORDINATES: violations=2 SQLSTATE: P0001
```

The ADF connector test used Debug on a temporary unpublished pipeline with
one Databricks Job activity, the existing Linked Service and ADF Managed Identity
authorized to run the temporary Job.

| ADF connector control | Positive | Negative |
|---|---|---|
| ADF Pipeline / Activity | Succeeded / Succeeded | Failed / Failed |
| Databricks Job / Task | Succeeded / Succeeded | Failed / Failed |
| Missing / invalid coordinates | 1 / 0 | 1 / 2 in the same synthetic negative case |
| Sentinel | Executed | Did not execute |
| Measured duration | Pipeline: 42 seconds | Activity execution: 32 seconds |
| Scenario verdict | Passed | Passed: expected failure propagated |

The owner confirmed that the Task Run belongs to the Job Run returned by ADF,
and that the Databricks exception above and unexecuted sentinel belong to that
same execution. The full ADF Error message was not supplied. Available evidence
is the reported statuses, ADF activity output, correlated Job/Task identifiers
and actual Databricks exception. This does **not** establish that ADF displayed
the complete original SQL exception. Identifiers and URLs remain in the owner's
local evidence. Neither isolated test modified production data.

### Positive production end-to-end run

The owner manually triggered the existing published `pl_f1_end_to_end` with
the reported input:

```json
[2025]
```

Only Bronze extraction for 2025 was requested; Silver and Gold processed the
complete existing dataset. This was not a new extraction of all five seasons.
The ADF pipeline and all four ADF activities succeeded. Databricks tasks
`validate_bronze`, `bronze_to_silver`, `silver_to_gold` and `deploy_analytics`
all succeeded. All 17 assertions passed, all six views were created, the final
SQL cell executed, and no execution errors were reported.

| Owner-reported production duration | Minutes and seconds |
|---|---|
| ADF pipeline | 7 min 26 s |
| Databricks Job | 4 min 24 s |
| `deploy_analytics` | 1 min 17 s |

This is a positive validation of the actual production path. These individual
timings do not demonstrate a performance improvement. This run intentionally
wrote Bronze, Silver and Gold. Post-run Delta version numbers were not supplied;
the unchanged-version observation from the SQL-only deployment does not apply
to this end-to-end run.

### Final dataset consistency and cleanup

| Object | Record count after the production run |
|---|---:|
| Silver `race_results` | 2278 |
| Gold `fact_race_results` | 2278 |
| Gold `dim_drivers` | 35 |
| Gold `dim_constructors` | 12 |
| Gold `dim_circuits` | 28 |
| Gold `dim_races` | 114 |
| Analytics `vw_race_results` | 2278 |

Total points were 11540.50 and duplicate `(race_id, driver_id)` keys were 0.
These are historical dataset observations, not universal data quality rules.
The owner saved evidence locally, removed the temporary unpublished ADF pipeline,
temporary Job and both temporary test notebooks, and retained local backups and
the previous production SQL notebook. All expected production resources were
preserved. Cleanup does not mean all Azure resources were deleted or ongoing
costs are zero.

### Remaining limitations and repository acceptance

- Negative cases were isolated; no destructive negative test targeted the
  actual production pipeline or data.
- The coordinate assertion represented cloud failure behavior. Other SQL rules
  have local negative regression coverage and passed positively in production,
  but were not individually forced to fail in production.
- Exact temporary/production runtime parity and the full ADF Error message are
  evidence gaps described above.
- View publication is not atomic; a failed assertion does not restore earlier
  view replacements or committed Delta writes. Inspect actual state before
  recovery and use saved view DDL when needed. Rollback was documented, not run.
- Missing coordinates remain permitted and reported; invalid supplied values
  are rejected. Gold coordinate diagnostics consistency remains future work.
- Empty aggregation and NULL reconciliation limitations remain unchanged.
- Final repository integration and Pull Request GitHub CI have not yet occurred.
  Issue #37 is not marked closed by this documentation update.

Reusable deployment, positive/negative validation and rollback procedures are
retained below for future owner-run validation; they are separate from this
completed historical record.

<a id="final-local-precommit-verification"></a>

## Final local pre-commit verification (2026-11-30)

This is a newly executed local documentation-round check, separate from the
owner-reported cloud results and the historical local runs below. Branch:
`fix/h03-sql-data-quality-3`; HEAD:
`de0e9525042f62512b7580add2e2bb64b45eb598`. The existing .venv reports
Python 3.12.10, PySpark 4.3.0, pandas 2.3.3 and Java 17.0.21.1.

| Executed command | Actual result in this round |
|---|---|
| `.\.venv\Scripts\python.exe -B -m pip check` | No broken requirements found |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider --collect-only -q` | 126 collected, 2.18 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` | 126 passed, 175.15 s; 0 failed/skipped; no pytest warnings |
| `git diff --check` | Passed |
| `git diff --stat` and `git status --short` | Reviewed; existing 12-file H03 scope retained |

The full run includes 57 original tests and 69 SQL regressions. The 187.84 s
full-suite and 129.87 s SQL-suite results elsewhere belong to the previous
correction round, not this new run. No additional SQL-only suite was needed
or claimed for this documentation round. Spark's known Windows startup logs
are distinct from pytest warnings.

Only the seven authorized H03 documentation files were edited in this round.
No production SQL, Python, notebooks, tests, dependencies, CI or infrastructure
were changed. The five other modified/untracked H03 files were hashed before
editing; their hashes match after the update:

| File | SHA-256 before this documentation round |
|---|---|
| `CONTRIBUTING.md` | `1cb765ea7a1dc8a159f6c6824a31ef7e1795a38a9ad78e7f09d5b3c9f94b485e` |
| `docs/pl/sql_business_analytics.md` | `2c17aa73feefafafc239f195916f49cbb1ab553b475ab88965cfd4abac8765c0` |
| `docs/sql_business_analytics.md` | `5e6d7507d13dd502316917391396a5a3b60826f15df3cc8e48ff69e3851f442b` |
| `sql/04_sql_business_analytics.sql` | `50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728` |
| `tests/test_sql_assertions.py` | `8583610133a39bac1e141de29d24a71943ea4de6d537b21c8b5d2665d99352f2` |

The production SQL hash therefore remains
`50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728`.
Verification also covers UTF-8, relative Markdown links/anchors, Python/JSON
example syntax and the unchanged native SQL example cells. AGENTS.md remains
ignored; no unexpected files or repository pytest/Ruff/bytecode caches were
introduced. All 10 existing visual assets, 54 image references and 23 Mermaid
blocks remain unchanged. No H03 screenshots were added. Only read-only Git
commands and local verification were used; the agent did not access Azure,
read backup contents or perform GitHub operations. Final owner review,
commit/PR integration and GitHub CI remain pending.

## Mandatory rule inventory

Every row below is now mandatory when its SQL cell executes. Locations refer
to the source above; the stable `-- H03 assertion: DQ_SQL_...` marker is the
preferred locator. Baseline lines identify the previous SELECT/CTE cell.

| `DQ_SQL_` suffix | Baseline line | Current marker line | Contract |
|---|---:|---:|---|
| COORDINATES | New SQL gate; Gold notebook 384 | 37 | Each supplied latitude in [-90,90], longitude in [-180,180]; no NaN/infinity |
| BASE_RECONCILIATION | 159 | 192 | Gold fact and base view have equal counts and SUM(points) |
| BASE_KEYS | 195 | 239 | No duplicate (race_id, driver_id) groups in base view |
| HISTORY_RECONCILIATION | 365 | 411 | History count equals base count |
| HISTORY_RANKS | 394 | 447 | Per driver/circuit: minimum rank 1, maximum and distinct ranks equal row count |
| CIRCUIT_RECONCILIATION | 577 | 632 | Circuit race entries and points reconcile with base |
| CIRCUIT_METRICS | 616 | 682 | Starts <= entries; starts + DNS = entries; wins <= podiums <= starts; classified <= starts; valid finishes = classified; rates in [0,100]; average finish > 0; points >= 0 |
| CIRCUIT_KEYS | 639 | 707 | No duplicate (driver_id, circuit_id) groups |
| POSITIONS_RECONCILIATION | 791 | 861 | Entries, valid results and sum of positions gained reconcile with base |
| POSITIONS_METRICS | 836 | 921 | Valid + excluded = entries; gained + lost + unchanged = valid; rate in [0,100]; best >= worst; absolute difference between average grid minus average finish and average gain <= 0.02 |
| POSITIONS_KEYS | 864 | 951 | No duplicate driver_id groups |
| SEASON_RECONCILIATION | 1077 | 1166 | Season entries and points reconcile with base |
| SEASON_METRICS | 1116 | 1216 | Season 2021–2025; starts + DNS = entries; wins <= podiums <= starts; classified <= starts; rates in [0,100]; points >= 0; YoY absent without consecutive season; points change null-safely matches subtraction for consecutive seasons |
| SEASON_KEYS | 1164 | 1266 | No duplicate (driver_id, season) groups |
| CONSTRUCTOR_RECONCILIATION | 1366 | 1470 | Driver entries and points reconcile with base |
| CONSTRUCTOR_METRICS | 1405 | 1520 | Appearances <= driver entries; race starts <= appearances and driver starts; driver starts + DNS = entries; classified <= driver starts; wins <= race starts and races with podium; podium races <= podiums and race starts; podiums <= driver starts; rates in [0,100]; points >= 0; average finish > 0 |
| CONSTRUCTOR_KEYS | 1445 | 1562 | No duplicate (constructor_id, circuit_id) groups |

For reconciliation, success means the original equality expression is TRUE.
For counted violations, success means zero offending rows/groups. FALSE or NULL
assertion conditions now raise an error naming the rule. Counters remain in the
result; errors include violation counts or both reconciliation summaries.
Duplicate counts measure groups, not surplus rows.

NULL policy is deliberately unchanged for the 16 existing predicates:

- `COUNT(*)` is non-NULL. Grouping includes NULL keys but uniqueness alone does
  not reject a singleton NULL key; upstream Silver/Gold key checks do that.
- `SUM` may be NULL for empty/all-NULL input. Existing equality then did not
  produce `PASSED`; the assertion now fails, including NULL = NULL. No zero
  totals or null-safe equalities have been invented to mask missing data.
- Metric violation filters retain their original three-valued SQL semantics.
  Undefined averages/rates remain optional NULLs. For example, zero starts can
  give a NULL rate without a violation. This task does not introduce a new
  completeness contract for every aggregated column. Required inputs are
  checked upstream; these SQL predicates are not a substitute for those checks.
- History's rank checks count non-NULL distinct ranks; NULL rank entries make
  the distinct count smaller. The existing season YoY predicate already uses
  null-safe equality for consecutive-season points changes.
- Coordinates allow either/both NULL, including one NULL with the other valid.
  A missing coordinate does not excuse an out-of-range partner. Boundaries and
  zero are valid supplied values. NaN and both infinities are invalid DOUBLEs.
  No source values are replaced. Empty coordinate input has zero violations;
  overall input completeness remains the responsibility of other gates.

## Diagnostics and other validation

The following SQL output remains informational, with no pass/fail threshold:
Gold table listing and fact totals (lines 22/26), view listing and schema
(157/161), base sample (165), flag totals (270), final view listing and six
row counts (1606/1610), and final Gold/analytics samples (1652/1674).
Business-question examples are also diagnostic. These help investigate a
failed assertion but do not enforce additional invariants or historical counts.
The documentation's invalid-points example is diagnostic SQL, not a separate
executed Job rule; mandatory points checks already exist in Silver.

Other notebooks were inspected, not changed or executed locally:

- Bronze 01: pagination, metadata, coverage, duplicates and completeness;
  final Python `assert` enforces its report.
- Silver 02: shared key/points utilities, required columns, value ranges,
  F1 logic, Bronze reconciliation, schema and read-back/content checks.
  Its SQL exploration cell at baseline 767 is descriptive, not an assertion.
- Gold 03: dimension/fact counts, NULL/duplicate keys, coordinates, points,
  foreign keys, star joins, Delta read-back/registration, reruns and optional
  development Time Travel. Python assertions enforce these checks.
- Manual notebook 05: historical counts, keys, Time Travel, file counts,
  nonempty analytics and historical points; it is **not in the Job template**.
- Snapshot notebook 06: source keys/points/seasons and export read-back;
  manual only. Environment notebook 00 is not in the Job either.
- Shared [data_quality.py](../src/data_quality.py) raises `DataQualityError`
  for NULL/duplicate keys and NULL/negative points. Existing automated tests
  cover these helpers and transformations; H03 adds actual SQL execution tests.

## Mechanism and execution path

Chosen: `assert_true(condition, message)`, a native scalar expression. It
returns NULL on success and raises when the condition is not TRUE. This is
documented by [Apache Spark](https://spark.apache.org/docs/4.3.0/api/sql/misc-functions/#assert_true)
and [Azure Databricks](https://learn.microsoft.com/en-us/azure/databricks/sql/language-manual/functions/assert_true).
`raise_error(message)` is also supported, but would require a CASE/IF branch
to implement the same conditional contract. SQL scripting `SIGNAL`/handlers or
new table constraints add runtime requirements and complexity without benefit
here. No exception suppression or new framework is needed.

Each validation cell is a top-level SELECT returning a single summary row.
The SQL notebook executes the result expression. In Python, use
`spark.sql(actual_assertion_cell).collect()`; merely constructing a DataFrame,
creating a view containing an assertion, or calling `.count()` on the result
can leave the expression unevaluated/pruned. Existing scans are reused inside
each query; H03 adds only one coordinate aggregation, not per-row Spark actions.

Confirmed from repository configuration:

1. [ADF end-to-end](../adf/pipeline/pl_f1_end_to_end.json) validates parameters,
   waits for Bronze ingestion, then uses a `DatabricksJob` activity with an
   environment-specific Job ID, zero retries and a one-hour activity timeout.
2. [Job template](../databricks/jobs/job_f1_lakehouse.json) runs
   `validate_bronze → bronze_to_silver → silver_to_gold → deploy_analytics`,
   with `ALL_SUCCESS` dependencies.
3. `deploy_analytics` points to
   `<WORKSPACE_NOTEBOOK_ROOT>/04_sql_business_analytics`, source `WORKSPACE`.
   The repository SQL file is not automatically loaded on every run. The owner
   must import it into the exact configured workspace notebook. No Job/ADF JSON
   changes are required for this integration.

An unhandled SQL error is expected to fail the notebook Task, Job, then the ADF
Job activity/pipeline. The configuration has no recovery branch swallowing this
failure. This source-review expectation follows the documentation for
[task dependencies](https://learn.microsoft.com/en-us/azure/databricks/jobs/run-if) and
[ADF Job activity](https://learn.microsoft.com/en-us/azure/data-factory/transform-data-databricks-job).
The owner subsequently reported successful manual verification of
native SQL and ADF failure propagation, recorded in the owner-report section.
The agent did not
access cloud resources or independently inspect deployed settings.

### Partial analytics publication and recovery

Each `CREATE OR REPLACE VIEW` executes before its corresponding validation
assertions. A later assertion failure can leave earlier views already replaced
while later views retain their previous definitions. Earlier successful Delta
writes also remain committed. A failed Task or Job does not automatically
restore view definitions or Delta versions. Before recovery, the owner must
inspect the actual view definitions, completed cells/tasks and table versions,
then restore saved view DDL where necessary and recheck joins, counts, keys and
points. The existing backup/rollback procedure below applies to each affected
object separately. Atomic publication and recovery remain future work; no
staging/swap architecture or automatic destructive rollback is introduced.

## Local and manual cloud validation

[test_sql_assertions.py](../tests/test_sql_assertions.py) executes the 17 production
assertion cells and six production view definitions. Only relation names and
TEMP VIEW creation are adapted for isolated local sessions. No real tables,
Azure credentials or live API are used. Every assertion result is collected.
The original H03 review had 41 SQL cases and 98 tests in total. The correction
adds 28 cases: the current SQL suite has 69 cases and the full suite has 126.
All original SQL cases remain. Extraction checks compare actual executable
`assert_true` cells with exactly one known marker each, unique rule IDs and the
complete expected set of 17. Strings/comments are masked; missing, unexpected,
duplicate or orphan markers/calls fail explicitly. Exactly six expected view
definitions are extracted and created. Broken-extraction and SQL-text decoy
regressions protect these assumptions without adding a SQL parser dependency.

The representative positive fixture includes DNS, unclassified DNF and DSQ,
classified retirement, NULL finishes/gains, grid zero, zero starts, a group with
no classified finishes, and a 2022-to-2024 gap. All 17 gates must pass, with
optional NULL metrics checked explicitly. Negative tests require
`SparkRuntimeException`, `getCondition() == 'USER_RAISED_EXCEPTION'`, SQLSTATE
`P0001`, and an exact `getMessageParameters()['errorMessage']` payload including
the rule and counts/totals. A real AnalysisException containing the rule ID in
its logical plan must be rejected. Wrong conditions, rule IDs and dynamic
counts are also rejected. Runtime APIs were inspected and probed in installed
PySpark 4.3.0; neither stack traces nor substring matches establish success.

Additional cases exercise an orphan constructor key through the actual
production inner join and base reconciliation, four other empty aggregate
reconciliations, a positions average beyond the unchanged 0.02 tolerance,
incorrect YoY and representative metric violations. A pre-existing limitation
is now recorded by a rejection test: otherwise legitimate all-unclassified input
has NULL sums of positions gained on both sides and fails the existing positions
reconciliation. Empty aggregate input is also still rejected. Neither rule was
weakened to make synthetic data pass; any business-policy change needs a separate
owner-approved task.

Local PySpark does not implement Unity Catalog/WORKSPACE Job deployment. The
tests do not execute `USE CATALOG`, production schema DDL, metadata listings,
Delta/cloud notebooks or ADF expressions. They cannot certify the actual
Databricks runtime. No runtime version is pinned in the Job template; record
the version/environment actually used before cloud verification. Python 3.12,
Java 17 and PySpark 4.3.0 describe the local test environment only.

### Historical H03 implementation verification before independent review

Branch `fix/h03-sql-data-quality-3`, initial HEAD `de0e952`, initially clean tree.
Interpreter `.venv/Scripts/python.exe`: Python 3.12.10; PySpark 4.3.0;
Pandas 2.3.3; OpenJDK 17.0.21.1. No dependencies were installed or changed.
The historical commands below were run from the repository root; `-B` and
`-p no:cacheprovider` suppress bytecode and pytest cache writes.

| Command | Actual result |
|---|---|
| `.\.venv\Scripts\python.exe -B -c "import sys; print(sys.executable)"` | Correct worktree interpreter; package versions also verified separately |
| `.\.venv\Scripts\python.exe -B -m pip check` | No broken requirements found |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` before edits | 57 passed, 56.84 s |
| Same baseline through an inline Python launcher using a test-local TEMP directory | 57 passed, 60.39 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_sql_assertions.py -v` during development | 41 passed, 1 teardown error, 84.96 s; corrected before full verification |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` after the correction | 98 passed, 121.27 s; 0 failed/skipped |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests -v` | 62 passed, 140.22 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider dashboard/tests -v` | 36 passed, 1.67 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q` | 98 passed, 135.89 s; 0 failed/skipped; no pytest warnings |
| `git diff --check` | Passed |

The initial sandboxed baseline attempts were interrupted because temporary
Java-gateway file creation was blocked. Local Spark checks then ran with the
required filesystem permission. A diagnostic process with a 20-second
faulthandler deadline confirmed the temporary-file location of the stall.
During development, a fixture's generic `listTables()` cleanup initialized a
Hadoop catalog requiring Windows winutils; cleanup now drops only known test
temporary views and requires no external catalog or new dependency.
The successful suites report no pytest warnings. Spark/JVM startup logs can
still mention the incubator vector module, missing winutils and native Hadoop
fallback; those are distinct from pytest warnings and cloud compatibility.
An intermediate sandboxed Ruff run also reported access warnings from the
temporary diagnostic directory; after removing that test-owned directory, the
final Ruff run passed without those warnings.

Inline Python checks also verified the exact 12-file scope, UTF-8 decoding,
87 relative Markdown targets/fragments, and compilation of Python documentation
cells. The SQL notebook header and cell delimiters are preserved, with one
additional coordinate cell. A source diff
comparison verified unchanged definitions of all six views, all 16 assertion
conditions, and their FROM/filter clauses; both language inventories match the
17 SQL marker locations. JSON and Python notebooks were not modified, so no
modified JSON/notebook structure validation was required. Cloud execution,
live resource checks and GitHub Actions were not performed. Dependency auditing
and Gitleaks were not rerun as part of H03; their existing protections remain
unchanged, and `pip check` does not establish vulnerability status.

### Review corrections: actual local results, 2026-11-29

The original MVP has 57 tests. H03 previously added 41 SQL cases (98 total);
these corrections add 28 more, for 69 SQL cases and **126 tests in total**.
The same existing .venv was used: Python 3.12.10, PySpark 4.3.0, Pandas 2.3.3
and Java 17. No dependency installation or cloud/GitHub/Git write operation
was performed.

| Command | Actual correction-run result |
|---|---|
| `.\.venv\Scripts\python.exe -B -m pip check` | No broken requirements found |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider --collect-only -q` | 126 collected, 1.02 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_sql_assertions.py -v` | 69 passed, 129.87 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` | 126 passed, 187.84 s; 0 failed/skipped; no pytest warnings |
| `git diff --check` | Passed |

An early development collection attempt reported 57 collected plus one error:
constructing the JVM-only USER_RAISED_EXCEPTION from Python's error catalog was
unsupported. This was corrected by capturing real SQL runtime exceptions in
the rejection regressions; the successful collection and runs above followed
that fix. The actual exception API probe confirmed the captured
SparkRuntimeException, USER_RAISED_EXCEPTION, P0001 and structured errorMessage.
Spark's Windows startup still logs incubator-vector/winutils/native-Hadoop
warnings; these are not pytest warnings and do not establish cloud compatibility.

The native SQL examples in EN/PL are identical, and their assertion cell is
compared with production after changing only the temporary relation name.
Local Spark also executed the positive view/assertion/sentinel and verified
the exact negative exception payload; this does not test Databricks cell stopping.
UTF-8, relative links/fragments and Python example syntax are checked locally.
Azure documentation links replace the AWS-specific task-dependency link.
At that correction-review stage, Databricks-native stop-on-error behavior,
Task/Job failure, ADF propagation and the actual production pipeline remained
manual acceptance criteria. The completed owner-reported validation is recorded
in the cloud-results section; the historical local results above are unchanged.

### Historical review corrections: protected files (2026-11-29)

This manifest belongs to the earlier five-file correction round. The final
documentation round has a separate allowlist and protected-file verification.

Correction work starts from branch `fix/h03-sql-data-quality-3`, HEAD
`de0e9525042f62512b7580add2e2bb64b45eb598`, with the 12 existing H03 changes.
Only these five files are authorized for correction: `tests/test_sql_assertions.py`,
this EN/PL guide, and `docs/data_quality_and_ci.md` with its PL counterpart.
The seven other changed files are protected by the pre-correction SHA-256
manifest below. Production SQL and notebook 03 must remain unchanged.
Final verification: all seven hashes match the pre-correction manifest.
The 12-file H03 Git status is unchanged in scope; only the five authorized files
were edited during correction. AGENTS.md remains ignored, dependencies/CI are
unchanged, and no repository pytest/Ruff/bytecode cache artifacts were found.

| File | SHA-256 recorded before corrections |
|---|---|
| `CONTRIBUTING.md` | `1cb765ea7a1dc8a159f6c6824a31ef7e1795a38a9ad78e7f09d5b3c9f94b485e` |
| `sql/04_sql_business_analytics.sql` | `50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728` |
| `docs/end_to_end_pipeline.md` | `31cd0aec7fe0ae605f372d89c18a43ab8afc3b12aaf9904a1daaf6e0143d7a41` |
| `docs/roadmap.md` | `d8ef59badd20e2735feebc67a559a9ea8c73a8aed3d07229e1679704d9c407d6` |
| `docs/pl/roadmap.md` | `197b89d52005b14d49ed416a8ad3402e575bfcde38b3f62e84291c470b8119af` |
| `docs/sql_business_analytics.md` | `5e6d7507d13dd502316917391396a5a3b60826f15df3cc8e48ff69e3851f442b` |
| `docs/pl/sql_business_analytics.md` | `2c17aa73feefafafc239f195916f49cbb1ab553b475ab88965cfd4abac8765c0` |

### Native SQL notebook: positive control, Task and Job failure

Create an isolated SQL-language notebook named `h03_native_sql_validation`.
Use the same compute type/environment as the real `deploy_analytics` Task where
practical, and record any difference. Do not add Bronze, Silver or Gold write
tasks. The following is the complete negative notebook in Databricks source
format: import it as SQL with exactly three separate cells. Cell 2 is the
production coordinate assertion, adapted **only** to use the temporary relation.

```sql
-- Databricks notebook source
CREATE OR REPLACE TEMP VIEW h03_review_coordinates AS
SELECT *
FROM VALUES
    (CAST(91 AS DOUBLE), CAST(0 AS DOUBLE)),
    (CAST(NULL AS DOUBLE), CAST(181 AS DOUBLE))
AS t(latitude, longitude);

-- COMMAND ----------

-- H03 assertion: DQ_SQL_COORDINATES
-- Missing coordinates are permitted; each supplied DOUBLE must be in range.
-- NaN and either infinity are invalid. No replacement values are introduced.
WITH coordinate_summary AS (
    SELECT
        COUNT_IF(latitude IS NULL OR longitude IS NULL) AS missing_coordinates,
        COUNT_IF(
            (latitude IS NOT NULL AND (
                ISNAN(latitude) OR latitude NOT BETWEEN -90 AND 90
            ))
            OR (longitude IS NOT NULL AND (
                ISNAN(longitude) OR longitude NOT BETWEEN -180 AND 180
            ))
        ) AS invalid_coordinates
    FROM h03_review_coordinates
)
SELECT
    missing_coordinates,
    invalid_coordinates,
    assert_true(
        invalid_coordinates = 0,
        CONCAT('DQ_SQL_COORDINATES: violations=', CAST(invalid_coordinates AS STRING))
    ) AS validation_assertion
FROM coordinate_summary;

-- COMMAND ----------

SELECT 'H03_SENTINEL_EXECUTED' AS sentinel;
```

Before the negative run, replace **only cell 1** with this positive control:

```sql
CREATE OR REPLACE TEMP VIEW h03_review_coordinates AS
SELECT *
FROM VALUES
    (CAST(0 AS DOUBLE), CAST(0 AS DOUBLE)),
    (CAST(-90 AS DOUBLE), CAST(-180 AS DOUBLE)),
    (CAST(90 AS DOUBLE), CAST(180 AS DOUBLE)),
    (CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE))
AS t(latitude, longitude);
```

Create a temporary unscheduled Job `h03-sql-validation` with one notebook Task
pointing to this native SQL notebook, one concurrent run, zero retries and a
short timeout (for example 10 minutes). Run the positive control first:
cell 2 must report `missing_coordinates=1`, `invalid_coordinates=0` and NULL
`validation_assertion`; cell 3 must return `H03_SENTINEL_EXECUTED`.
The Task and Job must both succeed. Save this run ID.

Restore the negative cell 1 shown in the full source and start a new Job run.
Expected: cell 2 raises condition `USER_RAISED_EXCEPTION`, SQLSTATE `P0001`,
and the exact dynamic message `DQ_SQL_COORDINATES: violations=2`.
The notebook Task and Job must be Failed. Cell 3 must **not execute**.
Inspect the current Job run's per-cell execution state/output, not output left
from the positive run or a previous interactive session. Record both run IDs,
cell 2's structured error details and proof that cell 3 has no execution in the
negative run. Do not manually execute the sentinel cell and do not catch the
SQL exception. If the sentinel executes or the Job succeeds, mark propagation
validation failed and investigate the actual runtime/task configuration.

This validates native SQL cell execution and temporary Job failure propagation.
It does not validate the production notebook's full Unity Catalog/view-publication
path or the complete production pipeline. The separate read-only/production
positive checks and ADF connector checks are still required.

### Optional Python isolation: structured exception verification

Python is useful for additional synthetic cases, but is not a substitute for
the native SQL notebook above. In PySpark 4.3.0, catch `SparkRuntimeException`
and inspect `getCondition()`, `getSqlState()` and `getMessageParameters()`.
Older supported runtime APIs may expose `getErrorClass()` instead of
`getCondition()`; record the actual exception class and API first. The example
below uses that explicit method fallback only. It does not accept a generic
Exception or a message substring. Missing structured fields or a different
exception/error condition require investigation, not a successful test verdict.

```python
from pyspark.errors import SparkRuntimeException

coordinate_cell = assertions['DQ_SQL_COORDINATES'].replace(
    'f1_lakehouse.gold.dim_circuits', 'h03_review_coordinates'
)
spark.sql("""CREATE OR REPLACE TEMP VIEW h03_review_coordinates AS
    SELECT CAST(91 AS DOUBLE) AS latitude, CAST(0 AS DOUBLE) AS longitude
    UNION ALL SELECT CAST(NULL AS DOUBLE), CAST(181 AS DOUBLE)""")
try:
    spark.sql(coordinate_cell).collect()
except SparkRuntimeException as error:
    get_condition = getattr(error, 'getCondition', None)
    condition = get_condition() if get_condition is not None else error.getErrorClass()
    assert condition == 'USER_RAISED_EXCEPTION'
    assert error.getSqlState() == 'P0001'
    assert error.getMessageParameters() == {
        'errorMessage': 'DQ_SQL_COORDINATES: violations=2'
    }
else:
    raise AssertionError('Expected coordinate assertion failure')
```

Here `assertions` is the production-cell mapping from the read-only procedure
in the Polish guide. AnalysisException, ParseException, unresolved relations,
schema errors and unrelated runtime errors must propagate as test failures,
even if their logical plan contains `DQ_SQL_COORDINATES`. In the native SQL UI,
check the error condition, SQLSTATE and exact custom payload separately from
query-plan text. On runtime 14.2+, the expected condition/SQLSTATE is documented
by [Azure Databricks](https://learn.microsoft.com/en-us/azure/databricks/sql/language-manual/functions/assert_true).

The [Polish manual procedure](pl/sql_data_quality_assertions.md#reczna-walidacja-azure-i-databricks)
contains exact cells, positive/negative tests, Task/Job/ADF gates, costs,
cleanup and rollback. In English, the same sequence is:

1. Owner verifies existing Azure resources, workspace access, Unity Catalog
   SELECT/USE permissions, analytics schema/view rights, Job run/edit rights
   and the existing ADF Managed Identity permissions. Do not create replacement
   resources or change authentication as part of H03.
2. Export prior workspace notebook, Job/ADF configuration and six view DDLs.
   Record current Silver/Gold Delta versions before any full Job rerun.
3. Import only the changed SQL source into the actual `deploy_analytics` path.
   Documentation and tests are not deployment artifacts. No other notebook,
   ADF definition, Job template or dependency is deployed by H03.
4. Execute assertion cells against existing valid data first (read-only), then
   run the imported SQL notebook in order to validate actual deployment. It
   replaces analytics views but does not write Bronze/Silver/Gold data.
5. Use the exact production coordinate cell redirected to a temporary view
   for synthetic positive, NULL, out-of-range, NaN and infinity tests. Keep
   assertion exceptions unhandled when checking Task/Job failure.
6. Create a temporary unscheduled test Job pointing to the native SQL notebook
   above: one Task, zero retries, one concurrent run and a short timeout.
   Verify the positive control, then Task FAILED, Job FAILED and an unexecuted
   sentinel SQL cell in the same notebook for the negative control.
7. Use an unpublished ADF test pipeline containing only a copy of the existing
   DatabricksJob activity, pointing to the temporary native SQL Job ID. Run the
   positive first-cell control, then restore the negative first cell. Never redirect
   the production activity or run ingestion for a negative test. Check activity
   and pipeline Failed and correlate run IDs. This proves connector propagation,
   not a deliberately failed production end-to-end run.
8. A positive complete production Job/ADF run is optional and owner-controlled:
   it refreshes Bronze and overwrites Silver/Gold separately. It is not needed
   for isolated negative testing and may incur materially greater costs.
9. Remove only test-owned artifacts, restore the prior notebook/view DDLs if
   rollback is necessary, and revalidate counts/keys/points. There is no atomic
   multi-table rollback. Do not delete data or VACUUM as routine recovery.

Cloud compute, ADLS reads, workspace storage and ADF activities may cost money.
Use one small unscheduled run, no retries, bounded timeouts and existing
compute; verify usage afterwards. Actual prices are not estimated here.
