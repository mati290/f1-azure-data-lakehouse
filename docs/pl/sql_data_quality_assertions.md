# H03 — asercje jakości danych SQL

[English](../sql_data_quality_assertions.md) | [Polski](sql_data_quality_assertions.md)

## Zakres i potwierdzone przyczyny

Baza analizy: `de0e9525042f62512b7580add2e2bb64b45eb598`, Issue #37.
Jedyny plik SQL, [04_sql_business_analytics.sql](../../sql/04_sql_business_analytics.sql),
jest eksportem notebooka Databricks. Jego 16 kontroli zwracało `PASSED` lub
`FAILED`. Sam tekst `FAILED` nie jest wyjątkiem: zapytanie nadal kończy się
sukcesem. Żadna z tych kontroli nie wymuszała błędu wykonania dla naruszenia danych.

Sprawdzenie współrzędnych znajduje się w PySpark, w
[03_silver_to_gold.py](../../notebooks/03_silver_to_gold.py), wiersze 384–398
w bazie zadania. `NOT BETWEEN` dla NULL daje UNKNOWN, a filtr zachowuje tylko
TRUE. Silver rzutuje współrzędne na DOUBLE, ale nie wymaga tych pól.
Właściciel zdecydował: **NULL jest dozwolony; zakres sprawdzamy dla podanych
wartości**. Pomijanie NULL nie jest więc potwierdzonym błędem reguły biznesowej.
Notebook Gold pozostaje bez zmian. Nowa asercja SQL jawnie opisuje tę politykę
i pokazuje liczbę rekordów z brakującymi współrzędnymi.

Potwierdzona polityka właściciela: latitude i longitude są opcjonalne. Braki
liczymy, ale nie zastępujemy ich zerami ani wymyślonymi współrzędnymi. Przyszła
mapa torów może wykluczać tory bez kompletnych poprawnych współrzędnych.
Przyszłe zadanie: ujednolicić niejawny filtr NULL w Gold z jawnym kontraktem SQL
i dodać tam raportowanie braków. Gold filtruje nieprawidłowe podane wartości,
ale nie opisuje i nie raportuje brakujących współrzędnych wprost. Ta niespójność
pozostaje poza korektą H03; notebook 03 nie jest zmieniany.

H03 nie zmienia klasyfikacji F1, punktów, kluczy, deduplikacji, sezonów,
paginacji, zależności, zabezpieczeń CI ani dashboardu.

<a id="walidacja-chmurowa-wlasciciela"></a>

## Zakończona ręczna walidacja chmurowa — relacja właściciela

Właściciel repozytorium przekazał poniższe zakończone wyniki H03, zapisane tutaj
30 listopada 2026. Są to ręczne wyniki zgłoszone przez właściciela, a nie operacje
chmurowe ani niezależna weryfikacja Azure wykonana przez agenta. Nie podano dat
wykonania poszczególnych run. Nowe dowody H03 opisano tekstem, tabelami i treścią
błędu; dotychczasowe obrazy, odnośniki i diagramy pozostają bez zmian.
Nie dodano nowych zrzutów ekranu.

Implementacja, korekty niezależnego przeglądu F-H03-01–F-H03-06 i ręczna
walidacja chmurowa są ukończone. Integracja repozytorium i GitHub CI końcowego
Pull Request pozostają do wykonania. Nie oznacza to zamknięcia Issue #37 ani
scalenia PR. Lokalne pokrycie to 57 pierwotnych testów i 69 regresji SQL,
łącznie 126. Nowy lokalny przebieg opisano oddzielnie od chmury i dawnych testów.

### Środowisko, kopie i wdrożenie

Właściciel potwierdził istnienie zasobów Azure, kontenerów Bronze/Silver/Gold,
obiektów Unity Catalog, produkcyjnego Job Databricks, pipeline'ów ADF
i Linked Services. Przekazany wynik chmurowego `version()` to:

```text
4.2.0 0000000000000000000000000000000000000000
```

Chmurowe `assert_true()` wykonano poprawnie. Lokalny PySpark ma wersję 4.3.0,
więc lokalny i chmurowy Spark różnią się. Ten napis nie potwierdza dokładnego
wydania Databricks Runtime ani wersji środowiska. Nie ustalono niezależnie pełnej
zgodności środowiska tymczasowego i produkcyjnego Job.

Właściciel zachował następujące lokalne kopie poza repozytorium:

- `04_sql_business_analytics_before_H03.sql`
- `job_f1_lakehouse_before_H03.json`
- `adf_f1_dev_before_H03.zip`
- `analytics_views_before_H03.sql`
- `delta_versions_before_H03.csv`

Zapisane numery wersji Delta są odniesieniami do odzyskiwania, a nie fizycznymi
kopiami danych historycznych. Odzyskanie nadal zależy od dostępności zachowanych
danych i historii. Nie publikujemy treści kopii, prywatnych ścieżek, adresów
workspace ani surowych identyfikatorów run. Nowy SQL zaimportowano ręcznie pod
istniejącą produkcyjną ścieżkę notebooka. Oryginał zachowano jako
`04_sql_business_analytics_before_H03`. Konfiguracji produkcyjnego Job nie
zmieniano celowo.

### Dodatnia walidacja produkcyjna samego SQL

Właściciel wykonał zaktualizowany notebook SQL na istniejących danych.
Wszystkie komórki, w tym ostatnia, zakończyły się poprawnie. Wszystkie 17 asercji
przeszło i utworzono sześć widoków analitycznych. Nie zgłoszono błędów SQL.
Liczby rekordów pozostały bez zmian, a suma punktów wynosiła nadal 11540.50.
Podczas tego wdrożenia samego SQL wersje wszystkich sześciu tabel Delta
Silver/Gold nie zmieniły się. Czasu notebooka nie zapisano. To inna próba niż
późniejszy przebieg end-to-end, który celowo wykonywał zapisy danych.

### Izolowane kontrole natywnego SQL i konektora ADF

Natywna próba używała tymczasowego notebooka SQL i Job z jednym zadaniem:
syntetyczny TEMP VIEW, rzeczywista asercja współrzędnych ze zmienioną wyłącznie
relacją źródłową, a następnie komórka sentinel SQL.

| Kontrola natywnego Job SQL | Dodatnia | Ujemna |
|---|---|---|
| Rekordy syntetyczne | 4 | 2, oba nieprawidłowe; jeden także z brakującą współrzędną |
| Brakujące / nieprawidłowe współrzędne | 1 / 0 | 1 / 2 |
| Asercja | NULL, sukces | Oczekiwany wyjątek SQL w komórce 2; komórka 1 przeszła |
| Sentinel | Wykonany | Niewykonany |
| Task / Job | Succeeded / Succeeded | Failed / Failed |
| Czas | 21 sekund | 23 sekundy |
| Wynik scenariusza | Zaliczone | Zaliczone: wystąpił oczekiwany błąd |

Dokładny zaobserwowany błąd Databricks:

```text
[USER_RAISED_EXCEPTION] DQ_SQL_COORDINATES: violations=2 SQLSTATE: P0001
```

Próba konektora ADF używała Debug w tymczasowym niepublikowanym pipeline
z jedną aktywnością Databricks Job, istniejącym Linked Service i Managed Identity
ADF z uprawnieniem do wykonania tymczasowego Job.

