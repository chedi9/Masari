# Tunisia Mobility Platform — Master Roadmap

**Roadmap version:** 0.23 — dashboard evidence cockpit styled and browser-checked; TUM-P0-004 remains open
**Product baseline:** Active SDD v0.9 and Decision Register v0.8  
**Date:** 3 December 2026
**Owner:** Human product owner  
**Cost rule:** Zero spend unless explicitly changed by the owner.

> Discovery remains in progress. This is the sole execution roadmap. `SDD_Tunisia_Mobility_Platform.md` is the active SDD; superseded source copies are archived under `docs/archive/`.

## CURRENT NEXT TODO

**TUM-P0-004 — Record owner-led source-rights follow-up.** **Owner:** Product owner. **Priority:** P0. **Dependencies:** Catalog/license evidence recorded in `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md`. The owner authorized internal project work to continue while official terms are pending and will contact operators in person. This is not a blocker to owner-authorized local development. Record exact applicable terms/resource/version for TRANSTU, SNTRI and national stops; resolve OTL scope; determine whether the direct SNCFT GPS GTFS URL/version is covered. **Acceptance:** dated official source-by-source evidence supplied by the owner and appended to the audit. Until then, resource rights remain `UNVERIFIED`; no dataset publication or legal-clearance claim. **Tools:** owner-provided evidence and official records; no assistant outreach or paid services.

## Current project state

- **Current phase:** Phase 0 — discovery and feasibility, with an owner-authorized data-independent mobile coding stream.
- **Status marker:** **DISCOVERY IN PROGRESS**.
- **Implementation gate:** Modular mobile UI, navigation, localization, accessibility and data-independent interactions may proceed with clearly labeled placeholders. Real transport records, service claims and production routing remain evidence-gated.
- **Latest audit (`TUM-P0-001`, 3 Dec 2026):** `REVIEW` — active baseline (`SDD_Tunisia_Mobility_Platform.md` v0.9, `Tunisia_Mobility_Decision_Register.md` v0.8, `AGENTS.md`, `CLAUDE.md`) and `docs/adr/` (`ADR-0001` ACCEPTED) verified; `.git/` resides in parent directory `../.git` (`main` at `7438657ff7e552b7a245f31f7471c6be72d33b11`). Dashboard matches the active baseline, task statuses, engineering stream, rights audit and MASARI Central Node identity; it embeds a labeled, attributed OpenStreetMap preview for central Tunis. `FILE_INVENTORY.txt` remains an older snapshot.
- **Active engineering task:** TUM-ENG-001 — REVIEW; merged into `main`; clean `npm ci` and `npm run typecheck` pass (2 Dec 2026); Android FR/AR review NOT RUN.
- **TUM-P0-004:** Owner directed project work to proceed and will contact operators in person. Applicable rights remain unverified in the records; this owner direction is authorization to continue work, not proof of license coverage.
- **Gate status:** **NOT APPROVED FOR EXIT**. TUM-P0-012 remains the formal gate-review task after blockers are addressed and owner review is obtained.
- **Cost:** No paid services or APIs used for this task.

## Phase 0 gate review snapshot

### Evidence available

- **TUM-P0-002:** Preliminary desk evidence for Greater Tunis, Sousse, Monastir and Sfax; no area certified ready.
- **TUM-P0-003:** Partial inventory; SNCFT GTFS archive profiled (24.39 MB; Spring 2021 version D; service dates through 2021-06-30); other operator sources are not fully verified.
- **TUM-P0-010:** Reproducible SQLite rail import/query prototype; not a current timetable or production multimodal router.
- **Mobile stream:** Expo TypeScript prototype uses placeholders; it is not evidence of production coverage or live operation.
- **TUM-P0-004:** Current package/resource IDs and dates are recorded in the audit. OTL's official definition appears Industry/Mining-specific and non-commercial, while the selected transport records show OTL; the direct SNCFT URL is not linked to the catalog's separate `sncft.rar` resource. Owner authorized project work to proceed and plans in-person contact. Rights are **UNVERIFIED**; do not describe them as legally cleared.

