---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r649-projector-parity-and-boundary-comparison",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.49: Cross-projector parity, boundary divergence audit, and read-only DockURI catalog",
  "status": "proposed",
  "owner": "wellmanifest/conversation-atlas",
  "scope": "repository",
  "created": "2026-12-29",
  "updated": "2026-12-29",
  "review_after": "2027-03-29",
  "source_revision": "21d523fb091424227616ad6ab30f08565224f863",
  "affected_repositories": [
    "wellmanifest/conversation-atlas",
    "wellmanifest/conversation-protocol"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r649-projector-parity-and-boundary-comparison.report.json",
    "repo://operations/dockuri.json",
    "repo://tests/test_projector_parity.py",
    "repo://tests/test_projector_parity_and_dockuri.py",
    "https://github.com/wellmanifest/conversation-atlas/pull/8",
    "https://github.com/wellmanifest/conversation-atlas/pull/9",
    "https://github.com/wellmanifest/conversation-atlas/pull/10",
    "https://github.com/wellmanifest/conversation-atlas/pull/11"
  ]
}
---

# Atlas r6.49 — porównanie dwóch projektorów URTLog, audyt granic bezpieczeństwa i katalog DockURI

<!-- docs:section question -->
## Pytanie
Jakie są dokładne różnice i wspólne inwarianty pomiędzy dwoma istniejącymi projektorami w `wellmanifest/conversation-atlas` (`src/urtlog_projector.py` z PR `#8` oraz `standard/journal_projection.py` z PR `#9`), jakie luki redakcji/schematu wymagają zamknięcia przed wspólną konwergencją (bez budowania trzeciego projektora) oraz czy katalog `operations/dockuri.json` (PR `#11`) spełnia wymagania read-only bez nadawania uprawnień wykonawczych?

<!-- docs:section scope -->
## Zakres
Odczytowa analiza porównawcza i testy zgodności w ramach `ticket-012` (`wellmanifest/conversation-atlas @ 21d523fb091424227616ad6ab30f08565224f863`), uzupełniające równoległy PR `#10` (`tests/test_projector_parity.py`) oraz PR `#11` (`operations/dockuri.json`). Żaden z istniejących projektorów (`src/urtlog_projector.py`, `standard/journal_projection.py`), walidator (`standard/atlas_view_check.py`) ani schemat (`schemas/conversation-atlas-view.schema.json`) nie był modyfikowany.

**0 nowych kanonicznych ID Atlasu.** `execution_authority: false`, `isEvidence: false`, `native_conversation_integration: NOT_RUN`, `production_gate: HOLD`.

<!-- docs:section method -->
## Metoda
1. Przegląd kodu źródłowego obu projektorów (`311d66a` vs `8b081e2`) w 12 wymiarach kontraktowych.
2. Uruchomienie pełnego zestawu `unittest discover -s tests -v`, obejmującego:
   - 30 bazowych testów schematu, projektorów i przeglądarki,
   - 6 testów parytetu między projektorami z PR `#10` (`tests/test_projector_parity.py`),
   - 5 nowych testów zgodności `operations/dockuri.json` i jawnych pinów rozbieżności w `tests/test_projector_parity_and_dockuri.py`.
3. Walidacja strict JSON i dynamiczny import każdego `runtimeRef` z `operations/dockuri.json` wraz ze skanem pod kątem sekretów i ścieżek lokalnych.
4. Przygotowanie dokumentu wg `wellmanifest/docs` (`check.py --prepare` / `--deliverable` na rewizji standardu `3c44d73f5c8c80d4db7c46777b9fc82439343d3f`).

<!-- docs:section evidence -->
## Dowody
- Załącznik maszynowy: [atlas-r649-projector-parity-and-boundary-comparison.report.json](atlas-r649-projector-parity-and-boundary-comparison.report.json).
- Katalog DockURI (PR `#11`, commit `21d523fb091424227616ad6ab30f08565224f863`, `autonomous-validator-proof`, approval `6543563170`): `operations/dockuri.json` — `4` czyste operacje (`effects: ["pure"]`), `authority: "catalog_only_no_execution_grant"`, `grants_execution_authority: false`:
  - `validate_view` (`proc://wellmanifest-conversation-atlas/validate-view/v1` → `standard/atlas_view_check.py:validate_view`)
  - `project_journal` (`proc://wellmanifest-conversation-atlas/project-journal/v1` → `standard/journal_projection.py:project_journal`)
  - `project_urtlog_records` (`proc://wellmanifest-conversation-atlas/project-urtlog-records/v1` → `src/urtlog_projector.py:project_urtlog_records`)
  - `build_viewer_html` (`proc://wellmanifest-conversation-atlas/build-viewer-html/v1` → `src/viewer/build.py:build`)
