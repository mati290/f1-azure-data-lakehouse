# Jakość danych i CI

[English](../data_quality_and_ci.md) | [Polski](data_quality_and_ci.md)

## 1. Wprowadzenie

Projekt F1 Azure Data Lakehouse wykorzystuje mechanizmy kontroli jakości danych na etapach pobierania, transformacji, modelowania wymiarowego, analityki i udostępniania danych w dashboardzie.

Automatyczne testy i ciągła integracja chronią logikę biznesową przed regresjami.

Walidacja integracyjna środowiska chmurowego jest wykonywana oddzielnie w Azure Databricks.

## 2. Architektura kontroli jakości

```mermaid
flowchart TD
    A[Źródłowe API] --> B[Walidacja Bronze]
    B --> C[Walidacja Silver]
    C --> D[Walidacja Gold]
    D --> E[Walidacja analityki SQL]
    E --> F[Walidacja snapshotu]
    F --> G[Dashboard]

    H[GitHub Actions] --> I[Testy PySpark]
    H --> J[Testy dashboardu]
    I --> K[Wynik CI]
    J --> K
    H --> L[Ruff]
    H --> M[Kontrola Pandas i pip check]
    H --> N[pip-audit]
    H --> O[Gitleaks i patche merge]
    L --> K
    M --> K
    N --> K
    O --> K
```

## 3. Walidacja poszczególnych warstw

| Warstwa | Walidacja |
|---|---|
| Bronze | Paginacja, metadane, zakres sezonów i kompletność |
| Silver | Schemat, klucze biznesowe, punkty i metryki |
| Gold | Klucze główne, obce i uzgadnianie rekordów |
| Analytics | Dostępność widoków, rankingi i spójność metryk |
| Snapshot | Schemat, metadane, liczba rekordów i klucze |
| Dashboard | Filtry, KPI, agregacje i generowanie wykresów |

Niepowodzenie walidacji na poziomie notebooka zatrzymuje zależne etapy przetwarzania.

Asercje SQL H03 egzekwują istniejące kontrole analityki; diagnostyka nadal wymaga
interpretacji. Zobacz [inwentarz asercji i ręczny plan chmurowy](sql_data_quality_assertions.md).

## 4. Wielokrotnego użytku logika transformacji

| Funkcja | Odpowiedzialność |
|---|---|
| cast_race_results() | Konwersja wartości do odpowiednich typów Spark |
| normalize_strings() | Usuwanie zbędnych spacji i zamiana pustych wartości na NULL |
| deduplicate_records() | Usuwanie identycznych duplikatów |

Implementacja:

- `src/transformations.py`
- `src/data_quality.py`

Sprzeczne rekordy posiadające ten sam klucz biznesowy są odrzucane zamiast automatycznego usuwania.

Nieprawidłowe rekordy wykryte przez współdzielone funkcje walidacyjne powodują zgłoszenie wyjątku `DataQualityError`.

## 5. Reguły biznesowe

| Reguła | Oczekiwane zachowanie |
|---|---|
| Unikalność klucza | Odrzucenie zduplikowanych kluczy |
| Kompletność klucza | Odrzucenie wartości NULL w kluczu |
| Kompletność punktów | Odrzucenie punktów NULL |
| Nieujemne punkty | Odrzucenie wartości ujemnych |
| Punkty ułamkowe | Zachowanie wartości dziesiętnych |
| Identyczne duplikaty | Usunięcie identycznych rekordów |
| Wynik nieklasyfikowany | Zachowanie brakującej pozycji końcowej |
| Zyskane pozycje | Wymagana prawidłowa pozycja startowa i klasyfikacja |
| Integralność referencyjna | Odrzucenie kluczy bez dopasowania w wymiarach |

Klucz biznesowy Silver:

`season + round + driver_id`

Klucz biznesowy tabeli faktów Gold:

`race_id + driver_id`

Klucze główne i obce są ograniczeniami logicznymi walidowanymi przez kod przetwarzający dane.

## 6. Zakres testów automatycznych

