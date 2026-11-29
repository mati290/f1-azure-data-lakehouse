"""Execute production SQL assertions against isolated, synthetic local views."""

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
import re

import pytest
from pyspark.errors import AnalysisException, SparkRuntimeException
from pyspark.sql import DataFrame, Row, SparkSession, functions as F


ROOT = Path(__file__).resolve().parents[1]
SQL_SOURCE = (ROOT / "sql/04_sql_business_analytics.sql").read_text(encoding="utf-8")
EXPECTED_RULES = (
    "COORDINATES", "BASE_RECONCILIATION", "BASE_KEYS", "HISTORY_RECONCILIATION",
    "HISTORY_RANKS", "CIRCUIT_RECONCILIATION", "CIRCUIT_METRICS", "CIRCUIT_KEYS",
    "POSITIONS_RECONCILIATION", "POSITIONS_METRICS", "POSITIONS_KEYS",
    "SEASON_RECONCILIATION", "SEASON_METRICS", "SEASON_KEYS",
    "CONSTRUCTOR_RECONCILIATION", "CONSTRUCTOR_METRICS", "CONSTRUCTOR_KEYS",
)
EXPECTED_VIEWS = (
    "vw_race_results", "vw_driver_circuit_history", "vw_driver_circuit_performance",
    "vw_driver_positions_gained", "vw_driver_season_performance",
    "vw_constructor_circuit_performance",
)
# Recognize literals before comments so SQL-looking text inside strings is ignored.
SQL_NON_CODE = re.compile(
    r"'(?:\\.|''|[^'\\])*'|\"(?:\\.|\"\"|[^\"\\])*\"|`(?:``|[^`])*`|--[^\n]*|/\*.*?\*/",
    re.S,
)


def sql_code_and_comments(source: str) -> tuple[str, list[tuple[int, int, str]]]:
    """Mask literals/comments without shifting offsets; retain genuine line comments."""
    comments = [
        (m.start(), m.end(), m.group()) for m in SQL_NON_CODE.finditer(source)
        if m.group().startswith("--")
    ]
    code = SQL_NON_CODE.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), source)
    return code, comments


def extract_production_sql(source: str) -> tuple[dict[str, str], dict[str, str]]:
    """Require a one-to-one match between executable assertions and known markers."""
    _, comments = sql_code_and_comments(source)
    boundaries = [(start, end) for start, end, text in comments
                  if text.strip() == "-- COMMAND ----------"]
    cells = []
    previous = 0
    for start, end in boundaries:
        cells.append(source[previous:start])
        previous = end
    cells.append(source[previous:])
    assertions: dict[str, str] = {}
    views: dict[str, str] = {}
    for cell in cells:
        code, comments = sql_code_and_comments(cell)
        markers = [text for _, _, text in comments if text.startswith("-- H03 assertion")]
        calls = re.findall(r"\bassert_true\s*\(", code, re.I)
        if markers or calls:
            if len(markers) != 1 or len(calls) != 1:
                raise ValueError("Each assertion cell requires exactly one marker and assert_true call")
            marker = re.fullmatch(r"-- H03 assertion: DQ_SQL_(\w+)\s*", markers[0])
            if marker is None or marker[1] not in EXPECTED_RULES:
                raise ValueError("Unexpected assertion marker")
            rule = marker[1]
            if rule in assertions:
                raise ValueError("Duplicate assertion identifier: " + rule)
            assertions[rule] = cell
        definitions = re.findall(r"\bCREATE\s+OR\s+REPLACE\s+VIEW\s+([\w.]+)", code, re.I)
        if definitions:
            if len(definitions) != 1:
                raise ValueError("Expected one view definition per cell")
            qualified = definitions[0]
            name = qualified.removeprefix("f1_lakehouse.analytics.")
            if qualified != "f1_lakehouse.analytics." + name or name not in EXPECTED_VIEWS:
                raise ValueError("Unexpected analytics view: " + qualified)
            if name in views:
                raise ValueError("Duplicate analytics view: " + name)
            views[name] = cell
    if set(assertions) != set(EXPECTED_RULES) or len(assertions) != 17:
        raise ValueError("Missing expected production assertion cells")
    if set(views) != set(EXPECTED_VIEWS) or len(views) != 6:
        raise ValueError("Missing expected analytics view definitions")
    return assertions, views