| Kontrola konektora ADF | Dodatnia | Ujemna |
|---|---|---|
| ADF Pipeline / Activity | Succeeded / Succeeded | Failed / Failed |
| Databricks Job / Task | Succeeded / Succeeded | Failed / Failed |
| Brakujące / nieprawidłowe współrzędne | 1 / 0 | 1 / 2 w tym samym syntetycznym przypadku ujemnym |
| Sentinel | Wykonany | Niewykonany |
| Zmierzony czas | Pipeline: 42 sekundy | Wykonanie aktywności: 32 sekundy |
| Wynik scenariusza | Zaliczone | Zaliczone: błąd został przekazany |

Właściciel potwierdził, że Task Run należy do Job Run zwróconego przez ADF,
a powyższy wyjątek Databricks i niewykonany sentinel dotyczą tego samego
wykonania. Nie przekazano pełnego komunikatu ADF Error. Dostępne dowody to
zgłoszone statusy, output aktywności ADF, powiązane identyfikatory Job/Task
i rzeczywisty wyjątek Databricks. Nie potwierdza to wyświetlenia przez ADF
pełnej oryginalnej treści wyjątku SQL. Identyfikatory i adresy pozostają
w lokalnych dowodach właściciela. Obie izolowane próby nie zmieniały danych
produkcyjnych.

### Dodatni produkcyjny przebieg end-to-end

Właściciel ręcznie uruchomił istniejący opublikowany `pl_f1_end_to_end`
z przekazanym wejściem:

```json
[2025]
```

Zażądano pobrania do Bronze tylko sezonu 2025; Silver i Gold przetwarzały cały
istniejący zbiór. Nie było to nowe pobranie wszystkich pięciu sezonów.
Pipeline ADF i wszystkie cztery aktywności ADF zakończyły się sukcesem.
Zadania Databricks `validate_bronze`, `bronze_to_silver`, `silver_to_gold`
i `deploy_analytics` przeszły. Wszystkie 17 asercji przeszło, utworzono sześć
widoków, wykonano ostatnią komórkę SQL i nie zgłoszono błędów wykonania.

| Czas produkcyjny przekazany przez właściciela | Minuty i sekundy |
|---|---|
| Pipeline ADF | 7 min 26 s |
| Job Databricks | 4 min 24 s |
| `deploy_analytics` | 1 min 17 s |

To dodatnia walidacja rzeczywistej ścieżki produkcyjnej. Pojedyncze czasy nie
dowodzą poprawy wydajności. Ten przebieg celowo zapisywał Bronze, Silver i Gold.
Nie przekazano końcowych numerów wersji Delta. Obserwacja niezmienionych wersji
z wdrożenia samego SQL nie dotyczy tego przebiegu end-to-end.

### Końcowa spójność danych i sprzątanie

| Obiekt | Liczba rekordów po przebiegu produkcyjnym |
|---|---:|
| Silver `race_results` | 2278 |
| Gold `fact_race_results` | 2278 |
| Gold `dim_drivers` | 35 |
| Gold `dim_constructors` | 12 |
| Gold `dim_circuits` | 28 |
| Gold `dim_races` | 114 |
| Analytics `vw_race_results` | 2278 |

Suma punktów wynosiła 11540.50, a liczba zduplikowanych kluczy
`(race_id, driver_id)` wynosiła 0. Są to obserwacje zbioru historycznego,
a nie uniwersalne reguły jakości danych. Właściciel zapisał dowody lokalnie,
usunął tymczasowy niepublikowany pipeline ADF, tymczasowy Job i oba tymczasowe
notebooki testowe. Zachował lokalne kopie i poprzedni notebook produkcyjny SQL.
Wszystkie oczekiwane zasoby produkcyjne pozostały. Sprzątanie nie oznacza
usunięcia wszystkich zasobów Azure ani zerowych kosztów dalszego utrzymania.

### Pozostałe ograniczenia i integracja repozytorium

- Przypadki ujemne były izolowane. Nie wykonano destrukcyjnego testu ujemnego
  na rzeczywistym pipeline ani danych produkcyjnych.
- Asercja współrzędnych reprezentowała chmurowy scenariusz błędu. Pozostałe
  reguły mają lokalne regresje ujemne i przeszły dodatnio w produkcji, ale nie
  wymuszano osobno ich błędów w produkcji.
- Dokładna zgodność środowisk Job i pełny ADF Error pozostają lukami dowodowymi
  opisanymi powyżej.
- Publikacja widoków nie jest atomowa; błąd asercji nie cofa wcześniejszych
  definicji widoków ani zatwierdzonych zapisów Delta. Przed odzyskiwaniem trzeba
  sprawdzić stan i w razie potrzeby użyć zapisanych DDL. Rollback opisano,
  ale go nie wykonywano.
- Brakujące współrzędne nadal są dozwolone i raportowane; nieprawidłowe podane
  wartości są odrzucane. Spójność diagnostyki współrzędnych Gold to przyszłe zadanie.
- Ograniczenia pustych agregacji i uzgodnień NULL pozostają bez zmian.
- Końcowa integracja repozytorium i GitHub CI Pull Request nie nastąpiły.
  Ta aktualizacja dokumentacji nie zamyka Issue #37.

Poniżej zachowano procedury wdrażania, dodatniej i ujemnej walidacji oraz
wycofywania do przyszłego ręcznego użycia. Są oddzielone od ukończonego zapisu
historycznego.

<a id="koncowa-weryfikacja-lokalna"></a>

## Końcowa lokalna weryfikacja przed commitem (2026-11-30)

To nowy lokalny przebieg rundy dokumentacyjnej, oddzielony od wyników chmurowych
właściciela i dawnych testów poniżej. Gałąź: `fix/h03-sql-data-quality-3`;
HEAD: `de0e9525042f62512b7580add2e2bb64b45eb598`.
Istniejąca .venv ma Python 3.12.10, PySpark 4.3.0, pandas 2.3.3 i Java 17.0.21.1.

| Wykonane polecenie | Rzeczywisty wynik tej rundy |
|---|---|
| `.\.venv\Scripts\python.exe -B -m pip check` | Brak niespójności zależności |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider --collect-only -q` | 126 zebranych, 2,18 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` | 126 passed, 175,15 s; 0 błędów/pominięć; bez ostrzeżeń pytest |
| `git diff --check` | Poprawnie |
| `git diff --stat` oraz `git status --short` | Przejrzane; zachowano istniejący zakres 12 plików H03 |

Pełny przebieg obejmuje 57 pierwotnych testów i 69 regresji SQL. Wyniki 187,84 s
pełnego zestawu i 129,87 s zestawu SQL w dalszej części pochodzą z poprzedniej
korekty, nie z nowego przebiegu. W tej rundzie dokumentacyjnej nie było potrzeby
osobnego zestawu SQL i nie przypisano mu nowego wyniku. Znane logi startowe
Spark na Windows są czymś innym niż ostrzeżenia pytest.

W tej rundzie edytowano tylko siedem zatwierdzonych dokumentów H03.
Nie zmieniono produkcyjnego SQL, Python, notebooków, testów, zależności, CI ani
infrastruktury. Przed edycją obliczono hashe pozostałych pięciu zmienionych lub
nieśledzonych plików H03. Po aktualizacji ich hashe są identyczne:

| Plik | SHA-256 przed tą rundą dokumentacyjną |
|---|---|
| `CONTRIBUTING.md` | `1cb765ea7a1dc8a159f6c6824a31ef7e1795a38a9ad78e7f09d5b3c9f94b485e` |
| `docs/pl/sql_business_analytics.md` | `2c17aa73feefafafc239f195916f49cbb1ab553b475ab88965cfd4abac8765c0` |
| `docs/sql_business_analytics.md` | `5e6d7507d13dd502316917391396a5a3b60826f15df3cc8e48ff69e3851f442b` |
| `sql/04_sql_business_analytics.sql` | `50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728` |
| `tests/test_sql_assertions.py` | `8583610133a39bac1e141de29d24a71943ea4de6d537b21c8b5d2665d99352f2` |

Hash produkcyjnego SQL nadal wynosi
`50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728`.
Sprawdzono też UTF-8, względne linki/kotwice Markdown, składnię przykładów
Python/JSON i niezmienione komórki przykładów natywnego SQL. AGENTS.md nadal
jest ignorowany. Nie wprowadzono nieoczekiwanych plików ani repozytoryjnych cache
pytest/Ruff/bytecode. Wszystkie 10 istniejących zasobów wizualnych, 54 odnośniki
do obrazów i 23 bloki Mermaid pozostały bez zmian. Nie dodano zrzutów H03.
Agent używał wyłącznie Git do odczytu i lokalnej weryfikacji; nie uzyskiwał
dostępu do Azure, nie czytał zawartości kopii i nie wykonywał operacji GitHub.
Końcowy przegląd właściciela, integracja commit/PR i GitHub CI nadal oczekują.

## Inwentarz reguł obowiązkowych

Wszystkie poniższe kontrole są teraz obowiązkowe przy wykonaniu ich komórki.
Lokalizacje dotyczą pliku SQL powyżej. Stały znacznik
`-- H03 assertion: DQ_SQL_...` pozwala znaleźć regułę także po przesunięciu wierszy.
Wiersz bazowy wskazuje początek dawnej komórki SELECT/CTE.

| Końcówka `DQ_SQL_` | Wiersz bazowy | Obecny znacznik | Reguła |
|---|---:|---:|---|
| COORDINATES | Nowa SQL; Gold 384 | 37 | Podana szerokość [-90,90], długość [-180,180]; bez NaN i nieskończoności |
| BASE_RECONCILIATION | 159 | 192 | Równe liczby wierszy i sumy punktów Gold oraz widoku bazowego |
| BASE_KEYS | 195 | 239 | Brak powtórzonych grup (race_id, driver_id) |
| HISTORY_RECONCILIATION | 365 | 411 | Liczba wierszy historii równa bazie |
| HISTORY_RANKS | 394 | 447 | Dla kierowcy/toru: minimum rankingu 1, maksimum i liczba różnych rang równe liczbie wierszy |
| CIRCUIT_RECONCILIATION | 577 | 632 | Suma wpisów wyścigowych i punktów agregacji torów równa bazie |
| CIRCUIT_METRICS | 616 | 682 | Starty <= wpisy; starty + DNS = wpisy; zwycięstwa <= podia <= starty; klasyfikowane <= starty; prawidłowe finisze = klasyfikowane; wskaźniki [0,100]; średni finisz > 0; punkty >= 0 |
| CIRCUIT_KEYS | 639 | 707 | Brak powtórzonych grup (driver_id, circuit_id) |
| POSITIONS_RECONCILIATION | 791 | 861 | Wpisy, prawidłowe wyniki i suma zyskanych pozycji równe bazie |
| POSITIONS_METRICS | 836 | 921 | Prawidłowe + wykluczone = wpisy; zyskane + stracone + bez zmian = prawidłowe; wskaźnik [0,100]; najlepszy >= najgorszy zysk; bezwzględna różnica średnia pozycja startowa minus średni finisz minus średni zysk <= 0,02 |
| POSITIONS_KEYS | 864 | 951 | Brak powtórzonych grup driver_id |
| SEASON_RECONCILIATION | 1077 | 1166 | Wpisy i punkty sezonów równe bazie |
| SEASON_METRICS | 1116 | 1216 | Sezony 2021–2025; starty + DNS = wpisy; zwycięstwa <= podia <= starty; klasyfikowane <= starty; wskaźniki [0,100]; punkty >= 0; brak YoY bez kolejnego sezonu; dla kolejnego sezonu zmiana punktów odpowiada różnicy, z porównaniem uwzględniającym NULL |
| SEASON_KEYS | 1164 | 1266 | Brak powtórzonych grup (driver_id, season) |
| CONSTRUCTOR_RECONCILIATION | 1366 | 1470 | Wpisy kierowców i punkty konstruktorów równe bazie |
| CONSTRUCTOR_METRICS | 1405 | 1520 | Występy <= wpisy kierowców; starty wyścigowe <= występy i starty kierowców; starty kierowców + DNS = wpisy; klasyfikowane <= starty kierowców; zwycięstwa <= starty wyścigowe i wyścigi z podium; wyścigi z podium <= podia i starty wyścigowe; podia <= starty kierowców; wskaźniki [0,100]; punkty >= 0; średni finisz > 0 |
| CONSTRUCTOR_KEYS | 1445 | 1562 | Brak powtórzonych grup (constructor_id, circuit_id) |

Poprawny wynik: pierwotny warunek uzgodnienia jest TRUE albo liczba naruszeń
wynosi 0. Wcześniej naruszenie zwracało tekst `FAILED`; teraz FALSE lub NULL
warunku asercji powoduje wyjątek z nazwą reguły. Kolumna
`validation_assertion` ma NULL przy sukcesie. Liczniki diagnostyczne pozostają;
komunikat błędu zawiera liczbę naruszeń lub obie porównywane sumy/liczby wierszy.
Licznik duplikatów oznacza grupy kluczy, nie nadmiarowe wiersze.

Polityka NULL dla istniejących 16 reguł pozostaje bez zmian:

- COUNT(*) nie daje NULL. GROUP BY uwzględnia klucze NULL, ale sama unikalność
  nie odrzuca pojedynczego klucza NULL. Kompletność kluczy sprawdzają Silver/Gold.
- SUM może dać NULL dla pustych danych lub samych NULL. Dawne porównanie nie
  dawało wtedy `PASSED`; teraz asercja przerywa wykonanie, także dla NULL = NULL.
  Nie dodano sztucznych zer ani nowych porównań traktujących braki jako zgodność.
- Filtry naruszeń metryk zachowują logikę trójwartościową. Niezdefiniowane średnie
  i wskaźniki pozostają opcjonalnymi NULL, np. wskaźnik dla zera startów.
  H03 nie dodaje nowego kontraktu kompletności każdej kolumny agregacji.
  Wymagane dane wejściowe nadal sprawdza wcześniejszy etap.
- Ranking liczy różne rangi z pominięciem NULL; brak rangi zmniejsza tę liczbę.
  Sezonowa kontrola różnicy punktów YoY już używa porównania uwzględniającego NULL.
