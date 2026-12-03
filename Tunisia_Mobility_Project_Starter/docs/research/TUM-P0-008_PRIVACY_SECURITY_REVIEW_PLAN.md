# TUM-P0-008 — Privacy and Security Review Plan

- **Author:** Antigravity (Privacy/Security Reviewer role)
- **Date:** 3 December 2026
- **Status:** REVIEW PLAN COMPLETE — external Privacy Impact Assessment (PIA), qualified Tunisian legal review, and independent penetration testing remain open release gates before persistent location collection or public launch.
- **Sources reviewed:** `AGENTS.md`, `SDD_Tunisia_Mobility_Platform.md` (v0.9: §0.1, §14, §28.5, §30, §32 `SEC-01`–`SEC-06`, §34 `P-08` and `P-05`), `Tunisia_Mobility_Decision_Register.md` (v0.8: `D-30`, `D-43`, `D-54`, `D-57`, `D-60`), `docs/adr/ADR-0001-modular-monolith-and-repository-layout.md`.
- **Cost constraint:** Zero spend; no paid security SaaS, billing accounts, or commercial SDKs authorized.
- **Limitations:** This document is a technical and governance review plan, **not legal advice** and **not** a penetration-test report or PIA sign-off. All legal/retention questions require qualified Tunisian counsel (`D-57`).

---

## 1. Non-Negotiable Scope & Privacy Boundaries

Per SDD v0.9 (§0.1, §14.2, §28.5) and `AGENTS.md` §8:

1. **No all-day or permanent background tracking.**
2. **Guest-first journey planning:** Core route search, stop discovery, basic reports, and critical safety reporting (`D-30` Option C) must work without requiring account creation or GPS permission.
3. **No blanket onboarding consent:** The single onboarding privacy/consent explanation (`SEC-04`) must **not** be treated as authorization for OS location access, background location, notifications, or optional trip contribution.
4. **No persistent location collection before gate clearance:** Persistent `gps_observation_sessions` / `gps_observations` collection must not be enabled in production until `D-57` (PIA + qualified Tunisian legal review) and `TUM-P0-008` legal/technical gates are satisfied.
5. **Strict data separation:** Official data, community reports, device-derived GPS observations, and computed predictions remain distinct evidence records; raw user movement traces must never be exposed publicly (§12, §28.5).
6. **Zero-spend & no pre-emptive ad/tracking SDKs:** Do not install ad SDKs or collect advertising identifiers in the initial implementation (§29.3).

---

## 2. Threat-Model Scope (Staged by Risk — `D-60`)

The threat model covers the modular monolith (`apps/mobile/`, `services/api/`, `PostgreSQL + PostGIS`, `SQLite` offline packages, and `tools/data_pipeline/`) across five trust boundaries:

| Surface / Boundary | Primary Assets & Threats | Required Mitigations (Baseline) | Stage Gate |
|---|---|---|---|
| **1. Public & Guest API (`/api/v1/*`)** | Spoofed reports, self-confirmation sybil attacks, API scraping/DoS, injection/malformed coordinates | Server-side schema/bounds validation (§12.1); idempotency keys; proportional per-user/session/IP rate limits; prevent reporter self-confirmation (§14.3); no raw GPS or secrets in responses | Before Phase 1 beta |
| **2. Authentication, Sessions & Accounts** | Credential stuffing, session hijacking, IDOR on saved journeys/preferences/exports, privilege escalation | Maintained auth provider or vetted passwordless/password flow (no plaintext passwords, §14.1); server-side RBAC (`passenger`, `moderator`, `operator`, `admin`); re-auth for sensitive actions; CSRF protection if cookie sessions used; HTTPS/TLS in transit | Before account-backed features |
| **3. Admin, Moderation & Data Ingestion** | Unauthorized route/fare tampering, corrupted/malicious GTFS ZIPs, unlogged point/reward manipulation | Role separation (`D-54`); human review for high-impact schedule/route/fare changes; immutable `audit_logs` with before/after/actor/reason/rollback (§30.9); bounded/sandboxed archive validation (`AUD-004`/`AUD-019`); immutable idempotent `reward_ledger` (§30.7) | Before admin/importer deployment |
| **4. Trip-Scoped GPS Contribution (`§28.5`)** | Unauthorized session injection, background tracking drift, re-identification of home/work from raw traces, stale queued upload after revocation | Session ownership check (`gps_observations` bound to active/recently ended session + consent version, §30.6); precision/frequency minimization; explicit active indicator + pause/stop control; discard queued offline samples if consent/session revoked (`NFR-CONN-05`) | **Gated:** Before Phase 3 / any persistent GPS collection (`D-57`) |
| **5. Mobile Client & Offline Pro Packages (`D-50`)** | Local SQLite tampering, stale/spoofed offline data presented as live, secret leakage in app bundle | No API secrets in mobile bundle; package version + content hash + `valid_until` age checks; explicit offline/stale labels (`NFR-CONN-03`); server-side entitlement checks once Pro is defined (`TBD`) | Before offline/Pro release |