### Unresolved blockers

- **TUM-P0-004 evidence gap:** Exact OTL applicability and direct SNCFT URL coverage still require evidence. This no longer blocks owner-directed project work; rights remain unverified for any scope not covered by the owner's explicit authorization.
- **TUM-P0-004 evidence refresh (3 Dec 2026):** Official transport-portal license guidance says to follow the license attached to each dataset and summarizes attribution to producer/publication date; current TRANSTU GTFS catalog page shows OTL but resource data last updated 17 Feb 2023; legacy SNTRI GTFS catalog entry exists but current artifact rights/date are not established; SNCFT direct feed remains historical (service through 2021-06-30) and separately unlicensed in inspected records. OSM data is ODbL 1.0 with attribution and share-alike obligations; Map Tunisia repo declares code MIT, map/data ODbL 1.0 derived from OSM. These evidence updates do not clear any operator dataset for public integration. See `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md` and 2026-12-03 handoff.
- **TUM-P0-005:** A research comparison exists, but candidate providers, Tunisia coverage, Arabic/French quality, current terms, usage limits, fallback behavior and on-device performance are not yet validated or approved for production.
- **TUM-P0-008:** Review plan (`docs/research/TUM-P0-008_PRIVACY_SECURITY_REVIEW_PLAN.md`) complete; external PIA, qualified Tunisian legal review, and pre-launch pentest remain open gates before persistent location collection or public launch.
- **TUM-P0-009:** Architecture/provider ADR pack incomplete.
- **TUM-P0-011:** Pro/offline scope, freshness, synchronization, storage, entitlements and licensing remain TBD.
- **Transport coverage:** TRANSTU, STS and SORETRAS remain partial; national stop/shared-transport sources are not resolved across pilot scope.
- **Freshness:** SNCFT timetable validity ends June 2021 and cannot be represented as current without operator-confirmed update.

### Proposed pilot scope (not approved)

Read-only Greater Tunis rail feasibility pilot based only on verified SNCFT records, with historical/scheduled labels for the 2020–2021 baseline; no live claims, public bus/metro/shared transport, location collection, paid/offline entitlements, or launch coverage claim. This remains a recommendation pending rights clearance and owner review.

## Phase 0 work and status