- Współrzędne mogą być pojedynczo lub razem NULL. Druga podana współrzędna nadal
  musi być w zakresie. Granice oraz podane zero są poprawne. NaN i obie
  nieskończoności są błędne. Nie zmieniamy źródłowych wartości.
  Pusta tabela współrzędnych ma zero naruszeń; kompletność całego zbioru to
  oddzielna kontrola.

## Diagnostyka i pozostałe notebooki

Informacyjne pozostają: lista tabel Gold i sumy faktów (wiersze 22/26), lista
widoków i schemat (157/161), próbka danych (165), liczniki flag (270), końcowa
lista i liczby wierszy sześciu widoków (1606/1610), próbki Gold/analityki
(1652/1674). Przykłady pytań biznesowych także służą analizie. Nie mają progu
błędu ani nowych historycznych oczekiwań. Przykład SQL nieprawidłowych punktów
w dokumentacji jest diagnostyką, nie osobną wykonywaną kontrolą Job.
Obowiązkowa kontrola punktów istnieje w Silver.

Sprawdzono też implementację, bez lokalnego uruchamiania notebooków chmurowych:

- Bronze 01: paginacja, metadane, sezony, duplikaty i kompletność; końcowy
  Python `assert` wymusza poprawność raportu.
- Silver 02: współdzielone klucze i punkty, wymagane pola, zakresy, logika F1,
  kompletność Bronze, schemat i odczyt zwrotny. Komórka SQL od wiersza bazowego
  767 jest eksploracją, nie asercją.
- Gold 03: liczby wymiarów/faktów, klucze NULL i duplikaty, współrzędne, punkty,
  klucze obce, połączenie gwiazdy, odczyt Delta, rejestracja i ponowne wykonania.
  Kontrole wymuszają asercje Python; część Time Travel służy rozwojowi.
- Notebook 05: historyczne liczby, klucze, Time Travel, pliki, niepuste widoki
  i punkty. Jest ręczny; **szablon Job go nie wykonuje**.
- Notebook 06: ręczny eksport snapshotu, klucze/punkty/sezony i odczyt zwrotny.
  Notebook 00 środowiska także nie jest zadaniem Job.
- [data_quality.py](../../src/data_quality.py): `DataQualityError` dla kluczy
  NULL/duplikatów oraz punktów NULL/ujemnych. Dotychczasowe testy obejmują te
  funkcje i transformacje. H03 dodaje wykonanie rzeczywistego SQL.

## Mechanizm i rzeczywista ścieżka