ASSERTIONS, VIEW_DEFINITIONS = extract_production_sql(SQL_SOURCE)


def local_sql(sql: str) -> str:
    """Redirect only catalog-qualified relations; retain production expressions."""
    return re.sub(r"f1_lakehouse\.(?:gold|analytics)\.(\w+)", r"h03_\1", sql)


def create_analytics_views(session: SparkSession) -> None:
    """Re-evaluate all six actual production definitions against the current fact."""
    created = []
    for name in EXPECTED_VIEWS:
        session.sql(local_sql(VIEW_DEFINITIONS[name]).replace(
            "CREATE OR REPLACE VIEW", "CREATE OR REPLACE TEMP VIEW"
        )).collect()
        created.append(name)
        assert session.catalog.tableExists("h03_" + name)
    assert tuple(created) == EXPECTED_VIEWS


def register_sources(session: SparkSession, base: DataFrame) -> None:
    """Build internally consistent synthetic facts and four dimensions."""
    base.createOrReplaceTempView("h03_fact_race_results")
    for name, columns in {
        "dim_drivers": ["driver_id", "driver_code", "full_name", "nationality"],
        "dim_constructors": ["constructor_id", "constructor_name", "nationality"],
        "dim_circuits": ["circuit_id", "circuit_name", "city", "country", "latitude", "longitude"],
        "dim_races": ["race_id", "season", "round", "race_name", "race_date", "race_time"],
    }.items():
        base.select(*columns).distinct().createOrReplaceTempView("h03_" + name)
    create_analytics_views(session)


@pytest.fixture
def sql_session(spark: SparkSession) -> Iterator[SparkSession]:
    """Keep the original two-row fixture for stable, independently expected payloads."""
    session = spark.newSession()
    base = session.sql("""
        SELECT race_id, season, 1 AS round, 'Test GP' AS race_name,
            make_date(season, 3, 1) AS race_date, '12:00:00Z' AS race_time,
            'driver' AS driver_id, 'DRV' AS driver_code, 'Driver' AS full_name,
            'Test' AS nationality, 1 AS driver_number,
            'team' AS constructor_id, 'Team' AS constructor_name,
            'circuit' AS circuit_id, 'Circuit' AS circuit_name,
            'City' AS city, 'Country' AS country,
            CAST(45 AS DOUBLE) AS latitude, CAST(90 AS DOUBLE) AS longitude,
            2 AS grid_position, 1 AS position, '1' AS position_text,
            1 AS finish_position, 1 AS positions_gained,
            CAST(12.5 AS DECIMAL(6, 2)) AS points, 1 AS laps_completed,
            'Finished' AS status, CAST(NULL AS BIGINT) AS race_time_ms,
            CAST(NULL AS INT) AS fastest_lap_rank,
            CAST(NULL AS INT) AS fastest_lap_number,
            CAST(NULL AS STRING) AS fastest_lap_time,
            true AS is_classified, true AS is_win, true AS is_podium,
            false AS is_dnf, false AS is_dns, false AS is_dsq
        FROM VALUES ('2024_01', 2024), ('2025_01', 2025) AS v(race_id, season)
    """)
    register_sources(session, base)
    yield session
    # newSession shares SparkContext: stop only the parent fixture, not this one.
    for name in ("fact_race_results", "dim_drivers", "dim_constructors", "dim_circuits",
                 "dim_races", *EXPECTED_VIEWS):
        session.catalog.dropTempView("h03_" + name)