Historyczna baza MVP zawiera 57 testów. Po korektach przeglądu H03 mamy
69 przypadków asercji SQL, czyli pełny zestaw ma 126 testów; zobacz
[walidację H03](sql_data_quality_assertions.md).
Poniższe tabele liczb testów przedstawiają pierwotną bazę MVP, przed testami SQL.

| Zestaw testów | Liczba |
|---|---:|
| Transformacje PySpark i jakość danych | 21 |
| Analityka dashboardu, ładowanie danych i wykresy | 36 |
| Łącznie | 57 |

Pełny zestaw testów został pomyślnie wykonany lokalnie podczas realizacji MVP.

### Testy PySpark

| Kategoria | Liczba testów |
|---|---:|
| Konwersja typów danych | 5 |
| Normalizacja tekstu | 4 |
| Deduplikacja | 3 |
| Walidacja jakości danych | 9 |
| Łącznie | 21 |

### Testy dashboardu

Zakres obejmuje:

- Ładowanie snapshotu.
- Walidację wymaganego schematu.
- Spójność metadanych.
- Walidację kluczy biznesowych.
- Filtrowanie kierowców i torów.
- Wybór ostatnich N wyścigów.
- Obliczanie KPI.
- Obsługę pustych wyników.
- Obsługę wyników nieklasyfikowanych.
- Agregacje według torów i konstruktorów.
- Generowanie wykresów Plotly.

## 7. Struktura testów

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

Testy wykorzystują kontrolowane dane testowe i nie wymagają aktywnych usług Azure.

## 8. Lokalne uruchamianie testów

Wymagania:

- Python 3.12
- Java 17
- Środowisko wirtualne Python