Wybrano `assert_true(condition, message)`: natywną funkcję zwracającą NULL
przy TRUE i błąd w pozostałych przypadkach. Obsługę opisują
[Apache Spark](https://spark.apache.org/docs/4.3.0/api/sql/misc-functions/#assert_true)
oraz [Azure Databricks](https://learn.microsoft.com/en-us/azure/databricks/sql/language-manual/functions/assert_true).
Alternatywne `raise_error(message)` wymagałoby CASE/IF do sprawdzania warunku.
Skrypty SQL z SIGNAL/handlerami i nowe ograniczenia tabel zwiększałyby wymagania
runtime i złożoność. Nie są potrzebne. Wyjątki nie są tłumione.

Każda asercja jest wykonywanym SELECT z jednym wierszem podsumowania.
Przy wywołaniu z Python trzeba użyć
`spark.sql(actual_assertion_cell).collect()` i odczytać kolumnę asercji.
Utworzenie leniwego DataFrame, widoku albo `.count()` może pozostawić tę
kolumnę bez obliczenia. Dotychczasowe agregacje zostają; jedyny dodatkowy
skan dotyczy współrzędnych. Nie ma osobnej akcji Spark dla każdego rekordu.

Potwierdzono z plików repozytorium:

1. [ADF](../../adf/pipeline/pl_f1_end_to_end.json) sprawdza parametry, czeka na
   zakończenie pobierania Bronze i uruchamia `DatabricksJob` ze środowiskowym
   Job ID. Aktywność ma zero ponowień i limit jednej godziny.
2. [Szablon Job](../../databricks/jobs/job_f1_lakehouse.json) wykonuje kolejno
   `validate_bronze → bronze_to_silver → silver_to_gold → deploy_analytics`;
   zależności używają `ALL_SUCCESS`.
3. `deploy_analytics` wskazuje
   `<WORKSPACE_NOTEBOOK_ROOT>/04_sql_business_analytics`, źródło `WORKSPACE`.
   Plik z repozytorium nie jest automatycznie ładowany przy każdym wykonaniu.
   Właściciel musi zaimportować aktualny SQL dokładnie pod tę ścieżkę.
   Nie trzeba zmieniać JSON Job ani ADF.

Oczekiwany skutek nieobsłużonego błędu: Task Failed → Job Failed → aktywność
ADF Failed → pipeline Failed. W definicji nie ma gałęzi odzyskiwania ukrywającej
ten błąd. Takie oczekiwanie wynikało z konfiguracji i dokumentacji
[zależności zadań](https://learn.microsoft.com/en-us/azure/databricks/jobs/run-if) oraz
[aktywności Job ADF](https://learn.microsoft.com/en-us/azure/data-factory/transform-data-databricks-job).
Właściciel następnie przekazał wyniki udanej ręcznej weryfikacji propagacji
błędu natywnego SQL i ADF, opisane w sekcji relacji właściciela. Agent nie uzyskiwał dostępu
do zasobów chmurowych ani nie sprawdzał samodzielnie wdrożonych ustawień.

### Częściowe opublikowanie analityki i odzyskiwanie

Każde `CREATE OR REPLACE VIEW` wykonuje się przed odpowiednimi asercjami.
Późniejszy błąd może pozostawić część widoków już zastąpionych, podczas gdy
dalsze widoki zachowają poprzednie definicje. Wcześniejsze udane zapisy Delta
pozostają zatwierdzone. Błąd Task lub Job nie przywraca automatycznie DDL
widoków ani wersji Delta. Przed odzyskiwaniem właściciel musi sprawdzić faktyczne
definicje, wykonane komórki/zadania i wersje tabel. W razie potrzeby przywraca
zapisane DDL i ponownie sprawdza połączenia, liczby, klucze oraz punkty.
Procedura kopii i wycofania poniżej dotyczy każdego obiektu osobno.
Atomowe publikowanie i odzyskiwanie pozostają przyszłym zadaniem. Nie dodajemy
staging/swap ani automatycznego destrukcyjnego rollbacku.

## Testy lokalne

[test_sql_assertions.py](../../tests/test_sql_assertions.py) wykonuje rzeczywiste
17 komórek asercji i definicje sześciu widoków. Dostosowuje tylko nazwy relacji
i tworzenie TEMP VIEW. Każda próba używa izolowanej sesji i danych syntetycznych.
Każdy wynik asercji jest pobierany przez collect. Nie ma zapisów do prawdziwych
tabel, połączeń Azure ani wywołań API.

Pierwszy przegląd H03 obejmował 41 przypadków SQL i 98 testów łącznie. Korekta
dodaje 28 przypadków: obecnie zestaw SQL ma 69 testów, a pełny zestaw 126.
Zachowano wszystkie pierwotne przypadki SQL. Ekstrakcja porównuje rzeczywiste
wykonywalne komórki `assert_true` z jednym znanym znacznikiem każdej reguły,
unikalnymi identyfikatorami i pełnym oczekiwanym zestawem 17 reguł.
Literały i komentarze są maskowane; brak, duplikat i nieoczekiwany lub osierocony
znacznik/wywołanie kończą się jawnym błędem. Wyodrębniamy i tworzymy dokładnie
sześć oczekiwanych definicji widoków. Testy błędnej ekstrakcji i pozornego SQL
w komentarzach/literałach chronią te założenia bez nowej zależności parsera.

Reprezentatywne poprawne dane obejmują DNS, nieklasyfikowane DNF i DSQ,
klasyfikowaną awarię, finisze i zyskane pozycje NULL, grid zero, zero startów,
grupę bez klasyfikowanych finiszów i przerwę 2022–2024. Wszystkie 17 asercji
muszą przejść; opcjonalne metryki NULL są sprawdzane wprost.
Test ujemny wymaga `SparkRuntimeException`, warunku
`getCondition() == 'USER_RAISED_EXCEPTION'`, SQLSTATE `P0001` i dokładnego
payloadu `getMessageParameters()['errorMessage']` z regułą i licznikami/sumami.
Rzeczywisty AnalysisException z identyfikatorem reguły w planie jest odrzucany.
Odrzucane są też błędny warunek, identyfikator i licznik. API sprawdzono w kodzie
i próbie wykonania zainstalowanego PySpark 4.3.0. Sam fragment tekstu lub stos
wyjątku nie potwierdza właściwej asercji.

Dodatkowe przypadki sprawdzają osierocony klucz konstruktora przez produkcyjny
INNER JOIN i uzgodnienie bazy, cztery pozostałe puste agregacje, błędną średnią
pozycji poza niezmienioną tolerancją 0,02, błędne YoY i przykładowe naruszenia
metryk. Test odrzucenia dokumentuje wcześniejsze ograniczenie: poprawny zbiór
samych nieklasyfikowanych wyników ma po obu stronach SUM zyskanych pozycji NULL
i nie przechodzi istniejącego uzgodnienia pozycji. Puste agregacje także nadal
są odrzucane. Nie osłabiono reguł dla danych testowych; zmiana polityki wymaga
osobnego zadania zatwierdzonego przez właściciela.

Lokalny Spark nie potwierdza Unity Catalog, importu notebooka WORKSPACE, Job
ani ADF. Testy nie wykonują USE CATALOG, produkcyjnego CREATE SCHEMA, list
metadanych i notebooków Delta/chmurowych. W szablonie Job nie ma przypiętej
wersji runtime. W chmurze trzeba zapisać rzeczywiście użyte środowisko.
Python 3.12, Java 17 i PySpark 4.3.0 opisują środowisko lokalne.

### Historyczna weryfikacja implementacji H03 przed niezależnym przeglądem

Gałąź `fix/h03-sql-data-quality-3`, początkowy HEAD `de0e952`, początkowo czyste
drzewo. Interpreter `.venv/Scripts/python.exe`: Python 3.12.10, PySpark 4.3.0,
Pandas 2.3.3 i OpenJDK 17.0.21.1. Niczego nie instalowano ani nie aktualizowano.
Poniższe historyczne polecenia wykonano z głównego katalogu repozytorium; `-B`
i `-p no:cacheprovider` wyłączają bytecode i cache pytest.

| Polecenie | Rzeczywisty wynik |
|---|---|
| `.\.venv\Scripts\python.exe -B -c "import sys; print(sys.executable)"` | Właściwy interpreter worktree; wersje pakietów sprawdzono dodatkowo |
| `.\.venv\Scripts\python.exe -B -m pip check` | Brak niespójności zależności |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` przed zmianami | 57 passed, 56,84 s |
| Powtórzenie bazy przez inline Python z TEMP w katalogu testowym | 57 passed, 60,39 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_sql_assertions.py -v` podczas pracy | 41 passed, 1 błąd sprzątania, 84,96 s; naprawiono przed pełną walidacją |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` po poprawce | 98 passed, 121,27 s; 0 błędów i pominięć |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests -v` | 62 passed, 140,22 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider dashboard/tests -v` | 36 passed, 1,67 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q` | 98 passed, 135,89 s; 0 błędów i pominięć; bez ostrzeżeń pytest |
| `git diff --check` | Poprawnie |

Pierwsze próby bazowe w sandboxie przerwano: blokada pliku tymczasowego
bramy Java zatrzymywała start Spark. Następne próby lokalne miały wymagane
uprawnienie do plików. Diagnostyka faulthandler z limitem 20 sekund potwierdziła
miejsce zatrzymania. Pierwszy przebieg nowych testów miał błąd sprzątania:
`listTables()` inicjalizowało katalog Hadoop wymagający winutils na Windows.
Fixture usuwa teraz wyłącznie znane widoki tymczasowe; nie wymaga katalogu
zewnętrznego ani nowej zależności.
Poprawne przebiegi nie zgłosiły ostrzeżeń pytest. Logi startowe Spark/JVM mogą
nadal zawierać informacje o incubator vector, braku winutils i natywnej biblioteki
Hadoop. Nie są one ostrzeżeniami pytest ani dowodem zgodności z chmurą.
Pośredni Ruff w sandboxie ostrzegał też o dostępie do katalogu diagnostycznego;
po usunięciu własnego katalogu końcowy Ruff przeszedł bez tych ostrzeżeń.

Inline Python sprawdził także dokładny zakres 12 plików, UTF-8, 87 celów
i fragmentów linków Markdown oraz składnię komórek Python w dokumentacji.
Zachowano nagłówek i separatory komórek notebooka SQL; dodano jedną komórkę
współrzędnych. Porównanie źródeł potwierdziło brak
zmian sześciu definicji widoków, 16 warunków i ich klauzul FROM/filtrów.
Inwentarze EN/PL wskazują prawidłowe 17 znaczników SQL. Nie zmieniono JSON
ani notebooków Python, więc kontrola struktury zmodyfikowanych takich plików
nie była potrzebna. Nie wykonywano chmury, sprawdzenia zasobów ani GitHub Actions.
Nie ponawiano audytu zależności i Gitleaks w H03; istniejące zabezpieczenia
pozostają bez zmian. `pip check` nie jest audytem podatności.

### Korekty przeglądu: rzeczywiste wyniki lokalne z 29 listopada 2026

Pierwotna baza MVP ma 57 testów. H03 dodało wcześniej 41 przypadków SQL
(98 łącznie). Korekta dodaje 28, czyli mamy 69 testów SQL i **126 łącznie**.
Użyto istniejącej .venv: Python 3.12.10, PySpark 4.3.0, Pandas 2.3.3 i Java 17.
Nie instalowano zależności ani nie wykonywano operacji chmurowych,
GitHub lub zapisujących stan Git.

| Polecenie | Rzeczywisty wynik korekty |
|---|---|
| `.\.venv\Scripts\python.exe -B -m pip check` | Brak niespójności zależności |
| `.\.venv\Scripts\python.exe -B -m ruff check --no-cache src tests dashboard` | All checks passed |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider --collect-only -q` | 126 zebranych, 1,02 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_sql_assertions.py -v` | 69 passed, 129,87 s |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v` | 126 passed, 187,84 s; 0 błędów/pominięć; bez ostrzeżeń pytest |
| `git diff --check` | Poprawnie |

Pierwsza robocza kolekcja zgłosiła 57 zebranych testów i jeden błąd:
katalog błędów Python nie obsługiwał tworzenia wyjątku JVM USER_RAISED_EXCEPTION.
Poprawiono to przez przechwytywanie rzeczywistych wyjątków SQL w regresjach
odrzucania. Powyższa poprawna kolekcja i przebiegi wykonano po tej poprawce.
Osobna próba API potwierdziła captured SparkRuntimeException, warunek
USER_RAISED_EXCEPTION, P0001 i strukturalny errorMessage.
Start Spark na Windows nadal loguje ostrzeżenia incubator-vector, winutils
i natywnej biblioteki Hadoop. Nie są to ostrzeżenia pytest ani dowód zgodności
ze środowiskiem chmurowym.

Przykłady natywnego SQL w EN/PL są identyczne, a komórkę asercji porównano
z produkcją po zmianie wyłącznie nazwy relacji tymczasowej.
Lokalny Spark wykonał też dodatni widok/asercję/sentinel i potwierdził dokładny
payload ujemny. To nie sprawdza zatrzymania komórek przez Databricks.
UTF-8, względne linki/fragmenty i składnię przykładów Python sprawdzono lokalnie.
Link zależności zadań AWS zastąpiono dokumentacją Azure.
Na etapie tamtego przeglądu zatrzymanie komórek natywnego notebooka po błędzie,
statusy Task/Job, propagacja ADF i właściwy pipeline produkcyjny pozostawały
ręcznymi kryteriami akceptacji. Ukończoną walidację przekazaną przez właściciela
opisuje sekcja wyników chmurowych; historyczne wyniki lokalne powyżej są zachowane.

### Historyczne korekty przeglądu: pliki chronione (2026-11-29)

Ten manifest dotyczy wcześniejszej korekty pięciu plików. Końcowa runda
dokumentacyjna ma osobny zakres i weryfikację plików chronionych.

Korektę rozpoczęto na gałęzi `fix/h03-sql-data-quality-3`, HEAD
`de0e9525042f62512b7580add2e2bb64b45eb598`, z 12 istniejącymi zmianami H03.
Do korekty dopuszczono wyłącznie pięć plików: `tests/test_sql_assertions.py`,
ten przewodnik EN/PL oraz `docs/data_quality_and_ci.md` z odpowiednikiem PL.
Pozostałe siedem zmienionych plików chroni poniższy zapis SHA-256 wykonany
przed korektami. Produkcyjny SQL i notebook 03 muszą pozostać bez zmian.
Weryfikacja końcowa: wszystkie siedem hashy jest zgodnych z manifestem sprzed
korekty. Zakres 12 plików H03 w Git nie zmienił się; podczas korekty edytowano
tylko pięć dopuszczonych plików. AGENTS.md nadal jest ignorowany, zależności/CI
są bez zmian i nie znaleziono repozytoryjnych artefaktów cache pytest/Ruff/bytecode.

| Plik | SHA-256 zapisany przed korektą |
|---|---|
| `CONTRIBUTING.md` | `1cb765ea7a1dc8a159f6c6824a31ef7e1795a38a9ad78e7f09d5b3c9f94b485e` |
| `sql/04_sql_business_analytics.sql` | `50aa38842516600d8e9349b3b5ae35d0cdba6469aca07ac01e11fd696b4e3728` |
| `docs/end_to_end_pipeline.md` | `31cd0aec7fe0ae605f372d89c18a43ab8afc3b12aaf9904a1daaf6e0143d7a41` |
| `docs/roadmap.md` | `d8ef59badd20e2735feebc67a559a9ea8c73a8aed3d07229e1679704d9c407d6` |
| `docs/pl/roadmap.md` | `197b89d52005b14d49ed416a8ad3402e575bfcde38b3f62e84291c470b8119af` |
| `docs/sql_business_analytics.md` | `5e6d7507d13dd502316917391396a5a3b60826f15df3cc8e48ff69e3851f442b` |
| `docs/pl/sql_business_analytics.md` | `2c17aa73feefafafc239f195916f49cbb1ab553b475ab88965cfd4abac8765c0` |

<a id="reczna-walidacja-azure-i-databricks"></a>

## Ręczna walidacja Azure i Databricks

Poniższa procedura pozostaje do ponownego użycia. Wyniki ukończonego przebiegu
H03 znajdują się w osobnej sekcji relacji właściciela.

Poniższe czynności wykonuje wyłącznie właściciel. Agent ich nie wykonał.
Nie trzeba tworzyć brakujących zasobów ani zmieniać uwierzytelniania w H03.

### 1. Zasoby, uprawnienia i kopie bezpieczeństwa

1. W Azure Portal otwórz właściwą subskrypcję i grupę zasobów. Potwierdź,
   że istnieją ADF, workspace Databricks i konto ADLS Gen2 używane przez projekt.
   Sprawdź ich stan, region i dostępność kontenerów Bronze/Silver/Gold.
   Jeśli zasobów nie ma, zatrzymaj walidację chmurową i zanotuj brak.
2. W Databricks otwórz Catalog Explorer oraz Jobs & Pipelines. Potwierdź katalog
   `f1_lakehouse`, schematy, pięć tabel Gold, Silver i sześć widoków analytics.
   Otwórz Job wskazany przez `execute_lakehouse_job` w aktualnym ADF i porównaj
   z szablonem. Zanotuj jego ID, ścieżki czterech notebooków i źródło WORKSPACE.
3. Potrzebne są USE CATALOG/USE SCHEMA i SELECT na źródłach, prawa utworzenia
   schematu analytics, jeśli go brak, i tworzenia/zastępowania jego widoków.
   Właściciel potrzebuje prawa edycji notebooka i testowego Job oraz uruchamiania
   używanego compute. Uruchomienie Job wymaga odpowiednich praw Job.
   Sprawdź istniejącą Managed Identity ADF i uprawnienie `Can Manage Run`
   do testowego Job. Nie kopiuj sekretów ani nie zmieniaj profili logowania.
   Uprawnienia i połączenie ADF sprawdzaj w UI zgodnie z istniejącą konfiguracją.
4. Zapisz użyty runtime/Spark, tryb serverless lub cluster, wersję notebooka
   i identity wykonującą Job. Sprawdź natywne funkcje na tym compute:

   ```sql
   SELECT version();
   SELECT assert_true(true, 'H03_RUNTIME_PROBE');
   ```

   Oczekuj jednego NULL z drugiego SELECT. W osobnej komórce wykonaj
   `SELECT assert_true(CAST(NULL AS BOOLEAN), 'H03_NULL_PROBE');` — oczekuj błędu
   `H03_NULL_PROBE`. Nie traktuj lokalnych wyników jako potwierdzenia tego testu.
5. Przed wdrożeniem wyeksportuj poprzedni workspace notebook 04, ustawienia Job
   i pipeline ADF. Zapisz DDL wszystkich sześciu widoków przez
   `SHOW CREATE TABLE f1_lakehouse.analytics.<view_name>;`, podstawiając kolejno
   nazwy z końcowego zestawienia SQL. Zachowaj pliki poza publicznym raportem,
   jeśli zawierają konfigurację środowiska.
6. Przed jakimkolwiek pełnym uruchomieniem Job zapisz wersje Delta poleceniem
   `DESCRIBE HISTORY <table_name> LIMIT 1;` dla Silver i każdej tabeli Gold.
   Zapisz też bieżące liczby wierszy i sumy punktów. Poprzednią rewizją kodu
   w repozytorium jest `de0e952`; faktyczna poprzednia wersja workspace może być
   inna i trzeba ją wyeksportować osobno.

### 2. Dokładny zakres wdrożenia

Jedynym plikiem do wdrożenia jest `sql/04_sql_business_analytics.sql`.
Zaimportuj go jako notebook SQL pod rzeczywistą ścieżkę `deploy_analytics`.
Porównaj treść/znaczniki 17 asercji z repozytorium. Testów i dokumentacji
nie wdraża się jako zadań. Notebook 03, szablon Job, ADF i zależności nie zmieniają się.

Do testów poniżej udostępnij tę samą niezmienioną treść także jako zwykły plik
workspace, np. `/Workspace/Users/<owner>/h03-review/04_sql_business_analytics.sql`.
Nie zakładaj, że zaimportowany notebook jest jednocześnie zwykłym plikiem SQL.

### 3. Dodatnie sprawdzenie istniejących danych i właściwej ścieżki

W osobnym notebooku Python odczytaj zwykły plik workspace, podstawiając właściciela:

```python
from pathlib import Path
import re

source_path = Path('/Workspace/Users/<owner>/h03-review/04_sql_business_analytics.sql')
sql_source = source_path.read_text(encoding='utf-8-sig')
assertions = {
    re.search(r'-- H03 assertion: (DQ_SQL_\w+)', cell).group(1): cell
    for cell in sql_source.split('-- COMMAND ----------')
    if '-- H03 assertion:' in cell
}
assert len(assertions) == 17
for rule, cell in assertions.items():
    print(rule, spark.sql(cell).collect())
```

To odczyt istniejących tabel i widoków, bez odtwarzania danych. Jeżeli widoków
jeszcze nie ma, ta próba zakończy się błędem braku obiektu — to nie pozytywny
wynik jakości. W takim przypadku właściciel najpierw decyduje o uruchomieniu
zaimportowanego notebooka 04, który tworzy/zastępuje widoki.
Nie zamieniaj nieprawidłowych danych na zera, aby uzyskać sukces.

Następnie uruchom notebook 04 po kolei na poprawnych istniejących danych.
Sprawdź 17 NULL w kolumnach asercji i liczniki. Ten krok sprawdza import,
Unity Catalog, składnię oraz tworzenie widoków, a nie propagację ADF.
Możesz utworzyć tymczasowy Job z jednym zadaniem wskazującym dokładnie tę samą
ścieżkę notebooka 04 i uruchomić go raz. Oczekuj Task Succeeded i Job Succeeded.

Pełny rzeczywisty Job i `pl_f1_end_to_end` wykonuj wyłącznie po osobnej decyzji
właściciela i zapisaniu wersji opisanych powyżej. To odświeża Bronze i osobno
nadpisuje Silver/Gold. Potwierdź cztery zadania, aktualny notebook oraz status
ADF Succeeded. Same kontrole SQL nie dowodzą wykonania całego pipeline'u.
Negatywny test nie wymaga takiego uruchomienia.

### 4. Bezpieczne testy ujemne asercji w izolacji

W tym samym notebooku testowym wykonaj poniższą komórkę Python. Używa ona
rzeczywistej komórki produkcyjnej i zmienia wyłącznie źródłową relację na TEMP VIEW:

```python
from pyspark.errors import SparkRuntimeException

coordinate_cell = assertions['DQ_SQL_COORDINATES'].replace(
    'f1_lakehouse.gold.dim_circuits', 'h03_review_coordinates'
)
cases = [
    ('valid', [(0.0, 0.0), (-90.0, -180.0), (90.0, 180.0)], 0),
    ('missing', [(None, 0.0), (0.0, None), (None, None)], 0),
    ('ranges', [(-90.01, 0.0), (90.01, 0.0),
                (0.0, -180.01), (0.0, 180.01)], 4),
    ('missing_partner', [(None, 181.0), (91.0, None)], 2),
    ('nonfinite', [(float('nan'), 0.0), (0.0, float('nan')),
                   (float('inf'), 0.0), (float('-inf'), 0.0),
                   (0.0, float('inf')), (0.0, float('-inf'))], 6),
]
for name, rows, expected_violations in cases:
    spark.createDataFrame(rows, 'latitude DOUBLE, longitude DOUBLE').createOrReplaceTempView(
        'h03_review_coordinates'
    )
    try:
        result = spark.sql(coordinate_cell).collect()
    except SparkRuntimeException as error:
        assert expected_violations > 0
        get_condition = getattr(error, 'getCondition', None)
        condition = get_condition() if get_condition is not None else error.getErrorClass()
        assert condition == 'USER_RAISED_EXCEPTION'
        assert error.getSqlState() == 'P0001'
        assert error.getMessageParameters() == {
            'errorMessage': f'DQ_SQL_COORDINATES: violations={expected_violations}'
        }
        print(name, 'expected assertion failure')
    else:
        assert expected_violations == 0, f'{name}: expected failure did not occur'
        assert result[0]['invalid_coordinates'] == 0
```

Oczekiwane liczniki błędów: `ranges` 4, `missing_partner` 2, `nonfinite` 6.
Komunikat zawiera `DQ_SQL_COORDINATES: violations=N`; dla poprawnych i NULL
nie ma wyjątku. Catch powyżej służy tylko porównaniu oczekiwań testu w izolacji.
Nie używaj go w próbie propagacji błędu Task/Job.

W PySpark 4.3.0 potwierdzono klasę `SparkRuntimeException`, `getCondition()`,
`getSqlState()` i `getMessageParameters()`. Starszy runtime może udostępniać
`getErrorClass()` zamiast `getCondition()`; przykład jawnie uwzględnia tylko tę
różnicę. Najpierw zapisz rzeczywistą klasę i API wyjątku używanego runtime.
Brak wymaganych pól strukturalnych oznacza brak potwierdzenia testu i potrzebę
sprawdzenia środowiska. AnalysisException, ParseException, brak widoku/kolumny,
błąd schematu i inne błędy wykonania muszą przerwać test, nawet jeśli plan SQL
zawiera identyfikator reguły. Nie dodawaj fallbacku do ogólnego Exception ani
sprawdzania wyłącznie fragmentu tekstu.

Możesz też użyć rzeczywistej reguły kluczy bez danych Gold:

```python
spark.sql('''CREATE OR REPLACE TEMP VIEW h03_review_keys AS
    SELECT * FROM VALUES ('r1', 'd1'), ('r1', 'd1'),
                         ('r2', 'd2'), ('r2', 'd2') AS t(race_id, driver_id)''')
key_cell = assertions['DQ_SQL_BASE_KEYS'].replace(
    'f1_lakehouse.analytics.vw_race_results', 'h03_review_keys'
)
spark.sql(key_cell).collect()
```

Oczekuj błędu `DQ_SQL_BASE_KEYS: violations=2`. Usuń duplikaty wyłącznie
z powyższej definicji syntetycznego widoku i uruchom ponownie: oczekuj sukcesu.
Na runtime 14.2+ dokumentacja podaje `USER_RAISED_EXCEPTION`, SQLSTATE P0001;
pełny tekst stosu może różnić się między runtime. Sprawdzaj warunek błędu,
SQLSTATE i dokładny payload reguły z licznikiem, a nie jej obecność w planie SQL.

### 5. Natywny notebook SQL: kontrola dodatnia, Task i Job Failed

Utwórz izolowany notebook języka SQL `h03_native_sql_validation`. Jeśli to
możliwe, użyj takiego samego typu compute i środowiska jak rzeczywisty Task
`deploy_analytics`; każdą różnicę zanotuj. Nie dodawaj zadań zapisujących
Bronze, Silver ani Gold. Poniżej pełny ujemny notebook w formacie źródłowym
Databricks. Zaimportuj go jako SQL z dokładnie trzema oddzielnymi komórkami.
Komórka 2 pochodzi z produkcji; zmienia się **wyłącznie** relacja źródłowa.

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

Przed próbą ujemną zastąp **tylko komórkę 1** kontrolą dodatnią:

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

Utwórz tymczasowy Job `h03-sql-validation` bez harmonogramu: jedno zadanie
notebookowe wskazujące ten natywny notebook SQL, jeden równoczesny run,
zero retries i krótki timeout, np. 10 minut. Najpierw wykonaj kontrolę dodatnią:
komórka 2 ma zwrócić `missing_coordinates=1`, `invalid_coordinates=0` oraz
NULL `validation_assertion`. Komórka 3 ma zwrócić `H03_SENTINEL_EXECUTED`.
Task i Job mają zakończyć się sukcesem. Zapisz run ID.

Przywróć ujemną komórkę 1 z pełnego źródła i uruchom nowy run Job.
Komórka 2 ma zgłosić warunek `USER_RAISED_EXCEPTION`, SQLSTATE `P0001`
i dokładny payload `DQ_SQL_COORDINATES: violations=2`. Task i Job mają status
Failed. Komórka 3 **nie może się wykonać**. Sprawdź stan wykonania i wynik
komórek bieżącego run Job, a nie pozostały wynik próby dodatniej lub sesji
interaktywnej. Zapisz oba run ID, strukturalne szczegóły błędu komórki 2
i dowód braku wykonania komórki 3 w run ujemnym. Nie uruchamiaj sentinel
ręcznie i nie przechwytuj wyjątku SQL. Jeżeli sentinel wykona się albo Job
zakończy się sukcesem, uznaj próbę propagacji za nieudaną i sprawdź runtime
oraz konfigurację zadania.

To próba natywnego wykonania SQL i propagacji w tymczasowym Job. Nie dowodzi
wykonania pełnej produkcyjnej ścieżki Unity Catalog/publikowania widoków ani
całego pipeline'u. Osobno pozostają dodatnia próba właściwego notebooka
oraz próba konektora ADF.

### 6. Propagacja przez ADF

W ADF Studio przygotuj tymczasowy, niepublikowany pipeline testowy zawierający
tylko kopię aktywności `execute_lakehouse_job`. Zachowaj typ DatabricksJob,
linked service, retry 0 i zasady błędu; wskaż ID tymczasowego Job.
Nie podmieniaj ID w produkcyjnym pipeline i nie dodawaj pobierania Bronze.
Nie dodawaj gałęzi błędu zamieniającej wynik na sukces.

Uruchom Debug z dodatnią komórką 1 w natywnym notebooku SQL tymczasowego Job:
oczekuj aktywność Succeeded i pipeline Succeeded. Następnie właściciel przywraca
ujemną komórkę 1 w testowym notebooku SQL i ponownie uruchamia Debug. Oczekuj aktywność Failed
i pipeline Failed. Połącz run ID ADF z run ID Databricks; potwierdź komunikat
reguły, warunek USER_RAISED_EXCEPTION, payload violations=2, Task Failed,
Job Failed i brak wykonania komórki sentinel w tym samym notebooku.
Jeśli nie można użyć Debug lub przyznać uprawnień do testowego Job bez zmian
bezpieczeństwa, zatrzymaj ten etap i poproś właściciela o osobną decyzję.

Ten test potwierdza propagację konektora ADF przy identycznym typie aktywności.
Nie dowodzi ujemnego przebiegu produkcyjnego `pl_f1_end_to_end` z jego Job ID.
Zgodność rzeczywistej konfiguracji trzeba sprawdzić osobno; nie uszkadzaj
produkcyjnych tabel, aby wymusić błąd.

### 7. Sprzątanie, wycofanie i koszty

Po zachowaniu wyników usuń wyłącznie własny testowy Job, notebooki testowe
i niepublikowany draft pipeline. Widoki tymczasowe znikają wraz z sesją;
możesz wcześniej wykonać `DROP VIEW IF EXISTS h03_review_coordinates;`
oraz `DROP VIEW IF EXISTS h03_review_keys;` w tej samej sesji.
Nie usuwaj schematów ani tabel projektu. Zakończ compute testowe, jeśli jest
dedykowane i nieużywane przez innych. Usuń kopię źródła SQL z katalogu testowego,
gdy nie jest już potrzebna.

Jeśli wdrożenie H03 trzeba wycofać: zatrzymaj kolejne ręczne uruchomienia,
przywróć wyeksportowaną wersję notebooka 04 i poprzednie DDL sześciu widoków.
Potwierdź ścieżkę Task i poprzednią konfigurację Job/ADF. Ponownie sprawdź
liczby wierszy, klucze i sumy punktów. Cofnięcie kodu przywraca też poprzednią
słabość kontroli SQL — wymaga ręcznej interpretacji wyników.

Izolowane próby i sam notebook 04 nie zapisują Bronze/Silver/Gold, więc nie
wymagają odtwarzania Delta. Jeśli właściciel wykonał pełny Job/ADF i potrzebna
jest odbudowa danych, nie traktuj wycofania notebooka jako cofnięcia danych.
Najpierw ustal wspólny poprawny zestaw zapisanych wersji i dostępność Time Travel.
W osobnym, zatwierdzonym przez właściciela planie odzyskiwania odtwarzaj Silver,
następnie wymiary Gold, fakt Gold, a na końcu widoki i ewentualny snapshot.
Po każdym etapie sprawdź schemat, klucze, liczby i punkty, a po fakcie także
klucze obce. Nie ma atomowego rollbacku wielu tabel. Nie stosuj rutynowo
kasowania danych ani VACUUM. Bronze wymaga osobno zachowanej poprawnej wersji
plików; wersje Delta nie cofają pobierania API.

Koszty mogą obejmować DBU/compute, odczyty ADLS, przechowywanie i aktywności ADF.
Użyj istniejących zasobów, pojedynczych ręcznych run, krótkich timeoutów,
braku retries i małych danych syntetycznych. Zacznij od izolacji, a pełny
pipeline wykonuj tylko gdy potrzebny. Sprawdź zużycie po teście.
Nie oszacowano cen. Istnienie zasobów w opisanym przebiegu potwierdził
właściciel; przed przyszłym uruchomieniem należy sprawdzić je ponownie.
Alert budżetu nie zatrzymuje wydatków.