@pytest.fixture
def representative_session(sql_session: SparkSession) -> SparkSession:
    """Include DNS, unclassified and classified retirements, DSQ, pit starts and gaps."""
    base = sql_session.sql("""
        SELECT concat(CAST(season AS STRING), '_', lpad(CAST(round AS STRING), 2, '0')) AS race_id,
            season, round, 'Test GP' AS race_name, make_date(season, 3, round) AS race_date,
            '12:00:00Z' AS race_time, driver_id, driver_id AS driver_code,
            driver_id AS full_name, 'Test' AS nationality, 1 AS driver_number,
            constructor_id, constructor_id AS constructor_name,
            circuit_id, circuit_id AS circuit_name, 'City' AS city, 'Country' AS country,
            CAST(NULL AS DOUBLE) AS latitude, CAST(90 AS DOUBLE) AS longitude,
            grid_position, coalesce(finish_position, 20) AS position,
            CASE WHEN finish_position IS NOT NULL THEN CAST(finish_position AS STRING)
                 WHEN status = 'Did not start' THEN 'W'
                 WHEN status = 'Disqualified' THEN 'D' ELSE 'R' END AS position_text,
            finish_position,
            CASE WHEN grid_position > 0 AND finish_position IS NOT NULL
                 THEN grid_position - finish_position END AS positions_gained,
            CAST(points AS DECIMAL(6,2)) AS points,
            CASE WHEN status = 'Did not start' THEN 0 ELSE 1 END AS laps_completed,
            status, CAST(NULL AS BIGINT) AS race_time_ms,
            CAST(NULL AS INT) AS fastest_lap_rank, CAST(NULL AS INT) AS fastest_lap_number,
            CAST(NULL AS STRING) AS fastest_lap_time,
            finish_position IS NOT NULL AS is_classified,
            coalesce(finish_position = 1, false) AS is_win,
            coalesce(finish_position <= 3, false) AS is_podium,
            status = 'Engine' AS is_dnf, status = 'Did not start' AS is_dns,
            status = 'Disqualified' AS is_dsq
        FROM VALUES
            (2024, 1, 'driver', 'team', 'circuit', 2, 1, 25.0, 'Finished'),
            (2025, 1, 'driver', 'team', 'circuit', 2, 1, 25.0, 'Finished'),
            (2022, 1, 'gap_driver', 'team', 'circuit', 6, 4, 12.0, 'Finished'),
            (2024, 1, 'gap_driver', 'team', 'circuit', 4, 3, 15.0, 'Finished'),
            (2024, 2, 'dns_driver', 'dns_team', 'no_start', 0, NULL, 0.0, 'Did not start'),
            (2024, 3, 'dnf_driver', 'retired_team', 'unclassified', 10, NULL, 0.0, 'Engine'),
            (2024, 4, 'dsq_driver', 'retired_team', 'unclassified', 5, NULL, 0.0, 'Disqualified'),
            (2025, 2, 'driver', 'team', 'circuit', 5, 10, 1.0, 'Engine'),
            (2025, 3, 'pit_driver', 'team', 'circuit', 0, 8, 4.0, 'Finished')
        AS v(season, round, driver_id, constructor_id, circuit_id,
             grid_position, finish_position, points, status)
    """)
    register_sources(sql_session, base)
    return sql_session


def execute_rule(session: SparkSession, rule: str) -> list[Row]:
    """Collect every output column so Spark cannot prune assertion evaluation."""
    return session.sql(local_sql(ASSERTIONS[rule])).collect()


def verify_assertion_error(error: BaseException, rule: str, payload: str) -> None:
    """Reject plan/analysis errors and unrelated runtime errors, even with a rule ID."""
    assert isinstance(error, SparkRuntimeException), "Expected SparkRuntimeException"
    assert error.getCondition() == "USER_RAISED_EXCEPTION"
    assert error.getSqlState() == "P0001"
    assert error.getMessageParameters() == {"errorMessage": f"DQ_SQL_{rule}: {payload}"}


@contextmanager
def assertion_failure(rule: str, payload: str) -> Iterator[None]:
    """Require the native exception type before checking structured assertion data."""
    with pytest.raises(SparkRuntimeException) as captured:
        yield
    verify_assertion_error(captured.value, rule, payload)