| Task ID | Task | Priority | Status | Owner | Dependencies | Deliverable / acceptance |
|---|---|---:|---|---|---|---|
| TUM-P0-001 | Repository and source-of-truth audit | P0 | REVIEW | Antigravity | None | Active baseline (SDD v0.9, Register v0.8, AGENTS.md, CLAUDE.md), roadmap, handoff log and `docs/adr/` verified. Dashboard refreshed to current baseline and task state; `FILE_INVENTORY.txt` remains stale; `git status`/branch/log later verified by Codex on 2026-12-03 (`main` at `7438657`). |
| TUM-P0-002 | Candidate-area readiness evidence review | P0 | DONE | Data researcher | Confirmed rollout areas; SDD/register | Preliminary desk audit; no area approval. |
| TUM-P0-003 | Transport dataset inventory | P0 | PARTIAL | Data researcher | P0-002 | SNCFT archive profiled; TRANSTU/SNTRI/STS/SORETRAS download scripts created with progress indicators; owner to run locally. |
| TUM-P0-003c | Multi-operator GTFS import | P0 | PARTIAL | Product owner + Antigravity | P0-003; P0-010 | Download and import TRANSTU, SNTRI, STS, SORETRAS, SRT Médenine GTFS. SRT Médenine imported (1,250 stops, 20 routes) and bus routing verified (Medenine ➔ Djerba). TRANSTU download pending. |
| TUM-P0-004 | Data licensing and reuse audit | P0 | IN_PROGRESS | Product owner | P0-003 | Owner authorized internal project work to continue while terms are pending; this is not a blocker to local development. Package/resource IDs and dates are recorded; OTL scope and direct SNCFT URL coverage remain unresolved. Rights stay UNVERIFIED pending official source-specific evidence. |
| TUM-P0-005 | Map/geocoding/routing comparison | P0 | REVIEW | Mapping researcher / Antigravity | P0-002; P0-004 | Produced zero-cost evaluation report (`docs/research/TUM-P0-005_MAP_GEOCODING_ROUTING.md`) covering MapLibre + CartoDB tiles, Photon/Nominatim multilingual geocoding, and OSRM walking routes. Desk research only; report status is PROPOSED. Tunisia coverage, Arabic/French quality, current terms and limits are unverified; rights evidence remains open in the P0-004 dependency. |
| TUM-P0-006 | UX validation and Pro offline detail pack | P1 | BACKLOG | Product/UX designer | P0-001b; P0-005 | Device/RTL/accessibility validation and required offline decisions. |
| TUM-P0-007 | Transport operations research | P1 | BACKLOG | Transport-data researcher | P0-003 | Branch/diversion/rural/taxi evidence handling. |
| TUM-P0-008 | Privacy/security review plan | P0 | DONE | Antigravity (Privacy/security reviewer) | P0-001b | Review plan authored at `docs/research/TUM-P0-008_PRIVACY_SECURITY_REVIEW_PLAN.md`; retention periods kept `TBD` and P-08 marked `PROPOSED`; external legal/PIA gate remains open before persistent GPS collection. |
| TUM-P0-009 | Approved-stack architecture pack | P0 | BACKLOG | Software architect | P0-003; P0-005 | ADR and provider/interface validation; no provider approved by default. |
| TUM-P0-010 | Data/routing feasibility prototype | P0 | DONE | Data/engineering contributor | P0-002–005; P0-009 | Reproducible rail import/query; historical schedule limitations documented. |
| TUM-P0-011 | Pro offline product/technical definition | P1 | BACKLOG | Product/engineering contributor | P0-005; P0-009 | Package matrix, freshness, sync, storage, licensing and entitlement definitions. |
| TUM-P0-012 | Phase 0 gate review | P0 | REVIEW | Product owner | P0-002–011 | Formal review package; no exit approval implied. |

## Engineering remediation stream

The source-code audit is recorded in `docs/CODE_AUDIT_REMEDIATION.md`. These engineering tasks are a separate, owner-authorized implementation stream; they do not approve Phase 0 exit, public data use, production routing, location collection, deployment or monetization.

| Task ID | Task | Priority | Status | Owner | Dependencies | Deliverable / acceptance |
|---|---|---:|---|---|---|---|
| TUM-ENG-001 | Demo trust boundary and passenger-report safety | P0 | REVIEW | GPT-6 (GitHub) | None; active SDD and audit plan | Removed hardcoded journey cards and Explore lines; report submission disabled; FR/AR unavailable and safety disclaimers added. Awaiting local typecheck and Android review. |
| TUM-ENG-002 | Safe GTFS import and data validation | P0 | DONE | Antigravity (Data engineer) | Existing importer/schema review | Shared `tools/data_pipeline/validation/safe_gtfs_import.py` + updated `sncft_importer.py`, `transtu_importer.py`, `download_and_import_transtu.py`, `rfr_importer.py`; temp-DB staging, coordinate/ZIP-path/bounded-download checks, validation report, atomic swap. 11/11 `unittest` fault-injection tests pass (exit 0). |
| TUM-ENG-003 | GTFS calendars, stop identity and fare correctness | P0 | DONE | Codex (Data engineer) | ENG-002 | Calendar/exception evaluation, after-midnight service-date rollover, normalized ranked stop candidates, per-route and stop-zone fares with explicit unknown, and returned source/as-of/confidence fields. 19/19 `unittest` tests pass. Exact alias tables are not added because they are an unapproved proposed data-model addition; fare as-of remains explicitly unknown when the feed provides no effective date. |
| TUM-ENG-004 | Journey-domain engine and deterministic ranking | P1 | BACKLOG | Routing engineer | ENG-003 | Tested direct journeys and real Economic/Fastest/Balanced ranking; transfers are a separately validated increment. |
| TUM-ENG-005 | FastAPI data-backed vertical slice | P1 | BACKLOG | Backend engineer | ENG-002, ENG-003; SDD v0.9 | Versioned API contracts, source metadata, endpoint tests and modular domain boundaries. |
| TUM-ENG-006 | Connect mobile Journey and Explore | P1 | BACKLOG | Mobile engineer | ENG-005 | Typed API client; hardcoded sample records removed from normal flows; loading/empty/error/stale states. |
| TUM-ENG-007 | Reports lifecycle and persistent preferences | P1 | BACKLOG | Backend + mobile engineers | ENG-005; privacy/security review for sensitive workflows | Server-persisted reports and preferences; moderation boundary; no false success. |
| TUM-ENG-008 | Geospatial walking and multilingual stop search | P1 | BACKLOG | Geospatial engineer | Source/coverage validation; ENG-002 | Alias-aware stop search and routed pedestrian distance; straight-line estimates explicitly labeled. |
| TUM-ENG-009 | Automated tests and CI hardening | P1 | BACKLOG | Engineering | Start with ENG-001/002 | Reproducible Python/mobile tests, TypeScript checks, dependency lock and CI gates. |