---

## 3. Staged Security Baseline & Release Gates (`D-60`, `SEC-05`)

Security controls scale with release risk rather than blocking early Phase 0/1 static prototypes:

1. **Stage A — Phase 0 / Pre-Backend Prototype (Current):**
   - No secrets in source control (`AGENTS.md` §8); environment-based configuration only.
   - No real user/location data collected; demo/placeholder states explicitly labeled (`TUM-ENG-001`).
   - Safe local data-pipeline handling: bounded downloads, ZIP path-traversal checks, atomic DB swap (`TUM-ENG-002`).
2. **Stage B — Phase 1 Pilot Beta (Static Transit + Guest/Basic Auth):**
   - Complete STRIDE-style threat model review for `services/api/` and `apps/mobile/`.
   - Automated CI security checks (free OSS linters/dependency advisories, TypeScript/Python static checks).
   - Server-side input validation, rate limiting, RBAC enforcement, encrypted transport (TLS), encrypted-at-rest managed DB where available, and tested backup/restore (`§14.1`, `NFR-REL-05`).
   - Pre-beta security code review of auth, RBAC, report anti-abuse, and importer trust boundaries.
3. **Stage C — Pre-Public Launch & Persistent GPS / Rewards / Pro:**
   - Independent pre-launch penetration test (`D-60`) scoped to API auth/RBAC, IDOR, report/referral anti-abuse, admin console, and mobile storage/API transport.
   - All `Critical` and `High` findings remediated and re-tested before public launch or enabling persistent GPS contribution.

---

## 4. Explicit Trip-Scoped GPS & Consent Boundaries (`§14.2`, `§28.5`, `SEC-01`, `SEC-04`)

| Control Area | Mandatory Design Rule | Status |
|---|---|---|
| **Onboarding disclosure (`SEC-04`)** | Single clear onboarding privacy/consent screen explaining what the app does; **never** acts as blanket consent for OS location, background GPS, notifications, or trip contribution. | Confirmed direction |
| **One-time origin lookup** | Separate, just-in-time OS foreground location permission when user requests "nearby" or auto-origin; manual override must always work without permission. | Confirmed direction |
| **Trip-scoped GPS contribution (`§28.5`)** | Requires explicit opt-in consent tied to a recorded `consent_version` and timestamp; visible active-recording indicator; immediate pause/stop/revoke controls; auto-end/timeout safeguards so sessions cannot run indefinitely. | Confirmed direction; UX/legal review pending |
| **Offline queueing (`NFR-CONN-05`)** | If connectivity drops during an active session, samples may queue locally only under active consent; **must purge/refuse upload** if the user pauses, stops, or revokes consent before sync. | Confirmed direction |
| **Android background location** | Not permitted by default; requires separate technical justification and qualified Tunisian legal review (`§28.5`) before requesting OS background-location permission. | **Gated (`TBD`)** |
| **Advertising personalization (`D-43`)** | Contextual only by default; any personalization requires explicit opt-in and is deferred until post-coverage/trust readiness (`§29`). | Confirmed; ads deferred |

---

## 5. Retention Options & Open Questions for Qualified Tunisian Counsel (`D-57`, `SEC-02`, `SEC-06`)

> **CRITICAL:** Retention periods remain **`TBD`**. Do **not** hardcode or assume numeric retention windows in code or policy until qualified Tunisian legal counsel completes the review below.

### 5.1 Proposed Legal Framework Reference (`SDD §34 P-08` — **PROPOSED, not approved**)