def test_all_production_assertions_pass(representative_session: SparkSession) -> None:
    for rule in EXPECTED_RULES:
        rows = execute_rule(representative_session, rule)
        assert len(rows) == 1
        assert rows[0]["validation_assertion"] is None
    assert "ELSE 'FAILED'" not in SQL_SOURCE


def test_optional_f1_metrics_and_season_gaps(representative_session: SparkSession) -> None:
    session = representative_session
    circuit = session.table('h03_vw_driver_circuit_performance').filter("driver_id = 'dns_driver'").first()
    assert circuit.race_starts == 0
    for column in ('avg_points_per_start', 'avg_finish_position', 'best_finish_position',
                   'win_rate_pct', 'podium_rate_pct'):
        assert circuit[column] is None
    unclassified = session.table('h03_vw_driver_circuit_performance').filter("driver_id = 'dnf_driver'").first()
    assert unclassified.race_starts == 1 and unclassified.classified_results == 0
    assert unclassified.avg_finish_position is None
    positions = session.table('h03_vw_driver_positions_gained').filter("driver_id = 'pit_driver'").first()
    assert positions.valid_results == 0 and positions.excluded_results == 1
    for column in ('avg_grid_position', 'avg_finish_position', 'avg_positions_gained',
                   'total_positions_gained', 'positions_gained_rate_pct'):
        assert positions[column] is None
    gap = session.table('h03_vw_driver_season_performance').filter("driver_id = 'gap_driver' AND season = 2024").first()
    assert gap.previous_season == 2022
    assert gap.points_yoy_change is None
    assert gap.avg_points_yoy_change is None
    assert gap.points_yoy_change_pct is None
    constructor = session.table('h03_vw_constructor_circuit_performance').filter("constructor_id = 'dns_team'").first()
    assert constructor.race_starts == 0 and constructor.classified_results == 0
    assert constructor.avg_finish_position is None
    assert constructor.win_rate_pct is None and constructor.podium_race_rate_pct is None
    retired = session.table('h03_vw_race_results').filter("driver_id = 'driver' AND round = 2").first()
    assert retired.is_classified and retired.is_dnf
    assert retired.finish_position == 10 and retired.positions_gained == -5
    assert execute_rule(session, 'COORDINATES')[0].missing_coordinates == 3


NEGATIVE_CASES = [
    ('BASE_RECONCILIATION', 'vw_race_results', None,
     'g.total_records=2, v.total_records=1, g.total_points=25.00, v.total_points=12.50'),
    ('BASE_KEYS', 'vw_race_results', 'duplicate', 'violations=2'),
    ('HISTORY_RECONCILIATION', 'vw_driver_circuit_history', None, 'b.total_records=2, h.total_records=1'),
    ('HISTORY_RANKS', 'vw_driver_circuit_history', 'recency_rank', 'violations=1'),
    ('CIRCUIT_RECONCILIATION', 'vw_driver_circuit_performance', 'total_points',
     'b.total_records=2, c.total_records=2, b.total_points=25.00, c.total_points=35.00'),
    ('CIRCUIT_METRICS', 'vw_driver_circuit_performance', 'race_starts', 'violations=1'),
    ('CIRCUIT_KEYS', 'vw_driver_circuit_performance', 'duplicate', 'violations=1'),
    ('POSITIONS_RECONCILIATION', 'vw_driver_positions_gained', 'total_positions_gained',
     'b.total_records=2, d.total_records=2, b.valid_results=2, d.valid_results=2, '
     'b.total_positions_gained=2, d.total_positions_gained=12'),
    ('POSITIONS_METRICS', 'vw_driver_positions_gained', 'valid_results', 'violations=1'),
    ('POSITIONS_KEYS', 'vw_driver_positions_gained', 'duplicate', 'violations=1'),
    ('SEASON_RECONCILIATION', 'vw_driver_season_performance', 'total_points',
     'b.total_records=2, s.total_records=2, b.total_points=25.00, s.total_points=45.00'),
    ('SEASON_METRICS', 'vw_driver_season_performance', 'season', 'violations=2'),
    ('SEASON_KEYS', 'vw_driver_season_performance', 'duplicate', 'violations=2'),
    ('CONSTRUCTOR_RECONCILIATION', 'vw_constructor_circuit_performance', 'total_points',
     'b.total_records=2, c.total_records=2, b.total_points=25.00, c.total_points=35.00'),
    ('CONSTRUCTOR_METRICS', 'vw_constructor_circuit_performance', 'race_starts', 'violations=1'),
    ('CONSTRUCTOR_KEYS', 'vw_constructor_circuit_performance', 'duplicate', 'violations=1'),
]