Instalacja zależności:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -r dashboard/requirements.txt
```

Sprawdzenie spójności zależności:

```bash
python -m pip check
```

Uruchomienie pełnego zestawu testów:

```bash
python -m pytest -q
```

Obecny pełny zestaw testów po korektach przeglądu H03:

```text
126 passed
```

Uruchomienie poszczególnych zestawów:

```bash
python -m pytest tests -v
python -m pytest dashboard/tests -v
```

Historyczne ostrzeżenie PySpark przy Pandas >=3.0 doprowadziło do zatwierdzenia pinu Pandas 2.3.3. Szczegóły zgodności i aktualna walidacja znajdują się poniżej.

## 9. CI

[Workflow](../../.github/workflows/ci.yml) działa dla push na `main`, `feature/**`,
`fix/**`, `chore/**`, `refactor/**`, `docs/**` i pull requestów do `main`.
Concurrency anuluje nieaktualne uruchomienia branchy deweloperskich i PR.
Wyrażenie `${{ github.ref != 'refs/heads/main' }}` zachowuje trwające CI `main`.
Domyślna kolejka dopuszcza tylko jeden oczekujący run w grupie, więc nowszy może
zastąpić starszy oczekujący; kolejność według zgłoszeń nie jest gwarantowana.
Kontrole brancha i scalenia PR pozostają osobne, bo sprawdzają różne rewizje.
Nie ma filtrów pomijających dokumentację lub konfigurację bezpieczeństwa.
Zobacz [zasady concurrency GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency).

| Kontrola | Cel | Zakres |
|---|---|---|
| pytest | Weryfikacja zachowania i kontraktów danych | Wszystkie testy `tests/` i `dashboard/tests/`, także integracja snapshotu |
| Ruff | Statyczne sprawdzanie poprawności Python | `src/`, `tests/`, `dashboard/`; `E4`, `E7`, `E9`, `F` |
| pip check | Spójność metadanych zainstalowanych zależności | Wspólne środowisko deweloperskie i dashboardu |
| Kontrola Pandas | Błąd przed pytest dla nieobsługiwanej głównej wersji | Zainstalowana główna wersja Pandas musi wynosić 2; inne ostrzeżenia są bez zmian |
| pip-audit | Wyszukiwanie znanych podatności | Zależności główne, deweloperskie i dashboardu wraz z rozwiązanymi zależnościami pośrednimi |
| Gitleaks | Wyszukiwanie potencjalnych sekretów w commitach | Osiągalne patche Git i osobne diffy względem każdego rodzica merge |

Pozostają Python 3.12 i Temurin Java 17. Zadania mają uprawnienie `contents`
tylko do odczytu, nie zachowują poświadczeń checkout i mają limity 5–15 minut.
Klucz cache pip uwzględnia wszystkie trzy pliki requirements. Lint i skany
działają niezależnie od pytest, więc błąd testów nie ukrywa ich wyników.
Żadne zadanie nie wdraża infrastruktury Azure.

Ruff stosuje domyślne reguły poprawności, bez ogólnych wyłączeń i bez `--fix`.
Notebooki są poza początkowym zakresem lintingu, ale obejmuje je skan sekretów.
Istniejące naruszenia należy omówić osobno przed zmianą źródeł. Instalacja
narzędzi korzysta ze wspólnego kodu Python przez kotwicę YAML, a jedynym źródłem
wersji jest `requirements-dev.txt`. Obsługuje LF/CRLF, spacje i komentarze inline;
brak deklaracji, duplikaty (także nazw po normalizacji) i nieobsługiwane zapisy
powodują czytelny błąd. Wymagany jest jeden liczbowy pin `==`. Lokalne próby
obejmują 17 przypadków z mockowaną instalacją.
[GitHub obsługuje kotwice YAML](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#yaml-anchors-and-aliases).

Audyt otrzymuje `requirements-dev.txt` i `dashboard/requirements.txt`, każdy
tylko raz. Plik deweloperski dołącza już główny `requirements.txt`, więc audyt
obejmuje wszystkie trzy zakresy bez powtórnego podawania głównego pliku.

pip-audit korzysta z publicznej bazy ostrzeżeń PyPI i rozwiązuje zależności,
bez `--no-deps`. `--strict` przerywa kontrolę, gdy nie uda się zebrać informacji
o pakiecie. Zgłoszone advisory to wykryta podatność; błąd sieci, rozwiązywania
zależności lub brak danych to niepełny audyt, a nie wynik bez podatności.
Nie ma ignorowanych identyfikatorów podatności ani obecnych wyjątków. Przyszły
wyjątek musi zawierać ID advisory, wersję, uzasadnienie, ograniczenie ryzyka,
właściciela i datę przeglądu. `pip check` nie szuka podatności. Wyniki audytu
mogą się zmieniać wraz z bazą advisory i nieprzypiętymi zależnościami pośrednimi.
Rozwiązanie zależności w Linux CI nie obejmuje wszystkich pakietów wyłącznie
dla Windows; w razie potrzeby należy też audytować lokalne środowisko.

Gitleaks CLI ma licencję MIT i nie wymaga płatnego klucza ani dodatkowego
tokenu dla tego osobistego publicznego repozytorium. CI pobiera ustaloną wersję
Linux x64 i weryfikuje SHA-256 przed uruchomieniem. `fetch-depth: 0` pobiera
historię, a `--log-opts="--all --diff-merges=separate"` wybiera commity osiągalne
z lokalnych referencji i emituje osobne diffy względem każdego rodzica merge.
Obejmuje to zmiany wprowadzone bezpośrednio w merge commitach, które zwykły
`git log -p` pomija. Działanie sprawdzono na Gitleaks 8.30.1 i 11 istniejących
merge commitach emitujących zmiany względem rodziców. Zobacz [dokumentację Git](https://git-scm.com/docs/git-log#Documentation/git-log.txt---diff-mergesltformatgt)
i [źródło Git Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/blob/v8.30.1/sources/git.go).

Liczba osiągalnych commitów i liczba zgłoszona przez Gitleaks opisują różne
metryki: parser patchy może pominąć commity bez zmian nadających się do skanowania.
Diffy merge mogą powtarzać treść rodziców. Skan nie obejmuje każdego obiektu Git,
commitów wyłącznie z refloga/nieosiągalnych ani całej zawartości binarnej;
lokalne referencje mogą różnić się od pobranych przez GitHub. Wyniki są w pełni
zredagowane, komentarze pomijające trafienia są ignorowane i nie wysyła się
raportu z wartościami sekretów. Zachowano domyślne reguły, wąskie wyłączenia
katalogów zależności/cache, kody błędów i timeout 300 sekund.
Osobny lokalny skan plików roboczych uruchomił `gitleaks dir` dla każdego pliku z
`git ls-files --cached --others --exclude-standard`: obejmuje bieżącą treść plików
śledzonych i nieignorowanych nowych, bez ignorowanych środowisk oraz lokalnych
plików poświadczeń. Nie deklaruje pokrycia ignorowanych plików roboczych.
Tryb historii nie sprawdza niezacommitowanych zmian. Właściciel może dodatkowo
sprawdzić zmiany staged: `gitleaks git . --staged --redact=100 --no-banner
--ignore-gitleaks-allow --timeout 300`. Nie należy udostępniać wartości sekretów.

[Dependabot](../../.github/dependabot.yml) sprawdza zależności główne Python,
dashboard i Actions co poniedziałek. Grupuje aktualizacje minor/patch Python,
a limity otwartych PR z aktualizacjami wersji to odpowiednio 3, 3 i 2. Aktualizacje
major Python pozostają osobne. Nie ma automatycznego scalania. Dependabot nie
aktualizuje pobieranego pliku Gitleaks: wersję i sumę trzeba zmieniać razem ręcznie.

Główny wpis pip wyklucza `dashboard/**`; osobny wpis `/dashboard` nadal
monitoruje zależności dashboardu. Główne `requirements.txt` i
`requirements-dev.txt` pozostają w zakresie. Fetcher Python wykrywa requirements
w bezpośrednich podkatalogach, więc poprzednie zakresy nakładały się. We wskazanym
matcherze wzorzec kończący się `/**` obejmuje katalog bazowy i jego zawartość;
dodatkowe `dashboard/` jest zbędne. Reguła ignore Pandas w root jest defensywna
na wypadek dodania Pandas do zależności głównych; nie zastępuje wykluczenia ścieżki.
Zobacz [GitHub exclude-paths](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#exclude-paths-),
[wykrywanie i filtrowanie Python](https://github.com/dependabot/dependabot-core/blob/198c21e0dba3c3e4961167abd15d240b2dc4cf68/python/lib/dependabot/python/shared_file_fetcher.rb)
oraz [dopasowanie ścieżek](https://github.com/dependabot/dependabot-core/blob/198c21e0dba3c3e4961167abd15d240b2dc4cf68/common/lib/dependabot/file_filtering.rb).
Źródła wyjaśniają konfigurację; jej działanie po scaleniu trzeba potwierdzić
w logach zdalnych zadań. Lokalna walidacja YAML nie jest uruchomieniem Dependabot.

Dla Pandas w obu wpisach pip stosowane jest tymczasowe `ignore` typu
`version-update:semver-major`. Zarówno `exclude-paths`, jak i `ignore.update-types`
dotyczą aktualizacji wersji; same te opcje nie wyłączają aktualizacji bezpieczeństwa.
Aktualizacje wersji minor i patch Pandas pozostają dopuszczone. Aktualizacja
bezpieczeństwa wymagająca Pandas 3.x nadal może zostać zaproponowana, jeśli takie
aktualizacje są włączone i istnieje odpowiednia poprawka. Kontrola zgodności Pandas
w CI pozostaje aktywna i odrzuca Pandas 3.x; taka propozycja wymaga wyraźnej
akceptacji właściciela. Ograniczenie i kontrolę należy zmienić razem dopiero po
potwierdzeniu wsparcia Pandas 3.x w PySpark, zaliczeniu pełnych testów i kontroli
dashboardu oraz zgodzie właściciela. Ten przegląd źródeł nie potwierdza, czy alerty
bezpieczeństwa repozytorium lub automatyczne aktualizacje bezpieczeństwa są włączone.
Zobacz [opcje ignore Dependabot](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#ignore--)
oraz [semantykę filtrowania aktualizacji wersji](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/manage-your-dependency-security/controlling-dependencies-updated).

### Weryfikacja Dependabot po scaleniu

Właściciel powinien sprawdzić zdalne uruchomienia po scaleniu. Logi konfiguracji
i zadań dostarczają dowodów zakresu; logi wyboru kandydatów i diffy PR pozwalają
sprawdzić wybór aktualizacji, gdy istnieją odpowiedni kandydaci:

1. Potwierdzić poprawne odczytanie konfiguracji, bez błędów walidacji.
2. Potwierdzić monitorowanie `requirements.txt` i `requirements-dev.txt` przez zadanie root pip.
3. Potwierdzić wykluczenie `dashboard/requirements.txt` przez zadanie aktualizacji wersji root pip.
4. Potwierdzić monitorowanie `dashboard/requirements.txt` przez osobne zadanie `/dashboard`.
5. Potwierdzić wczytanie reguły ignore major Pandas w obu zadaniach pip; gdy istnieje
   kandydat major, potwierdzić jego odfiltrowanie z aktualizacji wersji.
6. Potwierdzić dopuszczenie aktualizacji wersji minor/patch Pandas; sprawdzić wybór
   kandydata lub PR, gdy istnieje odpowiednia aktualizacja.
7. Potwierdzić dalsze skanowanie zależności workflow przez zadanie GitHub Actions;
   sprawdzić wybór aktualizacji lub PR, gdy istnieje odpowiednia aktualizacja akcji.
8. Potwierdzić zaliczenie kontroli bezpieczeństwa CI dla powstałego PR, w tym kontroli
   Pandas, `pip check`, audytu zależności i Gitleaks; sprawdzić też pytest i Ruff.

Sam brak nowego PR nie dowodzi poprawnego działania. Bez odpowiednich kandydatów
kontrole wyboru aktualizacji i PR należy oznaczyć jako niezweryfikowane. Kontrole
lokalne nie potwierdzają udanego zdalnego uruchomienia Dependabot lub CI.

### Wersje i źródła

Wersje oraz pełne SHA akcji sprawdzono w oficjalnych metadanych wydań i tagów
2026-11-29:

| Narzędzie | Wybrana wersja | Źródło oficjalne |
|---|---|---|
| actions/checkout | 7.0.1 | [Wydanie](https://github.com/actions/checkout/releases/tag/v7.0.1) |
| actions/setup-python | 7.1.0 | [Wydanie](https://github.com/actions/setup-python/releases/tag/v7.1.0) |
| actions/setup-java | 6.3.0 | [Wydanie](https://github.com/actions/setup-java/releases/tag/v6.3.0) |
| Ruff | 0.17.6 | [PyPI](https://pypi.org/project/ruff/0.17.6/), [konfiguracja](https://docs.astral.sh/ruff/configuration/) |
| pip-audit | 2.10.1 | [PyPI](https://pypi.org/project/pip-audit/2.10.1/), [użycie i ograniczenia](https://github.com/pypa/pip-audit) |
| Gitleaks CLI | 8.30.1 | [Wydanie](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), [CLI i licencja](https://github.com/gitleaks/gitleaks) |

Wybrane akcje używają Node 24; hostowane runnery Ubuntu zapewniają wymagany
runtime (runner >=2.327.1). Zmiana runtime akcji nie zmienia Python lub Java
projektu. Pełne SHA i suma pliku Gitleaks znajdują się bezpośrednio w workflow.

### Decyzja dotycząca zgodności Pandas

Właściciel zatwierdził i projekt stosuje następującą zmianę:
`dashboard/requirements.txt`: `pandas==3.1.1` → `pandas==2.3.3`.

- [Metadane Pandas 2.3.3](https://pypi.org/pypi/pandas/2.3.3/json) wskazują
  Python >=3.9 i pakiety wheel CPython 3.12 dla Windows/Linux. NumPy musi być
  >=1.26 na Python 3.12; wymagane są też python-dateutil, pytz i tzdata.
- PySpark 4.3.0 wymaga Pandas >=2.2.0 i PyArrow >=18.0.0 dla integracji SQL/Pandas.
  Kontrola wersji zainstalowanego PySpark ostrzega dla Pandas >=3.0.0 i zaleca
  <3.0.0. Zobacz [wymagania Spark](https://spark.apache.org/docs/4.3.0/api/python/getting_started/install.html).
- Metadane Streamlit 1.67.0 dopuszczają `pandas>=1.5.3,<4` i
  `pyarrow>=12.0.0,<27,!=25.0.0`; Pandas 2.3.3 i PyArrow 26.0.1 mieszczą się w zakresie.
- Plotly 7.2.0 i PyArrow 26.0.1 nie mają obowiązkowego pinu Pandas.
  Opcjonalne wymaganie PyArrow w Pandas 2.3.3 to >=10.0.1.
- Wczytywanie danych dashboardu, filtrowanie, grupowanie, daty, wykresy i eksport
  CSV używają API dostępnych w Pandas 2.3.3. Zgodność metadanych nie gwarantuje
  działania: zmiana głównej wersji Pandas może wpływać na typy danych, napisy
  i serializację. Przy przyszłych zmianach zależności trzeba powtórzyć
  pełny zestaw testów, `pip check` i audyt oraz sprawdzić filtry Streamlit, KPI, wykresy, tabele,
  wczytywanie snapshotu i eksport CSV. Nie regenerować snapshotu bez powodu.

Nie dodano wyciszania ostrzeżeń. Pozostałe piny runtime są bez zmian.
Instalacja Pandas 2.3.3 dodaje też wymaganą zależność `pytz`. Zaliczenie CI nie dowodzi wykrycia
wszystkich sekretów lub podatności. Walidacja lokalna nie potwierdza udanego
wykonania GitHub Actions.

### Walidacja lokalna po zmianie zgodności

Sprawdzono na Windows z Python 3.12.10, Java 17 i Pandas 2.3.3 dnia 2026-11-29:

| Kontrola | Faktyczny wynik |
|---|---|
| `python -B -m pip check` | No broken requirements found |
| Ruff 0.17.6, `check --no-cache src tests dashboard` | All checks passed; bez przepisywania źródeł i dodatkowych wyłączeń reguł |
| pip-audit 2.10.1, `--strict --progress-spinner off -r requirements-dev.txt -r dashboard/requirements.txt` | No known vulnerabilities found; rozwiązano zależności pośrednie |
| pip-audit 2.10.1, zainstalowane środowisko z `--strict` | No known vulnerabilities found; bez wpisów o pominiętych pakietach w JSON |
| `python -B -m pytest -p no:cacheprovider -q` | 57 passed w 51,94 s, bez ostrzeżeń |
| Gitleaks 8.30.1, `git --log-opts="--all --diff-merges=separate"` | 63 commity osiągalne z lokalnych referencji; Gitleaks zgłosił 61 przeskanowanych; nie wykryto sekretów |
| Gitleaks 8.30.1, pliki robocze | 95 plików śledzonych/nieignorowanych nowych; nie wykryto sekretów |
| Kontrola Pandas i odczyt pinów | Zaliczone lokalny Pandas 2.3.3, 6 wariantów wersji i 17 przypadków odczytu; bez instalacji pakietów |
| Streamlit AppTest i kontrola CSV w pamięci | Poprawne 6 KPI, 5 wykresów, filtry kierowcy/toru/ostatnich N i odczyt/eksport 2278 rekordów |

Wcześniejsze ostrzeżenie PySpark/Pandas nie powróciło; nie zostało wyciszone.
Podczas końcowych korekt nie zmieniano pinu Pandas 2.3.3 ani zainstalowanych
pakietów. Wcześniejsza zatwierdzona instalacja dodała wymagany `pytz==2026.6`.
PySpark, Streamlit, Plotly i PyArrow pozostają bez zmian.
AppTest wypisał ostrzeżenie logowania `missing ScriptRunContext` dla trybu bare,
bez wyjątków aplikacji. Błąd sprzątania katalogu tymczasowego w pierwszej próbie
AppTest w sandboxie nie powtórzył się poza nim. Jest to automatyczna walidacja
interfejsu, a nie ręczny przegląd w przeglądarce ani wynik GitHub Actions.
Audyt opisuje dane advisory dostępne podczas wykonania; nie dodano wyjątków
ignorujących podatności.

## 10. Walidacja integracyjna Azure

### H03 — zakończona ręczna walidacja przekazana przez właściciela

Właściciel przekazał ukończone wyniki H03, zapisane 30 listopada 2026.
Agent nie uzyskiwał dostępu do Azure ani nie wykonywał prób chmurowych.
Chmurowy Spark zwrócił `4.2.0 0000000000000000000000000000000000000000`,
a lokalny PySpark ma wersję 4.3.0. Ten napis nie ustala dokładnego wydania
Databricks Runtime ani zgodności środowiska tymczasowego i produkcyjnego.

| Etap H03 | Wynik przekazany przez właściciela | Zmierzony czas |
|---|---|---|
| Produkcyjny notebook samego SQL | Wszystkie komórki, 17 asercji i sześć widoków przeszły; liczby rekordów, 11540.50 punktów i sześć wersji Delta Silver/Gold bez zmian | Nie zapisano |
| Izolowany natywny Job SQL | Dodatni Task/Job przeszły i sentinel się wykonał; ujemny Task/Job zakończyły się oczekiwanym błędem bez wykonania sentinel | Dodatni 21 s; ujemny 23 s |
| Izolowany niepublikowany pipeline ADF Debug | Dodatni Pipeline/Activity/Job/Task przeszły; ujemne zakończyły się oczekiwanym błędem, z powiązaniem Job/Task i bez sentinel | Dodatni pipeline 42 s; wykonanie ujemnej aktywności 32 s |
| Opublikowany produkcyjny `pl_f1_end_to_end`, wejście `[2025]` | Cztery aktywności ADF i cztery zadania Databricks przeszły; wszystkie 17 asercji i sześć widoków poprawne | Pipeline 7 min 26 s; Job 4 min 24 s; analytics 1 min 17 s |

Scenariusze ujemne zaliczono, ponieważ wystąpił zamierzony błąd:
`[USER_RAISED_EXCEPTION] DQ_SQL_COORDINATES: violations=2 SQLSTATE: P0001`.
Nie przekazano pełnego ADF Error. Relację wspierają rzeczywisty wyjątek
Databricks, output/statusy ADF i powiązanie run potwierdzone przez właściciela.
Nie wynika z tego, że ADF wyświetliło pełny wyjątek SQL.

Zażądano pobrania Bronze tylko dla 2025; Silver/Gold odbudowały cały istniejący
zbiór. Ten przebieg end-to-end celowo zapisywał dane; nie przekazano jego
końcowych wersji Delta. Końcowe liczby to po 2278 w Silver/fakcie/analityce
bazowej, 35 kierowców, 12 konstruktorów, 28 torów i 114 wyścigów, 11540.50
punktów oraz zero duplikatów klucza wyścig/kierowca. To obserwacje historyczne,
a nie nowe uniwersalne reguły ani pomiar poprawy wydajności.

Właściciel usunął zasoby testowe, zachował kopie i wszystkie zasoby produkcyjne.
Zapisane wersje Delta są odniesieniami do odzyskiwania, nie kopiami danych.
Zobacz [pełne dowody i ograniczenia H03](sql_data_quality_assertions.md#walidacja-chmurowa-wlasciciela)
oraz procedury walidacji/wycofania do ponownego użycia. Integracja repozytorium
i GitHub CI końcowego PR pozostają do wykonania; rollbacku nie wykonywano.

### Pierwotna historyczna walidacja MVP

Pierwotny zweryfikowany zbiór historyczny dostarczył następujących wyników.

| Metryka | Wartość |
|---|---:|
| Pliki JSON Bronze | 25 |
| Rekordy Silver | 2 278 |
| Rekordy faktów Gold | 2 278 |
| Wyniki klasyfikowane | 2 007 |
| DNF | 288 |
| DNS | 14 |
| DSQ | 11 |
| Zwycięstwa | 114 |
| Podia | 342 |
| Zduplikowane klucze biznesowe | 0 |
| Klucze obce bez dopasowania | 0 |
| Widoki analityczne | 6 |

Flagi DNF i klasyfikacji nie wykluczają się wzajemnie.

### Uzgadnianie punktów

| Warstwa | Łączna liczba punktów |
|---|---:|
| Silver | 11 540,50 |
| Gold | 11 540,50 |
| Analytics | 11 540,50 |

Uzgadnianie obejmuje wyłącznie punkty wyścigów Grand Prix.

## 11. Idempotentność

Transformacje Silver i Gold wykorzystują tryb nadpisywania Delta.

Idempotentność na poziomie zawartości danych została zweryfikowana dla historycznego zbioru przy użyciu Delta Lake Time Travel.

Walidacja obejmowała:

- Porównanie schematów.
- Porównanie liczby rekordów.
- Unikalność kluczy biznesowych.
- Dwukierunkowe porównanie exceptAll.

Ponowne przetworzenie niezmienionych danych historycznych dało równoważną zawartość tabel w testowanej sekwencji uruchomień.

Nie gwarantuje to idempotentności dla wszystkich przyszłych zmian źródła ani scenariuszy równoległego wykonania.

## 12. Walidacja End-to-End

| Scenariusz | Udokumentowany wynik |
|---|---|
| Pełne ładowanie historyczne | PASS |
| Odświeżenie wybranego sezonu | PASS |
| Odrzucenie nieprawidłowych parametrów | PASS |
| Walidacja liczby rekordów | PASS |
| Unikalność kluczy biznesowych | PASS |
| Spójność zawartości Delta | PASS |
| Walidacja magazynu Bronze | PASS |
| Walidacja widoków analitycznych | PASS |
| Uzgadnianie punktów | PASS |

Dowody wykonania znajdują się w [dokumentacji pipeline'u End-to-End](../end_to_end_pipeline.md).

## 13. Bezpieczeństwo i koszty

- Brak wymaganych danych uwierzytelniających Azure podczas lokalnych testów.
- Brak wymaganych aktywnych zasobów chmurowych podczas CI.
- Uprawnienia GitHub Actions tylko do odczytu.
- Kontrolowane dane testowe.
- Ręczne testowanie integracyjne środowiska chmurowego.
- Brak automatycznego wdrażania infrastruktury.

## 14. Ograniczenia

- CI nie wykonuje pełnego pipeline'u Azure.
- Wyniki chmurowe H03 przekazał właściciel; nie dostarczono dokładnej zgodności środowisk Job ani pełnego ADF Error.
- GitHub CI końcowego PR H03 oczekuje. Publikacja widoków nie jest atomowa, a błąd nie cofa automatycznie zapisów ani zastąpionych widoków.
- Brak transakcyjnego wycofywania zmian obejmującego wiele tabel.
- Równoległe wykonywanie pipeline'u nie zostało w pełni przetestowane.
- Automatyczne raportowanie pokrycia testami pozostaje poza zakresem MVP.
- Kompatybilność Pandas wymaga dalszego monitorowania.

## 15. Przyszłe usprawnienia

- Szersze chmurowe scenariusze ujemne poza reprezentatywną asercją współrzędnych H03, po zatwierdzeniu przez właściciela.
- Dodatkowe scenariusze nieprawidłowych danych wejściowych.
- Rozszerzenie testów modelu wymiarowego.
- Automatyczne raportowanie pokrycia testami.
- Kontrola kompatybilności zależności.
- Kontrolowana automatyzacja wdrażania.

## 16. Powiązana dokumentacja

- [Architektura rozwiązania](architecture.md)
- [Analityka biznesowa SQL](sql_business_analytics.md)
- [Pipeline End-to-End (EN)](../end_to_end_pipeline.md)
- [Konfiguracja i odtwarzalność](setup.md)
- [Dokumentacja dashboardu (EN)](../../dashboard/README.md)
