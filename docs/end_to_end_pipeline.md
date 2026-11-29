
# End-to-End Pipeline Orchestration

## 1. Overview

The end-to-end pipeline orchestrates the complete F1
lakehouse data processing workflow, from historical race
results ingestion to analytical SQL views.

Azure Data Factory acts as the main orchestration layer,
while Azure Databricks manages data validation,
transformation, dimensional modeling and analytics.

The pipeline supports two execution modes:

- Full historical load.
- Selected season refresh.

The MVP covers Formula 1 race results from 2021 to 2025.

## 2. Architecture

```mermaid
flowchart TD
    A[Pipeline Parameters] --> B[Input Validation]
    B -->|Invalid| C[Fail Pipeline]
    B -->|Valid| D[ADF Bronze Ingestion]
    E[Jolpica F1 REST API] --> D
    D --> F[ADLS Gen2 Bronze]
    D -->|On Success| G[Databricks Job]
    F --> H[Bronze Validation]
    G --> H
    H --> I[Bronze to Silver]
    I --> J[Silver to Gold]
    J --> K[Deploy Analytics]
    I --> L[Silver Delta Table]
    J --> M[Gold Star Schema]
    K --> N[SQL Analytics Views]
```

### Technology Stack

| Component | Technology |
|---|---|
| Data source | Jolpica F1 REST API |
| Main orchestration | Azure Data Factory |
| Transformation orchestration | Databricks Jobs |
| Compute | Databricks Serverless |
| Storage | Azure Data Lake Storage Gen2 |
| Processing | Python and PySpark |
| Table format | Delta Lake |
| Governance | Unity Catalog |
| Analytics | Databricks SQL |
| Authentication | Managed Identity |
| Version control | Git and GitHub |

## 3. Azure Data Factory Configuration

### Main Pipeline

| Property | Value |
|---|---|
| Pipeline name | pl_f1_end_to_end |
| Linked service | ls_databricks_f1 |
| Integration runtime | AutoResolveIntegrationRuntime |
| Authentication | System Assigned Managed Identity |
| Execution | Manual |
| Schedule | Not configured |

### Pipeline Activities

| Activity | Type | Responsibility |
|---|---|---|
| filter_invalid_seasons | Filter | Identify unsupported seasons |
| validate_input_parameters | If Condition | Validate input parameters |
| fail_invalid_parameters | Fail | Reject invalid parameters |
| execute_bronze_ingestion | Execute Pipeline | Run historical data ingestion |
| execute_lakehouse_job | Databricks Job | Execute lakehouse processing |

All main activities use success-based dependencies.

The Databricks Job is executed only after successful
input validation and Bronze ingestion.

## 4. Pipeline Parameters

| Parameter | Type | Default value |
|---|---|---|
| seasons | Array | ["2021","2022","2023","2024","2025"] |

The API pagination limit is fixed at 100 records per page.

This ensures consistency with the existing Bronze
storage structure.

### Full Historical Load

```json
["2021", "2022", "2023", "2024", "2025"]
```

Downloads all supported historical seasons and rebuilds
the Silver and Gold layers.

### Selected Season Refresh

```json
["2025"]
```

Downloads only the selected season while rebuilding
Silver and Gold from the complete Bronze dataset.

Selected season refresh requires the remaining historical
seasons to already exist in Bronze storage.

The transformation layers use a full-refresh strategy
rather than incremental processing.

## 5. Input Validation

The pipeline validates the following conditions:

- The seasons array must not be empty.
- Every season must belong to the supported MVP range.
- Duplicate season values are not allowed.

Invalid input terminates execution with the following
error code:

```text
INVALID_PARAMETERS
```

Error message:

```text
Seasons must be a non-empty array of unique values
between 2021 and 2025.
```

Invalid parameters prevent both Bronze ingestion and
Databricks processing from starting.

## 6. Databricks Job Configuration

| Property | Value |
|---|---|
| Job name | job_f1_lakehouse |
| Compute | Serverless |
| Maximum concurrent runs | 1 |
| Queue | Enabled |
| Performance target | Performance optimized |
| Schedule | Not configured |

### Job Tasks

| Task | Notebook | Dependency |
|---|---|---|
| validate_bronze | 01_bronze_validation | None |
| bronze_to_silver | 02_bronze_to_silver | validate_bronze |
| silver_to_gold | 03_silver_to_gold | bronze_to_silver |
| deploy_analytics | 04_sql_business_analytics | silver_to_gold |

### Task Dependencies

```mermaid
flowchart TD
    A[validate_bronze] --> B[bronze_to_silver]
    B --> C[silver_to_gold]
    C --> D[deploy_analytics]
```

All dependent tasks use the ALL_SUCCESS execution
condition.