@pytest.mark.parametrize('rule,view,column,payload', NEGATIVE_CASES, ids=[c[0] for c in NEGATIVE_CASES])
def test_each_mandatory_rule_raises(
    sql_session: SparkSession, rule: str, view: str, column: str | None, payload: str,
) -> None:
    name = 'h03_' + view
    original = sql_session.table(name)
    if column is None:
        invalid = original.filter('season = 2025')
    elif column == 'duplicate':
        invalid = original.unionAll(original)
    elif column == 'recency_rank':
        invalid = original.withColumn(column, F.lit(1))
    else:
        invalid = original.withColumn(column, F.col(column) + 10)
    invalid.createOrReplaceTempView(name)
    with assertion_failure(rule, payload):
        execute_rule(sql_session, rule)


@pytest.mark.parametrize('points', [None, 'empty'])
def test_unknown_reconciliation_condition_raises(sql_session: SparkSession, points: str | None) -> None:
    source = sql_session.table('h03_vw_race_results')
    if points is None:
        source = source.withColumn('points', F.lit(None).cast('decimal(6,2)'))
        payload = 'g.total_records=2, v.total_records=2, g.total_points=25.00, v.total_points=NULL'
    else:
        source = source.limit(0)
        sql_session.table('h03_fact_race_results').limit(0).createOrReplaceTempView('h03_fact_race_results')
        payload = 'g.total_records=0, v.total_records=0, g.total_points=NULL, v.total_points=NULL'
    source.createOrReplaceTempView('h03_vw_race_results')
    with assertion_failure('BASE_RECONCILIATION', payload):
        execute_rule(sql_session, 'BASE_RECONCILIATION')


COORDINATES = [
    (None, 0.0, True), (0.0, None, True), (None, None, True),
    (-90.0, -180.0, True), (-90.0, 180.0, True),
    (90.0, -180.0, True), (90.0, 180.0, True), (0.0, 0.0, True),
    (-90.01, 0.0, False), (90.01, 0.0, False),
    (0.0, -180.01, False), (0.0, 180.01, False),
    (None, 181.0, False), (91.0, None, False),
    (float('nan'), 0.0, False), (0.0, float('nan'), False),
    (float('inf'), 0.0, False), (float('-inf'), 0.0, False),
    (0.0, float('inf'), False), (0.0, float('-inf'), False),
]


@pytest.mark.parametrize('latitude,longitude,valid', COORDINATES)
def test_coordinate_policy(
    sql_session: SparkSession, latitude: float | None, longitude: float | None, valid: bool,
) -> None:
    sql_session.createDataFrame([(latitude, longitude)], 'latitude DOUBLE, longitude DOUBLE').createOrReplaceTempView('h03_dim_circuits')
    if valid:
        result = execute_rule(sql_session, 'COORDINATES')[0]
        assert result.invalid_coordinates == 0
        assert result.missing_coordinates == int(latitude is None or longitude is None)
        assert result.validation_assertion is None
    else:
        with assertion_failure('COORDINATES', 'violations=1'):
            execute_rule(sql_session, 'COORDINATES')


def test_multiple_invalid_coordinates_are_counted(sql_session: SparkSession) -> None:
    sql_session.createDataFrame(
        [(91.0, 181.0), (None, -181.0), (0.0, 0.0), (None, None)],
        'latitude DOUBLE, longitude DOUBLE',
    ).createOrReplaceTempView('h03_dim_circuits')
    with assertion_failure('COORDINATES', 'violations=2'):
        execute_rule(sql_session, 'COORDINATES')