- Zestaw testów `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: **`41/41 OK`** (`0` pominiętych, `0` błędów, `0` niepowodzeń, `8.741 s`).
- `wellmanifest/docs` `check.py --prepare`: `plan_sha256: 96184e7c691f2171dcf874f37317cff07bcb1e5fa811d3f9d943f0ddb8f64d51`, `policy_sha256: 40744f7fadc83d1b38ddd370f6dabd7de13d7b0ee718aaad79057a929b4c1239` (jedyne znalezisko na poziomie repozytorium: brak `.governance/docs.json` — `DOCS_ADOPTION`).

<!-- docs:section facts -->
## Fakty
| # | Wymiar | `src/urtlog_projector.py` (PR `#8`, `311d66a`) | `standard/journal_projection.py` (PR `#9`, `8b081e2`) |
| --- | --- | --- | --- |
| 1 | Format wejścia | JSONL (`parse_urtlog_jsonl`) lub lista rekordów | Obiekt JSON `wellmanifest.conversation-atlas/journal-input/v1` |
| 2 | Wyjście API | Jeden słownik (`urtlog-projection/v1`) | Krotka `(view \| None, report)` |
| 3 | Flaga `anonymized` / `readAuthorized` | Nie wymagana na wejściu | Wymagana (`True`), inaczej fail-closed `HOLD` (`ATLAS-PROJ-AUTH` / `REDACTION`) |
| 4 | Obsługa kluczy prywatnych | Usuwa `PRIVATE_KEYS` i kontynuuje projekcję (`redactionCount > 0`) | Odrzuca fail-closed (`view is None`, `status="HOLD"`) |
| 5 | Wzorce sekretów/PII w tekście | `sk-`, `ghp_`, `gho_`, `AKIA`, `PRIVATE KEY`, email, **telefon**; brak `github_pat_` i `Bearer ` | `ghp_`, `github_pat_`, `sk-`, `AKIA`, `Bearer `, `PRIVATE KEY`, email; **brak regexu telefonu** |
| 6 | Luka sekwencji (`seq 1 -> 3`) | `hold=True` (`ATLAS-SEQ-GAP`) + wstrzykuje syntetyczne zdarzenie `gap-001` do `view.events` | `status="HOLD"` (`ATLAS-PROJ-SEQ-GAP`), **nie wstrzykuje** zdarzeń syntetycznych |
| 7 | Konflikt `id`/`seq` | `hold=True` (`ATLAS-SEQ-CONFLICT`) + syntetyczne zdarzenie `conflict-001` | `status="HOLD"` (`ATLAS-PROJ-CONFLICT`), bez syntetycznego zdarzenia |
| 8 | Odmowa zgody (`refused`) | Eskaluje do `hold=True` (`ATLAS-CONSENT-REQUIRED`) | Izoluje decyzję w `blockedDecisions` + `gaps`; `status` pozostaje `READY` |
| 9 | Unieważnienie rewizji | `invalidatedDecisions` + `ATLAS-STALE-REVISION` | `supersededDecisions` + `ATLAS-PROJ-STALE-REV` |
| 10 | Kontrola `STOP` | `hold=True` (`ATLAS-STOP-ACTIVE`) + blokuje mutację tematu | `status="HOLD"` (`stopped=True`, `ATLAS-PROJ-STOP`) |
| 11 | `REPORT_SCHEMA` | `wellmanifest.conversation-atlas/projection-report/v1` (klucze `eventCount`, `hold`, `holdReasons`) | Ta **sama nazwa** `projection-report/v1`, lecz inne klucze (`status`, `findings`, `parity`, `resumeCheckpoint`) |
| 12 | Format `viewSha256` | Gołe 64 znaki hex | Prefiks `"sha256:"` + 64 znaki hex |

Wszystkie 41 testów potwierdzają zgodność pozytywną dla ścieżki 2 ludzi + 3 agentów, idempotentnego replayu, walidacji `validate_view(view) == []`, `isEvidence is False`, `executionAuthorized is False` oraz renderowalności HTML w `src/viewer/build.py`.

<!-- docs:section hypotheses -->
## Hipotezy
1. Najmniejszym kosztem technicznym jest przyjęcie `standard/journal_projection.py` jako kanonicznego rdzenia fail-closed i sprowadzenie `src/urtlog_projector.py` do cienkiej warstwy normalizującej JSONL → `journal-input/v1`.
2. Rozbieżność `REPORT_SCHEMA` i prefiksu `sha256:` stanowi realne ryzyko pomyłki dla przyszłych konsumentów `URIExchange` / `wellmanifest/report` i wymaga rozdzielenia wersji schematu lub ujednolicenia formatu koperty.

<!-- docs:section limitations -->
## Ograniczenia
- Testy obejmują wyłącznie dane syntetyczne (`native_conversation_integration: NOT_RUN`).
- Repozytorium nie posiada jeszcze `.governance/docs.json` (`DOCS_ADOPTION` — wymaga osobnego biletu w workstreamie `governance`).
- `operations/dockuri.json` jest katalogiem wyłącznie deklaratywnym (`grants_execution_authority: false`) i nie rejestruje jeszcze wiązań cross-repo w centralnym rejestrze `DockURI` / `Registry`.
- Wynik testów nie zastępuje niezależnego odbioru kryteriów Atlasu (`564` kryteria nadal `UNKNOWN`).

<!-- docs:section recommendations -->
## Rekomendacje
1. **Nie budować trzeciego projektora.** Wyznaczyć `standard/journal_projection.py` jako kanoniczny rdzeń fail-closed, a `src/urtlog_projector.py` docelowo oddelegować do adaptera wejściowego JSONL (z opcjonalnym trybem wstępnej sanityzacji).
2. **Ujednolicić detekcję PII/sekretów:** dodać `github_pat_` i `Bearer ` do `src/urtlog_projector.py` oraz regex numerów telefonów do `standard/journal_projection.py` (zastąpić testy-piny rozbieżności testami pełnej równości po naprawie).
3. **Usunąć kolizję `REPORT_SCHEMA`:** rozdzielić identyfikatory raportów lub ujednolicić jedną kopertę z kanonicznym formatem `"sha256:<64-hex>"` oraz spójnymi nazwami pól (`status`, `findings`, `holdReasons`).
4. **Przyjąć `DOCS_ADOPTION`:** dodać `.governance/docs.json` w osobnym bilecie `governance`, aby `check.py --deliverable` zwracało pełne `ok: true`.
5. **Utrzymać `execution_authority: false`** i nie łączyć `operations/dockuri.json` z aktywnym wykonaniem przed natywną kwalifikacją `URIExchange` i `wellmanifest/conversation-protocol`.