A failed upstream task prevents dependent tasks from
starting.

The Job configuration template is stored in:

`databricks/jobs/job_f1_lakehouse.json`

## 7. Authentication and Security

Azure Data Factory uses its System Assigned Managed
Identity to authenticate with Azure Databricks.

The Managed Identity is registered as a Microsoft Entra
ID managed service principal in the Databricks workspace.

### Permissions

| Scope | Permission |
|---|---|
| Azure Databricks resource | Contributor |
| Databricks workspace | Workspace access |
| Databricks Job | Can Manage Run |

The Contributor role is scoped to the Databricks
workspace resource rather than the entire subscription
or resource group.

The ADF identity does not require Databricks administrator
permissions or unrestricted cluster creation.

The Job runs under the configured workspace user
identity.

Access to ADLS Gen2 is managed through Unity Catalog
storage credentials and external locations.

No personal access tokens, passwords or client secrets
are required for the ADF-to-Databricks integration.

For production environments, a dedicated service
principal should also be considered for the Job
execution identity.

## 8. Error Handling

The pipeline uses native Azure Data Factory and
Databricks failure propagation.

| Failure scenario | Expected behavior |
|---|---|
| Invalid input parameters | Pipeline terminates before ingestion |
| Bronze ingestion failure | Databricks Job does not start |
| Bronze validation failure | Silver and subsequent tasks do not start |
| Silver transformation failure | Gold and Analytics do not start |
| Gold transformation failure | Analytics does not start |
| SQL execution failure | Databricks Job reports failure |

The Bronze ingestion pipelines include retry policies
for API requests and Copy activities.

The Databricks Job activity in ADF uses zero automatic
retries to avoid unnecessary repeated processing.

Pipeline and task execution details are available
through Azure Data Factory Monitor and Databricks
Job Runs.