def test_empty_coordinate_input_passes(sql_session: SparkSession) -> None:
    sql_session.createDataFrame([], 'latitude DOUBLE, longitude DOUBLE').createOrReplaceTempView('h03_dim_circuits')
    assert execute_rule(sql_session, 'COORDINATES')[0].invalid_coordinates == 0


def test_analysis_exception_with_rule_in_plan_is_rejected(sql_session: SparkSession) -> None:
    with pytest.raises(AnalysisException) as captured:
        sql_session.sql("SELECT assert_true(missing_column = 0, 'DQ_SQL_BASE_KEYS: violations=2') FROM VALUES (1) AS t(x)").collect()
    assert 'DQ_SQL_BASE_KEYS' in str(captured.value)
    with pytest.raises(AssertionError, match='Expected SparkRuntimeException'):
        verify_assertion_error(captured.value, 'BASE_KEYS', 'violations=2')


@pytest.mark.parametrize('mismatch', ['condition', 'rule', 'count'])
def test_unrelated_runtime_condition_or_payload_is_rejected(
    sql_session: SparkSession, mismatch: str,
) -> None:
    if mismatch == 'condition':
        error = SparkRuntimeException(message='unrelated runtime failure with DQ_SQL_COORDINATES')
    else:
        sql_session.sql("SELECT CAST(91 AS DOUBLE) AS latitude, CAST(0 AS DOUBLE) AS longitude").createOrReplaceTempView('h03_dim_circuits')
        with pytest.raises(SparkRuntimeException) as captured:
            execute_rule(sql_session, 'COORDINATES')
        error = captured.value
    rule = 'BASE_KEYS' if mismatch == 'rule' else 'COORDINATES'
    payload = 'violations=9' if mismatch == 'count' else 'violations=1'
    with pytest.raises(AssertionError):
        verify_assertion_error(error, rule, payload)


def test_orphan_foreign_key_is_detected_by_production_join(sql_session: SparkSession) -> None:
    fact = sql_session.table('h03_fact_race_results').withColumn(
        'constructor_id', F.when(F.col('season') == 2025, F.lit('orphan_team')).otherwise(F.col('constructor_id'))
    )
    fact.createOrReplaceTempView('h03_fact_race_results')
    create_analytics_views(sql_session)
    assert fact.count() == 2
    joined = sql_session.table('h03_vw_race_results').collect()
    assert len(joined) == 1 and joined[0].season == 2024
    assert joined[0].points == Decimal('12.50')
    with assertion_failure('BASE_RECONCILIATION',
                           'g.total_records=2, v.total_records=1, g.total_points=25.00, v.total_points=12.50'):
        execute_rule(sql_session, 'BASE_RECONCILIATION')


EMPTY_RECONCILIATIONS = [
    ('CIRCUIT_RECONCILIATION', 'b.total_records=0, c.total_records=NULL, b.total_points=NULL, c.total_points=NULL'),
    ('POSITIONS_RECONCILIATION', 'b.total_records=0, d.total_records=NULL, b.valid_results=0, d.valid_results=NULL, b.total_positions_gained=NULL, d.total_positions_gained=NULL'),
    ('SEASON_RECONCILIATION', 'b.total_records=0, s.total_records=NULL, b.total_points=NULL, s.total_points=NULL'),
    ('CONSTRUCTOR_RECONCILIATION', 'b.total_records=0, c.total_records=NULL, b.total_points=NULL, c.total_points=NULL'),
]


@pytest.mark.parametrize('rule,payload', EMPTY_RECONCILIATIONS, ids=[c[0] for c in EMPTY_RECONCILIATIONS])
def test_empty_aggregate_reconciliations_fail(sql_session: SparkSession, rule: str, payload: str) -> None:
    sql_session.table('h03_fact_race_results').limit(0).createOrReplaceTempView('h03_fact_race_results')
    create_analytics_views(sql_session)
    with assertion_failure(rule, payload):
        execute_rule(sql_session, rule)