**Execution rule:** one active executor and one bounded task at a time, following `AGENTS.md`. Do not change the approved architecture or product decisions silently. The SDD's chosen backend direction is Python + FastAPI and PostgreSQL + PostGIS; the approved repository structure places the API under `services/api/`. Provider selection, operational details and any paid infrastructure remain gated by evidence and owner approval.

## Known approval gates

- Verify source-specific authorization and reuse terms before production integration or public redistribution.
- Do not present SNCFT's 2020–2021 service as current without operator-confirmed freshness.
- Review map, geocoding and routing providers for coverage, licenses and costs.
- Complete privacy and qualified Tunisian legal review before persistent location collection.
- Pro/offline entitlements remain TBD.
- Real bus/metro/taxi/live data and public rollout require evidence and owner review.
- SDD v0.9 section 34 (P-01 to P-13) is PROPOSED only. Owner decisions are needed on P-05 (safety-report handling), P-06 (ranking policies), P-07 (referral definition) and P-13 (rail-only pilot versus D-63) before the related work starts.

## Update log

| Date | Agent/tool | Task | Summary | Evidence |
|---|---|---|---|---|
| 2026-12-03 | Codex | TUM-P0-004 / dashboard refresh | Replaced the stale dashboard with responsive overview, roadmap task filters, source-level rights evidence, and a technical local import/query flow. Synchronized catalog IDs/dates and current statuses; kept P0-004 IN_PROGRESS with rights UNVERIFIED under owner authorization to proceed. | `dashboard.html`; `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md`; HTML parser, inline JavaScript syntax and `git diff --check` results recorded in the handoff log; rendered browser preview NOT RUN. |
| 2026-12-03 | Codex | Dashboard branding | Integrated the owner-created MASARI Central Node app icon and favicon; aligned the dashboard highlight color to the logo orange; included the source logo folder in the repository. | `dashboard.html`; `MASARI_app_logo/`; owner correction and local asset inspection recorded in `docs/AI_HANDOFF_LOG.md`. |
| 2026-12-03 | Codex | Dashboard map preview | Replaced the decorative network with an interactive OpenStreetMap embed centered on central Tunis, visible by default, with on-page attribution, tile-policy link, and a no-coverage disclaimer. This dashboard-only preview does not select the production app map provider. | Official OSM embed guidance and [tile usage policy](https://operations.osmfoundation.org/policies/tiles/); `dashboard.html`; online-only behavior and validation recorded in `docs/AI_HANDOFF_LOG.md`. |
| 2026-12-03 | Codex | TUM-P0-004 scope clarification | Recorded that owner-authorized internal work/local prototyping may continue without official terms; rights remain UNVERIFIED. Added comparison of LNDPO Art. 6's commercial/non-commercial condition with the national OTL page's non-commercial, Industry/Mining description. | Official [LNDPO PDF](https://data.gov.tn/documents/9/Licence_nationale_de_donn%C3%A9es_publiques_ouvertes.pdf), [OTL description](https://data.gov.tn/fr/licences-de-r%C3%A9utilisation-des-donn%C3%A9es-publiques-ouvertes/licence-ouverte-tunisienne-de-lindustrie-et-les-mines-open-tunisian-license/); `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md`. |
| 2026-12-03 | Codex | TUM-P0-004 evidence cockpit | Expanded the dashboard rights view with a visual scope-to-artifact diagram, explicit internal-work authorization boundary, eight-row evidence ledger, and client-side search/status/date sorting. No source is marked cleared; the audit remains IN_PROGRESS. | `dashboard.html`; HTML tokenization, inline JS syntax and `git diff --check` passed. Local browser render inspected; live filter reduced TRANSTU query to 1/8 matching row. |
| 2026-12-03 | Codex | Dashboard / engineering publish | Pushed reviewed dashboard, roadmap/handoff, licensing and privacy research, and TUM-ENG-002/003 code/tests to `origin/main` at `109d068`; follow-up copy correction and publish record pushed at `fdff963`. Excluded the unrelated logo bundle and generated Python caches. No transport dataset was published. | Both pushes succeeded; `git ls-remote origin refs/heads/main` confirmed final remote `fdff963555b1231b2516ceeda2d679f04a8a2fc9`; static dashboard checks passed; browser preview NOT RUN. |
| 2026-11-17 | GitHub repository review | TUM-P0-012 | Prepared gate review; summarized evidence, blockers and proposed rail-only boundaries; owner approval not claimed. | Existing roadmap/handoff and research records. |
| 2026-11-17 | GitHub research and repository tools | TUM-P0-004 | Added source-by-source licensing audit; retained OTL labels as unverified rights evidence; marked task blocked pending primary terms and owner action. | `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md`; official catalog/license links. |
| 2026-11-20 | Antigravity | TUM-P0-003c | Imported regional bus GTFS (SRT Médenine: 1,250 stops, 20 routes, 867 stop times) into SQLite (`srt_medenine.db`). Verified routing query engine: MEDENINE CENTRE ➔ HOUMET SOUK returns 4 direct departures (1h 55min, 10 intermediate stops). Multi-modal feasibility (Rail + Bus) proven. | `tools/data_pipeline/sources/tunisia_transport_data/srt_medenine/gtfs_2019-08-01.zip`, `data/processed/srt_medenine.db`; exit 0. |
| 2026-11-20 | Antigravity | TUM-P0-003c | Created `download_and_import_transtu.py` with download progress, retry logic, and SQLite import. Re-verified SNCFT routing prototype (5 direct options Tunis Ville → Borj Cédria, 800 millimes). Dashboard and roadmap updated. | `tools/data_pipeline/sources/download_and_import_transtu.py`; routing output verified exit 0. |
| 2026-11-20 | GPT-6 / GitHub repository review | TUM-ENG-AUDIT | Added a source-code audit remediation plan and a bounded engineering backlog. Corrected the roadmap's current next action and clarified that prior local route-query results are historical prototype evidence, not live service verification. | `docs/CODE_AUDIT_REMEDIATION.md`; static GitHub source inspection only; no code/runtime tests. |
| 2026-11-20 | GPT-6 / GitHub repository tools | TUM-ENG-001 | Removed synthetic journey results and Explore sample routes; disabled simulated passenger-report submission; added explicit FR/AR availability and non-emergency disclaimers. Status REVIEW pending local validation. | JourneyHomeScreen.tsx; TransitExplorerScreen.tsx; PassengerReportsScreen.tsx; messages.ts; static source verification only. |
| 2026-11-26 | Claude Code (Sonnet 5.5) | TUM-ENG-001 / roadmap | Ran mobile validation: `npm ci` and `npm install` fail with ERESOLVE; with `--legacy-peer-deps`, `npm run typecheck` exits 2 with one error (undeclared `react-native-safe-area-context`). Reset TUM-P0-005 DONE to REVIEW, corrected stale branch references, repaired this log table, updated AGENTS.md baseline. | Command output recorded in `docs/AI_HANDOFF_LOG.md` (2026-11-26 entry). |
| 2026-11-26 | Claude Code (Sonnet 5.5) | SDD v0.9 / baseline | Published SDD v0.9 (corrections plus section 34 PROPOSED items) and Decision Register v0.8 (canonical ID D-30 for report classification); archived SDD v0.8 and register v0.7 under `docs/archive/superseded/`; removed the duplicate `gemini/` folder; updated `AGENTS.md`, README, manifest and dashboard labels. | `docs/AI_HANDOFF_LOG.md` (2026-11-26 SDD v0.9 entry). |
| 2026-12-02 | Claude Code (Sonnet 5.5) | TUM-ENG-001 | Fixed mobile dependencies for Expo SDK 57 (declared safe-area-context, screens, linking, constants, react-dom 19.2.3, expo-router ~57.0.29); lockfile updated (react-dom, safe-area-context, screens, scheduler only). `npm ci` exit 0, `npm run typecheck` exit 0. Removed stale `data/apps/mobile/` (16 files, no unique content). `npx expo install --check` crashed, so not used. | Command output in `docs/AI_HANDOFF_LOG.md` (2026-12-02 entry). |
| 2026-12-03 | Antigravity | TUM-P0-001 | Audited active baseline (`SDD_Tunisia_Mobility_Platform.md` v0.9, `Tunisia_Mobility_Decision_Register.md` v0.8, `AGENTS.md`, `CLAUDE.md`), `README_START_HERE.md`, `PROJECT_FILE_MANIFEST.md`, `dashboard.html`, `docs/MASTER_ROADMAP.md`, `docs/AI_HANDOFF_LOG.md`, `docs/adr/`. Confirmed `..\\.git` on `main` (`7438657`); live git CLI `NOT RUN` (PowerShell hung). Documented `dashboard.html` and `FILE_INVENTORY.txt` drift, duplicate README/template files, and nominated `TUM-P0-008` as next Phase 0 TODO. | Inspected files + `../.git/{HEAD,logs/HEAD,refs/heads/main}`; recorded in `docs/AI_HANDOFF_LOG.md` (2026-12-03 entry). |
| 2026-12-03 | Antigravity | TUM-P0-008 | Authored `docs/research/TUM-P0-008_PRIVACY_SECURITY_REVIEW_PLAN.md` covering staged threat-model scope (`D-60`), security baseline (`§14.1`), trip-scoped GPS & non-blanket consent boundaries (`§14.2`, `§28.5`, `NFR-CONN-05`), and retention options / counsel questions (`D-57`). Kept retention periods `TBD` and `P-08` marked `PROPOSED`. | `docs/research/TUM-P0-008_PRIVACY_SECURITY_REVIEW_PLAN.md`, `docs/AI_HANDOFF_LOG.md` (2026-12-03 TUM-P0-008 entry). |
| 2026-12-03 | Antigravity | TUM-ENG-002 | Implemented shared `safe_gtfs_import.py` (temp-DB staging, integrity/FK checks, atomic swap, ZIP traversal/size caps, coordinate validation without `(0,0)` fallback, bounded HTTP download, structured `ImportReport`) and updated all 4 importers (`sncft`, `transtu`, `download_and_import_transtu`, `rfr`). Added 11 fault-injection tests (`python -m unittest discover -s tools/data_pipeline/tests -v`: 11/11 ok, exit 0; `pytest` not installed). | `tools/data_pipeline/validation/safe_gtfs_import.py`, `tools/data_pipeline/tests/test_safe_gtfs_import.py`, `docs/AI_HANDOFF_LOG.md` (2026-12-03 TUM-ENG-002 entry). |
| 2026-12-03 | Codex | TUM-ENG-003 | Added calendar and exception imports/evaluation; Africa/Tunis date defaults and correct multi-day GTFS-time service-date rollover; Unicode-normalized ranked stop candidates with operator/mode context; route/zone fare resolution, TND-only millimes and explicit unknown/unverified provenance fields. | `python -m unittest discover -s tools/data_pipeline/tests -v`: 19/19 passed, exit 0, 38.553s. `tools/data_pipeline/query_journey.py`, `tools/data_pipeline/validation/safe_gtfs_import.py`, `tools/data_pipeline/tests/test_query_journey.py`. |
| 2026-12-03 | Codex | TUM-P0-004 | Refreshed source-specific IDs/dates for TRANSTU, SNTRI and the National Stop Registry; reviewed the National Open Data License and OTL descriptions. Owner instructed project work to proceed and plans in-person contact. Recorded that this owner authorization is not evidence that OTL covers the transport resources or direct SNCFT GPS URL. | Official portal/CKAN pages and API metadata; `docs/research/TUM-P0-004_DATA_LICENSE_AUDIT.md`; owner instruction; no datasets downloaded or published. |

## Current task state

- **Active Phase 0 audit:** TUM-P0-001 — REVIEW; baseline docs and `docs/adr/` verified; `git status --short` verified on 2026-12-03 (local untracked `MASARI_app_logo.zip` / `MASARI_app_logo/` preserved).
- **Completed Phase 0 plan:** TUM-P0-008 — DONE (`docs/research/TUM-P0-008_PRIVACY_SECURITY_REVIEW_PLAN.md`); external Tunisian legal/PIA review remains an open gate before persistent GPS collection.
- **Completed engineering task:** TUM-ENG-002 — DONE (11/11 `unittest` fault-injection tests pass).
- **Completed engineering task:** TUM-ENG-003 — DONE (19/19 `unittest` tests pass; calendar, candidate, zone-fare and explicit-unknown cases covered).
- **Active engineering task:** TUM-ENG-001 — REVIEW; merged into `main`. Dependencies fixed, typecheck passes; Android review pending.
- **Engineering next TODO:** Run the Android (Expo Go) review of Journey, Explore and Reports in French and Arabic from `Tunisia_Mobility_Project_Starter/apps/mobile/` (`npx expo start`) against the ENG-001 acceptance criteria. Mark DONE only after it passes.
- **CURRENT NEXT TODO:** TUM-P0-004 — product owner to record the results of planned in-person operator conversations against the exact package/resource URLs and feed versions, including applicable license clauses and SNCFT direct-URL coverage. Until then, rights remain UNVERIFIED. TUM-P0-012 remains in REVIEW; Phase 0 exit is not approved.
- **TUM-P0-004 review (3 Dec 2026):** Current TRANSTU and SNTRI resource IDs/dates and National Stop Registry package/resource IDs were captured. The national LNDPO text permits commercial and non-commercial reuse with attribution, but records show OTL; official OTL description says Industry/Mining scope and non-commercial. This conflict is not resolved by assuming the general license overrides catalog metadata. The national SNCFT catalog item points to a different `sncft.rar` resource, and current sectoral GTFS listing has no resources; no evidence links the direct GPS feed to a licensed artifact. The product owner has directed project work to proceed and will contact operators in person; the rights evidence itself remains unresolved.
- **Data import follow-up:** TUM-P0-003c remains PARTIAL. The TRANSTU download/import still requires a successful, reproducible local run against a verified source. Do not treat the downloader script or an old local archive as proof of current service.
- **Historical prototype evidence only:** Previous local query runs were recorded for SNCFT Banlieue Sud, SNCFT Sahel Metro, SRT Médenine and a synthesized RFR feed. These results demonstrate that prototype queries ran against those particular local datasets; they do not establish current timetables, live services, national coverage, legal clearance or a production multimodal router.
- **Validation evidence:** See dated TUM-P0-003c/TUM-P0-010 handoff entries and the source-specific dataset inventory. Re-run all checks against the actual local database versions before relying on them.