H03 adds assertions to the SQL notebook already referenced by `deploy_analytics`.
Importing the updated workspace notebook is manual; editing the repository does
not update a WORKSPACE task. The owner has reported successful H03 native SQL,
ADF connector and positive production-path validation, recorded separately below.
The agent did not access Azure or execute those tests. See the
[inventory and completed validation record](sql_data_quality_assertions.md#owner-reported-cloud-validation) and its
[Polish deployment procedure](pl/sql_data_quality_assertions.md).

Failure propagation does not provide transactional
rollback across all lakehouse tables.

## 9. End-to-End Execution Results

The original historical tests below were performed on November 27, 2026.
The H03 follow-up is a separate owner-reported record; existing screenshots
and their references are preserved, and no H03 screenshots are added.

### Full Historical Load

Input:

```json
["2021", "2022", "2023", "2024", "2025"]
```

Result: **PASSED**

| Metric | Result |
|---|---|
| ADF pipeline status | Succeeded |
| ADF main activities | 4/4 succeeded |
| Databricks Job status | Succeeded |
| Databricks tasks | 4/4 succeeded |
| Bronze ingestion duration | 11m 53s |
| Databricks Job activity duration | 4m 44s |
| Databricks Job duration | 4m 14s |
| Approximate total duration | 16m 37s |

### Azure Data Factory Execution

![ADF end-to-end execution](images/adf_end_to_end_success.png)

### Databricks Job Execution

![Databricks Job execution](images/databricks_job_success.png)

### Negative Parameter Test

Input:

```json
["2026"]
```

Result: **PASSED**

The unsupported season was rejected by the input
validation logic.

Bronze ingestion and Databricks processing were not
started.

![Invalid parameters test](images/adf_invalid_parameters_test.png)

### Selected Season Refresh

Input:

```json
["2025"]
```

Result: **PASSED**

| Metric | Result |
|---|---|
| ADF pipeline status | Succeeded |
| Bronze ingestion duration | 2m 23s |
| Databricks Job activity duration | 4m 30s |
| Approximate total duration | 6m 53s |

![Selected season refresh](images/adf_season_refresh_success.png)

### H03 follow-up — owner-reported completed validation

The following results were supplied by the owner and recorded on 2026-11-30;
execution dates were not supplied. They are not independent cloud tests by
the agent. The owner confirmed existing production resources, Unity Catalog
objects, ADF pipelines/Linked Services and the Databricks Job, retained local
configuration/view-DDL backups and saved Delta version references, and manually
imported the updated SQL notebook under its existing production path. The
previous notebook was retained; Job configuration was not intentionally changed.
Saved Delta versions are recovery references, not physical data backups.

| H03 validation | Reported outcome | Duration |
|---|---|---|
| SQL-only production notebook | All cells, 17 assertions and six analytics views succeeded; counts, 11540.50 points and all six Silver/Gold Delta versions unchanged | Not recorded |
| Isolated native SQL Job, positive | Four rows, missing=1, invalid=0, NULL assertion; sentinel executed; Task/Job Succeeded | 21 s |
| Isolated native SQL Job, negative | Two invalid rows, one also missing a coordinate; cell 1 succeeded, cell 2 failed; no sentinel; Task/Job Failed as expected | 23 s |
| Isolated unpublished ADF Debug pipeline, positive | Pipeline/Activity/Job/Task Succeeded; sentinel executed | Pipeline 42 s |
| Isolated unpublished ADF Debug pipeline, negative | Pipeline/Activity/Job/Task Failed as expected; no sentinel; owner confirmed matching Job/Task execution | Activity execution 32 s |

Observed Databricks error in the negative controls:

```text
[USER_RAISED_EXCEPTION] DQ_SQL_COORDINATES: violations=2 SQLSTATE: P0001
```

Both negative scenarios passed because the intended failure occurred. The full
ADF Error message was not supplied: evidence comprises statuses, ADF activity
output, correlated Job/Task identifiers and the actual Databricks exception.
This does not establish that ADF displayed the complete SQL exception. Raw
identifiers and workspace URLs remain in the owner's evidence. Isolated tests
did not modify production data.

The owner then manually triggered the existing published `pl_f1_end_to_end`
with reported input `[2025]`. Only 2025 Bronze extraction was requested;
Silver/Gold processed the complete existing dataset. The pipeline, all four ADF
activities and all four Databricks tasks succeeded. All 17 SQL assertions
passed, six views were created, the final SQL cell executed and no errors
were reported. Pipeline duration was 7 min 26 s, Job duration 4 min 24 s and
`deploy_analytics` duration 1 min 17 s, interpreted as minutes and seconds.
This was a positive test of the actual production execution path, not a new
extraction of all five seasons or evidence of a performance improvement.

Final counts: Silver/fact/base analytics 2278 each, drivers 35, constructors 12,
circuits 28 and races 114. Total points were 11540.50 and duplicate race/driver
keys were 0. These are historical observations, not universal assertions.
This production run intentionally wrote Bronze, Silver and Gold; post-run
Delta versions were not supplied. Unchanged versions from the SQL-only test
must not be attributed to this end-to-end run.

Cloud Spark reported `4.2.0 0000000000000000000000000000000000000000` and
successfully executed `assert_true()`; local PySpark is 4.3.0. This does not
identify an exact Databricks Runtime release or independently establish parity
between temporary and production environments. Cloud failures used the
coordinate assertion as a representative scenario; other rules have local
negative coverage but were not individually forced to fail in production.
No destructive negative run targeted the actual production pipeline.

The owner saved evidence, removed the temporary unpublished ADF pipeline,
temporary Job and both temporary test notebooks, and retained backups and all
production resources. This does not imply zero ongoing Azure costs. Rollback
was documented but not performed. View replacements are not atomic and Job
failure does not undo committed writes or prior view definitions; inspect
actual state before recovery. Implementation and manual cloud validation are
complete; repository integration and final Pull Request GitHub CI are pending.
See the [full bilingual H03 record and reusable procedures](sql_data_quality_assertions.md#owner-reported-cloud-validation).

## 10. Performance Comparison

| Processing stage | Full load | Season refresh | Time reduction |
|---|---|---|---|
| Bronze ingestion | 11m 53s | 2m 23s | 79.9% |
| Databricks Job activity | 4m 44s | 4m 30s | 4.9% |
| Total | 16m 37s | 6m 53s | 58.6% |

Selected season refresh reduced the observed execution
time by approximately 9 minutes and 44 seconds.

The largest improvement occurred in the ingestion layer,
where only one season was downloaded instead of five.

Transformation duration remained similar because the
Silver and Gold layers still process the complete
historical dataset.

These measurements represent individual test executions,
not a statistical performance benchmark.

## 11. Data Quality Validation

The post-execution validation notebook is stored in:

`notebooks/05_end_to_end_validation.py`

### Record Counts

| Table | Expected | Actual | Result |
|---|---:|---:|---|
| silver.race_results | 2278 | 2278 | PASS |
| gold.dim_drivers | 35 | 35 | PASS |
| gold.dim_constructors | 12 | 12 | PASS |
| gold.dim_circuits | 28 | 28 | PASS |
| gold.dim_races | 114 | 114 | PASS |
| gold.fact_race_results | 2278 | 2278 | PASS |

### Business Key Validation

All six Silver and Gold tables were checked for
duplicate business keys.

Result: **PASS**

Duplicate business keys detected: **0**

### Bronze Storage Validation

| Season | JSON files |
|---|---:|
| 2021 | 5 |
| 2022 | 5 |
| 2023 | 5 |
| 2024 | 5 |
| 2025 | 5 |
| Total | 25 |

Result: **PASS**

### Analytics Validation

All six analytical views were successfully queried
and returned non-empty results.

- vw_race_results
- vw_driver_circuit_history
- vw_driver_circuit_performance
- vw_driver_positions_gained
- vw_driver_season_performance
- vw_constructor_circuit_performance

Result: **PASS**

### Points Reconciliation

| Layer | Total race points |
|---|---:|
| Silver | 11540.50 |
| Gold | 11540.50 |
| Analytics | 11540.50 |

Result: **PASS**

The reconciliation covers race result points only.
Sprint race points are outside the current MVP scope.

## 12. Idempotency Validation

Delta Lake Time Travel was used to compare the two
latest WRITE versions of each Silver and Gold table.

Validation included:

- Schema data type comparison.
- Record count validation.
- Business key uniqueness.
- Bidirectional exceptAll content comparison.

### Delta Version Comparison

| Table | Previous version | Current version | Result |
|---|---:|---:|---|
| silver.race_results | 1 | 2 | PASS |
| gold.dim_drivers | 2 | 3 | PASS |
| gold.dim_constructors | 2 | 3 | PASS |
| gold.dim_circuits | 2 | 3 | PASS |
| gold.dim_races | 2 | 3 | PASS |
| gold.fact_race_results | 2 | 3 | PASS |

All six tables contained identical data across the
compared versions.

The tested refresh execution did not introduce
duplicate records or unexpected content changes.

This demonstrates content-level idempotency for the
tested historical dataset and execution sequence.

## 13. Deployment and Version Control

Azure Data Factory resources are version-controlled
through GitHub integration.

Relevant configuration files:

```text
adf/
├── linkedService/
│   └── ls_databricks_f1.json
└── pipeline/
    └── pl_f1_end_to_end.json

databricks/
└── jobs/
    └── job_f1_lakehouse.json

notebooks/
└── 05_end_to_end_validation.py
```

The Databricks Job JSON is a sanitized configuration
template.

Before deployment to another environment:

1. Configure Azure resources and Unity Catalog.
2. Import the required notebooks into Databricks.
3. Replace the WORKSPACE_NOTEBOOK_ROOT placeholder.
4. Create the Databricks Job.
5. Configure the execution identity.
6. Grant the ADF Managed Identity Job permissions.
7. Update the Job ID in the ADF activity.
8. Configure environment-specific linked services.
9. Validate and publish the ADF configuration.
10. Execute the full historical load.

Automated infrastructure deployment is outside the
current MVP scope.

## 14. Cost Management

The project uses manual pipeline execution rather than
a recurring production schedule.

Cost management decisions include:

- Serverless compute instead of persistent clusters.
- No continuously running ingestion services.
- Selected season refresh to reduce ingestion work.
- Limited automatic retries.
- Sequential Databricks Job execution.
- Azure budget monitoring.

Actual execution costs depend on Azure pricing,
Databricks usage and resource configuration.

## 15. Limitations

The current implementation intentionally prioritizes
simplicity and reproducibility.

Known limitations:

- Historical data scope is limited to 2021-2025.
- Selected season refresh is not incremental
  transformation processing.
- Bronze ingestion is sequential.
- Silver and Gold use full-refresh processing.
- Cross-table transactional rollback is not implemented.
- Concurrent ADF pipeline executions have not been tested.
- The original negative end-to-end test covers invalid parameters. H03 SQL
  failure tests were isolated; no destructive production negative run was performed.
- At the time of these historical runs, SQL validation did not always fail
  execution. H03 adds assertions and owner-reported cloud failure propagation
  evidence, with the limitations described in the H03 follow-up above.
- Validation counts are specific to the tested dataset.
- Job template redeployment has not been tested.
- Automated CI/CD deployment is not implemented.
- Performance measurements are based on individual runs.

## 16. Test Summary

| Test scenario | Result |
|---|---|
| Full historical load | PASS |
| Selected season refresh | PASS |
| Invalid parameter rejection | PASS |
| Record count validation | PASS |
| Business key uniqueness | PASS |
| Delta content consistency | PASS |
| Bronze storage validation | PASS |
| Analytics views validation | PASS |
| Points reconciliation | PASS |

All nine documented test scenarios passed.

## 17. Subsequent MVP Development

The end-to-end orchestration provided the foundation
for the remaining MVP features.

Subsequent development introduced:

- Automated data quality tests.
- Reusable transformation logic.
- GitHub Actions continuous integration.
- Interactive Streamlit dashboard.
- Bilingual portfolio documentation.

See the [Project Roadmap](roadmap.md) for future
development beyond the MVP.