ADDITIONAL_METRICS = [
    ('POSITIONS_METRICS', 'vw_driver_positions_gained', 'avg_positions_gained', 1.03, 1),
    ('SEASON_METRICS', 'vw_driver_season_performance', 'points_yoy_change', 1.0, 2),
    ('CIRCUIT_METRICS', 'vw_driver_circuit_performance', 'win_rate_pct', 100.01, 1),
    ('CIRCUIT_METRICS', 'vw_driver_circuit_performance', 'valid_finish_results', 0, 1),
    ('CONSTRUCTOR_METRICS', 'vw_constructor_circuit_performance', 'races_with_podium', 0, 1),
    ('SEASON_METRICS', 'vw_driver_season_performance', 'total_points', -1.0, 2),
]


@pytest.mark.parametrize('rule,view,column,value,count', ADDITIONAL_METRICS)
def test_additional_metric_violations(
    sql_session: SparkSession, rule: str, view: str, column: str, value: float, count: int,
) -> None:
    name = 'h03_' + view
    sql_session.table(name).withColumn(column, F.lit(value)).createOrReplaceTempView(name)
    with assertion_failure(rule, f'violations={count}'):
        execute_rule(sql_session, rule)


def test_existing_all_unclassified_positions_sum_rejection(representative_session: SparkSession) -> None:
    session = representative_session
    session.table('h03_fact_race_results').filter('NOT is_classified').createOrReplaceTempView('h03_fact_race_results')
    create_analytics_views(session)
    # Legitimate input can have no usable positions. Preserve and report the old rule.
    with assertion_failure('POSITIONS_RECONCILIATION',
                           'b.total_records=3, d.total_records=3, b.valid_results=0, d.valid_results=0, b.total_positions_gained=NULL, d.total_positions_gained=NULL'):
        execute_rule(session, 'POSITIONS_RECONCILIATION')


@pytest.mark.parametrize('mutation', [
    'missing_marker', 'missing_assertion_cell', 'duplicate_marker', 'unexpected_marker',
    'marker_without_call', 'multiple_markers', 'unmarked_call', 'unexpected_view',
    'missing_view', 'duplicate_view',
])
def test_extraction_rejects_broken_assumptions(mutation: str) -> None:
    source = SQL_SOURCE
    marker = '-- H03 assertion: DQ_SQL_COORDINATES'
    if mutation == 'missing_marker':
        source = source.replace(marker, '')
    elif mutation == 'missing_assertion_cell':
        source = source.replace(ASSERTIONS['COORDINATES'], '')
    elif mutation == 'duplicate_marker':
        source = source.replace('-- H03 assertion: DQ_SQL_BASE_KEYS', marker)
    elif mutation == 'unexpected_marker':
        source = source.replace(marker, '-- H03 assertion: DQ_SQL_UNEXPECTED')
    elif mutation == 'marker_without_call':
        source = source.replace('assert_true(', 'not_an_assertion(', 1)
    elif mutation == 'multiple_markers':
        source = source.replace(marker, marker + '\n-- H03 assertion: DQ_SQL_BASE_KEYS')
    elif mutation == 'unmarked_call':
        source += '\n-- COMMAND ----------\nSELECT assert_true(false);'
    elif mutation == 'unexpected_view':
        source = source.replace('f1_lakehouse.analytics.vw_race_results', 'f1_lakehouse.analytics.vw_unexpected', 1)
    elif mutation == 'missing_view':
        source = source.replace(VIEW_DEFINITIONS['vw_race_results'], '')
    else:
        source += '\n-- COMMAND ----------\n' + VIEW_DEFINITIONS['vw_race_results']
    with pytest.raises(ValueError):
        extract_production_sql(source)


def test_extraction_ignores_comments_and_sql_literals() -> None:
    decoys = """
-- COMMAND ----------
SELECT 'assert_true(false); -- H03 assertion: DQ_SQL_DECOY' AS example,
       'it''s a literal with -- COMMAND ----------' AS escaped;
-- assert_true(false)
/* assert_true(false); -- H03 assertion: DQ_SQL_DECOY */
"""
    assertions, views = extract_production_sql(SQL_SOURCE + decoys)
    assert assertions == ASSERTIONS and views == VIEW_DEFINITIONS