- **`P-08` (PROPOSED — awaiting owner/counsel confirmation):** Name **Organic Law No. 2004-63** on personal data protection and the **INPDP** (*Instance Nationale de Protection des Données Personnelles*) as the baseline compliance framework to verify, including cross-border data-transfer rules against the eventual hosting region (`D-49`), plus consumer-protection and advertising rules for `D-61`.
- *Note:* The citation of Organic Law No. 2004-63 and INPDP above is recorded strictly as a **PROPOSED** item (`P-08`) for qualified counsel to confirm, not as a legal finding.

### 5.2 Retention & Deletion Options to Evaluate with Counsel

| Data Category | Sensitivity | Policy Options for Counsel Review (All `TBD`) | Technical Requirement (`§14.2`, `§30.10`) |
|---|---|---|---|
| **Raw `gps_observations`** | High (movement trace) | Option 1: Ephemeral processing only (discard raw trace immediately after map-matching); Option 2: Short bounded raw retention for quality/anti-fraud, then purge; Option 3: Pseudonymized/coarse aggregate only. | Separate from account identity where possible; hard TTL purge job; never expose publicly. |
| **Guest `journey_searches`** | Medium (origin/dest intent) | Option 1: Anonymous session-only, not linked to user ID; Option 2: Short operational log window for performance/abuse, then aggregate. | Align with `P-07` referral anti-fraud if owner approves `P-07`. |
| **Account & `consent_version` logs** | Medium (identity + legal proof) | Retain while account is active; define post-deletion retention window for legal consent/audit proof vs. erasure (`§14.2`). | Support account export (`GET /api/v1/me/export`, proposed `P-04`) and deletion/anonymization (`DELETE /api/v1/me`, `§30.10`). |
| **Passenger & Safety Reports (`D-30`)** | Medium–High | Separate public/aggregated transit status from reporter metadata; safety-report handling (`P-05`, **PROPOSED**) must define whether reporter IP/device hash is retained briefly for abuse rate-limiting and then purged. | No raw location stored for unauthenticated safety reports unless explicitly approved (`P-05`). |
| **Audit & `reward_ledger` logs** | Low–Medium (integrity) | Append-only operational/financial-style integrity logs (`§30.7`, `§30.9`) — define anonymization of `user_id` upon account deletion so ledger totals remain auditable without retaining PII. | Immutable ledger + compensating reversals (`§30.7`). |

### 5.3 Specific Questions for Qualified Tunisian Counsel (`D-57`, `SEC-06`)

1. Which formal filings, authorizations, or notifications (e.g., under **Organic Law No. 2004-63 / INPDP**, if confirmed under `P-08`) are required before launching (a) guest journey search, (b) user accounts & community reports, and (c) opt-in trip-scoped GPS collection?
2. What exact retention/deletion ceilings apply to raw `gps_observations`, IP/device anti-abuse hashes, and deleted-account audit/reward records?
3. What cross-border transfer restrictions apply if free-tier/low-cost hosting (`D-49`) is located outside Tunisia (e.g., EU/US regions)?
4. What exact Arabic and French consent wording and age/capacity rules are required for onboarding (`SEC-04`), trip-scoped GPS (`§28.5`), and future opt-in ad personalization (`D-43`)?
5. For guest-accessible critical safety reporting (`D-30`), what legal disclaimers and escalation boundaries are required so the platform is never misconstrued as an emergency dispatch service (`P-05`, **PROPOSED**)?

---

## 6. Exit Checklist for `TUM-P0-008` Gate Closure

- [x] Threat-model scope defined across public API, auth/RBAC, admin/importers, trip-scoped GPS, and offline mobile storage (`D-60`).
- [x] Staged security baseline and pre-launch penetration-test gate defined (`D-60`, `SEC-05`).
- [x] Explicit trip-scoped GPS and non-blanket onboarding consent boundaries documented (`§14.2`, `§28.5`, `SEC-04`).
- [x] Retention periods kept `TBD` and `P-08` marked `PROPOSED` with structured legal questions for qualified Tunisian counsel (`D-57`, `SEC-02`, `SEC-06`).
- [ ] **External gate (pending owner/counsel):** Qualified Tunisian legal review and PIA completed before any persistent/background location collection or public launch.
