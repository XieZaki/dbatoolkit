# DBA Toolkit V0.9.1 Acceptance Evidence Ledger

## 1. Document role

This document records evidence, not task status. Task state is maintained only in `DBA_TOOLKIT_V0.9.1_BACKLOG.md`.

Baseline code HEAD: `f840cdc fix(oracle): align emergency SQL and identity presentation`

Package version: `0.9.0`

Baseline date: 2026-10-19

Product target decision: 2026-10-19. A later higher version is not formally supported solely because the target uses `+`; it must have an explicit Profile and feature-specific acceptance evidence.

## 2. Evidence taxonomy

| Evidence level | Meaning |
|---|---|
| `SOURCE_IMPLEMENTED` | Current source contains the path and reviewed contracts. |
| `STATIC_VALIDATED` | Registry/profile/permission/schema/lint/type checks passed for the recorded HEAD. |
| `UNIT_PASSED` | Deterministic unit tests passed without a database. |
| `FAKE_MOCK_PASSED` | Composed fake/mock Adapter or CLI tests passed; this is not real database E2E. |
| `HISTORICAL_E2E_PASSED` | A repository record proves a real database path for its historical code/version/environment only. |
| `CURRENT_HEAD_E2E_PASSED` | The exact recorded HEAD completed the scoped real CLI/database path. |
| `E2E_VERIFIED` | Summary label for a specific database-version-feature/environment real E2E; the record must identify historical versus current HEAD. It never implies all features or versions. |
| `USER_PROVIDED_PARTIAL` | The user observed real behavior, but the repository lacks enough reproducible scope to call the full task current-HEAD E2E. |
| `NOT_VERIFIED` | Required evidence has not been run or recorded. |
| `BLOCKED` | A known prerequisite prevented the evidence path. |

No level implies another unless explicitly recorded. In particular, Unit/Fake does not imply E2E, and historical E2E does not imply current-HEAD E2E.

## 2.1 Official target versus capability state

| Database | Official product target | Current implementation/evidence summary |
|---|---|---|
| MySQL | 5.7 and 8.0+ | 5.7/8.0/8.4 feature Profiles exist for current relational capabilities; verification is feature/version-specific, not blanket. |
| Oracle | 11gR2+ | Listed 11gR2 and modern Profile routes exist for several features; 11gR2 remains largely real-E2E unverified. |
| PostgreSQL | 14+ | Current code retains 13–18 families. PG14–18 overlap the target; PG13 is retained compatibility code outside the target and is not formally promoted. |
| SQL Server | 2008 R2+ | Existing routes cover named 2008 R2–2022 feature families with different evidence; later releases require explicit Profile/acceptance. |
| MongoDB | 4.0+ | Long-term TARGET. Python runtime dependency readiness exists; current Toolkit diagnostic capability is `UNSUPPORTED`/not implemented because no feature Profile/path exists. |
| Redis | 4.0+ | Long-term TARGET. Python runtime dependency readiness exists; current Toolkit diagnostic capability is `UNSUPPORTED`/not implemented because no feature Profile/path exists. |

State interpretation for every row in this ledger:

- `TARGET` is approved scope only.
- `IMPLEMENTED` requires a reviewed feature path/Profile for the named family.
- `IMPLEMENTED` does not imply `E2E_VERIFIED`; the latter requires an actual real database run for the named feature/version/environment and an explicit historical/current-HEAD label.
- `E2E_VERIFIED` is never inferred from source, static checks, unit tests, fake/mock tests, Profile presence, or a product `TARGET` declaration.
- `UNVERIFIED` means target or implementation lacks that acceptance.
- `UNSUPPORTED` requires an explicit feature/version no-route decision and is not a synonym for unverified.

The `+` in a product target does not automatically implement or verify a future release. A newly released family remains target-but-unverified until detection/Profile, SQL/permission/parser contracts where needed, automated checks, and scoped acceptance are complete.

## 3. Baseline offline quality evidence

These commands were run earlier on 2026-10-19 at the same Git HEAD `f840cdc`, before this documentation-only task. They were not rerun for `V091-P0-BASELINE-001`.

| Gate | Result | Classification | Limitation |
|---|---|---|---|
| `python -m pytest -q` | 751 passed, 2 skipped | `UNIT_PASSED` / `FAKE_MOCK_PASSED` according to test markers | Ordinary suite did not enable opt-in database System/Docker tests. |
| `ruff check .` | Passed | `STATIC_VALIDATED` | Style/static lint only. |
| `mypy --strict dba` | Passed for 60 source files | `STATIC_VALIDATED` | Type evidence only. |
| `dba validate` | Passed; 4 local entries and 103 SQL scripts | `STATIC_VALIDATED` | Registry/profile/config validation; no database connection. Local Inventory values are not recorded here. |
| tracked-file Secret Scanner | Passed | `STATIC_VALIDATED` | Scans Git-tracked files only and does not prove untracked/local files are secret-free. |

## 4. SQL Server evidence baseline

| Capability | Current source and automated evidence | Historical real E2E | Current-HEAD real E2E | Known limits / required evidence |
|---|---|---|---|---|
| Slow / Blocking | `SOURCE_IMPLEMENTED`; Version-Aware Slow profile, requests/sessions/transactions/connections, blocking graph, bounded report; current offline suite passed. | `docs/VERIFICATION_V0_3.md` and `docs/audits/test-report-v0.9.0.md` record SQL Server 2022 real paths at earlier commits. | `NOT_VERIFIED` after `f840cdc` as a formal full run. | Old SQL Server families and recent shared P0/report changes need scoped current evidence; historical results remain valid only for their versions/commits. |
| Plan version route and permission | `SOURCE_IMPLEMENTED`; Resolver binds reviewed SQL, version-specific permission, parser, and support state; mismatch/ambiguity/cache-miss tests exist. | Post-status in `docs/design/execution-plan-capability-safety-audit-v0.9.1.md` records the earlier SQL Server 2022 route evidence. | `CURRENT_HEAD_E2E_PASSED` for SQL Server 2022 `16.0.4305.5`: profile, permission preflight, cache-miss degradation, cached/current plan retrieval and outputs are recorded below. | Permission-denied live degradation and complete account-security classification remain unverified; no generalization beyond the tested scope. |
| Representative cached Plan retrieval | `SOURCE_IMPLEMENTED`; plan request/cache Registry SQL and bounded Showplan parser exist. | `docs/VERIFICATION_V0_4.md` records SQL Server 2022 representative cached plans on the earlier path. | `CURRENT_HEAD_E2E_PASSED` for SQL Server 2022 `16.0.4305.5`, `sqlserver_plan_shared`, the recorded monitor identity, and AdventureWorks2022 only; detailed Stage A/B record below. | Does not generalize to other versions, accounts, databases, or features; monitor account security classification remains `UNKNOWN`. |
| Disk-Growth | `SOURCE_IMPLEMENTED`; current Version-Aware route and automated tests exist. | `docs/VERIFICATION_V0_8.md` and later profile records include SQL Server 2022 real evidence. | `NOT_VERIFIED` as part of a post-`f840cdc` four-database run. | One snapshot is current state, not growth rate. Older families remain unverified. |
| Replication | `SOURCE_IMPLEMENTED`; AG route, permission, parser, analyzer, and report tests exist. | `docs/audits/test-report-v0.9.0.md` records SQL Server 2022 `NOT_CONFIGURED` with complete evidence. | `NOT_VERIFIED` after `f840cdc`. | SQL Server 2008 R2 is unsupported for AG; older supported AG families lack broad real E2E. |

## 5. PostgreSQL evidence baseline

The official PostgreSQL product target is 14+. Current source still contains PostgreSQL 13–18 Profile families. PG14–18 overlap the target; PG13 is retained existing compatibility code outside the current target and is not a formal support or verification claim. PG12/13 are not current target versions, but this scope decision does not delete existing code or retroactively change historical evidence.

| Capability | Current source and automated evidence | Historical real E2E | Current-HEAD real E2E | Known limits / required evidence |
|---|---|---|---|---|
| Slow / Blocking | `SOURCE_IMPLEMENTED`; pg_stat_activity/locks/transactions, identity, blocking graph, required/optional evidence, and action-safety tests exist. | PostgreSQL Docker/system records include Slow paths before the latest P0.1 fixes. | `NOT_VERIFIED` after `f684271` and later shared changes. | PID reuse needs backend_start/transaction identity recheck; visibility depends on monitor permissions. |
| P0.1 transaction/action safety fixes | `SOURCE_IMPLEMENTED`; `dba/postgresql_slow.py`, Incident/Presenter, and targeted automated tests changed in `f684271`. | No repository record proves the complete post-fix real path. | `NOT_VERIFIED`. | `V091-P0-FOURDB-004` must record blocking, non-blocking, incomplete evidence, output, and cleanup if a safe target is available. |
| Disk-Growth | `SOURCE_IMPLEMENTED`; database/relation/slot/archive/transaction profiles and tests exist. | PG16.15 real evidence exists in V0.8 and later system records. | `NOT_VERIFIED` after `f840cdc`. | Database protocol does not provide reliable pg_wal filesystem size; cumulative temp counters are not current rates. |
| Replication | `SOURCE_IMPLEMENTED`; primary/standby/slot/receiver/archiver routes and tests exist. | V0.9.0 records PG16.15 real evidence. | `NOT_VERIFIED` after `f840cdc`. | A single snapshot is not a trend; replay timestamp and no-standby semantics require context. |
| Top SQL / pg_stat_statements | No Toolkit Top SQL Profile/Collector. | None. | `NOT_VERIFIED`. | Extension may be used only when already configured; Toolkit never installs/enables it. |

## 5.1 PostgreSQL target/evidence boundary

| Version family | Product state | Implementation state | Verification state |
|---|---|---|---|
| PostgreSQL 12 | Outside current target | No current declared family in `dba/versioning.py` | No current claim. |
| PostgreSQL 13 | Outside current target | Existing compatibility Profile code retained | Historical/Fake evidence does not make it formally supported. |
| PostgreSQL 14–15 | `TARGET` | Existing Profile routes for current features | `UNVERIFIED` on real current-HEAD instances unless a feature-specific record says otherwise. |
| PostgreSQL 16 | `TARGET` | Existing Profile routes | Historical PG16.15 E2E exists for named features; current-HEAD scope remains separately recorded. |
| PostgreSQL 17–18 | `TARGET` | Existing Profile routes with feature-specific variants | Mostly automated/static evidence; real matrix remains `UNVERIFIED`. |
| PostgreSQL 19+ | Covered only as future product direction by 14+ | No automatic route | Requires new Profile and acceptance before formal support. |

## 6. MySQL evidence baseline

| Capability | Current source and automated evidence | Historical real E2E | Current-HEAD real E2E | Known limits / required evidence |
|---|---|---|---|---|
| Slow / Blocking | `SOURCE_IMPLEMENTED`; 5.7/8.0/8.4 profile variants, sessions/current statements/transactions/locks, and action safety tests exist. | MySQL 8.0.46 historical Slow and MySQL 8.4.11 V0.9.0 system evidence exist. | `NOT_VERIFIED` after recent P0/MySQL changes. | Sleep is not an idle transaction without InnoDB transaction evidence. |
| Recent SQL | `SOURCE_IMPLEMENTED`; bounded blocker-directed `events_statements_history` path, redaction, fallback, and report tests exist. | No formal real record for this current feature. | `NOT_VERIFIED`. | Consumer state, ring-buffer overwrite, permissions, and connection/thread identity must be tested; recent history is not digest Top SQL. |
| Wait Detail | Current collector can preserve partial evidence and use reviewed fallback when the wait consumer is unavailable. | V0.9.0 MySQL 8.4.11 reported Slow `DEGRADED/PARTIAL` because current wait detail was unavailable. | `NOT_VERIFIED` after current fixes. | Missing wait detail must remain partial, not zero/healthy. |
| Digest Top SQL | Not implemented. | None. | `NOT_VERIFIED`. | `events_statements_summary_by_digest` belongs to Phase 2; do not confuse it with recent statements. |
| Disk-Growth | `SOURCE_IMPLEMENTED`; version-specific binlog configuration and bounded size evidence exist. | MySQL 8.4.11 real evidence exists in V0.8 and later records. | `NOT_VERIFIED` after `f840cdc`. | Binlog total is not growth rate; rows examined is not physical read. |
| Replication | `SOURCE_IMPLEMENTED`; exact legacy/modern SHOW routes and alias parsers exist. | V0.9.0 records MySQL 8.4.11 `NOT_CONFIGURED`/partial evidence. | `NOT_VERIFIED` after `f840cdc`. | Query failure cannot be interpreted as no channels; old versions remain Fake-only. |

## 7. Oracle evidence baseline

The old V0.9.0 ORA-01045 record and the user's later real blocking exercise are both retained. Neither overwrites the other because they cover different accounts, dates, code paths, and evidence scope.

| Capability | Current source and automated evidence | Historical/user real evidence | Current-HEAD real E2E | Known limits / required evidence |
|---|---|---|---|---|
| Slow / Blocking base | `SOURCE_IMPLEMENTED`; session/request/transaction/lock capability routes, RAC degradation, identity, and action-safety tests exist. | `docs/VERIFICATION_V0_7_1.md` records Oracle Free 23 historical full Slow/blocking E2E. | `NOT_VERIFIED` after the latest P0.1/P0.2 fixes. | Historical pass does not prove the latest presentation/identity path. |
| P0.1 / P0.2 fixes | `SOURCE_IMPLEMENTED`; commits `f7375b3`, `5266bfa`, and `f840cdc` improve current/previous SQL, XID, V$TRANSACTION time source, identity quality, action status, CLI/HTML/JSON. Automated tests passed at baseline. | `USER_PROVIDED_PARTIAL`: on 2026-10-19 the user observed a real root blocker, XID, blocking chain, and manual action reference. Exact reproducible command/environment/full acceptance record is not yet in the repository. | `NOT_VERIFIED` as formal complete current-HEAD E2E. | `V091-P0-ORACLE-002` must preserve the user evidence, record exact scope, and verify baseline/blocking/incomplete paths without executing KILL. |
| V0.9.0 Oracle system path | Source existed at that historical commit. | `docs/audits/test-report-v0.9.0.md` records endpoint/driver/alias availability but ORA-01045 due to missing CREATE SESSION; dependent queries were skipped. | Not applicable as a current pass. | This is a historical account-permission blocker, not evidence that Oracle functionality failed or that later evidence is invalid. |
| Disk-Growth | `SOURCE_IMPLEMENTED`; Version-Aware core/optional routes and automated tests exist. | V0.8 records Oracle 23 historical E2E; later Phase D system evidence reached version/permission gate and recorded four missing required core grants. | `NOT_VERIFIED` after `f840cdc`. | Current route requires explicit direct object grants; no automatic grant. |
| Replication | `SOURCE_IMPLEMENTED`; 11gR2/12.1 legacy and modern Data Guard routes have static/Fake coverage. | No complete real current route record; V0.9.0 account could not connect. | `NOT_VERIFIED`. | Oracle 11gR2 remains explicitly not E2E verified. |
| Plan Collector | Not implemented. Current SQL_ID/child/cursor statistics are not a plan collector. | None. | `NOT_VERIFIED`. | `PLAN-PC-001` is a future design/permission feasibility task; no default AWR/ASH or re-execution. |

## 8. Cross-cutting foundation evidence

| Foundation | Source/automated evidence | Real/platform evidence | Current limitation |
|---|---|---|---|
| Credentials and encrypted/session security | Providers, encrypted store, agent/session, fail-closed tests; baseline suite passed. | Historical Windows/local workflows exist. | Real Linux peer-UID/socket and broader platform verification remain incomplete. |
| Inventory / Connection Profile | Strict schema, directory precedence, sensitive-field rejection, connection resolver, tests. | Used by historical System tests. | Local Inventory is ignored and must never be treated as repository configuration. |
| Permission Registry / Preflight | Four-database definitions, feature readiness, account security, consistency tests. | Historical target-specific readiness records exist. | Preflight is conservative evidence, not proof of all database permissions. |
| SQL Registry | Reviewed/read-only metadata, digest recheck, timeout/row bounds, validation. | Historical real queries used Registry paths. | Static checks do not prove absence of function side effects; least privilege remains final boundary. |
| Offline Runtime / Wheelhouse | Manifest, extras, locks, bootstrap/upgrade/rollback tests/docs. | Windows is primary recorded host. | Linux and old native driver/TLS matrices remain incomplete. |
| Reporting | Shared bounded console/JSON/HTML and `.sqlplan` handling; automated escaping/redaction/omission tests. | Historical system reports exist. | Business literals cannot be claimed fully anonymized; reports remain sensitive. |

## 8.1 MongoDB and Redis long-term target boundary

| Database | Target | Current capability | Evidence state | Required before formal feature support |
|---|---|---|---|---|
| MongoDB | 4.0+ | Driver/runtime packaging readiness only; no Toolkit diagnostic Adapter/Profile/Collector/Analyzer contract is claimed. | Product target is `UNVERIFIED`; current diagnostic feature is `UNSUPPORTED`/not implemented. | User-approved feature scope, version detection/Profile, read-only/minimum-permission design, bounded collection, tests, and real acceptance. |
| Redis | 4.0+ | Driver/runtime packaging readiness only; no Toolkit diagnostic Adapter/Profile/Collector/Analyzer contract is claimed. | Product target is `UNVERIFIED`; current diagnostic feature is `UNSUPPORTED`/not implemented. | User-approved feature scope, version detection/Profile, read-only/minimum-permission design, bounded collection, tests, and real acceptance. |

## 9. Next evidence requirements

### `V091-P0-ORACLE-002`

#### 2026-10-20 current-HEAD preparation result

| Item | Result |
|---|---|
| Exact Git HEAD | `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (`fix(oracle): align emergency SQL and identity presentation`) |
| CODE COMPLETE / implementation | P0.2 source paths are present at this HEAD in `dba/oracle_slow.py`, `dba/incident.py`, `dba/oracle_slow_reporter.py`, Oracle Registry SQL, and CLI/reporting; no business code was changed in this task. This is not real E2E evidence. |
| AUTOMATED TESTS | `.venv\Scripts\python.exe -m pytest -q tests/test_oracle.py` — **47 passed** on Python 3.12.14. Offline Fake/unit evidence only; not database E2E. The default Python launcher could not start, so the project virtual-environment interpreter was used. |
| Existing isolation evidence | `docs/VERIFICATION_V0_7_1.md` documents a historical Oracle Free 23.0 single-instance `FREEPDB1` test and cleanup. `docs/audits/test-report-v0.9.0.md` later records a missing-`CREATE SESSION` blocker for a different account/path. Both remain historical and do not establish the current target state. |
| Current target readiness | Docker CLI was present, but `docker ps` could not connect to the Docker Desktop Linux engine pipe. An ignored local Oracle Inventory candidate has a version-family declaration inconsistent with the historical Free 23 evidence; neither establishes current database version or authorization. No credential alias or password was read or recorded. |
| REAL E2E VERIFIED | **No.** There is no current-HEAD Oracle real E2E pass. |
| REAL E2E PENDING | `BLOCKED`. No database connection, container start, test-object creation, SQL workload, grant, or cleanup operation was attempted. |
| Blocker to clear | Confirm an available isolated target and exact service/PDB/instance, current Oracle queried version, explicit authorization for the disposable fixture/actors and DML workload, owner-provisioned permissions, approved credential alias, offline client readiness, and cleanup owner/window. |

The task is not E2E-verified. The prior user-provided real blocking exercise remains `USER_PROVIDED_PARTIAL` and is not overwritten or promoted.

#### Historical Phase 0 scheduling note (2026-10-20; superseded by §10)

At this point in the chronology, the Oracle prerequisites above remained unresolved and `V091-P0-ORACLE-002` was blocked; it did not globally block Phase 0. This records the state before the later Docker-lab authorization and current-HEAD run. The subsequent §10 evidence supersedes this blocker state without rewriting the earlier runbook or the 47-test offline evidence.

#### Prepared isolated E2E runbook (not executed)

This is a gated procedure, not authorization to connect. Run only after the user approves the exact disposable Oracle service/PDB, Oracle version, test window, and cleanup owner. Production endpoints are categorically out of scope. Do not use production credentials or run workload SQL there. The Toolkit monitor account remains least-privilege/read-only; Toolkit must never execute `KILL`, `ALTER SYSTEM`, `COMMIT`, `ROLLBACK`, grants, DDL, or DML. Only the separate test driver may operate on the explicitly approved disposable fixture.

**Existing code/test evidence inspected:** `tests/test_oracle.py` includes blocking graph/RAC/cycle and missing-root cases, correlated transaction identity/XID and `V$TRANSACTION.START_DATE`, missing/mismatched/truncated evidence suppression, current-versus-previous SQL distinction, and shared CLI/HTML/JSON action-gate tests. Relevant test names include `test_oracle_chain_victims_sleep_and_long_sql_are_separate`, `test_oracle_root_gate_requires_correlated_transaction_identity`, `test_oracle_truncated_transaction_sample_is_observed_but_not_verified`, `test_oracle_previous_sql_context_is_explicit_and_duration_matches_html`, `test_oracle_suppression_is_shared_by_cli_html_and_json`, and `test_oracle_allowed_reference_is_identical_across_cli_html_and_json`. The existing `tests/integration/run_oracle_verification.ps1` / `verify_oracle.py` are historical V0.7.1 fixtures, not approved current-HEAD commands: the PowerShell wrapper targets a fixed lab instance, uses privileged setup, creates users/table, and runs `pip install` from the Internet. Do not run them unchanged; use a reviewed, pinned, offline client/harness and unique test identifiers after authorization.

**Gates and sequence:**

1. Before touching a database, record `git rev-parse HEAD`, worktree status, package version, and run the offline Oracle regression set (`python -m pytest -q tests/test_oracle.py`). This is not E2E evidence. Check that the selected Oracle server is disposable (dedicated disposable PDB/container, not merely a schema on a shared/production service), identify service/PDB and version/edition, confirm credentials are supplied through the configured credential provider, and confirm the test client has no network/package-install step. If any condition is unclear, stop.
2. Have the isolated-environment owner provision, outside Toolkit, a unique test owner/table and separate test actors plus a monitor account with only the reviewed direct read grants for the Oracle Slow Profile. Do not add grants automatically. Store secrets only in the approved credential provider; use a temporary Inventory with aliases, not passwords. Reserve output under a private temporary directory excluded from Git.
3. With actors disconnected, inspect the read-only permission assessment using `dba --inventory <temporary-inventory> permissions <database-id> --feature slow`; confirm required direct grants and account/role safety, and do not use grant-generation options. Then run `dba --inventory <temporary-inventory> test-connection <database-id>` and `dba --inventory <temporary-inventory> diagnose <database-id> slow --report <private-temp>/baseline.html`. Require successful readiness, zero observed blocker roots, no `ROOT_BLOCKER` action text, bounded offline HTML, and no credential markers. Save sanitized metadata only.
4. For the blocking case, use only the dedicated disposable fixture table with two pre-seeded rows. Actor A updates row 1 and holds its transaction; actor B updates row 2, then attempts row 1; actor C attempts row 2. This establishes A → B → C (two lock edges) without changing application data. Use bounded client call timeouts and explicit coordinator signals confirming each lock/wait before sampling. The monitor performs only `dba ... diagnose ... slow --format json --report <private-temp>/blocking.html`; also capture a normal console run. Never execute the displayed ReferenceCommand. Check exactly one Root Blocker, at least two blocked victims with direct/indirect counts, transaction XID (`XIDUSN:XIDSLOT:XIDSQN`), start time sourced from `V$TRANSACTION.START_DATE`, root `INST_ID/SID/SERIAL#`, and distinct SQL identity/context: root `PREV_SQL_ID`/previous SQL is not relabeled current SQL; waiting actors' current SQL is associated with their own session identities. Verify the text-only action is gated by complete correlated identity and says Toolkit did not execute it.
5. Compare normalized evidence across console, JSON, and HTML: same sampled root identity, XID/start-time source, blocker chain/counts, current/previous SQL availability labels, and action `AVAILABLE`/`SUPPRESSED` status. HTML must be self-contained and bounded; outputs must contain no passwords or unrelated SQL. Raw SQL and identifiers are sensitive, so retain only sanitized excerpts/hashes and controlled local artifacts.
6. Exercise fail-closed paths before live workload cleanup: offline Fake tests must cover absent/conflicting session identity, transaction address mismatch/missing transaction, and truncated core evidence, and prove action suppression in CLI/JSON/HTML. If real truncation is additionally authorized, make a temporary copy of the SQL Registry under the private temp directory, lower only the copied Oracle collector row limit, invoke via `--sql-root <temporary-copy>`, and verify `truncated`/incomplete evidence suppresses the reference. Never edit the repository Registry for this test. Missing identity should use the existing Fake fixtures unless a safe, reproducible isolated-server mechanism has been separately approved; do not revoke shared grants just to manufacture a failure.
7. Cleanup in `finally`: release root A with client-side `ROLLBACK`; this should unblock B, then C; ensure both worker calls return within timeout, issue client-side `ROLLBACK` on each actor connection, close all connections/cursors, verify no test sessions remain, and drop only the uniquely named disposable fixture objects/users if their owner approves. No DBA-side KILL. If rollback/cleanup fails, stop and escalate to the isolated-environment owner; do not broaden cleanup to other sessions or objects.
8. Record exact HEAD, target type/version/edition/service scope, driver version/Thin mode, Profile, monitor direct grants/roles, sanitized command shapes, scenario results, output consistency, cleanup result, and any skipped case. Mark only the tested feature/version/environment `CURRENT_HEAD_E2E_PASSED`/`E2E_VERIFIED`; leave all untested targets/features `UNVERIFIED`. User-provided partial evidence remains separately labeled and is not overwritten.

The single documented invocation shape after approval is `dba --inventory <temporary-inventory> [--sql-root <reviewed-temporary-registry-copy>] diagnose <database-id> slow [--format json] --report <private-temp>/<case>.html`; the console case omits `--format json`. Do not run an invocation until the approval gate above is met.

- Exact Git HEAD, Oracle product version/edition, single-instance/RAC status, driver, service, Profile, direct permissions, and test account roles.
- No-block baseline and an approved disposable A→B→C or equivalent blocking chain.
- Root identity: INST_ID/SID/SERIAL#, logon/session identity, XID, V$TRANSACTION start-date source, current/previous SQL availability, direct/indirect victim counts.
- Complete versus missing/truncated/optional evidence behavior and ReferenceCommand suppression/display; `Toolkit Executed: NO`.
- Chinese CLI, JSON, offline HTML, redaction, report bounds, exit behavior, rollback, actor/session/object cleanup.
- The monitor account remains read-only and never executes KILL, GRANT, DDL, or DML.

### `V091-P0-PLAN-003`

The environment-gate, pre-unlock, and Stage A sections below are contemporaneous historical records and remain unchanged. They are superseded as the current Plan-003 result by the credential-provider recovery and Stage B current-HEAD record dated 2026-10-20 at the end of this section. The current task state is maintained only in Backlog.

#### 2026-10-20 environment gate result (preparation only; no database access)

| Item | Result |
|---|---|
| Exact Git HEAD | `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (`fix(oracle): align emergency SQL and identity presentation`). |
| Local Inventory metadata | An ignored local Inventory entry identified the approved SQL Server 2022 test target and its monitor credential alias; no username/password was read or recorded. The Inventory is local-only and is not part of this repository. Metadata alone does not prove the current service is disposable. |
| Historical target/version/driver | `docs/audits/test-report-v0.9.0.md` records SQL Server Developer `16.0.4305.5`; `docs/design/execution-plan-capability-safety-audit-v0.9.1.md` records pyodbc 5.3.0 and ODBC Driver 17 fallback. The Plan permission assessment was `READY` with `VIEW SERVER PERFORMANCE STATE`. These facts are historical and were not refreshed against the current instance. |
| Historical Plan fixture | `docs/VERIFICATION_V0_4.md` records a separate one-time disposable Docker SQL Server `16.0.4295.3` run using Python 3.12.15, pyodbc 5.3.0 and ODBC Driver 18; it reports fixture cleanup. The existing `tests/integration/verify_plan_sqlserver.py` and `plan_fixture.sql` create a workload login/table/index and later drop them. They were inspected but not run; the old `plan --session` route is not by itself proof of the current Version-Aware path. |
| Current isolation availability (initial sandboxed check) | Docker metadata inspection failed with permission denied in the initial execution context. A later metadata-only check after user confirmation is recorded below. |
| Current version / ODBC / test principal / live permissions | `NOT_VERIFIED` for the current instance. Historical values above must not be promoted. |
| Automated tests | Not run in this preparation-only turn. Prior audit records 111 targeted Plan/version/permission tests and quality gates, but they were not rerun. |
| Database access / writes / captured SQL | No database connection; no database read or write; no captured SQL executed. Credentials were not accessed. |
| Real E2E | `REAL_E2E_PENDING` / `BLOCKED`; current-HEAD Version-Aware representative cached-plan verification remains incomplete. |
| Blocker / required next step | Confirm an available isolated SQL Server target and explicitly confirm the exact test object/workload, cleanup boundary, and authorization. Then re-check actual server version, driver, Profile, principal and direct permissions before any live validation. |

No software Bug was opened: the stopping condition is unavailable/unconfirmed test infrastructure and scope, not an identified code defect. This record does not alter Oracle's independent blocked status or authorize any database operation.

#### Follow-up container identity and isolation review after user confirmation (2026-10-20)

| Item | Result |
|---|---|
| Container identity/runtime | Read-only Docker metadata matched the user-confirmed SQL Server 2022 test instance. |
| Network | The port was published beyond loopback, so this was not network-isolated by binding alone. Reachability remained dependent on host/network controls. |
| Data mounts | Persistent database and backup mounts were present; their contents were not inspected. |
| Credentials / live account | A local monitor credential alias was configured; no secret was read. The actual current principal and permission grants had not yet been refreshed from the database. |
| Decision | Container identity was confirmed, but network exposure, persistent mounts, and unrefreshed monitor permissions left the data/exposure boundary unresolved. Stop before database access until the user confirms these are acceptable for the isolated test scope and confirms the monitor principal/permission boundary. |
| Operations performed | Docker metadata only. No SQL Server connection, database read/write, credential access, query execution, object change, or test run. |

#### Stage A resumed after user confirmation (2026-10-20; stopped before DB connection)

| Item | Result |
|---|---|
| Authorization scope | User approved read-only environment checks and existing Plan Registry reads for the confirmed local SQL Server 2022 test instance only. No other Inventory asset or database was selected. Network publication, mounts, and volumes were left unchanged. |
| Inventory path/identity | The ignored local Inventory loaded offline and resolved one SQL Server 2022 test target with a monitor alias; local show selected ODBC Driver 17. No database connection was made by `show`. |
| Local client driver | `.venv/Scripts/dba.exe ... driver-info --json` reports Python 3.12.14, pyodbc 5.3.0, ODBC Driver 17 selected and Driver 18 absent. This describes the local client, not a server handshake. |
| Credential retrieval | The configured credential route reported `CredentialUnavailable` in this execution context because interactive unlock was required. No password/master password was requested in chat, retrieved, displayed, or modified. |
| Current server identity/version and live permission preflight | Not run because the existing encrypted credential session is locked. No fallback credential source was used. Historical `16.0.4305.5` and `VIEW SERVER PERFORMANCE STATE` readiness remain historical only. |
| Plan Registry, CLI/JSON/HTML, `.sqlplan` | Not run; no Plan query/report/artifact generated. Current cache hit, cache miss, permission degradation, and identity association remain pending. |
| Database writes/captured SQL | None. No SQL Server connection or query was performed; no captured SQL executed; no objects changed. |
| Risk record | The test service remained published beyond loopback; this is retained as an independent lab risk. Persistent data and backup mounts were not accessed or changed. |
| Status | `REAL_E2E_PENDING` / `BLOCKED` until the user unlocks the existing encrypted credential session locally. After unlock, resume only read-only checks and existing Plan reads. |

This environment gate does not imply a Plan code defect. No Bug was opened, and no database operation was attempted.

#### Stage A resumed after user unlock (2026-10-20; read-only loopback E2E partial)

| Item | Result |
|---|---|
| Exact Git HEAD / package version | `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (`fix(oracle): align emergency SQL and identity presentation`); package version remains `0.9.0`. |
| Authorized target | Only the user-confirmed local SQL Server 2022 test target was used. The configured monitor alias returned `READY` via the OS credential provider; no credential value was retrieved into output or recorded. No other asset/host was contacted. |
| Live server identity | Existing `server-info` Registry Collector reported SQL Server 2022 Developer Edition on Linux, product version `16.0.4305.5`, product level `RTM`, and no named instance. This matched the expected SQL Server 2022 test target. Host/container identifiers are intentionally omitted. |
| Client / profile | Python `3.12.14`, pyodbc `5.3.0`, ODBC Driver 17 selected (Driver 18 absent). The live detected family and Version-Aware Plan profile were `2022` / `sqlserver_plan_shared`; Permission Profile `sqlserver_plan_2022`; parser contract `sqlserver_showplan_v1`; version status `VERIFIED`, support `SUPPORTED`. |
| Permission/security readiness | Plan preflight `READY`, with `VIEW SERVER PERFORMANCE STATE` available and no missing required privileges. Account-security classification remained `UNKNOWN`; no role or permission changes were attempted. The connection configuration reported `Encrypt=no` and `TrustServerCertificate=yes`; ODBC 17 compatibility warning remained. These are recorded limitations, not changed here. |
| Read-only sequence and time | 2026-10-20 18:59–19:01 Asia/Shanghai: credential readiness, `check`, `server-info`, `active-sessions`, and `diagnose plan` commands were run against the approved test target. The Plan queries were the current reviewed `plan_request` and `plan_cached` Registry scripts. |
| Existing-session candidate | Only one non-Toolkit session was visible: session 53, `SQLServerCEIP`, sleeping, zero open transactions. No active user request was observed. Plan request Registry returned zero rows; cached Plan Registry returned one candidate row, but no reusable Showplan XML. Result: `PLAN_NOT_AVAILABLE`, `plan_available=false`, `metrics_scope=cached_last_execution`, `operator_count=0`, confidence `UNKNOWN`. Do not promote this to a representative plan/cache-hit verification or infer a defect. |
| Output agreement / artifact | Human CLI incident summary reported missing Plan evidence and no session termination command; structured JSON reported `PLAN_NOT_AVAILABLE`; generated offline HTML reported unavailable Plan evidence and had no external resource references. No `.sqlplan` was generated. Generated reports remain local, ignored, and potentially sensitive; report paths are not recorded here. |
| Writes / captured SQL / cleanup | Toolkit executed only reviewed read-only metadata and Plan Registry queries. Captured SQL was **not** executed. No DDL/DML, object creation, KILL, DBCC, transaction control, container/network/mount change, or backup-mount access occurred. No test objects or transactions were created, so no database cleanup was required. No `.sqlplan` file was emitted. |
| Automated tests | No tests were run in this E2E turn. This record is live read-only E2E evidence, not a new unit-test run. |
| Result / remaining acceptance | `E2E_PARTIAL`; task remains `E2E_PENDING`. Current identity/version/Profile/permission routing and unavailable-plan degradation are observed. A representative cached-plan hit, active-request plan, permission-denied live degradation, and artifact behavior with an actual `.sqlplan` remain unverified. Stage B requires a separate exact workload/object/cleanup proposal and explicit user approval; do not run a workload to force a cache hit. |
| Environment risk | The test service remained published beyond loopback as previously inspected. This remains a separate security risk; local Toolkit access does not authorize remote access. Persistent data and backup mounts remained untouched. |

**Follow-up connection gate:** the live check exposed `Encrypt=no` with `TrustServerCertificate=yes`, which does not meet `docs/PROJECT_RULES.md`'s SQL Server requirement for explicit encryption and certificate validation. No settings were changed. Do not make further live DB connections until the local runtime is configured compliantly, or the user explicitly approves the exact loopback-only unencrypted exception. This gate is independent of the pending test-workload approval.

No Bug was opened: a plan-unavailable result for the only visible system session is not evidence of a broken Plan feature. Oracle `V091-P0-ORACLE-002` remains independently blocked and unchanged.

#### Stage B preparation (2026-10-20; static review only, not authorized to connect)

**TLS source audit**

| Layer | Static finding |
|---|---|
| Effective source | Ignored local Inventory for the SQL Server test asset has `connection.encrypt: false` and `connection.trust_server_certificate: true`. This is the direct source of the Stage A effective values. No password/credential values were inspected or recorded. |
| Precedence | `dba/cli.py::_effective_settings` applies `resolve_connection_settings`; `dba/connection.py::resolve_connection_settings` validates the instance options and `dataclasses.replace`s the runtime defaults, so per-instance Inventory overrides runtime. The local `config/runtime.yaml` has secure defaults `encrypt: true`, `trust_server_certificate: false`; `dba/settings.py::SQLServerSettings` has the same secure code defaults. |
| Adapter / driver | `dba/sqlserver.py` explicitly emits both ODBC keywords from effective settings. Driver selection prefers ODBC 18, then 17. Stage A observed ODBC 17 selected and ODBC 18 absent. Current connection option allowlist does not support `HostNameInCertificate`; avoid relying on that Driver-18-only keyword. |
| Documentation discrepancy | `README.md` still states an isolated target may opt into `Encrypt=no` and says the Docker test entry is ready to connect. That wording is not authorization under the user's current decision and must not be used to bypass TLS. It remains for the later docs-fact task; README was not changed in this static-only turn. |

**TLS remediation proposal (no change made)**

1. Keep both client and server authentication checks enabled. Provision a CA-issued, valid server-authentication certificate for the SQL Server 2022 Linux instance, with the canonical client DNS name in its certificate identity (CN/FQDN and SAN as required by the chosen CA/client), and a chain trusted by the Windows client. Keep the private key only in a protected server-side location accessible to `mssql`; never put it in Git, Inventory, runtime YAML, backup mounts, or reports.
2. Because the current Inventory host is an IP literal while the certificate should be validated by a DNS identity, choose a stable test-only DNS name whose client-side resolution is explicitly restricted to the local machine; issue/configure the certificate for that exact name and have the future temporary test Inventory use that name. This resolution/Inventory change is a proposal only and needs separate approval. Do not use an untrusted alias or a certificate-name override to conceal mismatch.
3. An authorized SQL Server environment owner would install the certificate and key into the Linux SQL Server instance, restrict ownership/read permissions to the `mssql` account, configure `network.tlscert` / `network.tlskey`, and schedule the required SQL Server restart. Do not set global `network.forceencryption` or change container mounts/ports in this task; certificate rollout/restart is a separate explicitly approved operation. The existing all-interface published port remains an independent network risk.
4. Set effective client values to `Encrypt=yes` and `TrustServerCertificate=no` (prefer removing the insecure per-instance overrides so secure runtime defaults apply, or explicitly set the secure pair after the cert/name is ready). ODBC Driver 17 accepts `yes`/`no` and performs validation when encryption is requested; Driver 18 may be used when installed. Do not set `TrustServerCertificate=yes`, `Encrypt=no`, ODBC `ServerCertificate` pinning, or a client-wide TLS policy exception. After separate approval and cert provisioning, verify a test connection succeeds with normal chain and hostname validation; a certificate error must fail closed, not trigger a fallback.

Microsoft documentation reviewed: [ODBC 17/18 encryption differences](https://learn.microsoft.com/en-us/sql/connect/odbc/major-version-differences?view=sql-server-ver15), [ODBC encryption and connection-string keywords](https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute?view=sql-server-ver17), [SQL Server on Linux TLS certificate and configuration](https://learn.microsoft.com/en-us/sql/linux/security/encrypted-connections?view=sql-server-ver16), and [`mssql-conf` TLS paths and restart behavior](https://learn.microsoft.com/en-us/sql/linux/configure/mssql-conf?view=sql-server-ver17). Microsoft documents that `TrustServerCertificate=yes` skips certificate validation, Driver 17 defaults to no encryption while Driver 18 defaults to encryption, and SQL Server on Linux needs an accessible TLS cert/key. No live TLS check was performed in this turn.

**Decision precedence note:** this latest user instruction supersedes the earlier Stage A note that left room for a narrowly approved no-TLS exception. For the current task no unencrypted exception is accepted; only trusted TLS with hostname/chain validation clears the connection gate.

**Proposed Stage B isolation boundary**

| Field | Proposal / gate |
|---|---|
| Stage B database | Proposed dedicated database `DBAToolkitPlanTest` on the already identified SQL Server 2022 test instance. It was not found/confirmed/created in this static review. It must be owner-provisioned and explicitly approved before execution. `master` is prohibited as the test database; do not create any fixture object there. No database creation command is included in the Toolkit path. |
| Objects | Pre-provision a test-only schema `[dba_toolkit_plan_test]` (owned by `dbo` or an explicitly named nonprivileged owner) and use only `[dba_toolkit_plan_test].[PlanFixture]`, constraint `[PK_DbaToolkitPlanFixture]`. Abort if the exact table already exists; never drop an object not created by this run. No secondary index is needed. |
| Test identities | Keep the Toolkit monitor identity separate from a dedicated test-only fixture identity. Do not put secrets in JSON, CLI args, environment variables, source, or logs; use the approved OS credential provider and keep values in process memory. Existing account-security evidence is `UNKNOWN`; before any run the owner must confirm the monitor is not `sysadmin`/`db_owner` and its direct permissions are least-privilege. |
| Monitor permissions | On SQL Server 2022, only the Plan Profile's existing required server permission `VIEW SERVER PERFORMANCE STATE`, `CONNECT SQL`, and database `CONNECT` to `DBAToolkitPlanTest` are in scope. No `VIEW ANY DEFINITION`, `sysadmin`, `db_owner`, `CONTROL SERVER`, GRANT execution, or production permission changes. Re-run current Permission Registry/Preflight after TLS and database readiness; if it reports a gap, stop and request an owner-reviewed grant decision. |
| Fixture-driver permissions | Separate isolated test-only identity, limited to `CONNECT` on `DBAToolkitPlanTest`, database `CREATE TABLE`, `ALTER` on `[dba_toolkit_plan_test]`, and `SELECT, INSERT` on that schema. No server role or production access. A test-environment owner must provision the schema and identity outside Toolkit after approval. |
| Execution boundary | A separate test driver owns all fixture DDL/DML and SELECT workload. Toolkit receives only a session ID and executes the existing reviewed `plan_request` / `plan_cached` Registry queries. Toolkit must not receive fixture-owner credentials and must not execute the sample SQL. No `DBCC FREEPROCCACHE`, cache clearing, KILL, stored procedure installation, server configuration, or application-data access. |

**Exact proposed workload SQL (not executed)**

Precondition: `DBAToolkitPlanTest` exists and the exact fixture table does not. The dedicated schema may be pre-provisioned; if it is absent, only the environment owner may create it using a connection explicitly opened to `DBAToolkitPlanTest` (never `master`):

```sql
IF DB_NAME() <> N'DBAToolkitPlanTest'
BEGIN
    ;THROW 51001, 'Wrong database; refusing Plan fixture setup.', 1;
END;
CREATE SCHEMA [dba_toolkit_plan_test] AUTHORIZATION [dbo];
```

The independent driver first checks that the target table is absent and aborts on collision:

```sql
IF OBJECT_ID(N'dba_toolkit_plan_test.PlanFixture', N'U') IS NOT NULL
    THROW 51000, 'Plan fixture already exists; refusing to overwrite it.', 1;
```

Then, only in `DBAToolkitPlanTest`, the independent fixture driver runs:

```sql
CREATE TABLE [dba_toolkit_plan_test].[PlanFixture] (
    [id] int NOT NULL
        CONSTRAINT [PK_DbaToolkitPlanFixture] PRIMARY KEY CLUSTERED,
    [join_key] int NOT NULL,
    [sort_key] int NOT NULL,
    [payload] varchar(80) NOT NULL
);
```

```sql
;WITH n ([id]) AS (
    SELECT CONVERT(int, 1)
    UNION ALL
    SELECT [id] + 1 FROM n WHERE [id] < 5000
)
INSERT INTO [dba_toolkit_plan_test].[PlanFixture]
    ([id], [join_key], [sort_key], [payload])
SELECT [id], [id] % 100, 5001 - [id], CONCAT('fixture-', [id])
FROM n
OPTION (MAXRECURSION 5000);
```

On one persistent fixture-driver connection, capture its `@@SPID`, then run one query at a time; after each query finishes, invoke Toolkit for that same SPID to test the `cached_last_execution` path:

```sql
SELECT SUM(CONVERT(bigint, [join_key])) AS [checksum]
FROM [dba_toolkit_plan_test].[PlanFixture] WITH (INDEX(1));
```

```sql
SELECT COUNT_BIG(*) AS [matches]
FROM [dba_toolkit_plan_test].[PlanFixture] AS a
INNER HASH JOIN [dba_toolkit_plan_test].[PlanFixture] AS b
    ON b.[join_key] = a.[join_key]
WHERE a.[id] BETWEEN 1 AND 500
OPTION (MAXDOP 1);
```

```sql
SELECT TOP (100) [id], [payload]
FROM [dba_toolkit_plan_test].[PlanFixture]
ORDER BY [sort_key] DESC
OPTION (MAXDOP 1);
```

Expected evidence to inspect in the *actual* Showplan, not assume from SQL text: a clustered scan in the scan query, a Hash Match in the hinted join, and a Sort/Top-N Sort in the unindexed sort query. If SQL Server produces another operator, record the actual plan without forcing additional workload or changing indexes.

For current-request capture, the driver runs this bounded read on a worker thread and signals immediately before dispatching the Toolkit's read-only Plan command; the 2.5 million row-pair shape is limited to the 5,000-row fixture and `a.id <= 500`. If it completes before sampling, record current-request E2E as pending; do not enlarge the workload or add `WAITFOR`/blocking merely to force a hit.

```sql
SELECT SUM(CONVERT(bigint, a.[join_key]) * CONVERT(bigint, b.[join_key])) AS [checksum]
FROM [dba_toolkit_plan_test].[PlanFixture] AS a
CROSS JOIN [dba_toolkit_plan_test].[PlanFixture] AS b
WHERE a.[id] BETWEEN 1 AND 500
OPTION (MAXDOP 1);
```

For the live-request and subsequent cached result, compare identity internally: `session_id`, `sql_handle`, statement start/end offsets, `query_hash`, `query_plan_hash`, and `plan_handle` where present. The current sample should be `source=active_request`; after completion the same still-connected SPID should return `source=cached_last_execution`. Do not publish raw handles in shared evidence. Verify operator nodes from parsed Showplan and distinguish current-request metrics from last-execution cache metrics.

**CLI/report check and cleanup**

1. Use a temporary, non-versioned Inventory at a private local path that points only to `DBAToolkitPlanTest` and the verified DNS name, references the existing monitor alias, and sets `encrypt: true`, `trust_server_certificate: false`. Do not edit the existing local Inventory in this task. After TLS is ready and separately authorized, run `dba ... diagnose <asset> plan --session <spid>` for normal human CLI and `dba ... diagnose <asset> plan --session <spid> --json --report <private>/plan.html` for JSON plus offline HTML and paired `.sqlplan` when available. Current CLI accepts `--json`; the legacy `--format json` is a hidden compatibility option, not needed.
2. Compare normalized availability/source/session/statement identity/operator fields across CLI, JSON and HTML. Confirm HTML is self-contained and does not embed raw Showplan XML; inspect the `.sqlplan` as a sensitive artifact. Check output/report/artifact in memory for known credential markers, `UID=`, `PWD=`, connection strings, and unrelated SQL; never print secret values. Keep reports local/ignored and do not commit them.
3. After worker completion, close all fixture/workload sessions. The independent fixture driver drops only the table it created:

   ```sql
   IF DB_NAME() <> N'DBAToolkitPlanTest'
   BEGIN
       ;THROW 51001, 'Wrong database; refusing Plan fixture cleanup.', 1;
   END;
   DROP TABLE [dba_toolkit_plan_test].[PlanFixture];
   ```

   Verify only that exact table is absent. Leave the owner-provisioned schema and database intact. If a worker has an open transaction, the driver rolls back its own transaction and closes that connection before drop; Toolkit never commits/rolls back, kills sessions, or cleans objects. On cleanup failure, stop and escalate to the test-environment owner; do not broaden cleanup.

**Existing fixture reuse decision:** `tests/integration/plan_fixture.sql` and `verify_plan_sqlserver.py` were inspected only; neither was executed. Reusable ideas are a small deterministic row set, query shapes for scan/join/sort, persistent workload SPID, paired HTML/`.sqlplan`, and a `finally` cleanup block. The existing script must not be reused unchanged because it hardcodes a Docker host and `master`, connects setup as `sa`, creates a server login/user and a `dbo` table/index, grants broad `VIEW ANY DEFINITION`, uses `TrustServerCertificate=yes`, and accepts administrator/workload/monitor password values in a JSON stdin config. It marks setup complete only after the whole setup batch, so partial setup can bypass its cleanup; its assertions verify post-completion cached plans but don't deliberately sample a live current request, and it doesn't scan `.sqlplan` for credentials. Its current CLI `--format json` option is accepted but hidden; prefer `--json`.

**This turn result:** static source/document review only. No database connection, `pytest`, integration script, SQL workload, DDL/DML, TLS/certificate/DNS/Inventory change, package install, commit, or push occurred. Task stays `E2E_PENDING`; Stage A evidence remains partial and unchanged.

#### Stage B authorization recovery and environment check (2026-10-20; no DB connection)

The user's latest lab authorization supersedes the earlier Stage B workload/TLS approval gates. It permits bounded operations in the identity-confirmed local Docker lab by an independent test driver, while the Toolkit remains on its separate least-privilege monitoring identity and reviewed read-only Registry path. The lab-only `Encrypt=no` / `TrustServerCertificate=yes` exception was accepted for this confirmed SQL Server test target only; it is not production-compliant and does not change secure defaults. `LAB-SQLSERVER-TLS-001` tracks later lab hardening.

| Item | Result |
|---|---|
| Exact Git HEAD / package version | `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (`fix(oracle): align emergency SQL and identity presentation`); package version `0.9.0`. |
| Container identity | Read-only Docker metadata confirmed the user-authorized SQL Server 2022 test instance and its published service port. No network, container, mount, or volume changes. This reconfirms container metadata only, not the live SQL Server product version. |
| Test-driver configuration | A user-designated local-only configuration identified the SQL Server sample database and a test principal; no credential value was retained. The configuration was not changed or copied, and no other configured target was contacted. |
| Toolkit Inventory and TLS source | Ignored local Inventory selected the SQL Server test asset and monitor alias; its per-instance override set `encrypt: false` and `trust_server_certificate: true`. CLI effective-setting output confirmed `Encrypt=no; TrustServerCertificate=yes` before connection. This exception was explicitly limited to the authorized lab. |
| Toolkit credential gate | The Toolkit check and credential-readiness probe stopped with `CredentialUnavailable` because the configured encrypted store required interactive unlock in that execution context. A prompt was cancelled without entering a secret. The administrator test-driver credential was not used by Toolkit and no credential was emitted in the report. |
| Existing script audit | `sqlserver_lab.py` is for a lock chain and `WAITFOR` slow query over `dbo.DBA_INCIDENT_LAB`; it creates/inserts and later drops that fixed table, so it is not a Plan E2E driver and must not be run for this task. `verify_plan_sqlserver.py` / `plan_fixture.sql` are V0.4-only and unsafe unchanged: fixed target, `master`, login/user/table/index creation, grants, and JSON-stdin secrets. Neither script was executed. |
| Preferred Stage B workload | Once the monitor identity is available, prefer existing `AdventureWorks2022` sample data and no new objects. An independent test driver may run a bounded, read-only representative join/group/sort SELECT over the sample's Sales and Product tables; verify the objects and query shape before execution. Do not force plan operators. Keep the driver session open for cached-last-execution lookup; if an active request cannot be captured naturally, record it as not verified rather than adding an unbounded workload. No SQL was run in this attempt. |
| Cleanup boundary | The preferred sample-data path creates no database objects or persistent data changes. Close only the driver sessions started for the test; confirm they are gone. No plan-cache flush, DDL, DML, transaction cleanup, or global state change is permitted/needed for this query-only plan. Locally generated reports/`.sqlplan`, if later produced, remain sensitive ignored artifacts and are not copied into tracked docs. |
| Operations and result | Docker metadata reads and local file/source review only; no SQL Server connection, query, database read/write, captured SQL execution, report, or `.sqlplan`. No automated test was run in this environment-check portion. Stage B did not execute. |
| Status and resumption | Stage A remains `E2E_PARTIAL`. Current-HEAD cache hit, live request, identity association, actual node parsing, CLI/JSON/HTML/`.sqlplan`, and output redaction remain unverified. The task status was `BLOCKED` solely until the approved monitor credential route became available; the lab and ordinary bounded workload were already authorized. Do not ask for a lab password in chat or substitute the administrator account in Toolkit. |

The earlier TLS remediation proposal and dedicated `DBAToolkitPlanTest` fixture remain historical options only; they are not prerequisites under the latest user decision. The all-interface port publication remains a separate exposure risk and is not changed by this loopback test authorization.

#### Offline Plan regression after environment gate (2026-10-20)

`& .venv\Scripts\python.exe -m pytest tests/test_execution_plan.py -q` completed with **26 passed** in 11.32 seconds. This is automated/offline evidence only; it does not change the Stage A partial or Stage B blocked real-E2E result. No database was accessed by pytest.

#### Credential-provider recovery and SQL Server Stage B current-HEAD E2E (2026-10-20)

This record supersedes the earlier Stage B note that required unlocking the Encrypted Local Store. The approved OS credential provider was verified with Credential Session locked; no credential-store mutation or code change was required.

| Item | Result |
|---|---|
| Exact HEAD / package | `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`; software version remains `0.9.0`. |
| Credential session/provider | Credential status returned `LOCKED`; the configured OS credential provider returned `READY` for the approved SQL Server and MySQL monitor aliases. The Encrypted Local Store remained present but locked. No secret value was displayed/read into this evidence record, and the encrypted store was not unlocked/read/modified. |
| Routing review | `CredentialResolver(auto)` checks the OS store first and immediately returns a matching OS alias before querying `CredentialSessionClient` or the encrypted store. The CLI credential test path likewise resolves the OS alias before encrypted fallback. In a restricted sandbox, the Windows API returned access denied (`ERROR_ACCESS_DENIED`), making the provider unavailable in that process; the authorized same-user execution context successfully retrieved the alias. This is an execution-context boundary, not a reproduced application fallback defect. No source fix was warranted. |
| Live Toolkit identity/profile | `dba check` succeeded through the configured monitor alias on the single approved test target. SQL Server Developer Edition 64-bit, `16.0.4305.5`, family `2022`; Python `3.12.14`, pyodbc `5.3.0`, ODBC Driver 17. Profile `sqlserver_plan_shared`; Permission Profile `sqlserver_plan_2022`; parser `sqlserver_showplan_v1`; Plan Preflight `READY` (`VIEW SERVER PERFORMANCE STATE`). The approved lab-only `Encrypt=no` / `TrustServerCertificate=yes` setting was used; this is not production TLS validation. |
| Account-safety caveat | Toolkit account-security classification remained `UNKNOWN`; the check reported no high-risk server roles/permissions or database roles/ownership, but also reported unknown/unclassified effective permission evidence. This is not a complete privilege audit and is not represented as one. Toolkit ran only its existing reviewed read-only Registry path. The independent lab test driver authenticated as the configured lab administrator (`sysadmin`); that identity was never passed to Toolkit. |
| Independent workload | Reused an existing lab-driver connection helper and local-only configuration in-process, but not its lock/DDL/DML simulator path. After validating the approved target, sample database, actual version, and driver account, the driver executed only a bounded `TOP (5000)` join/sort SELECT across SalesOrderHeader, SalesOrderDetail, and Product tables, date-bounded to 2013 and `MAXDOP 1`. The captured run made 10 read-only repetitions and streamed 50,000 rows. No schema/object creation, data modification, transaction control, plan forcing, or cache clearing occurred. |
| Cache and current request | Cached Plan returned `PLAN_AVAILABLE`, source `cached_last_execution`. Concurrent bounded sampling captured three `active_request` plans in four probes; a subsequent cached read returned `cached_last_execution`. For the same driver session, the active and cached results matched `session_id`, `sql_handle`, `plan_handle`, `query_hash`, `query_plan_hash`, and statement start/end offsets. Values were compared in memory and are intentionally not recorded. |
| Parsed plan | Eight RelOp nodes, with observed physical operators `Clustered Index Scan`, `Index Scan`, `Hash Match`, `Merge Join`, `Sort`, and `Compute Scalar`. Operators are reported from the actual Showplan, not inferred from query text. |
| CLI / JSON / HTML / `.sqlplan` | Human CLI and JSON commands exited successfully and reported plan availability. JSON source distinguishes `active_request` from `cached_last_execution`; offline HTML contains the actual operator labels, has no external references, and does not embed raw `ShowPlanXML`. Paired `.sqlplan` files parsed with a `ShowPlanXML` root and eight RelOp nodes. The known test-driver password was absent from the inspected HTML and `.sqlplan`; connection-string credential fields were absent. Reports remain ignored local artifacts; report paths are intentionally omitted. |
| Writes and cleanup | Toolkit executed only reviewed read-only Plan/permission Registry SQL; `Toolkit write: NO`. Independent test driver executed only SELECT; `test-driver write: NO`. No test objects were created. Driver connection was closed; a final session check found zero remaining `dba-toolkit` sessions. No object/data cleanup was required. Docker port/network/mounts/data volume and backup mounts were not changed/accessed. |
| Automated tests | Credential-provider/session/connection regression set: `.venv\Scripts\python.exe -m pytest tests/test_encrypted_credentials.py tests/test_connection_credentials.py tests/test_credential_session.py -q` — **73 passed, 1 skipped**. Plan parser/route set: `.venv\Scripts\python.exe -m pytest tests/test_execution_plan.py -q` — **26 passed** on this same HEAD. No product code changed. |
| Result / limits | Stage A `PLAN_NOT_AVAILABLE` cache-miss degradation remains valid evidence. Stage B cached and active request retrieval, SQL/plan identity association, nodes, outputs and cleanup are verified for this SQL Server 2022 lab scope only. This is not a claim for other SQL Server versions, drivers, accounts, databases, or complete monitor-account privilege classification. No Bug was found. |

The local lab service remained published beyond loopback; no network change was made. The earlier “credential alias requires encrypted-store unlock” blocker is superseded by successful default-provider retrieval while the session was locked.

- Exact HEAD/version/driver/Profile/permission and safe target identity.
- One available cached plan retrieved through the current route and one ordinary cache-miss result.
- HTML/JSON/`.sqlplan` bounds, sensitive-artifact handling, ambiguity behavior, no captured-SQL execution, and cleanup.

### `V091-P0-FOURDB-004`

- Per-database target, version, driver, account safety, Profile, feature, result, completeness, and limitations.
- Explicit `NOT_RUN`, `BLOCKED`, or `PARTIAL` rather than inferred success for unavailable targets.
- No cross-version or cross-feature extrapolation.

#### 2026-10-20 current-HEAD four-lab regression

This addendum supersedes earlier scheduling notes that FOURDB-004 or Oracle-002 were awaiting authorization/target confirmation. Those notes remain historical. Only user-approved local Docker labs were used; no other Inventory assets were accessed. Exact source HEAD for every run: `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (`fix(oracle): align emergency SQL and identity presentation`); package version remained `0.9.0`. Times below are local `Asia/Shanghai` on 2026-10-20. A lab network-exposure risk remained separately recorded; no port, network, mount, volume, or backup-path change/access occurred.

| Database | Target/version and client | Toolkit credential/Profile/Preflight | Current-HEAD findings and output | Status and explicit limits |
|---|---|---|---|---|
| SQL Server | Approved local SQL Server 2022 test instance; Developer `16.0.4305.5`; ODBC Driver 17; `pyodbc 5.3.0`; diagnostic Inventory remained on `master` because the monitor login was denied opening `AdventureWorks2022` (4060). Tested 22:14–22:40. | Separate monitor identity; Slow `sqlserver_slow_shared` / `sqlserver_shared_slow` / `sqlserver_slow_2022` READY; Disk `sqlserver_disk_2022` READY; Replication permission READY; Plan profile `sqlserver_plan_shared` / permission `sqlserver_plan_2022` referenced from the separate verified Plan-003 record. Account security classification `UNKNOWN` (unclassified effective permission evidence). | Slow baseline and bounded A→B→C simulator: `BLOCKING`, `ROOT_BLOCKER`, `IDLE_TRANSACTION_BLOCKER`, `LONG_RUNNING_SQL`, `WAITING_SQL`; one root and two graph edges; root XID/transaction age/time and session identity; current/previous SQL fields were observed. CLI/JSON/offline HTML aligned; ReferenceCommand remained manual-only; Disk-Growth collection/output succeeded. Replication collector returned `REPLICATION_NOT_CONFIGURED`. | `VERIFIED` for the exercised SQL Server 2022 features. Plan E2E is referenced, not repeated. Monitor could not connect directly to AdventureWorks2022, and account-security classification is not a full privilege audit. No broad version claim. |
| PostgreSQL | PostgreSQL `16.15 (Debian)`; `psycopg 3.3.6`; fixture was isolated to a temporary unique schema in the existing `pagila` sample database. Tested 22:20–22:23. | Separate monitor identity; Slow `pg13_18_slow` READY; Disk `postgresql_disk_13_16` / permission READY; Replication permission READY; Plan is not applicable/unsupported on this path. Monitor classified `NON_PRIVILEGED`. | Baseline Slow/Disk-Growth and Replication collections succeeded; `REPLICATION_NOT_CONFIGURED`. Bounded A→B→C workload produced `BLOCKING`, `ROOT_BLOCKER`, `IDLE_IN_TRANSACTION`, `LONG_RUNNING_SQL`, `WAITING_SQL`; one root, two graph edges; root PID matched the actor and transaction start/current SQL context were present. CLI/JSON/offline HTML aligned; ReferenceCommand manual-only; truncation/sensitive-value checks passed. | `VERIFIED` for the exercised PostgreSQL 16 paths. No replica topology was provisioned, and this does not verify all supported PostgreSQL target versions. |
| MySQL | MySQL Community `8.4.11`; `PyMySQL 1.1.3` distribution metadata. Tested 22:24–22:27. | Separate monitor identity; Slow `mysql_slow_modern` / `mysql84_slow` READY; Disk `mysql_disk_84` READY; Replication permission READY. Monitor classified `NON_PRIVILEGED`. | Baseline Slow/Disk-Growth and Replication collections succeeded; `REPLICATION_NOT_CONFIGURED`. Bounded A→B→C workload produced `BLOCKING`, `ROOT_BLOCKER`, `IDLE_TRANSACTION`, `LONG_RUNNING_SQL`, `WAITING_SQL`; one root/two graph edges; root process ID and test-driver identity matched, transaction/XID and age evidence were present. Sleeping-root current SQL was absent as expected; last-SQL evidence was not inferred from the snapshot. CLI/JSON/offline HTML aligned; manual-only reference and truncation/sensitive-value checks passed. | `PARTIAL`: exercised MySQL 8.4 diagnostic scenarios passed, but the imported module reports version `2.2.8` while installed distribution metadata and Toolkit report `1.1.3`. This runtime provenance mismatch was not modified or explained. `MYSQL-DRIVER-PROVENANCE-001` is retained in Backlog; do not extrapolate driver compatibility until resolved. Digest Top SQL remains unimplemented/out of this task. |
| Oracle | Oracle AI Database 26ai Free `23.26.3.0.0` (`v$instance.version=23.0.0.0.0`); `python-oracledb 3.4.2`, Thin. Fixture in confirmed test schema `CHINOOK`. Tested 22:28–22:35. | Separate monitor identity; Slow `oracle_modern_slow`; required route worked, but optional `V$LOCK` / `V$LOCKED_OBJECT` checks made preflight `PARTIAL`; Disk-Growth route also `PARTIAL` for optional recovery/archive views; Replication permission READY. Monitor classified `NON_PRIVILEGED`. | Baseline and A→B→C tests; `BLOCKING`, `ROOT_BLOCKER`, `IDLE_TRANSACTION`, `LONG_RUNNING_SQL`, `WAITING_SQL`; root SID/SERIAL# matched the independent driver, XID and transaction start time were present, current/previous SQL were distinguished, and current SQL was observed on an active fixture request. CLI/JSON/offline HTML aligned; incomplete/truncated evidence suppressed ReferenceCommand; complete evidence rendered it as manual-only. SQL redaction and offline HTML checks passed. Replication returned `REPLICATION_NOT_CONFIGURED`. | `PARTIAL` for FOURDB feature breadth because optional Slow/Disk permissions are absent and no grants were made. The narrower P0.2 acceptance task `V091-P0-ORACLE-002` is `VERIFIED` for this Oracle Free 26ai lab scenario only. No 11gR2/older, RAC, or full Disk-Growth claim. |

**Driver workload and cleanup.** SQL Server reused the reviewed lab simulator against `AdventureWorks2022` and its dedicated fixture; the independent driver performed bounded test DDL/DML/lock simulation, each worker rolled back and exited, the exact table was dropped, and the final read-only check confirmed it absent with zero tagged sessions. PostgreSQL and MySQL used isolated fixtures in existing public sample databases; Oracle used only a confirmed test schema. Each fixture was prechecked, workers rolled back/closed, only the run-owned fixture was removed, and independent post-cleanup checks confirmed each object absent and zero tagged sessions. Previously existing fixtures were deliberately preserved. No production or non-lab DB was accessed.

For every database, `Toolkit writes: NO`; Toolkit used a separate monitor identity, reviewed read-only Registry/permission paths, and never executed captured business SQL, KILL, grants, or remediation. Driver-side DDL/DML was confined to the authorized disposable test fixtures and cleaned. Replication was not configured on the single-instance lab targets; no primary/replica topology was created. SQL Server Plan is covered only by the separate Plan-003 Acceptance section. Reports are local ignored artifacts; they were checked for offline references and test credential markers and were not added to Git. Raw Oracle identity values/SQL handles and credential values are not recorded here.

**Automated evidence.** `.venv\Scripts\python.exe -m pytest tests/test_sqlserver.py tests/test_postgresql.py tests/test_mysql.py tests/test_oracle.py tests/test_slow.py tests/test_slow_profiles.py tests/test_disk_growth.py tests/test_replication.py -q` — **349 passed in 46.85s**. This is automated regression evidence in addition to, not a substitute for, the per-database real E2E above. No product source, SQL Registry, Adapter, Inventory, or version was changed.

**Oracle-002 closure scope.** The current-HEAD run covered a non-blocking baseline; a multi-level blocker chain; correlated root identity, XID and transaction start; active current SQL and prior SQL context; CLI/JSON/HTML consistency; complete-evidence manual-only ReferenceCommand display; and safe suppression on truncated evidence. A test-only Registry copy limited rows and was kept outside the repository; it did not weaken or change the production Registry. No KILL was executed. This closes the specified P0.2 acceptance for the recorded Oracle Free 26ai lab only, while the optional permission gaps and cross-version/RAC limitations remain separate evidence gaps.

## 11. Documentation fact reconciliation (2026-10-20)

`V091-P0-DOCS-005` updated current product descriptions to reflect the user-confirmed six-database targets and distinguish target ranges, implemented Version-Aware routes, and exact current-HEAD E2E cells. README and Version Profiles now refer to the evidence above rather than promoting historical or single-version results. Existing historical Verification reports and the reconciliation audit were not rewritten.

No database was connected and no E2E or pytest suite was rerun for this documentation task. Documentation checks cover relative Markdown link targets, task-ID references, scope/status wording, and `git diff --check`; results are recorded in Progress. The separate `LAB-CREDENTIAL-OUTPUT-001` Backlog item tracks the prior sensitive-output incident and requires a safe allowlisted reader/redaction design with automated regression coverage. No credential value is included in this ledger. `MYSQL-DRIVER-PROVENANCE-001` and `LAB-SQLSERVER-TLS-001` remain independent Backlog items; neither blocks Phase 1 triage. The user approved Phase 0 closeout and Phase 1 entry on 2026-10-20.

## 12. Phase 1 baseline and planned acceptance — V091-P1-TRIAGE-001

### Baseline inspection (2026-10-20)

This is a static source/design review at HEAD `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e` (package version `0.9.0`). No database was connected, no pytest or integration test was run, and no code or SQL Registry changed. Phase 0 results above remain scoped to their recorded databases/versions; they are not new Phase 1 evidence.

| Capability | Reusable current implementation | Baseline gap / safe boundary |
|---|---|---|
| Root Blocker / chain | `dba/slow.py`, `dba/postgresql_slow.py`, `dba/mysql_slow.py`, and `dba/oracle_slow.py` each build vendor-specific blocking graphs, roots, anomalies, and root evidence. Existing code has identity gates for action references. | Reuse graph/root facts; do not duplicate root attribution in a universal analyzer. Incomplete/truncated/anomalous graphs cannot support a definitive “no blocker” conclusion. |
| Blocking Victim | Graph descendants and victim/request details already exist; MySQL and Oracle expose `blocked_victims` explicitly, and the shared Presenter renders blocking trees. | SQL Server/PostgreSQL do not expose the same normalized victim contract. Make victim a distinct evidence-backed label, not a cause/root; preserve native edge and wait fields. |
| Independent Slow SQL | Existing per-database `LONG_RUNNING_SQL` findings use existing request/session evidence and thresholds. MySQL and Oracle already exclude confirmed blocked victims from independent slow candidates; PostgreSQL filters blocked/intentional sleep sessions in its long list. | Preserve these semantics; ensure blocking requests are not recast as independent root causes. Runtime threshold is a duration signal only and cannot imply CPU, I/O, or lock causality. |
| Long-running Transaction | Existing transaction collectors and idle/open-transaction findings exist across the four relational adapters; root evidence includes transaction context where collected. | Transaction age is not SQL runtime. SQL Server has stronger association in the confirmed blocking-root path than a general standalone long-transaction classifier; the other engines have different idle/open transaction states. Missing transaction rows, timestamps, or identity must remain UNKNOWN. |
| Evidence Insufficient / UNKNOWN | Slow profiles declare required/optional collectors; reports retain samples, timestamps, success/truncation and completeness; permission/Profile checks fail closed. | Convert missing, failed, truncated, unsupported, permission-limited, or identity-conflicting evidence into explicit classification/source reasons, never healthy/no-issue by default. |
| Identity and SQL context | `dba/slow_profiles.py` has vendor parser mappings; CLI runs the current Profile-resolved Slow path and serializes report details. | Do not flatten identities: SQL Server session/request IDs; PostgreSQL PID plus backend start; MySQL PROCESSLIST_ID vs Performance Schema THREAD_ID vs InnoDB trx_id; Oracle INST_ID/SID/SERIAL# plus SQL_ID/XID. Preserve current/previous SQL source and availability reason. |
| Presentation | `dba/incident.py`, `dba/presentation.py`, `dba/reporting/presenters.py`, and the shared offline HTML renderer provide incident summaries, priority candidates, JSON, CLI, and HTML. | `build_priority_candidates` has a categories list but current related-session presentation stores a single role string and does not consistently expose each conclusion's source/completeness as a stable common contract. Add only minimal reusable triage result/source references and render them consistently; do not create another renderer. |

Existing capability is sufficient for a first triage result without adding database SQL, provided existing required evidence is available and internally consistent. Insufficient evidence must produce UNKNOWN/PARTIAL. The minimum implementation delta is a reusable multi-label domain result (classification(s), native identity, evidence references/source IDs, observed time/window, completeness/unknown reasons, and safe next check) plus shared CLI/JSON/HTML fields and focused tests. No new Collector, Registry SQL, Permission Registry entry, profile, service, Top SQL ranking, double-sampling, or historical-trend claim is part of this task unless implementation review proves an indispensable gap and that delta is separately approved.

### Planned acceptance — not yet executed

These are acceptance criteria for `V091-P1-TRIAGE-001`, not evidence that the task has passed:

1. Fake/unit cases independently produce Root Blocker, Blocking Victim, Independent Slow SQL, Long-running Transaction, and Evidence Insufficient/UNKNOWN. A session may retain multiple supported labels; a victim is not called a root cause, and a root/transaction label is not erased by another role.
2. Chain, duration, wait, transaction, SQL, database identity, and evidence source are traceable to actual Collector/Registry/Profile data. Missing permission, failed/unsupported/truncated sampling, ambiguous identity, inconsistent snapshots, or graph anomalies produce explicit UNKNOWN/PARTIAL and reasons.
3. A blocked long-duration request remains a Blocking Victim and is not used to claim an independent slow SQL cause. Non-blocked long SQL is only a duration candidate; no CPU/I/O/lock attribution without a matching native metric/wait fact.
4. Long-running transaction is computed from transaction evidence/state, not the SQL elapsed threshold. Distinguish idle-open, active, and unavailable/ambiguous transaction evidence according to each engine's native semantics.
5. SQL Server, PostgreSQL, MySQL, and Oracle retain distinct identity keys, wait semantics, SQL-context semantics, and supported/optional evidence behavior. Do not infer equivalence from normalized labels.
6. JSON, CLI, and offline HTML show consistent labels, identity, evidence source/time, completeness, and limitations; HTML remains escaped, bounded, and offline. Raw payloads and SQL text remain under existing redaction/report budgets.
7. Existing Slow/Blocking regression tests pass; security review confirms Toolkit remains strict read-only, with no captured SQL execution, KILL, DDL/DML, or privilege expansion. Test-driver workload, if needed for later E2E, remains separate.
8. Automated Fake/Mock evidence and real E2E evidence are recorded separately per exact current HEAD/database/version. Reuse Phase 0 E2E where applicable without presenting historical or scoped evidence as fresh Phase 1 verification.

Evidence state: this baseline review adds no Phase 1 test or E2E result. `V091-P1-TRIAGE-001` is the first implementation task and sole task owner in Backlog.

### Implementation and automated evidence (2026-10-20; final verification 2026-10-21 Asia/Shanghai)

Implemented at working tree based on Git HEAD `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`; package version remains `0.9.0`. No commit was created. `dba.incident.build_performance_triage` adds a bounded, multi-label contract over existing Slow snapshot evidence. Every recognized or withheld rule has a rule ID, classification-level status, source collector/analyzer, stable source path, sample timestamps, integrity, bounded facts, and uncertainty reasons. It carries database/profile/permission and snapshot metadata, uses evidence-derived review ordering, and always reports `root_cause_status=NOT_ESTABLISHED`.

Root Blocker requires a complete, anomaly-free observed graph and downstream impact; Blocking Victim requires an observed edge and adequate identity; an intermediate node keeps both labels. Independent Slow SQL requires existing long-request evidence and a complete graph proving the session is outside every known graph node; a blocked/root-chain request can retain a long-request observed signal without being labeled independent. Long-running Transaction requires the engine's existing transaction finding plus native transaction age/identity; SQL elapsed time is not substituted. Oracle `INST_ID/SID/SERIAL#` disagreements or incomplete session identity suppress affected classifications. MySQL PROCESSLIST_ID, THREAD_ID and trx_id remain distinct; PostgreSQL PID/backend_start and SQL Server session/request identifiers remain distinct. Missing/failed/truncated/unresolved evidence is UNKNOWN/PARTIAL, not a clean health assertion.

The contract is attached to the existing Slow report `details`, preserving older fields. JSON carries the same structured object; console and bounded offline HTML expose the labels, rule IDs, identity, source/time/integrity and limitations. No SQL text, credentials, new Registry SQL, database permission, Adapter/Profile, or product version change was added. The default legacy priority candidate list remains compatible; the CLI triage view explicitly includes blocker/victim nodes. No CPU/I/O cause, history, or confirmed root cause is inferred.

Automated evidence (Fake/fixtures; not database E2E):

- `.venv\\Scripts\\python.exe -m pytest -q` — **763 passed, 2 skipped**.
- `.venv\\Scripts\\python.exe -m pytest tests/test_performance_triage.py tests/test_emergency_diagnosis.py tests/test_mysql.py::test_mysql_realistic_blocking_chain_threshold_sleep_and_transaction_identity tests/test_oracle.py::test_oracle_priority_candidate_reason_join_has_clean_chinese_punctuation tests/test_html_reports.py tests/test_incident.py -q` — **56 passed**.
- `.venv\\Scripts\\python.exe -m ruff check .` — passed.
- `.venv\\Scripts\\python.exe -m mypy dba` — passed, 60 source files.

The tests cover a three-level A→B→C chain, B's simultaneous victim/intermediate roles, root plus long transaction, independent/blocked long requests, distinct transaction and SQL durations, graph truncation/anomalies, permission failure, Oracle serial conflict, four database-native identity shapes, per-label evidence references, JSON/CLI/HTML consistency, SQL/credential non-copying in the triage object, and existing Slow/Blocking compatibility.

### Current-HEAD real E2E — partial (2026-10-21 Asia/Shanghai)

Exact source HEAD: `f840cdc15f91648dc2bc683b5ea8eb5a8d08b74e`; package version remains `0.9.0`. The working tree was already dirty before this run; no product source, SQL Registry, Adapter, Profile, Inventory, Docker configuration, or package version was changed. Only the previously authorized local Docker lab was used. An initial sandboxed Docker API call returned `permission denied`; a read-only retry in the approved execution context succeeded. No context switch, restart, rebuild, volume deletion, or remote connection occurred. Four local lab targets matched the authorized database families: SQL Server 2022, PostgreSQL 16, MySQL 8.4, and Oracle Free. Their services were published beyond loopback; all Toolkit and driver connections in this run remained on the local machine.

The four configured monitoring aliases returned `OS credential provider / READY`. A sandboxed auto-provider check had selected the locked Encrypted Local Store because OS access was not exposed in that process; the approved local-provider check succeeded. No master password was requested, no encrypted-store value was read, and the encrypted store was left locked and unchanged. The independent driver validated its local-only target and credential availability in-process; no configuration value or password was emitted or copied.

| Lab target / actual identity | Permission/profile and workload | Current-HEAD triage result | E2E state |
|---|---|---|---|
| SQL Server 2022; Developer `16.0.4305.5`; Toolkit target database `master`; `AdventureWorks2022` was reported ONLINE by reviewed `sys.databases`. | Toolkit pyodbc `5.3.0` / Microsoft ODBC Driver 17; Slow permission readiness `READY`. Independent driver used an elevated lab-only principal, separate from Toolkit. The reviewed simulator created one previously absent dedicated fixture, ran bounded 100-second A→B→C plus independent slow-request workload, then dropped only that fixture. An earlier 75-second attempt was sampled after it ended and is not counted. | At `2026-10-21T00:21:40+08:00`: triage `COMPLETE`; root carried `ROOT_BLOCKER` + `LONG_RUNNING_TRANSACTION`; middle carried `BLOCKING_VICTIM` + `INTERMEDIATE_BLOCKER`; leaf was a `BLOCKING_VICTIM`; chain-external request was `INDEPENDENT_SLOW_SQL`. Rule IDs/source paths and snapshot time were present; all root-cause statuses stayed `NOT_ESTABLISHED`. Human CLI, JSON, and offline HTML showed the same five labels. | **VERIFIED for the exercised SQL Server 2022 triage scenarios only.** Not a version-matrix claim. |
| PostgreSQL 16; server `16.15`, `server_version_num=160015`; `psycopg 3.3.6`; an existing public sample database and fixture were used. | Separate monitor identity; tested Slow permission readiness `READY`. The fixture had the expected columns and keys; the test identity had SELECT/UPDATE and test-scope object-creation permission. Ran the reviewed simulator against the existing fixture only; no setup/drop. All workers rolled back and exited. | At `2026-10-21T00:28:43+08:00`: triage `COMPLETE`; root had `ROOT_BLOCKER` + `LONG_RUNNING_TRANSACTION`, middle had both victim/intermediate labels, leaf had victim; PID + `backend_start` and evidence references were present. Human CLI/JSON/offline HTML agreed on the observed labels. Synthetic sleep is explicitly excluded from independent-long-SQL attribution by the current analyzer, so `INDEPENDENT_SLOW_SQL` was not proven by this fixture. A late post-workload sample returned UNKNOWN/no candidates and was not treated as a pass or health assertion. | **PARTIAL.** Blocking roles and transaction were verified; independent slow SQL and a genuine incomplete-evidence scenario remain unverified. |
| MySQL 8.4; Community `8.4.11`; existing public sample database and fixture were used. | Imported PyMySQL module `2.2.8`, distribution metadata `1.1.3` (existing `MYSQL-DRIVER-PROVENANCE-001`; not changed). `permission_status=READY`, but reports showed `data_visibility=PARTIAL`. Independent driver used fixture-scoped SELECT/UPDATE; extra fixture-management privileges were observed but unused. Ran bounded simulator transactions on the existing fixture only; no setup/drop. | At `2026-10-21T00:31:57+08:00` and `00:32:57+08:00`: root had `ROOT_BLOCKER` + `LONG_RUNNING_TRANSACTION`, middle had victim/intermediate labels, leaf had victim. Identities kept `PROCESSLIST_ID`, `THREAD_ID`, and root `trx_id` separate; rule/source references were present; root cause stayed unestablished. Triage remained `PARTIAL` because `data_visibility=PARTIAL`. The independent synthetic sleep session was absent from the read-only active-request result, so no `INDEPENDENT_SLOW_SQL` label was claimed. In a repeated chain sample, CLI/JSON/offline HTML agreed on the observed role labels and offline status. | **PARTIAL.** Blocking roles, native IDs, and long transaction verified. Independent slow SQL and the source of partial visibility remain unverified. |
| Oracle Free; `V$INSTANCE.VERSION=23.0.0.0.0`; `python-oracledb 3.4.2`, Thin. A confirmed test schema was used. | Separate monitor identity; Toolkit read-only baseline used profile `oracle_modern_slow`, with permission readiness and data visibility `PARTIAL`. Independent driver connection to the approved test target failed with vendor code ORA-28009. No alternate authentication mode, grant, schema change, or workload was attempted. | At `2026-10-21T00:37:27+08:00`: JSON triage was `UNKNOWN`, permission status `PARTIAL`, and no candidate assessment was emitted; this is not a clean-health conclusion. JSON/HTML exposed UNKNOWN/PARTIAL, but the human CLI did not print the overall triage/permission status or corresponding evidence limitation. | **BLOCKED** for failure-scenario E2E; read-only identity/baseline only. See `BUG-P1-TRIAGE-CLI-STATUS-001` in Backlog. |

**Commands and evidence artifacts.** The E2E used read-only Docker metadata checks; credential readiness, `server-info`/`database-status`, and `slow` diagnosis commands; and the reviewed standalone lab simulator `simulate` actions. No Toolkit command ran custom SQL. Generated reports remain local/ignored and were not copied into versioned docs; their paths and contents are intentionally omitted because they may contain sensitive diagnostic evidence.

**Cleanup and write boundary.** Toolkit database writes/DDL/DML/KILL/privilege changes: **NO**. It used separate monitor identities, reviewed Registry/Profile/preflight paths, and only performed current diagnosis reads. Test-driver SQL Server writes: **YES**, limited to creating/populating and then dropping the run-specific fixture in `AdventureWorks2022`; post-cleanup read verified that fixture absent and zero tagged simulator sessions. PostgreSQL/MySQL test drivers issued updates only inside transactions and rolled back; pre-existing fixtures were preserved, and post-checks found zero simulator sessions. Oracle test-driver writes: **NO**. Docker configuration, persistent mounts, credentials, grants, and instance settings were not changed. No captured business SQL was run by Toolkit.

**Unclosed acceptance gaps.** `INDEPENDENT_SLOW_SQL` was only demonstrated on SQL Server. The PostgreSQL lab helper uses synthetic `pg_sleep`, which existing code deliberately excludes; MySQL's synthetic SLEEP session did not appear in the current active-request evidence and must remain unclassified. No controlled incomplete/truncated evidence case was created in the databases; Fake/Mock regression remains separate from real E2E. Oracle test workload remains blocked by ORA-28009 and requires a correctly scoped test-driver connection decision. Oracle's empty/partial baseline also exposed a CLI-vs-JSON/HTML status/limitation presentation gap; `BUG-P1-TRIAGE-CLI-STATUS-001` is recorded as TODO. The first SQL Server and PostgreSQL samples taken after their workload ended are recorded as mistimed/UNKNOWN evidence, not passes.

Automated evidence remains the prior implementation run at this same source HEAD: full pytest **763 passed, 2 skipped**; `ruff check .` and `mypy dba` passed. These suites were not rerun during this E2E/documentation turn. Real E2E status is per the matrix above and is not inferred from those offline tests. `V091-P1-TRIAGE-001` remains `E2E_PENDING` in Backlog; no Phase 2 task was started.

## 13.1 CLI status Bug fix and final E2E recovery attempt (2026-10-21 Asia/Shanghai)

**Source baseline.** Git HEAD was `469083a3cf0680ad24aaad7aa496740722e5b45a`; package version remains `0.9.0`. The worktree already contained the user's untracked operation manual and it was preserved. This entry records working-tree code/tests plus an E2E readiness attempt; no commit was created.

**BUG-P1-TRIAGE-CLI-STATUS-001 — fixed, automated scope verified.** The gap was in `render_emergency_triage` in the shared CLI presentation layer: it rendered a generic incomplete-evidence sentence but did not consume the existing `performance_triage` status or uncertainty fields. The fix adds a bounded human summary of overall triage status, permission readiness, data visibility, root-cause status, and up to five evidence-limit reasons. Collector behavior, triage classification rules, and JSON fields were not changed. New tests cover an empty Oracle UNKNOWN baseline and a truncated PARTIAL snapshot and compare CLI output with the existing JSON and offline HTML values. Real Oracle presentation remains unverified in this turn.

**Automated evidence (current working tree, not database E2E).** `tests/test_performance_triage.py` — **14 passed**; full `.venv\\Scripts\\python.exe -m pytest -q` — **765 passed, 2 skipped**; `.venv\\Scripts\\ruff.exe check .` — passed; `.venv\\Scripts\\python.exe -m mypy dba` — passed (60 source files). No database E2E evidence is inferred from these tests.

**Lab availability and write boundary.** Read-only checks found the selected local Docker context's engine unavailable, Docker Desktop not running, and all four approved loopback database ports (SQL Server 1433, PostgreSQL 5432, MySQL 3306, Oracle 1521) closed. No Toolkit or independent test-driver database connection was attempted; no SQL workload, DDL/DML, account, object, or database cleanup action occurred. Windows Credential Manager retrieval was READY for the existing SQL Server, PostgreSQL, and MySQL monitor aliases. No Oracle-named credential target was present in the OS credential listing. An attempt in the restricted process to test a monitor alias prompted for the encrypted-store master password; no password was entered, and the encrypted store was not unlocked or modified.

**Oracle driver static review.** The existing standalone Oracle simulator reads a single configured credential for its driver user, and the configured user is `SYS`; its connection function does not request SYSDBA mode and uses that same identity for setup and workload sessions, which explains the previously observed ORA-28009 and violates the ordinary-workload-identity boundary. It creates/updates `DBA_INCIDENT_LAB` in the login's current schema and removes that table during cleanup. No driver or schema change was applied because the live target is unavailable and a corrected, separate ordinary actor identity cannot be verified in this run. The required safe adaptation is: use SYSDBA only for bounded PDB identity verification and provisioning/cleanup; create a unique temporary low-privilege actor schema (or use an existing ordinary test-schema credential if available); run all simulated sessions as that ordinary actor; clean up only the run-owned table/account after confirming no worker sessions remain. The separate Toolkit monitor account remains read-only. No production path is involved.

| Database | Latest result for this task attempt | E2E status |
|---|---|---|
| SQL Server 2022 | Earlier triage E2E remains historical at its recorded HEAD; shared CLI Presenter changed in this working tree, so current-HEAD output regression was not live-tested. | `PENDING` |
| PostgreSQL 16 | No connection; bounded compute-only independent slow SQL and live complete-blocking-graph evidence were not sampled. Existing `pg_sleep` is not accepted as the required independent slow SQL sample. | `BLOCKED` |
| MySQL 8.4 | No connection; bounded compute-only independent slow SQL and live `data_visibility`/identity behavior were not sampled. Existing `SLEEP` is not accepted as active-request evidence. | `BLOCKED` |
| Oracle Free 26ai | No connection; current configured driver principal is SYS but is used as an ordinary login; no Oracle monitor alias was available from Windows Credential Manager in this process. P0.2/earlier Oracle evidence remains scoped to its historical HEAD and does not verify this Phase 1 working tree. | `BLOCKED` |

**UNKNOWN/PARTIAL evidence.** Automated tests pass for missing permissions, missing/failed/truncated blocking evidence, identity conflict, and UNKNOWN/PARTIAL presentation. No live database evidence-loss scenario was run. `Toolkit writes: NO`; `test-driver writes: NO`; cleanup is `NOT_APPLICABLE` because no workload/session/object was created. A representative current-HEAD SQL Server E2E regression is still required because the shared Presenter changed.

`BUG-P1-TRIAGE-CLI-STATUS-001` is `VERIFIED` for the automated rendering fix in Backlog. `V091-P1-TRIAGE-001` remains `E2E_PENDING`; the four-database evidence matrix is incomplete and no Phase 2 work started. Resume only after the existing Docker lab is available and the Oracle monitor alias/test-driver adaptation gates are resolved.

## 13.2 Oracle lab simulator SYSDBA/ordinary-actor repair (2026-10-21 Asia/Shanghai)

**Source baseline.** Git HEAD is `469083a3cf0680ad24aaad7aa496740722e5b45a`; software version remains `0.9.0`. The repository worktree was already dirty, including an untracked user manual; it was preserved. Only the specifically authorized external Oracle simulator files were edited for this repair. No commit or push was made.

**Oracle lab driver adaptation (code changed; live behavior unverified).** `oracle_lab.py` now rejects `SYS` through the ordinary `connect()` function. Its separate `connect_sysdba()` explicitly requests `oracledb.AUTH_MODE_SYSDBA` and gates the operation to a loopback host, port 1521, and service `FREEPDB1`. When the configured lab user is SYS, the driver permits only a single `simulate` action: it verifies the connected PDB is `FREEPDB1`, checks the Free 23.x instance version, and confirms the existing `CHINOOK.TRACK` sample rows before making changes. It then creates an unpredictable disposable actor, grants only CREATE SESSION and SELECT/UPDATE on `CHINOOK.TRACK`, and runs the bounded lock-chain driver workload through the ordinary actor. The run performs transactional row updates and the shared driver rolls them back. Finally, the simulator checks `V$SESSION`; it drops the temporary actor only if all actor sessions have exited, otherwise it leaves the account in place to avoid interrupting a live test session and reports its generated username for cleanup. The existing user config/password was neither displayed, modified, nor copied. Toolkit Collector, Registry, Adapter, Profile, Inventory, and production monitor identity were not changed.

This is a statically reviewed adaptation, not a successful Oracle execution. In particular, the presence/shape of `CHINOOK.TRACK`, the grants, SYSDBA connection to the configured PDB, and cleanup behavior still require live validation against the approved lab. The script fails closed before account creation if the target identity/version or expected sample rows do not match.

**Current availability and database boundary.** Read-only checks on this run found Docker context `desktop-linux`, Docker Desktop not running, Docker Engine API unavailable, and `127.0.0.1:1521` closed. No Oracle connection attempt was made; no database SQL, account, grant, workload, or cleanup action occurred. No other approved endpoint was contacted. Accordingly Oracle Root Blocker, victim/intermediate roles, transaction duration, native identity/evidence association, CLI/JSON/HTML, and live UNKNOWN/PARTIAL remain unverified for this working-tree state.

**Automated and static evidence (not E2E).** `test_oracle_lab_driver.py` — **4 passed** with fake modules and no credential/config import; cases cover ordinary SYS rejection, explicit SYSDBA mode, remote-target rejection, and use/cleanup of a disposable ordinary actor against the existing sample object. Ruff passed for the new test file. AST parsing passed for the two edited/added external Python files. Repository tests `tests/test_oracle.py tests/test_performance_triage.py` — **61 passed**. The full project suite was not rerun. Running Ruff against the entire legacy `oracle_lab.py` reports three existing E701 one-line-suite findings at the legacy `setup`, `cleanup`, and `timeout` helpers; those unrelated lines were not changed.

**Files and secrets.** Outside the repository: the existing `oracle_lab.py` received the narrow driver change and `test_oracle_lab_driver.py` was added for credential-free Mock coverage. Neither `local_config.py` nor other engine scripts were changed. No password, DSN, or config object was printed or added to Git. Toolkit database writes: **NO**. Test-driver database writes: **NO** in this attempt, because the lab was unavailable. Cleanup: **NOT APPLICABLE** (no account/session/object created).

`V091-P1-TRIAGE-001` stays `E2E_PENDING`. The Oracle simulator fix removes the observed ordinary-SYS authentication defect by separating administrative setup from ordinary workload identity in its intended execution path, but does not close Oracle live acceptance. Resume when the existing Docker lab is running and its Oracle target is accessible; resolve the distinct Toolkit Oracle monitoring credential through an approved provider without unlocking or modifying the encrypted store. Then run the simulator and Toolkit read-only diagnosis, verify the actual SQL/identity/evidence and report parity, and confirm zero test sessions and removal of the disposable account. Other triage gaps remain as recorded above.

## 13.3 Four-database triage recovery and PARTIAL-visibility correction (2026-10-21 Asia/Shanghai)

**Source baseline and scope.** Commit HEAD remained `469083a3cf0680ad24aaad7aa496740722e5b45a`; package version remains `0.9.0`. All four user-approved loopback targets were reached through their existing Inventory entries and Credential Manager monitor aliases; the encrypted local store was not unlocked. Database identities/versions checked for this run were SQL Server Developer `16.0.4305.5`, PostgreSQL `16.15`, MySQL `8.4.11`, and Oracle Free 26ai in `FREEPDB1` (`V$INSTANCE.VERSION=23.0.0.0.0`). Docker Engine availability was not used as a gate. No local credential file was printed, copied, or edited.

**SQL Server 2022 — Presenter regression VERIFIED for the empty/UNKNOWN snapshot.** The current read-only command was `dba diagnose sqlserver2022 slow --json`, paired with the human CLI invocation and the generated HTML. The JSON triage status was `UNKNOWN`, with zero assessments and no confirmed labels; CLI also contained `UNKNOWN` and no Independent label; paired HTML contained `UNKNOWN` and had no external-resource references. This is a snapshot result, not a database-health assertion. No test-driver workload or database writes were used in this check. This closes the requested real current-HEAD empty-baseline status-presentation regression; it does not extend SQL Server feature/version coverage.

**PostgreSQL 16 — blocking roles VERIFIED; Independent Slow SQL remains PENDING.** The existing `pagila` fixture and rows were reused. A finite computation-only `generate_series`/MD5 SELECT started at `2026-10-21T11:59:47Z` and ran for 77.12 seconds under a transaction-local 85-second `statement_timeout`; no `pg_sleep`, DDL, or DML was used. Several live Toolkit samples did not expose a qualifying long-running candidate, so no `INDEPENDENT_SLOW_SQL` conclusion is claimed. A final synchronized sampling attempt failed in its local Python wrapper while decoding subprocess JSON with the host GBK codec; it produced no usable Toolkit result. Afterward, a read-only check found zero `DBA-Standalone-PG-Lab` sessions and the existing fixture rows remained `(1,0)` and `(2,0)`. This sampling/visibility gap is not evidence that the Collector is defective or that no slow SQL existed; the independent-slow real E2E remains open.

**MySQL 8.4 — PARTIAL-safe Independent Slow SQL behavior observed; positive independence remains unverified.** The existing Sakila data and fixture were reused; no setup/cleanup DDL was run. A finite SHA2 aggregation over bounded `sakila.film` row subsets used the statement-scoped `MAX_EXECUTION_TIME` hint (85-second cap, then 80-second cap) and did not use `SLEEP`. At approximately `2026-10-21T11:55:49Z`, a live snapshot observed a running statement with distinct `PROCESSLIST_ID` and Performance Schema `THREAD_ID`; post-test read-only checks found no matching active computation and fixture rows remained unchanged. Performance Schema statement/thread views were readable, but preflight/data visibility was `PARTIAL` (`instrumented_waits` unavailable). The Toolkit did not execute captured SQL. The query was interrupted by its per-statement timeout; the driver connection closed.

The first live snapshot exposed a false-positive path: despite PARTIAL data visibility and UNKNOWN evidence integrity, a long request received `INDEPENDENT_SLOW_SQL / CONFIRMED`. A minimal fix now treats top-level or permission-profile PARTIAL/UNKNOWN visibility, non-ready permission states, and non-complete full-profile evidence as incomplete blocking evidence in both priority-candidate and triage assessment construction. Regression cases cover report-level and nested PARTIAL/UNKNOWN visibility, missing permission, and incomplete full-profile evidence. A post-fix live sample retained an UNKNOWN classification and did not assign the Independent label; its offline HTML assessment also showed UNKNOWN evidence status and the explicit uncertainty that blocking evidence does not prove independence. The human CLI sample contained no Independent label and retained the PARTIAL limitation. Positive real MySQL independence is not verified because the blocking graph cannot currently prove full visibility.

**Oracle Free 26ai — blocker-chain behavior PARTIAL, identity and cleanup VERIFIED for this workload.** The reviewed existing `oracle_lab.py` was run once for 75 seconds (local start `2026-10-21T19:57:02+08:00`; Toolkit sample `2026-10-21T11:57:45Z`). Its local `SYS AS SYSDBA` connection was limited to PDB identity/sample-row checks, disposable actor creation, minimal grants, and cleanup. Three ordinary actor sessions used existing `CHINOOK.TRACK` rows; transactional updates were rolled back. The real graph contained one root candidate and two blocking edges. Toolkit output associated `INST_ID/SID/SERIAL#` for all three sessions; the root's XID and transaction duration were observed, and SQL_ID/session associations were present for active victims. The middle session retained both `BLOCKING_VICTIM` and `INTERMEDIATE_BLOCKER`; the leaf was `BLOCKING_VICTIM`; the root retained `LONG_RUNNING_TRANSACTION`. Root attribution was explicitly `UNKNOWN`, not confirmed, because the read-only monitor lacks optional `SELECT SYS.V_$LOCK` and `SELECT SYS.V_$LOCKED_OBJECT`; data visibility and the result remained `PARTIAL`. No privilege change was made to the Toolkit monitor. The live workload snapshot's positive role labels and evidence limits were present in the paired CLI/JSON/HTML reports; subsequent empty baseline checks showed `UNKNOWN`/`PARTIAL` consistently across all three outputs and offline HTML had no external resources. A read-only SYSDBA cleanup verification found zero `DBATRIAGE%` users and zero corresponding sessions. No existing user password was changed.

**UNKNOWN/PARTIAL and read-only boundary.** Real UNKNOWN was observed on the SQL Server empty baseline. Real PARTIAL was observed in MySQL due incomplete wait/blocking visibility and in Oracle due optional lock-view permissions. PostgreSQL's missed long-query candidate is recorded as unverified, not a negative/healthy result. Toolkit database writes, DDL/DML, KILL, grants, and captured-business-SQL execution: **NO**. Independent Oracle test-driver writes: **YES**, limited to one disposable user/grant set and transactional updates on existing sample rows, rolled back; cleanup verified. PostgreSQL/MySQL drivers issued only bounded read-only SELECTs. Existing sample databases and fixtures were retained. No test session remained after checks.

**Automated/static evidence.** After the final classifier and regression-test edits: `.venv\Scripts\python.exe -m pytest -q` — **770 passed, 2 skipped**; `.venv\Scripts\ruff.exe check .` — passed; `.venv\Scripts\python.exe -m mypy dba` — passed (60 files); credential-free external `test_oracle_lab_driver.py` — **4 passed**; `git diff --check` — passed. The Oracle live workload is distinct from these automated tests.

**Current conclusion.** `BUG-P1-TRIAGE-PARTIAL-VISIBILITY-001` is `VERIFIED` for the fix and safety behavior: automated regression plus a live MySQL PARTIAL sample withheld the Independent label. `V091-P1-TRIAGE-001` remains `E2E_PENDING`: PostgreSQL independent-slow candidate was not observed; MySQL positive independent classification is not provable with current PARTIAL visibility; Oracle Root Blocker remains UNKNOWN under current least privilege; and no live malformed/truncated-evidence injection was made. Task status remains controlled by Backlog. No commit/push or Phase 2 work occurred.

## 13.4 Targeted triage gaps, Oracle grant/revoke, and final CLI parity (2026-10-21 Asia/Shanghai)

**Source and scope.** Commit HEAD was `469083a3cf0680ad24aaad7aa496740722e5b45a`; package version remained `0.9.0`. Tests ran against the current uncommitted working tree, including the shared CLI final-summary fix and the existing evidence-safety changes. No commit or push was created. Only the four previously authorized local loopback labs were used. Database CLI output was captured in memory with explicit UTF-8 decoding; no credential values, raw local configuration, or full SQL text were emitted. Docker CLI availability was not used as a gate.

**PostgreSQL 16 — Independent Slow SQL VERIFIED for this scoped case.** The earlier 77.12-second computation began at `2026-10-21T11:59:47Z` and ended at approximately `12:01:04Z`; the first saved report capture began at `12:01:13.626925Z`, around nine seconds after completion. A subsequent saved report began at `12:02:35.784172Z`. Those samples did not overlap the workload, so the prior absence of a candidate was a sampling-window miss; saved evidence did not indicate a Collector, profile, permission, identity, or analyzer-filter failure. A separate orchestration attempt was lost when its implicit Windows GBK decoder rejected CLI output. A test-only wrapper now pins `encoding="utf-8"` with strict decoding, covered by a regression simulating `cp936` locale and Chinese JSON text (`tests/test_triage_cli_runner.py`).

For the bounded retest, PostgreSQL `16.15`, profile `pg13_18_slow`, Permission Readiness `READY`, and the `60s` long-running threshold were confirmed. One compute-only SELECT over existing Pagila sample data and bounded generated values ran with transaction-local `statement_timeout=82s`; it started at `12:22:33.993543Z`, completed at `12:23:49.930850Z`, and was sampled at `12:23:36.589961Z` with native PID `157`, duration `62,615ms`, `state=active`, and no wait event. Active-session, transaction, blocking, and long-running collectors succeeded without truncation; visibility was `FULL`. The result was `INDEPENDENT_SLOW_SQL / CONFIRMED`, rule `TRIAGE-INDEPENDENT-SLOW-01`, backed by complete long-running duration evidence and a complete blocking sample. Paired offline HTML: `reports/pg16_slow_20261021_202336.html`. The test connection closed and a read-only post-check found zero `DBA-Standalone-PG-Triage` sessions. No DDL/DML or Toolkit business-SQL execution occurred.

**MySQL 8.4 — PARTIAL source verified; no forced independence.** Current read-only evidence identified MySQL Community `8.4.11`, profile `mysql84_slow`, Permission Readiness `READY` with no missing optional permissions, but `data_visibility=PARTIAL` and full-profile status `PARTIAL`. All five current collectors succeeded without truncation. Preflight could read Performance Schema setup state and found the `events_waits_current` consumer disabled. The adapter consequently selected its reviewed `active_requests_no_waits` fallback, which intentionally supplies no current wait detail; the report explicitly records this limitation. This is a Performance Schema configuration limitation, not a missing grant, empty-data inference, or demonstrated Collector defect. Existing live evidence retained distinct `PROCESSLIST_ID` and `THREAD_ID`; the post-fix real sample withheld `INDEPENDENT_SLOW_SQL` in CLI/JSON/HTML while visibility remained PARTIAL. No wait consumer, MySQL permission, or server setting was changed. Current offline reports: `reports/mysql84_slow_20261021_203644.html` and `reports/mysql84_slow_20261021_203645.html`. Positive MySQL independence remains unverified while blocking/wait visibility cannot support it.

**Oracle Free 26ai — Root Blocker VERIFIED after temporary exact grants; initial permissions restored.** Before any change, the monitoring identity connected through its existing Windows Credential Manager alias to PDB `FREEPDB1`; SYSDBA independently confirmed Oracle Free version `23.0.0.0.0`. Direct `SELECT` grants on `SYS.V_$LOCK` and `SYS.V_$LOCKED_OBJECT` were absent, and there were zero `DBATRIAGE%` disposable users/sessions. In this PDB only, SYS AS SYSDBA temporarily granted exactly those two object privileges. Toolkit preflight changed from `PARTIAL` to `READY`, visibility `FULL`; no DBA, catalog-wide, role, or unrelated privilege was granted.

The reviewed `oracle_lab.py` used SYSDBA only for temporary ordinary-actor setup/cleanup; three workload sessions used a disposable ordinary actor against existing `CHINOOK.TRACK` rows, with updates rolled back. At `12:35:23.729567Z`, the graph supported one confirmed root and two victim edges. The root had `(INST_ID=1, SID=177, SERIAL#=11078)`, XID `9:20:790`, labels `ROOT_BLOCKER` and `LONG_RUNNING_TRANSACTION`, and complete evidence for `TRIAGE-ROOT-01` from `active_sessions:details.blocking_graph.roots`, plus transaction-age evidence. The middle session retained `BLOCKING_VICTIM` and `INTERMEDIATE_BLOCKER`; the leaf was `BLOCKING_VICTIM`; native Oracle identities included INST_ID/SID/SERIAL# and active SQL_ID associations. JSON, human CLI final update, and offline HTML agreed on the four labels; root cause remained `NOT_ESTABLISHED`. Paired live reports: `reports/oraclefree_slow_20261021_203523.html` and `reports/oraclefree_slow_20261021_203524.html`.

After the simulator exited, checks found zero temporary users and sessions. Only the grants added by this run were revoked; the final direct-grant set was empty, matching the initial state. A read-only post-revoke diagnosis returned `PARTIAL` permission/data visibility and `UNKNOWN` triage in JSON, CLI, and offline HTML; no existing password changed. Post-revoke reports: `reports/oraclefree_slow_20261021_203645.html` and `reports/oraclefree_slow_20261021_203646.html`.

**SQL Server 2022 — final shared Presenter parity VERIFIED.** The lab identity was SQL Server `16.0.4305.5`, database `AdventureWorks2022`, ODBC Driver 17, profile `sqlserver_shared_slow`, permission profile `sqlserver_slow_2022` READY. The run-owned `dbo.DBA_INCIDENT_LAB` fixture was confirmed absent before setup; the bounded 75-second simulator created/populated it, ran A→B→C plus an independent request, rolled back worker transactions, and explicit cleanup dropped the fixture. No Plan E2E was repeated. The first run showed JSON/HTML confirmed Root/Victim/Intermediate/Independent/Long-transaction labels while the human summary reflected an earlier partial snapshot. `BUG-P1-TRIAGE-CLI-FINAL-PARITY-001` was registered and fixed: when supplemental evidence changes the triage fingerprint, CLI emits a final updated summary while preserving the early emergency summary. After the fix, a second bounded A→B→C sample showed the same five labels in final CLI, JSON, and offline HTML; overall status was `COMPLETE`, while root-cause status remained `NOT_ESTABLISHED`. Empty post-cleanup baseline was `UNKNOWN` with zero assessments in JSON, CLI, and offline HTML. Reports: `reports/sqlserver2022_slow_20261021_203317.html`, `reports/sqlserver2022_slow_20261021_203318.html`, and empty baseline `reports/sqlserver2022_slow_20261021_203416.html`. Cleanup confirmed the fixture absent and zero `DBA-Standalone-SQLServer-Lab` sessions.

**CLI bug and automated verification.** The CLI fix changes presentation timing only; it does not alter database collectors, SQL Registry, classification rules, or JSON schema. Regressions cover completed-summary fingerprint changes, two-stage collection order, and UTF-8 subprocess decoding under simulated Chinese Windows `cp936`. Full repository pytest: **772 passed, 2 skipped**; `ruff check .`: **passed**; `mypy dba`: **passed** (60 source files); external credential-free Oracle simulator tests: **4 passed** (pytest emitted only a cache-write permission warning for the parent `.pytest_cache`). `git diff --check`: **passed** (Git emitted only line-ending normalization warnings).

**UNKNOWN/PARTIAL, write boundary, and remaining gaps.** Real `UNKNOWN` was observed on the SQL Server empty baseline. Real `PARTIAL` was observed for MySQL's disabled waits consumer and Oracle after the exact grants were revoked; all channels preserved the limitations, and neither asserted Independent. Toolkit DDL/DML, grants, KILL, or captured-SQL execution: **NO**. Independent drivers performed only authorized Oracle temporary user/privilege setup and transactional fixture updates (rolled back), plus SQL Server's run-owned fixture setup/drop; PostgreSQL workload was read-only; no new MySQL workload ran in this targeted turn. Temporary identities, sessions, and the SQL Server fixture were cleaned; no data volume or sample database was removed. No real malformed/truncated-evidence injection was performed; those cases remain automated-only.

`BUG-P1-TRIAGE-CLI-FINAL-PARITY-001` is `VERIFIED` in Backlog. `V091-P1-TRIAGE-001` remains `E2E_PENDING`: MySQL positive Independent classification is not currently provable while its wait consumer is disabled, and live malformed/truncated/incomplete evidence injection remains unverified. Do not start Phase 2. No commit or push occurred.

## 13.5 MySQL positive Independent Slow SQL and layered evidence closeout (2026-10-21 Asia/Shanghai)

**Source and scope.** Commit HEAD remains `469083a3cf0680ad24aaad7aa496740722e5b45a`; the working tree was already dirty and remains uncommitted. Software/package version is `0.9.0`. This was a targeted MySQL 8.4 follow-up; previously recorded SQL Server 2022, PostgreSQL 16, and Oracle Free 26ai evidence in §13.3–§13.4 was not rerun or overwritten. Only the authorized MySQL Docker lab at `127.0.0.1:3306` was used. Existing Toolkit Inventory target `mysql84` resolved to the OS Credential Manager alias `test-only-mysql-monitor`; credential status was READY in the approved local execution context. The independent test driver used the existing external lab configuration in memory; no config contents or credential values were emitted or copied. The instance identity was rechecked as MySQL Community `8.4.11`, database `sakila`, with `@@performance_schema=1`.

**Consumer and Instrument baseline.** Before the test, the exact raw `performance_schema.setup_consumers.ENABLED` value for `events_waits_current` was `NO`. The read-only Toolkit preflight showed `instrumented_waits=false` and selected the reviewed `active_requests_no_waits` fallback. The independent test driver had an applicable Performance Schema setup-table UPDATE privilege. The relevant existing lock Instruments `wait/lock/metadata/sql/mdl` and `wait/lock/table/sql/handler` were already `ENABLED=YES, TIMED=YES`; no Instrument was changed. Other wait Instrument groups were observed as `wait/io`: 52 enabled/7 disabled, `wait/lock`: 2 enabled, `wait/synch`: 342 disabled. For this path the reviewed active-request Registry query left-joins `events_waits_current`, while the blocking graph comes from the separate `data_lock_waits` Collector; the required minimal setting change was therefore the single Consumer, not a broad Instrument enablement. MySQL 8.4 documentation confirms setup-consumer changes take effect immediately and `ENABLED` is mutable ([setup_consumers](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-setup-consumers-table.html)); current wait events are exposed per thread through `events_waits_current` ([wait event tables](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-wait-tables.html)).

The driver temporarily changed only `events_waits_current` from `NO` to `YES`, verified the live value, and Toolkit preflight then reported `instrumented_waits=true`. It did not alter `setup_instruments`, server startup settings, global Toolkit configuration, grants, schema objects, or sample data. After sampling, the driver restored `events_waits_current=NO`; read-only post-check confirmed the exact original value. Wait Instrument group counts and the selected lock Instrument states remained as before. No temporary account/object or persistent server configuration was created.

**MySQL 8.4 — positive Independent Slow SQL VERIFIED.** A single independent test-driver session ran one compute-only aggregate over existing Sakila rows with the SQL statement's `MAX_EXECUTION_TIME(85000)` cap; it performed no business-data write, DDL, or DML. While the same request was observed active at 60 seconds, its native identity was `PROCESSLIST_ID=40` and Performance Schema `THREAD_ID=82`. Toolkit used the separate monitor alias and the existing `mysql84_slow` SQL and Permission Profiles; permission readiness was `READY`. Active-request and blocking collectors succeeded without truncation, `data_visibility=FULL`, full-profile evidence was `COMPLETE`, and triage status was `COMPLETE`. The matching assessment was `INDEPENDENT_SLOW_SQL / CONFIRMED`, rule `TRIAGE-INDEPENDENT-SLOW-01`, with matching PROCESSLIST_ID/THREAD_ID evidence and a sampled time of `2026-10-21T13:48:30.132866Z`. `root_cause_status` remained `NOT_ESTABLISHED`.

The final human CLI and JSON assessment both contained the same confirmed label and rule; the paired offline HTML contained them as well and had no external `http(s)` resources. The report is `reports/mysql84_slow_independent_20261021_214829.html`. Toolkit executed only its reviewed read-only Registry path: no Toolkit database writes, grants, KILL, or captured business SQL. The separate test driver changed only the temporary Performance Schema Consumer and executed the bounded SELECT. It closed the workload connection; post-check found zero remaining sessions for the workload `PROCESSLIST_ID`. The Consumer was restored before task closeout.

**Four-database evidence review.** This closeout adds no new SQL Server, PostgreSQL, or Oracle run. The existing §13.4 current-working-tree evidence remains the source for SQL Server 2022 final CLI/JSON/HTML parity and multi-label A→B→C plus Independent sample; PostgreSQL 16 `INDEPENDENT_SLOW_SQL / CONFIRMED` with complete blocking evidence; and Oracle Free 26ai root/victim/intermediate evidence with exact temporary lock-view grants, followed by revocation and the original permission state restored. These are scoped lab/version cells only; no legacy-version matrix is implied. Real `UNKNOWN` remains evidenced by the SQL Server empty baseline; real `PARTIAL` remains evidenced by MySQL after Consumer restoration and Oracle after grant revocation.

**Layered exception for anomalous evidence.** Per the user's explicit approval in this closeout request, malformed Collector evidence, identity conflict, synthetic truncation, and forced Collector failure are accepted through the existing Collector-boundary automated tests rather than requiring additional live database damage/injection. This is an acceptance-method adjustment, not a claim that those malformed states were reproduced against live databases. Real DB evidence still covers current positive classification, empty-baseline UNKNOWN, configuration/permission-derived PARTIAL, and CLI/JSON/HTML parity. The automated tests and this real E2E record are kept as distinct evidence classes.

**Automation and static gates.** Current working tree full suite: `.venv\Scripts\python.exe -m pytest -q` — **772 passed, 2 skipped**. `.venv\Scripts\ruff.exe check .` — passed. `.venv\Scripts\python.exe -m mypy dba` — passed (60 source files). `git diff --check` — passed; Git emitted only its existing LF-to-CRLF normalization warnings. These automated results do not substitute for the live MySQL sample above. No business source or tests were changed during this final acceptance turn.

**Current conclusion.** MySQL positive independence now has real evidence without forcing `PARTIAL` to `COMPLETE`; the server's exact original Consumer value and wait Instrument state were restored/retained, and no test session remained. Together with the scoped four-database evidence and automated UNKNOWN/PARTIAL boundary coverage, the task's approved acceptance scope is met. `V091-P1-TRIAGE-001` is updated to `VERIFIED` in the Backlog. This does not claim all diagnostic capabilities are complete across all six target databases or all target versions. No Phase 2 work, commit, or push occurred.

## 14. Phase 2 Top SQL architecture audit — V091-P2-TOPSQL-DESIGN-001 (2026-10-21)

**Scope/evidence.** Current source HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`; package version `0.9.0`; working tree was already dirty. Read-only inspection of existing SQL Registry files, profiles, permissions, collectors, presenters, and relevant tests; no database was accessed and no tests or source code were run/changed for this design-only task. The detailed design and primary vendor references are in [performance triage and SQL analysis design §15](../design/performance-triage-and-sql-analysis-v0.9.1.md#15-phase-2-top-sql-design-audit-and-implementation-split-2026-10-21).

| Engine | Current-HEAD audit result | Target/implementation/evidence boundary |
|---|---|---|
| SQL Server 2008 R2+ | Current `dm_exec_requests` exposes request-scoped values. `plan_cached.sql` contains cached-stat fields for a single session/handle in the Plan feature; no ranked `dm_exec_query_stats` Top SQL Collector/Profile exists. | Source-adjacent fields are `IMPLEMENTED` only for their present request/plan scope. Generic Top SQL is not implemented; no cross-version Top SQL E2E exists. Query Store is optional and not a requirement. |
| PostgreSQL 14+ | `pg_stat_activity` current request and `pg_stat_database` database-wide statistics are present; no `pg_stat_statements` Registry/Profile/Collector exists. | SQL-level Top SQL is not implemented. Extension is optional/preconfigured only; PG16+ `pg_stat_io` is not SQL-level attribution. No SQL-level E2E exists. |
| MySQL 5.7, 8.0+ | Current statement and blocker-directed recent history paths exist; no `events_statements_summary_by_digest` Top SQL path. | Recent SQL is not digest ranking. No SQL-level CPU or defensible SQL-level physical-read Top SQL is established by current code; no digest Top SQL E2E exists. |
| Oracle 11gR2+ | Current active request can carry associated V$SQL cursor cumulative fields; no SQL_ID/child Top SQL Collector/Profile exists. | Existing fields are not an independent ranked list; no all-version or RAC Top SQL E2E exists. No AWR/ASH/paid-pack dependency is allowed by this design. |

**Designed contract and implementation gates.** Future rows carry engine/version/Profile, database-native SQL and plan identity, metric name/value/unit, `CURRENT`/`CUMULATIVE`/`INTERVAL_DELTA`/`HISTORICAL` semantics, observation/window times, collection scope, source, permission and visibility status, plus reset/eviction limitations. Current snapshots, cache/digest/cursor counters, interval deltas, and genuinely retained history remain distinct. Counts without a measured interval do not establish current frequency. Interval deltas require two explicit bounded samples, exact identity/epoch matching, and safe handling of reset, restart, cache/child/digest churn; they remain a later opt-in task with no persistence or daemon. Missing metrics remain unavailable, not zero. Each engine task must update Registry, Profile, Permission Registry, Preflight, tests and shared output together.

**Acceptance plan (not test evidence).** `V091-P2-TOPSQL-CONTRACT-001` will first prove the shared typed contract and quality-state serialization with fixtures only. Each separately selected engine task then needs version-route and permission tests, unit/visibility tests, bounded current-HEAD lab E2E, exact metric units/semantics and CLI/JSON/offline-HTML parity. The interval-delta task additionally needs matching-counter, reset/eviction/identity-change, sampling-budget and low-impact lab cases. No criterion is satisfied by this design document itself.

**Status cross-check.** `V091-P1-TRIAGE-001` remains `VERIFIED` per the last Acceptance conclusion in §13.5 and canonical Backlog; this audit does not reopen it. The design task is recorded `VERIFIED` in Backlog for the documentation/static-audit scope only. No Phase 2 implementation started. Existing user changes and untracked files were preserved. No commit or push was created.

## 15. Shared Top SQL contract — V091-P2-TOPSQL-CONTRACT-001 (2026-10-21)

**Scope and baseline.** Implemented on working-tree base HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`; package version remains `0.9.0`. The worktree already contained user changes before this task; those were preserved. This task adds only the collector-neutral domain contract, shared presentation hooks, tests and this evidence. No database was connected, no database SQL/Collector/Adapter/Profile/Inventory was changed, and no engine-specific Top SQL capability or live E2E is claimed.

**Contract.** `dba/top_sql.py` defines timezone-aware collection time, engine/version/Profile, metric and ranking metadata, unit, `CURRENT`/`CUMULATIVE`/`INTERVAL_DELTA`/`HISTORICAL` semantics, scope, source, permission, data visibility, completeness, collection status, explicit limitations, and ranked items. A measured zero is a valid finite observation; an unavailable metric uses `null` plus a reason/status and cannot be ranked. A successful complete empty collection is distinguishable from unconfigured, unsupported, denied, failed, or unavailable collection. Completeness and representativeness/visibility are independent fields. Rows must follow the declared direction; comparisons require matching database, engine/version/Profile, metric, direction, unit, semantics, scope and evidence source.

**Native identity and safety.** Identity kinds explicitly separate SQL statement, plan and active request. Allow-listed native fields retain SQL Server handles/hashes/offsets/database ID; PostgreSQL queryid/dbid/userid separately from PID/backend_start; MySQL DIGEST/SCHEMA_NAME separately from PROCESSLIST_ID/THREAD_ID; and Oracle SQL_ID/CHILD_NUMBER/INST_ID separately from plan hash and session identity. No missing native identifier is synthesized. The contract has no SQL-text, credential, host, or connection-string field. Human renderers only emit allow-listed identity values, a bounded number of rows, metric values and quality metadata; they never render SQL text. HTML remains the existing escaped/offline shared renderer. Reports without `details.top_sql` are unchanged; an empty or unavailable result never produces a fabricated ranking.

**Automated evidence.** `.venv\Scripts\python.exe -m pytest tests/test_top_sql_contract.py tests/test_html_reports.py tests/test_presentation.py -q` — **46 passed**. Full suite `.venv\Scripts\python.exe -m pytest -q` — **798 passed, 2 skipped**. `.venv\Scripts\ruff.exe check .` passed. `.venv\Scripts\mypy.exe dba` passed (61 source files). `git diff --check` passed (Git reported only existing LF-to-CRLF normalization warnings). Tests verify native identity separation, Oracle child/instance data, SQL Server offsets, zero versus null, all four semantics, metric name/unit preservation without conversion, ordering and comparability guards, explicit reset/eviction/truncation limitations, JSON and human CLI mapping, offline HTML parity/redaction and unchanged legacy Slow report without a Top SQL section.

**Conclusion and boundary.** `V091-P2-TOPSQL-CONTRACT-001` is `VERIFIED` in the Backlog for shared contract and fixture/presentation scope only. No real Top SQL source, four-database ranking, Collector acceptance, or cross-engine ranking exists yet. The first engine remains undecided; the user must select one existing engine task before any Collector implementation starts. No commit or push was created.

## 17. SQL Server cache-resident Top SQL — V091-P2-TOPSQL-SQLSERVER-001 (2026-10-21)

### Current single-collection acceptance standard (2026-10-24; offline implementation)

This approved method supersedes the historical before/Toolkit/after DMV comparison procedure for the next live run. The helper performs exactly one Top SQL CLI collection for each of the seven required metrics. The JSON result and its corresponding saved offline HTML report come from that invocation; the human CLI Formatter is run in-process against the exact same `top_sql` object. A separate local read-only identity/permission query confirms the approved SQL Server instance and required permission; it is not a Top SQL collection. DMV snapshots, dynamic interval/rank-swap classification, the extra CPU Top-3 collection, and the temporary targeted-sampling mode have been removed.

Live checks retain SQL Server 2022 identity/version and Profile, permission readiness, complete collection/visibility, metric name/unit/cumulative semantics, at-most-10 rows, contiguous ranks, descending values and precision, SQL statement plus plan identity completeness, same-result JSON/HTML/CLI parity, non-sysadmin status, and the no-write/no-captured-SQL safety declaration. HTML and human CLI are display projections; full native SQL/plan identity remains in JSON and is checked by fixed expected-field mapping tests. This offline change does not close the task.

Independent deterministic regressions use fixed, independently checked SQL Server values and expected native fields. They cover each metric's source field/unit, Registry-side `TOP (?)` and deterministic tie ordering, complete statement identity and plan generation (including two plans for one statement), invalid collector ordering, and known average operands: `1494425 / 41 -> 36449.390243 -> 36449.3902` and `1528406 / 42 -> 36390.619047 -> 36390.6190`. These tests check six-place SQL division and four-place ranking separately; they do not use live Collector output as their oracle. Negative checks retain wrong rank, identity, plan, value, unit, completeness, permission, sysadmin and write-path failures.

Historical E2E JSON files are unchanged. Earlier reports' complete after-snapshot matches for logical reads, physical reads, execution count and elapsed time are historical auxiliary observations only, with their original sampling-window limitations; they do not decide PASS under the current standard. No live E2E was run after this change. `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`, limited to SQL Server 2022 lab evidence; compatibility E2E for the broader SQL Server target range is not implied.

**Offline verification (2026-10-24; HEAD `469083a`).** The focused acceptance and SQL Server collector suite passed **71 tests**; full pytest passed **870 tests, 2 skipped**. Ruff passed. MyPy passed for `dba` (64 files), the helper/acceptance tests (2 files), and the SQL Server collector tests with imported legacy test helpers excluded (1 file). `git diff --check` passed with only the existing LF-to-CRLF normalization notices. The full suite ran without the shared pytest cache and used a unique task-local basetemp after the existing `.tmp/pytest` ACL prevented cleanup of that shared path. No database, credential lookup, SQL load, or Docker operation was performed. Software version remains `0.9.0`; task remains `E2E_PENDING` for user review and the revised live run.

**Diagnosis-subcommand option placement correction (2026-10-22).** Static comparison with the user's successful `dba.exe diagnose ... top-sql ... --json` found `--credential-backend os` before `diagnose`, although `dba.cli` registers it on the `diagnose` subparser. A local parser-only `--help` check confirmed the misplaced form exits 2 and the corrected form exits 0. The helper now places the option after `diagnose <database_id> top-sql`; `--json` remains after metric/Top-N. It uses the same `.venv\\Scripts\\dba.exe`, `cwd=ROOT`, 90-second timeout, captured text output and default `env=None`, inheriting the invoking Windows user's environment/token. Explicit OS backend selection avoids encrypted-store fallback. Regression coverage asserts argument order and subprocess settings. No DB was accessed; user-reported valid JSON smoke is consistent with this correction but does not complete live raw-DMV/metric/output-parity checks. Task remains `E2E_PENDING`.

**Scope and baseline.** Implemented against current working-tree base HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`; package version remains `0.9.0`. The repository had pre-existing dirty files and an untracked user manual; those were preserved. The Backlog task is `E2E_PENDING`. SQL Server 2022 lab E2E is not claimed.

**Implementation.** Added reviewed SQL Server Registry query `sql/sqlserver/top_sql.sql` / YAML metadata. It server-ranks bounded `TOP (?)` rows from `sys.dm_exec_query_stats`, correlating `sys.dm_exec_sql_text` for database context. A row remains a statement/compiled-plan observation, not a query-hash aggregate: native `sql_handle`, `plan_handle`, `query_hash`, `query_plan_hash`, statement start/end offsets, `database_id` when available, and `plan_generation_num` are retained. No plan XML or SQL statement text is returned. The query has a 15-second Registry timeout and 101-row fetch cap; CLI Top N is bound, deterministic and limited to 1–100. No captured SQL is executed and the plan cache is not modified or cleared.

The implemented rankings are all `CUMULATIVE`: worker CPU time (microseconds; native accuracy is millisecond precision), logical reads (pages), physical reads (pages, explicitly not OS/device I/O), execution count (executions, not QPS), elapsed time (microseconds; millisecond precision), average CPU and average elapsed (microseconds/execution, computed from cumulative totals divided by execution count). Query text is deliberately omitted from CLI/JSON/HTML rather than copied into a diagnostic artifact. Results carry counter-epoch-unknown, cache-eviction, recompile-reset and metric-specific precision/device-I/O limitations. Empty successful cache reads are complete empty results, not fabricated zero-ranked entries; text or native-identity loss and fetch truncation lower completeness.

**Version/Profile/Permission evidence.** Profile/Registry validation accepts a shared query route for SQL Server 2008 R2, 2012, 2014, 2016, 2017, 2019 and 2022 without later-only DMV columns. The legacy permission profile requires `VIEW SERVER STATE` through SQL Server 2019; SQL Server 2022 uses `VIEW SERVER PERFORMANCE STATE`. SQL Server 2025 is explicitly `UNKNOWN`, has no executable Registry route and is not represented as implemented or verified. Static route validation is not live old-version compatibility evidence. Diagnosis requires a verified declared/detected version and permission preflight; missing permissions produce a manual-only reference grant, never an executed GRANT. No Query Store or additional permission is required.

**Product/output path.** CLI: `dba diagnose <database_id> top-sql --metric cpu_time --top 10`; supported metric arguments are `cpu_time`, `logical_reads`, `physical_reads`, `execution_count`, `elapsed_time`, `average_cpu_time` and `average_elapsed_time`. Default human CLI and offline HTML show at most ten identities, with omitted-row count; JSON includes the requested Top N. All outputs identify metric, unit, cumulative semantics, source, profile, permission/data visibility, collection time and limitations. SQL text is absent from all outputs. The shared offline HTML renderer is reused.

**Automated evidence.** `.venv\Scripts\python.exe -m pytest -q` — **811 passed, 2 skipped** after the final timeout-degradation test and Adapter compatibility fix. `.venv\Scripts\ruff.exe check .` — passed. `.venv\Scripts\mypy.exe dba` — passed (64 source files). `.venv\Scripts\python.exe -m dba validate` — passed (4 Inventory entries, 104 Registry SQL scripts). `git diff --check` — passed; Git emitted only its existing LF-to-CRLF normalization warnings. New focused tests cover SQL Server 2008 R2 through 2022 static route declarations, 2025 UNKNOWN, version permission differences, all metric units/semantics and averages, statement offsets and plan generation identity, server-bound Top N/metric parameters, bounded fetch/timeout, empty cache, missing text/identity, truncation, and CLI/JSON/offline-HTML result parity. The Top SQL Incident Summary remains `UNKNOWN / NOT_ASSESSED`; a cumulative ranking does not claim current database health. These fixtures are automated evidence only.

**Real E2E gate.** Read-only environment checks found Docker CLI could not access `npipe:////./pipe/dockerDesktopLinuxEngine` (permission denied). `Test-NetConnection 127.0.0.1 -Port 1433` returned `False`; `Get-NetTCPConnection -LocalPort 1433 -State Listen` returned no listener. The existing Inventory target is the approved loopback SQL Server 2022 asset, but its live identity/version could not be reconfirmed. No Credential Manager query, database connection, test SQL/workload, or database write occurred. The real E2E matrix therefore remains `PENDING`, not failed and not verified. Resume after the approved SQL Server 2022 lab listener is available: re-check identity/version and monitor permission Profile, seed multiple bounded statements with distinct execution/resource totals using the separate test driver, compare cache DMV ranks against those observations, run Toolkit read-only collection, inspect CLI/JSON/HTML parity, then confirm driver sessions/resources are clear. No legacy-version E2E is inferred.

**Conclusion.** `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING` in the canonical Backlog. The next engine Collector is not started; `V091-P2-TOPSQL-POSTGRESQL-001` remains `BACKLOG`. No software version change, commit, or push occurred.

**Lab availability recheck (2026-10-21).** At HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`, `Test-NetConnection 127.0.0.1 -Port 1433` returned `TcpTestSucceeded=False`, and `Get-NetTCPConnection -LocalPort 1433 -State Listen` returned no listener. Docker CLI availability was not treated as a database-availability test. Since the approved endpoint was not listening, no credential lookup, SQL Server identity/version query, Toolkit diagnostic, test-driver workload, database write, or output comparison was attempted; this is an environment block, not an E2E failure. The task remains `E2E_PENDING`.

**Static scope note (not live evidence).** The reviewed Registry SQL reads `sys.dm_exec_query_stats` without a database filter, so its ranking population is the instance plan cache. `st.dbid` is retained per returned statement as its database context when available. The current result contract's `metric_scope=SQL_STATEMENT` describes item granularity; it does not encode the collection population as `INSTANCE` or `DATABASE`. Static review did not find an explicit `DATABASE` scope claim, but live CLI/JSON/HTML scope presentation remains unverified and must be checked after the lab returns. No code was changed while the endpoint was unavailable.

**Scope contract correction and automated evidence (2026-10-21).** Added `CollectionScope` and the additive `TopSQLResult.collection_scope` field. Existing constructor calls remain compatible and default to `UNKNOWN`; SQL Server collector results—including unavailable/error results—declare `collection_scope=INSTANCE`, while retaining `metric_scope=SQL_STATEMENT`. Native per-row `database_id` remains only the SQL statement's database context and does not imply a database-filtered ranking. Collection scope participates in result comparability. Human CLI, JSON, and offline HTML expose the collection scope. Regression coverage verifies instance population versus statement granularity, retained row database context, collection-scope comparability, output parity, and legacy reports without the new field.

**Automated verification.** Focused command `.venv\Scripts\python.exe -m pytest tests/test_top_sql_contract.py tests/test_top_sql_sqlserver.py tests/test_presentation.py tests/test_html_reports.py -q` — **61 passed**. Full `.venv\Scripts\python.exe -m pytest -q` — **813 passed, 2 skipped**. `.venv\Scripts\ruff.exe check .` passed. `.venv\Scripts\python.exe -m mypy dba` passed (64 source files). `git diff --check` passed with only existing LF-to-CRLF normalization notices. These are automated/contract results, not database E2E.

**Remaining real E2E.** Per the user's instruction, this turn did not repeat Docker/port checks or connect to a database. No actual SQL Server version, monitor permission readiness, cache contents, metric ranks/units/averages, Top N behavior, native identity association, CLI/JSON/HTML live parity, or database write/cleanup status was observed. `V091-P2-TOPSQL-SQLSERVER-001` therefore remains `E2E_PENDING`; resume live validation only when the user reports the existing lab is reachable. No next-engine Collector or comprehensive-diagnosis integration was started. The user decided that all four engine collectors must be completed before a separate integration task is defined and approved.

**Live E2E resume attempt (2026-10-21).** The user reported the SQL Server Docker lab running. Existing Inventory identifies target `sqlserver2022` on the authorized loopback endpoint, database `master`, declared family `2022`, using alias `sqlserver-test-monitor`. Before connecting, Toolkit credential checks reported Windows Credential Manager `UNAVAILABLE`; direct OS-keyring retrieval for the alias failed, while the default command path selected the locked Encrypted Local Store and required interactive unlock. No unlock, password input, or credential change was attempted. This is a credential-access blocker in the current execution context, not evidence that the lab is down. No database connection was made; actual identity/version, profile/preflight, metrics, ranks, native handles, collection scope in live output, and CLI/JSON/HTML live parity remain unverified. No test workload, Toolkit query, database write, session, transaction, object, or configuration change occurred; cleanup is not applicable. The task stays `E2E_PENDING`.

**Automated gates on the current dirty working tree.** Focused tests `.venv\Scripts\python.exe -m pytest tests/test_top_sql_contract.py tests/test_top_sql_sqlserver.py tests/test_presentation.py tests/test_html_reports.py -q` — **61 passed**. Full suite `.venv\Scripts\python.exe -m pytest -q` — **813 passed, 2 skipped**. Ruff and MyPy passed. `git diff --check` passed with existing line-ending notices. One initial concurrent pair of pytest runs raced while cleaning the shared `.tmp/pytest` tree and produced setup/test errors; focused and full suites were then rerun serially and passed. No product code changed in this E2E resume attempt.

**Final acceptance resume (2026-10-22; HEAD `469083a3cf0680ad24aaad7a496740722e5b45a`).** The user reports a successful command from their normal Windows PowerShell: `dba.exe diagnose sqlserver2022 top-sql --metric cpu_time --top 10`. The user-observed output identifies SQL Server 2022 `16.0.4305.5`, Profile `sqlserver_top_sql_shared`, `COLLECTED`, Permission `READY`, Visibility/Completeness `COMPLETE`, collection population `INSTANCE`, item granularity `SQL_STATEMENT`, and descending cumulative CPU Top 10. This confirms one user-run CPU smoke path and live scope/status display, but it is not independently captured or compared against DMV rows in this session.

**Current execution-context result.** Retrying through the local `.venv\Scripts\dba.exe` with JSON and a temporary HTML report returned `CredentialUnavailable: Interactive terminal required to unlock credential store` before connecting. No database identity query, metric collection, raw DMV query, or write was made by this Codex process; Encrypted Local Store was not unlocked. This is a process-context credential limitation, not a database availability finding. No workload or database object was created, and there is no cleanup work.

**Prepared live-verification helper.** Added `scripts/acceptance/verify_sqlserver_top_sql.py` for the user to run in the normal interactive PowerShell context where the existing alias works. The helper strictly limits itself to Inventory target `sqlserver2022` at `127.0.0.1:1433` / `master`, requires live SQL Server 2022 identity, uses the existing OS credential alias without fallback to the encrypted store, and connects with read-only/autocommit options. Its bounded independent reference query reads cache DMV statistics only; it generates no load, DDL, DML, business SQL, or persistent files, and deletes only its own temporary HTML directory on exit. The sanitized JSON output compares CPU, logical reads, physical reads, execution count, cumulative elapsed and both average metrics against adjacent raw DMV snapshots; checks Top 10/Top 3 ordering, statement/plan identity and generation, scope, permissions, CLI/JSON/HTML metric parity, and reports whether any non-zero physical-read sample existed. The helper contains no password and suppresses raw driver exception text. It was syntax-checked and linted, but has not yet been executed against the database.

**Automated gates.** Focused `.venv\Scripts\python.exe -m pytest tests\test_top_sql_contract.py tests\test_top_sql_sqlserver.py -q` — **41 passed**. Full suite using a unique per-run pytest temp root to avoid the shared `.tmp\pytest` cleanup race — **813 passed, 2 skipped**. `.venv\Scripts\mypy.exe dba` — passed (64 source files). The first full-suite attempt overlapped a pytest temp cleanup and produced one fixture setup error; it is not counted. A subsequent isolated-temp serial full run passed. `.venv\Scripts\ruff.exe check .` and helper compilation passed; `git diff --check` passed with only existing LF-to-CRLF notices. These automated checks do not replace the pending live metric-to-DMV E2E.

**Identity and limitations to resolve from helper output.** The same visible `sql_handle`/statement offsets/`query_hash` appearing in different ranked rows must remain separate if `plan_handle` or plan generation differs; do not merge or file a product bug without matching live raw DMV identities. The shared CLI and HTML table emphasize SQL statement identity and metric value, while JSON carries the separate native plan identity; review rank/value parity across all three and plan identity in the structured result. CPU/elapsed DMV time has millisecond source resolution despite microsecond units; logical/physical reads are page counters, and physical reads are not device I/O. Cache counters are cumulative only for a plan's current cache lifetime and can reset on recompile, eviction, restart or cache removal; no cache flush is permitted. Zero physical reads is a valid observation and should remain a limitation/sample note, not a failure or fabricated positive result.

**Conclusion.** `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`; current-session evidence does not yet prove metric values/ranks against raw DMV rows, Top N live behavior, native plan distinctions, or HTML parity. User-reported CPU smoke is preserved without overstating it as full E2E. Next action is for the user to run `scripts/acceptance/verify_sqlserver_top_sql.py` in normal PowerShell and return its sanitized JSON. The Backlog records human CLI readability and bounded/redacted SQL summary/detail viewing as requirements for the future comprehensive-diagnosis integration task, which remains deferred until all four engine collectors are VERIFIED; no separate Task ID is created now. No PostgreSQL Collector, comprehensive-diagnosis integration, commit or push was started.

**Acceptance-helper AttributeError hardening (2026-10-22).** The user's `{"result":"BLOCKED","error_type":"AttributeError"}` output did not include a traceback or source location, so the original runtime line cannot be truthfully identified from that output alone. Static interface review confirmed `Inventory.get`, `KeyringCredentialStore.get`, `SQLServerSettings.load`, and the CLI's `top_sql` JSON envelope are present in current source. It also identified an unchecked JSON-shape access in `_run_toolkit`: a valid non-object JSON response could reach `.get()` before type validation and raise `AttributeError`. The helper now validates the CLI envelope/result/item/identity/profile shapes before field access, and its failure JSON reports an allow-listed stage, script basename, script line, exception class and fixed summary; raw exception text, DSN, credentials and SQL are never emitted. Credential lookup remains a direct OS-store alias read with no encrypted-store fallback. This is helper-only hardening and does not modify the Collector or normal `dba ... top-sql` path. Credential/result-shape/exception-path Mock regressions: 10 passed; Ruff passed; MyPy passed for the acceptance test and 64 `dba` source files; `git diff --check` passed with existing line-ending notices. No database connection was attempted and no live E2E evidence was added. The user should rerun the helper and provide its sanitized JSON if it remains blocked; the Top SQL task status is still `E2E_PENDING`.

**Raw DMV helper timeout defect (2026-10-22).** The user's sanitized report identifies `stage=raw_dmv`, line 200. At that line `_raw_rows()` assigned `cursor.timeout = 10`. The connection is the native object returned by `pyodbc.connect()` (`pyodbc.Connection`); its `.cursor()` returns a native `pyodbc.Cursor`. Local pyodbc 5.3.0 API introspection (no DB connection) confirmed `Connection.timeout` exists while `Cursor.timeout` does not; Cursor `.execute`, `.description`, and `.fetchall` do exist. The project's `SQLServerAdapter` also sets `self._connection.timeout` before creating the cursor. The exact cause is therefore an invalid Cursor attribute assignment, not a dict/tuple conversion problem. The helper now sets `connection.timeout = 10` before creating the cursor. It still runs the same raw DMV query, reads `description` column tuples and `fetchall()` row tuples, and maps those tuples to dictionaries for rank/value/identity comparisons. A strict-slot Mock regression models the pyodbc object shape and verifies timeout placement, bounded Top N parameter, original DMV query, tuple mapping, and cursor closure. Targeted tests: 25 passed; Ruff, MyPy, and `git diff --check` passed (existing line-ending warnings only). No database was accessed or modified; this does not establish live E2E. Task remains `E2E_PENDING` pending user rerun.

**Toolkit JSON failure localization (2026-10-22).** The user's later report identifies `stage=toolkit_json`, line 305, which maps to the `RuntimeError` raised when `json.loads(completed.stdout)` fails. Thus the confirmed immediate condition is non-parseable CLI stdout (the caught cause is `JSONDecodeError` or `UnicodeError`); the old report cannot establish whether stdout was empty, contained non-JSON text, or had an encoding issue. It does not implicate DMV value drift because no DMV comparison has run at that point. The helper now distinguishes nonzero child exit, empty stdout, JSON syntax/encoding failure, invalid JSON envelope/result/profile, and a Toolkit-reported failure using fixed `check_id` and `failure_reason` values; JSON syntax errors may include numeric line/column only. It never includes stdout/stderr text or exception messages. Once output parses, per-metric `failure_checks` now separately classify Collection, Permission, Visibility, completeness, Top-N limit, order, identity, average formula, CLI/HTML parity, and raw DMV comparison. Each raw comparison is bracketed by timestamps and reports whether the top-N cache identities/counters changed between snapshots. A changed snapshot is labeled `DMV_STATS_CHANGED_DURING_WINDOW` only when neither before nor after sample matches; it remains a failed comparison, with no percentage tolerance or forced pass. The Top 3 count remains exact; Top 10 is an upper limit because a valid cache may contain fewer rows. New Mock coverage exercises the reported JSON parse path, exit/contract classifications, sanitized location, quality failures, and changing DMV identities/counters. Targeted tests: 30 passed; Ruff, MyPy, and `git diff --check` passed. No database connection or Toolkit product code change occurred. Whether this Windows CLI subprocess actually emitted empty output, console text, or invalid JSON is still unconfirmed until the user reruns the helper; no Toolkit product Bug is established. The task remains `E2E_PENDING`.

**PARTIAL result targeted static analysis and helper correction (2026-10-22; no database access).** The user supplied aggregate counts only (7 `CLI_HTML_PARITY`, 4 `RAW_DMV_COMPARISON`, 2 `AVERAGE_FORMULA`, 1 `HUMAN_CLI_PARITY`); the per-row sanitized output was not available, so the historical raw/average failures cannot be conclusively adjudicated from those counts alone. Static source review establishes that each metric's JSON and HTML are emitted by the same `dba diagnose ... top-sql --json --report ...` subprocess invocation and therefore share one Toolkit report snapshot. The helper's HTML parser had expected English headers while the current offline renderer localizes the table headers (`排序`, `SQL 原生身份`, `指标值`); its seven HTML parity failures are explained by this helper parser mismatch, not evidence of seven Collector data divergences. The parser now accepts both localized and English headers and compares rank, native SQL identity, and numeric value exactly by decimal equivalence (format scale such as `100` versus `100.0000` is not a tolerance).

The separate human CLI command is a distinct invocation and therefore a distinct cache snapshot. The helper now brackets that invocation with raw DMV samples; exact output parity is distinguished from a snapshot-consistent value change (`INCONCLUSIVE`) and a real representation/identity mismatch (`MISMATCH`). The raw DMV reference is also bracketed around each JSON/HTML invocation and compares complete statement/compiled-plan identity (`sql_handle`, offsets, database context, query/plan hashes, `plan_handle`, generation) plus visible counters. Stable differing results remain failures; if identities/counters/top-N membership changed and neither adjacent snapshot matches, the outcome is `INCONCLUSIVE`, with entering/leaving top-N/cache membership explicitly ambiguous. No arbitrary percentage tolerance is used.

Average checks now join observations by complete native statement/plan identity rather than rank position, validate cumulative total divided by `execution_count` using the returned SQL decimal scale and exact rounded value, and report `INCONCLUSIVE` only when no adjacent snapshot can establish the same identity while DMV data changed. The SQL Registry expression remains `CONVERT(decimal(38, 4), total) / NULLIF(execution_count, 0)`; no product formula defect was established from the aggregate failure count. The helper's previous rank-position matching and permissive numeric tolerance are removed, not used to force a pass.

The prior helper's permission observation used a different `HAS_PERMS_BY_NAME` scope from `sql/sqlserver/monitor_capabilities.sql` and collapsed SQL `NULL` to false. It now uses the same `HAS_PERMS_BY_NAME(NULL, NULL, ...)` probes and preserves `NULL` as unknown. For SQL Server 2022, `VIEW SERVER PERFORMANCE STATE` is the required Top SQL permission; `VIEW SERVER STATE` is not required by this feature. Thus `VIEW SERVER STATE=false` alone is compatible with `READY`, but a same-snapshot `VIEW SERVER PERFORMANCE STATE=false` conflicts with a `READY` profile and must remain a reported mismatch; no `sysadmin` grant or permission change is proposed. The supplied prior values are not a fresh probe and cannot resolve whether the old scope caused the reported discrepancy.

These are acceptance-helper corrections only; no Collector, Registry, Adapter, Permission Profile, or Toolkit Presenter was changed. Mock regressions: `.venv\Scripts\python.exe -m pytest tests/test_sqlserver_top_sql_acceptance.py -q` — 26 passed. Ruff passed for the helper/tests; MyPy passed for the acceptance tests and `dba` (64 files); `git diff --check` passed with existing line-ending normalization notices. An initial test collection caught an indentation error in the helper's average calculation; it was corrected before the passing run. No database connection, workload, Toolkit query, or permission operation was performed. The reported four raw comparisons and two average checks must be rerun by the user: the helper will report stable mismatches as failures and changing-cache comparisons as `INCONCLUSIVE`. `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`; this static/Mock result is not real E2E.

**Follow-up to latest user-reported PARTIAL (2026-10-22; static review and Mock regressions only).** The user's latest JSON reports all seven `HTML_JSON_PARITY` checks failing after the localized-header support was added. The remaining common mismatch is the UI identity projection: the shared HTML Presenter emits only `sql_identity` (not `plan_identity`), redacts/bounds each native field to 100 characters, then bounds the whole cell; the helper had compared the full JSON SQL identity string. SQL Server's `sql_handle` can render to 130 characters, so that exact comparison can fail even when the displayed projection is correct. This is not evidence of a Presenter defect: HTML is a bounded DBA-facing view, while full SQL and compiled-plan identities are retained and validated in JSON. The helper now mirrors the Presenter projection for HTML parity, separately checks complete SQL/plan identity in JSON, and returns fixed reasons `PARSER_MISMATCH`, `ROW_NOT_FOUND`, `IDENTITY_MISMATCH`, or `VALUE_MISMATCH`; it also records the HTML identity display contract. Tests compare against the actual shared Top SQL section, including a long handle and distinct plan identity. No Presenter change was needed.

The counter diff now checks monotonicity only for cumulative totals (`total_cpu_time`, logical/physical reads, execution count, total elapsed time). A decrease in derived average fields is reported separately as `NORMAL_AVERAGE_CHANGE`; it cannot produce `COUNTER_DECREASED_OR_RESET`. A numeric regression mirrors the reported pattern: CPU/elapsed/count totals increase while average CPU and average elapsed decrease.

The two previous average `INCONCLUSIVE` results also had a precision-contract defect: JSON `metric_value` is the ranking value explicitly cast to `decimal(38,4)`, while the adjacent DMV's raw `average_*` expression has finer division precision (commonly six decimal places). The helper incorrectly compared those two distinct representations. It now compares JSON to DMV `ranking_value`, and independently recomputes raw average from cumulative total/execution count at the returned SQL decimal scale. This removes the false precision mismatch without a tolerance; formula disagreement remains `MISMATCH`, and no matching identity/snapshot remains `INCONCLUSIVE`. The Registry formula was inspected and no product formula bug is indicated by the current static evidence.

Human CLI remains a separate invocation: when JSON and human output each match their own adjacent DMV snapshot but the counter population changes between invocations, the helper reports both observations and keeps cross-time exact parity `INCONCLUSIVE`. It does not erase that state or turn it green. Targeted tests: **33 passed**; full pytest: **846 passed, 2 skipped**; Ruff passed for helper/tests; MyPy passed for helper tests and all 64 `dba` source files; `git diff --check` passed with existing line-ending notices. No database access, load, permission change, or Toolkit write occurred. Software remains `0.9.0`; `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING` until the user reruns the live helper and the real result supports closure.

**Follow-up to latest seven HTML and two average inconclusive checks (2026-10-22).** Further static comparison against `dba/reporting/presenters.py` confirmed the HTML table is a bounded presentation contract: it renders `sql_identity` only, applies redaction and a 100-character cap to each native value, then caps the full identity cell; it does not render `plan_identity`. SQL Server handles can be 130 characters. The prior helper's full-string comparison therefore falsely marked a valid shortened display as `IDENTITY_MISMATCH`; it now mirrors the exact display projection. JSON is separately checked for full SQL and plan identities; no claim is made that HTML exposes plan identity. HTML parity now reports `PARSER_MISMATCH`, `ROW_NOT_FOUND`, `IDENTITY_MISMATCH`, or `VALUE_MISMATCH`, and persists a display-contract label. A full Presenter-to-helper regression verifies long-handle truncation and plan identity separation. No product Presenter change was justified.

Average checking now distinguishes the raw SQL division result from the ranked result: Registry ranking wraps the division in `CONVERT(decimal(38,4), ...)`, while the raw average retains finer scale. JSON must match raw `ranking_value`; the independent formula check compares cumulative total / execution count with the unrounded DMV average at that DMV value's exact scale. Formula mismatch remains a failure; snapshot/value drift remains `INCONCLUSIVE`, with fixed reason and before/after statuses. A regression with total CPU `1,000,000`, count `3`, raw average `333333.333333`, and ranked value `333333.3333` verifies precision separation without tolerance. The diff routine now treats only cumulative totals/counts as monotonic counters and labels changing derived averages `NORMAL_AVERAGE_CHANGE`; a test mirrors increasing CPU, elapsed, reads/counts alongside declining averages.

The helper/Mock changes and tests passed: focused **33 passed**, full **846 passed, 2 skipped**, Ruff `check .`, MyPy for the acceptance tests and all 64 source files, and `git diff --check` (line-ending notices only). Human CLI remains a different sampling instant; matching each output to its bracketed DMV sample does not establish cross-time exact equality and remains `INCONCLUSIVE` when counters change. No database connection, workload, write, permission change, or captured SQL execution occurred. This is not live E2E; task status remains `E2E_PENDING`.

**Latest user-reported `PARTIAL` follow-up (2026-10-22; static analysis and helper regression only).** The latest run reports seven `HTML_JSON_PARITY / IDENTITY_MISMATCH`, one `average_elapsed_time / RAW_DMV_AVERAGE_FORMULA_MISMATCH`, and one `HUMAN_CLI_PARITY / CLI_OUTPUT_PARITY_MISMATCH`. This disproves the earlier working hypothesis that the remaining seven HTML failures were explained by comparing full JSON identity to the intended bounded display: the prior run's result did not include the actual sanitized cells, and the current repository contains no retained report artifact. The helper deletes its temporary HTML on exit. Therefore the first differing HTML field and actual average operands cannot be reconstructed from the aggregate result; no Presenter, SQL arithmetic, or CLI product defect is established yet.

The helper now computes the expected HTML row by invoking the actual shared `_top_sql_section` Presenter, then compares the parsed DOM cell and numeric value exactly. On an identity mismatch it emits only a fixed classification, first differing field name, field-name lists, and cell lengths—never identity values. The human CLI mismatch similarly gets a fixed first-difference classification (row shape/count, rank, identity field, or numeric value); its full stdout remains suppressed. Average mismatch output now records the matched full SQL/plan identity field set and numeric-only operands (raw cumulative elapsed, execution count, raw DMV average, Toolkit rank value, and DMV ranking value) for both adjacent snapshots. This can distinguish a formula issue from representation or result mismatch on the next local run without exposing SQL or credentials.

The Registry and raw-DMV reference both use `CONVERT(decimal(38,4), total_elapsed_time) / NULLIF(execution_count, 0)`; ranking is separately converted to `decimal(38,4)`. SQL Server decimal division precision rules yield a `decimal(38,6)` raw average for this bigint denominator when the integral-result precision exceeds 32 digits; the ranked output remains four decimal places. The helper now checks six-place `ROUND_HALF_UP` for the raw formula and exact numeric equality against the four-place ranking value; no tolerance was added. This type derivation follows [Microsoft's precision/scale rules](https://learn.microsoft.com/en-us/sql/t-sql/data-types/precision-scale-and-length-transact-sql?view=sql-server-ver15). Whether the supplied real mismatch is caused by operands, a type difference, or an incorrect expression remains unproven because those per-row numbers were not retained in the provided result.

Targeted acceptance-helper regressions: **35 passed**; full pytest: **848 passed, 2 skipped**; `ruff check .` passed; MyPy passed for the acceptance tests and all 65 discovered source files; `git diff --check` passed (Git emitted only existing LF-to-CRLF normalization notices). No database connection, workload, permissions, Collector, Registry, CLI Formatter, Presenter, or product code was changed. Task remains `E2E_PENDING`; rerun the acceptance command in the user's PowerShell context and return its sanitized JSON, which now includes the precise diagnostics.

**Identity parity root cause confirmed from the user's next result and fixed offline (2026-10-22).** The user reports seven HTML `IDENTITY_MISMATCH` results with `expected_field_names=[]`, expected-cell length 20, and actual-cell lengths 195/217; the CLI expected identity is also length 20 while the actual is 185. Source tracing proves `_json_rows()` extracted `sql_identity.fields` and `plan_identity.fields` into convenience maps (`fields`, `plan_fields`) but discarded the original contract objects. The parity code then passed this flattened row to `_top_sql_section()` and `_expected_native_identity()`, both of which read the nested `sql_identity` member. With it missing they correctly emitted the 20-character fallback `identity unavailable`; the actual HTML/CLI contained the native identity. This is a shared acceptance-helper object-shape defect, not evidence of a Presenter/CLI product defect. The fix retains both original identity objects alongside the flattened DMV-comparison maps. Identity-diff parsing now excludes placeholder text from field-name extraction, and the CLI result keeps the outer `IDENTITY_MISMATCH` category separate from the more specific nested difference classification.

An offline fixed-JSON regression reproduced the exact 20-character fallback and empty expected field list with a long SQL Server handle, then verified the corrected parser against the actual `_top_sql_section` projection and `render_top_sql_human()` output, including full plan identity retention in the structured row. Focused acceptance tests: **37 passed**; full pytest: **850 passed, 2 skipped**; Ruff passed; MyPy passed for 65 source files; `git diff --check` passed with existing line-ending notices. No live database run was made. This resolves the script defect in the reported seven HTML checks and the shared CLI expected-identity mismatch at code level; the live result is not reclassified from the existing run. The remaining average-elapsed failure, the additional failure(s) within the reported total of 10, and the one inconclusive result still require their sanitized check details for precise disposition; no average rule or acceptance threshold was weakened. `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`.

**Average formula precision correction (2026-10-22; offline fixed operands only).** The user supplied exact SQL Server 2022 values, which resolve the earlier open average-formula question without another database run: for `total_cpu_time=1,494,425` and `execution_count=41`, exact division is `36,449 + 16/41 = 36,449.390243902…`; the DMV's raw `decimal(38,6)` expression returns `36,449.390243`, while the separately cast `decimal(38,4)` ranking is `36,449.3902`. For `total_elapsed_time=1,528,406` and `execution_count=42`, exact division is `36,390 + 26/42 = 36,390.619047619…`; the raw DMV result is `36,390.619047`, and the ranking value is `36,390.6190`. The numerator is `decimal(38,4)` and the denominator `bigint` (`decimal(19,0)`); the division precision formula initially yields precision 58, scale 24, and SQL Server's maximum-precision reduction produces a `decimal(38,6)` result when the integral part requires more than 32 digits. The observed raw values are truncated at six places, not rounded half-up. A subsequent conversion to `decimal(38,4)` is a distinct operation; its result is validated separately against the observed ranking value. Microsoft's documentation describes the precision/scale derivation and scale reduction ([precision, scale, and length](https://learn.microsoft.com/en-us/sql/t-sql/data-types/precision-scale-and-length-transact-sql?view=sql-server-ver15)) and default rounding when converting to a lower decimal scale ([decimal and numeric](https://learn.microsoft.com/en-us/sql/t-sql/data-types/decimal-and-numeric-transact-sql?view=sql-server-ver17)); the specific division truncation above is established by the user's supplied SQL Server outputs. The helper's former `ROUND_HALF_UP` raw-division expectation was wrong; it is replaced with exact six-place truncation and a separate four-place cast check. Fixed offline regressions cover both operand sets, reject six-place rounded-up raw values, and independently reject incorrect ranking values. This corrects the prior paragraph's raw-average `ROUND_HALF_UP` expectation; it does not alter the Registry expression, Collector, database, or live E2E status. Current task remains `E2E_PENDING`; no database connection or workload was run in this follow-up.

**Offline verification for the average correction.** `tests/test_sqlserver_top_sql_acceptance.py`: **38 passed**. Full pytest: **851 passed, 2 skipped**. `ruff check .`: passed. `mypy dba`: passed (64 source files); explicit MyPy check for `scripts/acceptance/verify_sqlserver_top_sql.py` and its focused tests: passed (2 files). `git diff --check`: passed; only existing LF-to-CRLF normalization notices were printed. No SQL Server connection or test workload was run. The user need not resubmit any prior evidence; live E2E remains `E2E_PENDING` until a future run of the corrected helper supplies new results.

**Superseded offline parity investigation (2026-10-22–23).** An earlier real run reported seven HTML/JSON matches, seven average-formula matches, six raw-DMV metric matches, a CPU raw-DMV inconclusive result, and one human-CLI numeric mismatch. Subsequent offline analysis found the saved report did not contain paired human-CLI rows sufficient to establish whether that mismatch was due to cache movement; it did not establish a product formatter bug. A separate identity investigation likewise could not reconstruct the reported 184/186-character difference or prove the hypothesized rank swap from the saved summary. Fixed same-result formatter tests passed, but those tests did not reclassify either historical live report.

**Historical E2E sampling evidence (2026-10-23; source report unchanged).** The report recorded `COLLECTION_VALIDATION=PASS`, `OUTPUT_PARITY=PASS`, `PERMISSION_AND_SAFETY=PASS`, zero failures, and `RAW_DMV_VALIDATION=INCONCLUSIVE` with six unresolved checks. Complete after-snapshot matches were recorded for logical reads, physical reads, execution count, and elapsed time. Average CPU and average elapsed raw formula checks matched 10/10 rows at each recorded endpoint, while complete ranked-list validation remained inconclusive. These are historical auxiliary observations only; they do not establish the current run's correctness or change the original report result. The available report did not establish a SQL Server restart or cache-reset cause, and it has not been modified.

The earlier cross-invocation identity/rank-swap analysis and temporary multi-snapshot sampling procedure are historical and superseded. Their implementation and temporary entry point have been removed. Use only the current single-collection standard recorded at the start of this section. No live run was made during this offline cleanup; `V091-P2-TOPSQL-SQLSERVER-001` remains `E2E_PENDING`. After review, the single live evidence step is `.\.venv\Scripts\python.exe scripts\acceptance\verify_sqlserver_top_sql.py` in the authorized SQL Server 2022 PowerShell environment.

### Final SQL Server 2022 E2E closeout (2026-10-24)

The final available report is the local workspace artifact `top_sql_e2e_simplified.json` (not added to Git); it records `result=VERIFIED`, scope `SQLSERVER_2022_TOP_SQL`, software `0.9.0`, and SQL Server `16.0.4305.5`. It contains all seven requested metrics: `cpu_time`, `logical_reads`, `physical_reads`, `execution_count`, `elapsed_time`, `average_cpu_time`, and `average_elapsed_time`. Each metric is `COLLECTED` with Permission `READY`, Visibility and Completeness `COMPLETE`, 10 rows, valid Top N/order, complete native identity, and CLI/HTML/output parity `MATCH`. The three acceptance layers `COLLECTION_VALIDATION`, `OUTPUT_PARITY`, and `PERMISSION_AND_SAFETY` are `PASS`; there are zero failure checks. The report records no Toolkit write and no captured business SQL execution. The approved acceptance basis is one Collector collection per metric, with corresponding output formats evaluated from that result; cross-time DMV snapshot equality is not a required pass condition.

The user confirms the full test suite at `889 passed, 2 skipped, 0 failed`; this documentation update did not rerun tests or E2E. The user-provided confirmation and available final report support `VERIFIED` only for the recorded SQL Server 2022 `16.0.4305.5` scope. SQL Server 2008 R2 remains syntax-design/automated-compatibility coverage only, without real E2E. SQL Server 2025 and other untested versions are not inferred as verified. Backlog is the sole task-status source. Earlier failure, partial, inconclusive and pending notes above remain historical records and are not rewritten.

## 18. SQL Server live Active SQL Top N — V091-P2-ACTIVE-SQL-SQLSERVER-001 (2026-10-24)

This is a distinct current-request snapshot feature, not the cache-resident cumulative Top SQL collector in §17, and not a replacement for the original Slow/Blocking route. Software remains `0.9.0`. The command is `dba diagnose <database_id> active-sql --sort cpu|logical-reads|elapsed --top 10`; CPU is the default and Top N is bounded to 1–100. A single reviewed, read-only Registry statement derives the three SQL Server request rankings from `sys.dm_exec_requests`, excludes the Toolkit's own request, applies stable identity tie-breakers, unions and deduplicates by `(session_id, request_id, start_time)`, and leaves room for at most 300 candidates with `max_rows=301` so exactly 300 rows are not treated as truncated. Text is extracted at the current statement offsets and capped in SQL at 2,000 characters, with unavailable/truncated states and native SQL/plan identity retained. SQL text is not written to ordinary runtime logs.

The report keeps three separate rankings (CPU, logical reads, elapsed) and one deduplicated SQL Text collection; request rows reference SQL Refs, and HTML refs link to the corresponding text section. JSON carries structured request evidence without repeating text across rankings. Human CLI emphasizes the selected sort. The shared ReportModel, presenters, HTML renderer, anchor escaping, and bounded report path are reused. SQL Server permission routing is version-aware: earlier families use the existing server-state permission route and SQL Server 2022+ uses the performance-state route. Top N is parameter-bound through a strict integer allowlist, not SQL interpolation.

Automated evidence: `tests/test_active_sql_sqlserver.py` — 19 passed; targeted compatibility regression group (Active SQL, existing Plan, Permissions, Replication, cumulative Top SQL, SQL Server, and CLI output) — 221 passed. `ruff check .` passed and `mypy dba` passed for 68 files. The final full suite reported **888 passed, 2 skipped, 1 failed**. The one failure is `tests/test_sqlserver_top_sql_acceptance.py::test_acceptance_runs_exactly_one_toolkit_collection_per_metric`, whose fixed Top SQL fixture returned `CONTRACT_RANK_OR_VALUE_INVALID` instead of the expected `VERIFIED`. This is in the separate cache-resident cumulative Top SQL acceptance path, not the Active SQL scenario; it remains unresolved and the full suite is not described as passing.

No database was connected, no workload/DDL/DML or permission change was run, and no real output was recorded. SQL uses CTEs, `ROW_NUMBER`, `UNION`, `OUTER APPLY`, `SUBSTRING`, and ODBC `?` parameters compatible with the SQL Server 2008 R2-era syntax family; this is static/automated compatibility review only and does not verify any live version. SQL Server 2008 R2 and newer live behavior, real permission readiness, DMV field availability, actual SQL/Plan metadata visibility, runtime query cost, and current-HEAD CLI/JSON/HTML parity remain unverified. `V091-P2-ACTIVE-SQL-SQLSERVER-001` remains `E2E_PENDING` pending code review and a separately authorized lab E2E. The task state is maintained only in Backlog; no cumulative Top SQL state is changed.

**User-confirmed SQL Server 2022 E2E closeout (confirmation received 2026-10-24; execution timestamp not separately supplied).** The tested instance was SQL Server 2022 `16.0.4305.5`. The user confirms three independent sessions produced correct rankings for current-request CPU, logical reads, and elapsed time; SQL Ref to SQL Text associations were correct; JSON and HTML data matched; and SQL Text was stored once rather than repeated in ranking lists. Active SQL focused tests were `19 passed`; the user reports the full suite as `889 passed, 2 skipped, 0 failed`. No tests or database runs were repeated for this documentation-only closeout.

Scope remains exact: this result verifies the reported SQL Server 2022 `16.0.4305.5` scenarios only. SQL Server 2008 R2 has syntax-design compatibility review but no real E2E. Statement text longer than 2,000 characters is covered by offline tests but was not specifically verified in the live environment. The confirmation names JSON/HTML parity; it does not provide separate live human-CLI parity evidence. Package version remains `0.9.0`. Backlog records `V091-P2-ACTIVE-SQL-SQLSERVER-001` as `VERIFIED`; the separate cumulative cache-resident `V091-P2-TOPSQL-SQLSERVER-001` is now `VERIFIED` for the SQL Server 2022 scope recorded in §17.

## 19. PostgreSQL cumulative Top SQL — V091-P2-TOPSQL-POSTGRESQL-001 (2026-10-24)

**Implementation and automated evidence.** Software remains `0.9.0`. A PostgreSQL-specific collector now uses the optional, preconfigured `pg_stat_statements` source and the existing shared Top SQL contract, CLI entry point, permission/profile routing, and report presenters. Version/Profile and Registry routes are explicitly limited to PostgreSQL 14–18; PostgreSQL 13 is not included in this task's Top SQL route. The SQL is read-only, binds the metric and Top N, orders and limits on the server, returns at most 100 ranked rows with `max_rows=101`, and does not fetch query text or execute captured SQL. The statement identity retains `(dbid, userid, queryid, toplevel)`; the boolean is represented as integer `0/1` only to fit the existing scalar identity contract. Per-server statistics collection scope is `INSTANCE`, while each row's metric scope is `SQL_STATEMENT`.

The seven supported ranking metrics preserve their declared native meaning and unit: `total_exec_time` and `mean_exec_time` in milliseconds, `calls` in executions, `shared_blks_read`, `shared_blks_hit`, and `temp_blks_written` in blocks, and `wal_bytes` in bytes. `wal_bytes` retains exact integer precision through the adapter and collector. No SQL CPU metric is exposed; shared block reads are not described as physical device I/O; execution-time metrics exclude planning time. PostgreSQL documents the metric types/units, per-server statistics scope, and four-part statement key in the [`pg_stat_statements` documentation for PostgreSQL 14](https://www.postgresql.org/docs/14/pgstatstatements.html) and [PostgreSQL 18](https://www.postgresql.org/docs/18/pgstatstatements.html).

The source remains optional and is not a global PostgreSQL Adapter prerequisite. Read-only source discovery distinguishes extension/module/track absence (`SOURCE_NOT_CONFIGURED`), permissions (`PERMISSION_DENIED` or partial permission evidence), unavailable source, failed reads, and a configured but empty result. It does not run `CREATE EXTENSION`, alter `shared_preload_libraries` or other settings, restart PostgreSQL, or reset statistics. Only the fixed `public` extension schema is queried; a non-default schema is reported unavailable without constructing SQL from a server-sourced identifier. `stats_reset` and `dealloc` are retained where available, with explicit reset/eviction limitations; `queryid` is not claimed stable across major versions.

Automated evidence on the current workspace: focused PostgreSQL/Top SQL and compatibility group — **201 passed**; full pytest — **927 passed, 2 skipped**; `ruff check .` passed; `mypy dba` passed for 68 source files and the focused PostgreSQL Top SQL test file passed a separate MyPy check. `git diff --check` is recorded with the final task closeout. The first full-suite attempt exposed legacy shared-contract fixtures missing `toplevel` and a system-temp-directory permission failure; fixtures were updated to the new identity contract and the final full suite used an isolated temporary directory inside the repository. No database connection, workload, permission change, extension installation, or database configuration change was performed.

**Implementation-stage E2E status (before the later closeout below).** At this point the implementation and automated compatibility coverage existed, but no database had been verified. The planned PostgreSQL 16 Docker E2E was to check actual server version, extension readiness, Profile and `pg_read_all_stats` permission preflight, metrics, native identities, ranking/Top N, source degradation, and CLI/JSON/offline-HTML parity. This is a dated implementation-stage record; the later PG16.15 evidence and current scoped status are recorded below.

### PostgreSQL 16.15 real E2E closeout (user-provided evidence)

The user reports PostgreSQL `16.15` with `pg_stat_statements` `1.10`. `total_exec_time` was collected through the real CLI and returned 9 rows in descending order. For `wal_bytes`, JSON and HTML from the same collection matched across Top 10 rank, metric value, and native identity: rank 1 was `299083` bytes and ranks 2–10 were `0`. Both collections reported `COLLECTED`, `Completeness=COMPLETE`, `Permission=READY`, and `Visibility=COMPLETE`. The `wal_bytes` result had `dealloc=0` and `limitations=[]`, confirming the prior `CACHE_EVICTED` false positive is absent in this run. This evidence does not establish JSON/HTML parity for `total_exec_time` or live results for the other five metrics.

The task status in Backlog is `VERIFIED` for the reported PostgreSQL 16.15 scenarios above. This is not blanket verification of PostgreSQL 14–18: PG14, PG15, PG17, and PG18 have code compatibility coverage only, without real E2E. `mean_exec_time`, `calls`, `shared_blks_read`, `shared_blks_hit`, and `temp_blks_written` were not individually live-tested. The exact E2E HEAD and execution timestamp were not included in the supplied evidence. Software version remains `0.9.0`.

Offline test runs are separate: implementation-stage full pytest reported **927 passed, 2 skipped**; after the subsequent `dealloc` fix, the PostgreSQL Top SQL focused suite reported **41 passed**. These counts are not a single combined run. No tests or database E2E were run during this documentation closeout.

## 20. MySQL cumulative Top SQL implementation — V091-P2-TOPSQL-MYSQL-001 (2026-10-24)

The current dirty worktree adds a MySQL-specific cumulative digest collector and reuses the shared Top SQL result, CLI, Permission/Profile routing, JSON, human, and offline HTML contracts. The reviewed source is `performance_schema.events_statements_summary_by_digest`; row identity is `(SCHEMA_NAME, DIGEST)`. A NULL schema with a non-NULL digest is preserved as a valid identity; the special `DIGEST IS NULL` aggregate bucket is excluded from ordinary rankings and marks source coverage/identity partial. The collector does not fetch digest SQL text.

The SQL is common across the declared MySQL 5.7, 8.0, and 8.4 routes and uses legacy-compatible SELECT, CASE, ORDER BY, and LIMIT syntax; both metric and Top N are bound through a dedicated allowlisted Adapter method. Server-side ordering uses native metric counters and deterministic schema/digest tie-breaks; Top N is 1–100 and Registry `max_rows=101`. The Profile resolver has separate MySQL 8.0 pre-8.0.22 and 8.0.22+ route variants, but the query deliberately references only fields common to 5.7/8.0/8.4. No `SUM_CPU_TIME`, memory field, recent-statement identity, or Active SQL behavior is included.

Seven cumulative metrics are implemented: `sum_timer_wait` (`SUM_TIMER_WAIT`, milliseconds), `avg_timer_wait` (`AVG_TIMER_WAIT`, milliseconds/execution), `count_star` (`COUNT_STAR`, executions), `sum_rows_examined` and `sum_rows_sent` (rows), `sum_created_tmp_disk_tables` (tables), and `sum_no_index_used` (executions). Timer counters are converted from native picoseconds to milliseconds for display while the SQL ranks by the raw native counter; `SUM_TIMER_WAIT` is not labeled CPU time. MySQL documents the digest summary fields and `(SCHEMA_NAME, DIGEST)` key in its [Performance Schema statement summary tables reference](https://dev.mysql.com/doc/mysql-perfschema-excerpt/5.7/en/performance-schema-statement-summary-tables.html), and the timer normalization in [Performance Schema timing](https://dev.mysql.com/doc/refman/8.2/en/performance-schema-timing.html).

Read-only source probes check `@@performance_schema`, the `statements_digest` consumer, statement instrument enabled/timed coverage, summary-table availability, `Performance_schema_digest_lost`, and presence of the null-digest catch-all. Disabled/unavailable source is not reported as a complete empty ranking. Digest loss and null catch-all evidence mark coverage incomplete; neither is mislabeled as plan-cache eviction. The source notes the unknown counter epoch rather than inventing a reset timestamp. The digest-loss status variable indicates statements that could not be instrumented because the digest table was full; see the [MySQL status variable reference](https://dev.mysql.com/doc/mysql-perfschema-excerpt/5.7/en/performance-schema-status-variables.html). The Toolkit does not enable consumers/instruments, change configuration, grant permissions, or execute captured statements.

Offline verification at HEAD `469083a3cf0680ad24aaad7a496740722e5b45a` (worktree already dirty): MySQL/Top SQL focused compatibility group — **210 passed**; full pytest rerun with the temporary directory pointed inside the existing `.venv` — **966 passed, 2 skipped**; `ruff check .` passed; `mypy dba` passed for 68 files; `git diff --check` passed before this documentation addition and is rerun after it. The first full-suite attempt hit a Windows sandbox `PermissionError` while a pre-existing SQL Server acceptance test wrote its temporary HTML into the restricted OS temp directory; the in-repository-temp rerun passed. No MySQL connection, Docker command, database workload, or permission/configuration change was performed for this task.

This is implementation and automated compatibility evidence only. Real MySQL 8.4 Docker E2E remains pending: all seven live metric rankings, source/instrument visibility, permission preflight, and live CLI/JSON/HTML parity have not yet been verified. Automated route coverage for MySQL 5.7/8.0/8.4 is not live E2E for those versions. Package version remains `0.9.0`; canonical task state is maintained in Backlog.

### MySQL 8.4.11 real E2E closeout (2026-10-24; user-provided evidence)

The implementation-stage pending statement immediately above records the state before the user's live run. The later evidence closes `V091-P2-TOPSQL-MYSQL-001` as `VERIFIED` in Backlog for the MySQL 8.4.11 Docker environment and the scenarios listed here; it does not imply fully complete digest-source coverage or verification of every metric/version.

`sum_timer_wait` was collected successfully (CLI exit code 0), returned 10 rows in descending order, displayed milliseconds, and had matching JSON and HTML generated from the same collection. `count_star` was collected successfully (CLI exit code 0), returned 10 rows in descending order with executions as the unit, and rendered correctly in HTML; a JSON artifact was not independently checked for this metric. A valid row with `SCHEMA_NAME=NULL` and a non-NULL digest was retained. The source probe observed `digest_lost=0` and no NULL-DIGEST aggregate bucket. Of 214 statement instruments, 15 had both `ENABLED=NO` and `TIMED=NO`; consequently, source completeness remained `PARTIAL`, with `COUNTER_EPOCH_UNKNOWN` and `SOURCE_COVERAGE_INCOMPLETE`. These limitations describe observed instrumentation coverage and an unknown cumulative-statistics epoch, not a collector failure or proof that all historical statements are represented.

The other five metrics were not individually verified against a live MySQL instance. MySQL 5.7 and 8.0 have offline compatibility coverage only, not real E2E. The earlier implementation-stage automated evidence remains separately attributed to its prior runs: focused Top SQL tests **210 passed**; full suite **966 passed, 2 skipped**; Ruff and MyPy passed. Those results were not rerun as part of this documentation closeout. No new database access or test run was performed for this closeout; software version remains `0.9.0`.

## 21. Oracle cumulative Top SQL implementation — V091-P2-TOPSQL-ORACLE-001 (2026-10-24)

The Oracle implementation reads cumulative counters from the currently visible `V$SQL` child-cursor rows. It does not aggregate by `SQL_ID` or `PLAN_HASH_VALUE`: statement identity retains `SQL_ID`, `CHILD_NUMBER`, and the connected instance's `INST_ID`; on 12c and newer it also retains the current container's `CON_ID`. A positive `PLAN_HASH_VALUE` is attached only as auxiliary plan identity, so different children remain distinct even when they share a plan hash. A null or zero plan hash yields no plan identity. `CHILD_NUMBER` is a current cursor identity, not a durable identifier across cursor invalidation, reload, or aging.

The 11gR2 Registry route uses reviewed `V$SQL` columns, bind parameters and the ordered inline view followed by `ROWNUM`; it contains neither `CON_ID` nor `FETCH FIRST`. The 12c+ route reads the current `CON_ID`/`CON_NAME` from `SYS_CONTEXT` and binds that container ID into the `V$SQL` filter. It retains native `CON_ID=0` when returned and permits an unavailable container name to remain null; it does not substitute another container identity. It uses local `V$SQL`, not `GV$SQL`, and therefore reports only the connected instance, not an RAC-wide merge. The current container is exposed in source metadata and child identities. Top N is bound and limited to 1–100; Registry fetch allowance is 101 rows. No user value is interpolated into SQL.

Implemented metrics are `cpu_time` and cumulative `elapsed_time` (microseconds), `buffer_gets` (gets), `disk_reads` (reads), and `executions` (executions). Results use `CUMULATIVE` semantics and `CHILD_CURSOR` metric scope. Elapsed time is explicitly marked as cumulative and not a single-execution wall-clock duration. Counter epoch remains unknown because child-cursor statistics begin with cursor loading and can be reset by invalidation/reload or disappear when cursors age out; no `CACHE_EVICTED` claim is made without direct eviction evidence. No SQL text is captured. The permission profile requires the existing direct common-monitor object grants including `SELECT SYS.V_$SQL`; no AWR, ASH, ADDM, Tuning Pack, role escalation, or privilege change is introduced.

Oracle documents `V$SQL` as one row per child cursor; its CPU and elapsed counters are in microseconds, and elapsed time is database time (including parse/execute/fetch), not wall-clock duration. The 12c+ `SYS_CONTEXT('USERENV', ...)` route uses the documented current container identity. See the [Oracle V$SQL reference](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/V-SQL.html) and [Oracle CDB administration reference](https://docs.oracle.com/database/121/ADMIN/cdb_admin.htm).

Offline verification at HEAD `469083a3cf0680ad24aaad7a496740722e5b45a` (the worktree remains dirty): Oracle/Top SQL-focused compatibility group — **281 passed**; Ruff — passed; MyPy — passed for 68 source files. The first full pytest run had one Windows sandbox `PermissionError` when an existing acceptance test wrote into the OS temp directory; rerunning with `TEMP`/`TMP` directed to `.venv/test-tmp` passed — **994 passed, 2 skipped**. These are deterministic/offline tests, not database evidence. No Oracle database, Docker, workload, grants, or database objects were accessed or changed. Software version remains `0.9.0`.

Oracle Free 26ai real E2E remains pending. No live Oracle version has been verified by this implementation turn; automated route coverage for 11gR2, 12c, 18c, 19c, 21c, 23ai, and 26ai is not live compatibility evidence. The canonical task state is maintained in Backlog.

### Oracle Top SQL HTML identity rendering follow-up (2026-10-24)

The user reports that the Oracle Free 26ai E2E JSON contains SQL_ID, CHILD_NUMBER, INST_ID, CON_ID, and valid PLAN_HASH_VALUE values for some rows; the reported gap was the HTML projection. The shared Top SQL HTML presenter now includes the existing Oracle CON_ID from each statement identity. It reads PLAN_HASH_VALUE only from that item's Oracle PLAN identity, and displays the value only when it is a positive integer; missing or zero values display —. The 11gR2 statement identity has no CON_ID, and the renderer does not synthesize one. This uses the already collected JSON result and adds no database query. SQL Server, PostgreSQL, and MySQL Top SQL render paths remain unchanged.

Offline regression evidence: the focused four-engine Top SQL rendering group passed **153 tests**; Ruff passed; mypy dba passed for 68 source files; git diff --check reported no whitespace errors (only existing Windows line-ending notices). No database or Docker was accessed. The user requested that the Oracle Free 26ai HTML route remain pending; this follow-up does not independently verify the reported JSON/live HTML parity, so V091-P2-TOPSQL-ORACLE-001 remains E2E_PENDING.

### Oracle Free 26ai E2E closeout (2026-10-24; user-provided evidence)

The user reports a real Oracle Free 26ai E2E against service FREEPDB1, with INST_ID=1 and CON_ID=3. The cpu_time metric passed. The buffer_gets metric passed with CLI exit code 0, unit gets, CHILD_CURSOR metric scope, and a correctly descending Top 10. JSON and HTML were produced from the same collection: all 10 ranks, metric values, SQL_ID, CHILD_NUMBER, INST_ID, and CON_ID values matched. Seven rows had valid PLAN_HASH_VALUE values and all seven matched; the remaining three had no valid plan hash and HTML displayed an em dash rather than inventing plan identity.

Both reported collections were COLLECTED with COMPLETE completeness, READY permission status, and COMPLETE data visibility. COUNTER_EPOCH_UNKNOWN remains the known cursor-statistics epoch limitation; it does not indicate collection failure. This closes V091-P2-TOPSQL-ORACLE-001 as VERIFIED only for the reported Oracle Free 26ai FREEPDB1 scenarios and the cpu_time and buffer_gets metrics. No real E2E is claimed for other Oracle versions or the other three Oracle metrics.

The prior four-engine Top SQL focused regression result of 153 passed, Ruff, and MyPy passed is historical evidence from the HTML renderer follow-up and was not rerun for this closeout. No tests, database, or Docker were run in this documentation-only closeout. Software version remains 0.9.0.

## 22. Oracle cached execution plan MVP — PLAN-PC-001 (2026-10-25)

### Scope and implementation evidence

The current uncommitted worktree implements Oracle `diagnose <database_id> plan` for a caller-selected current shared-pool child cursor. The source is limited to reviewed `V$SQL` and `V$SQL_PLAN` Registry queries; it does not execute captured/business SQL, use `EXPLAIN PLAN`, collect runtime row-source statistics, inspect `V$SQL_SHARED_CURSOR`, read optimizer object statistics, or access AWR/ASH/ADDM/SQL Monitoring.

The routed reviewed scripts are `sql/oracle/oracle_plan_identity_11g.sql`, `oracle_plan_rows_11g.sql`, `oracle_plan_context_modern.sql`, `oracle_plan_identity_modern.sql`, and `oracle_plan_rows_modern.sql`, each paired with READ_ONLY, reviewed metadata. Identity and row scripts use binds and bounded result counts. The identity query requires an exact `SQL_ID` and `CHILD_NUMBER` on the current connection instance; the plan query rechecks the immediately observed `ADDRESS`, `HASH_VALUE`, `CHILD_ADDRESS`, `CHILD_NUMBER`, `PLAN_HASH_VALUE`, and, on 12c+, `CON_ID`. It does not search another child or plan hash. The extra 501st row detects plans larger than the 500-operator maximum; oversized plans are unavailable and no partial tree is presented.

11gR2 SQL does not reference `CON_ID`; current instance identity comes from the existing Oracle preflight. 12c+ first reads the current session instance/container using a reviewed Registry query, checks an optional caller-supplied instance/container, and then binds the resulting current `CON_ID` into both cursor queries. The routes cover declared families 11gR2, 12c, 18c, 19c, 21c, 23ai, and 26ai. Compatibility is source/route validated only; no old-version database was contacted.

`dba/oracle.py` provides validated identity value objects and dedicated bind-only methods for the exact reviewed plan scripts. `dba/oracle_plan.py` validates current cursor identity, detects conflicts and missing cache evidence, returns structured statuses, preserves the operator parent/child IDs, and leaves non-contiguous plan node IDs intact. `dba/oracle_plan_profiles.py`, `dba/versioning.py`, and `dba/permissions.py` define routes and require existing Oracle monitor capabilities plus direct `SELECT SYS.V_$SQL_PLAN`; permissions output remains reference-only. The CLI supports `--sql-id`, `--child-number`, optional `--inst-id`, `--con-id`, and `--plan-hash`, while retaining SQL Server `--session`. JSON uses the report's structured data and the shared HTML renderer shows the Oracle plan tree and identity separately from SQL Server Showplan XML.

The field contract was cross-checked against Oracle's [11g Release 2 `V$SQL_PLAN` reference](https://docs.oracle.com/cd/E18283_01/server.112/e17110/dynviews_3054.htm) and [21c `V$SQL_PLAN` reference](https://docs.oracle.com/en/database/oracle/oracle-database/21/refrn/V-SQL_PLAN.html). These document the cache-resident child-cursor plans, `CHILD_ADDRESS`, `ADDRESS`/`HASH_VALUE`/`CHILD_NUMBER` association, optimizer estimate meaning, 12c+ `CON_ID`, and additional adaptive-plan rows. This documentation review is not a live version compatibility test.

### Identity and interpretation limits

The report identifies the current cache source and reports cursor/plan mismatch, ambiguity, no cached cursor, no cached plan, timeout, permission failure, or operator-limit outcomes without falling back to another child. A supplied non-zero Plan Hash must equal the current `V$SQL.PLAN_HASH_VALUE`. A missing requested Plan Hash is not fabricated: the report can show a valid *current* plan hash, but explicitly states that historical cursor load generation is not captured and cannot prove that a historical Top SQL sample came from this same cursor generation. Current RAC instance only is supported; no `GV$` scan occurs.

`CARDINALITY`, `COST`, and `BYTES` are labeled optimizer estimates. No A-Rows, actual elapsed time, or estimate/actual comparison is produced. Plan node IDs and parent IDs are retained. Adaptive plan candidate/final branches are not classified, and the report says so. SQL text, `OTHER_XML`, outline data, and bind values are not collected.

### Offline verification

- Focused command: `python -m pytest tests/test_oracle_plan.py tests/test_execution_plan.py tests/test_oracle.py -q` — **87 passed**. A targeted combination with `tests/test_permissions.py` was **67 passed**.
- Full suite: `python -m pytest -q` — **1012 passed, 2 skipped**. The run used a temporary directory below the project `.tmp` because the default Windows sandbox Temp path denied a pre-existing acceptance test's temporary file write. No test was removed or weakened.
- Ruff: `ruff check dba tests/test_oracle_plan.py` — passed.
- Strict MyPy: `mypy dba` — passed, 70 source files.
- Registry/Profile validation: `dba validate --json` — passed, 119 SQL scripts, no warnings.
- `git diff --check` — passed with only Git line-ending normalization notices.

No Oracle connection, Docker command, permission change, test workload, commit, or push occurred. These results establish source and offline implementation only, not live Oracle execution. Oracle Free 26ai E2E, permission-denied behavior on a real monitor account, and actual compatibility on 11gR2/12c/18c/19c/21c/23ai remain unverified. PLAN-PC-001 therefore remains `E2E_PENDING` in Backlog. Software version remains 0.9.0.

### Oracle Free 26ai plan-root and incremental-grant correction (2026-10-25)

The user-reported 26ai three-row plan was rejected because `_validate_plan_rows()` required every `POSITION` to be an integer. Oracle's valid root `SELECT STATEMENT` has `PARENT_ID=NULL` and `POSITION=NULL`; null estimates were already preserved, and node uniqueness is based on `ID`, not `POSITION`. Validation now accepts a null `POSITION` only for a root at depth zero, continues to permit repeated positions across different parents, and rejects duplicate IDs, missing parents, self-parenting, and parent/child depth conflicts. Per-row SQL_ID, child, instance, container, cursor-match count, and plan-hash checks remain unchanged. HTML regression asserts all three operations and renders null estimates as an em dash.

The Oracle Plan profile already required direct `SELECT SYS.V_$SQL_PLAN`, and the Oracle runtime preflight correctly detected its absence. README's Oracle monitor setup text omitted the Plan view. It now distinguishes the common initialization grants from the additional Plan MVP grant. `render_profile_sql()` keeps its existing default of rendering the complete profile grant set; an optional validated subset supports incremental suggestions. The Plan CLI now supplies only `missing_required` when preflight identifies missing privileges, and a later Plan-view permission failure suggests only `SELECT SYS.V_$SQL_PLAN`. No new privilege, role, or automatic GRANT path was added. `docs/MONITOR_PERMISSIONS.md` documents the full-initialization versus missing-only behavior.

Offline verification for this correction: `tests/test_oracle_plan.py tests/test_permissions.py tests/test_oracle.py` — **100 passed**, including duplicate node, invalid parent/depth, and per-row cursor identity conflict cases; `ruff check .` passed; `mypy dba` passed (70 source files); `dba validate --json` passed (119 scripts, no warnings); `git diff --check` passed (only existing LF-to-CRLF notices). No Oracle connection or Docker command was run. The supplied 26ai output remains user-reported evidence; corrected parsing, rendered report, missing-only grants, real monitor-account permission behavior, and other Oracle version families require another real E2E. PLAN-PC-001 remains `E2E_PENDING`; software remains 0.9.0.

### Oracle Plan report closeout (2026-10-25)

The user reports positive Oracle Free 26ai E2E: the requested current cursor/Plan Hash matched, the three-node plan was available and complete, and JSON/HTML node counts and nodes matched. The prior “no Oracle E2E” note above reflects the earlier offline-only correction turn; this positive run is user-reported, not rerun in this turn. This turn's report regression confirms the Oracle-only plan tree displays Estimated Rows, Estimated Cost, and Estimated Bytes from existing report data, renders NULL estimates as `—`, and does not add Actual Rows or runtime statistics. The cost/row/bytes columns were already populated by the Oracle-specific presenter; the rows label was clarified and the rendered values are now asserted.

The shared Incident Summary had treated complete Plan-only evidence as an all-clear snapshot: generic complete-sample logic set `HEALTHY`, `NOT_DETECTED`, and an immediate action stating no active issue was detected. Oracle Plan is cache-only and makes no database-health assessment. Its summary now uses the existing `UNKNOWN` / `NOT_ASSESSED` semantics used for isolated SQL evidence and omits the all-clear immediate action. SQL Server current-request Plan and other diagnosis status paths are unchanged.

Offline verification: `tests/test_oracle_plan.py tests/test_incident.py tests/test_execution_plan.py` — **63 passed**; `ruff check .` passed; `mypy dba` passed (70 files); `git diff --check` passed with existing line-ending notices. No database or Docker was used. PLAN-PC-001 remains `E2E_PENDING` for the requested wrong-Plan-Hash reverse real E2E and other unverified version families; software remains 0.9.0.

### Final E2E acceptance and status (2026-10-25; user-provided evidence)

The user reports both positive and reverse real E2E on Oracle Free 26ai, service/PDB `FREEPDB1`, `INST_ID=1`, `CON_ID=3`, `SQL_ID=0sbbcuruzd66f`, `CHILD_NUMBER=2`:

- Positive target `PLAN_HASH_VALUE=2239883476`: `plan_available=true`, `plan_status=AVAILABLE`, `identity_validation=MATCHED_CURRENT_CURSOR_AND_PLAN_HASH`, `permission_readiness=READY`; all three real plan nodes are present, including root `POSITION=NULL`, and JSON and HTML agree.
- Reverse target deliberately requests `PLAN_HASH_VALUE=2239883477`. The current `V$SQL` identity read returns `PLAN_HASH_VALUE=2239883476` with `cursor_match_count=1`; Toolkit returns `PLAN_HASH_MISMATCH`, `plan_available=false`, `operator_count=0`, and `identity_validation=NOT_VERIFIED`. It does not read a plan for another child. JSON and HTML agree. Plan-only summary remains `UNKNOWN / NOT_ASSESSED` and does not claim database health.

Based on these supplied positive and negative E2E results, `PLAN-PC-001` is **VERIFIED only for the Oracle Free 26ai scope and identities stated above**. This does not verify other Oracle versions. Runtime row-source statistics, shared-failure analysis, and optimizer statistics remain outside the MVP.

Non-blocking display follow-up: in the wrong-hash case, raw collection has the observed current hash `2239883476`, but the report's `current_plan_hash_value` is `NULL`. Record this for a future report-presentation fix; it does not change the mismatch rejection or current acceptance. No code change was made for it.

This documentation-only closeout did not rerun tests, invoke the database, start Docker, change source, commit, or push. The earlier **63 passed**, Ruff and MyPy results above are historical and were not rerun. Software version remains `0.9.0`.

## 23. MySQL active-statement Plan feasibility gate — PLAN-PD-MYSQL-001 (2026-10-25)

### Verified local target and credential separation

The live checks ran from the user's Windows host and project `.venv`, not the Codex isolated loopback. Docker reported the existing `mysql84` container using image `mysql:8.4` and mapping local port 3306; a read-only Toolkit `test-connection mysql84 --json` succeeded against MySQL `8.4.11`. The Windows Credential Manager alias used by Inventory was readable, and Toolkit preflight identified the account as non-privileged. The simulator's `local_config.py` was parsed as a Python literal only and used solely by a separate PyMySQL test-driver connection; its credential was never passed to Toolkit, printed, or written. The tested statements were bounded `SELECT SLEEP(...)`; each completed naturally. No data, account, grants, server setting, or Performance Schema configuration was changed.

### Performance Schema event identity

The monitor account read `performance_schema.threads` joined to `performance_schema.events_statements_current`. Live rows supplied `PROCESSLIST_ID`, `THREAD_ID`, `EVENT_ID`, `END_EVENT_ID`, `EVENT_NAME`, SQL text, and digest. For the controlled active event, `END_EVENT_ID` was NULL both before and after EXPLAIN, and PROCESSLIST_ID, THREAD_ID, EVENT_ID, event name, SQL-text fingerprint, and digest matched. Thus the requested event fields and the same-event check are available on this 8.4.11 instance. This is a pair of observations, not an atomic association between EXPLAIN and the event; a statement can still change between the snapshots and the EXPLAIN request.

### EXPLAIN and permission result

Using two connections authenticated as the same dedicated monitor account, `EXPLAIN FORMAT=TRADITIONAL FOR CONNECTION <validated live connection id>` returned one plan row, and the surrounding event snapshots matched. This confirms that MySQL 8.4.11 accepts `FORMAT=TRADITIONAL` for the tested statement.

Using a separate local test-driver account for the same controlled `SELECT SLEEP(...)`, the monitor account could see and identify the live event. Both `EXPLAIN FOR CONNECTION <id>` and `EXPLAIN FORMAT=TRADITIONAL FOR CONNECTION <id>` failed with MySQL error 1045 and a generic access-denied message. A read-only inspection of the monitor account's current grants found PROCESS and global SELECT; its normal Toolkit preflight still classified it `NON_PRIVILEGED`. The failure did not identify a particular missing privilege or object, so no GRANT suggestion is asserted. The test did not exercise a table-specific SELECT or SHOW VIEW target. The same-account pass and cross-account denial make the requested cross-user capability unverified and prevent proceeding with a general active-session Plan MVP until a DBA resolves the authorization behavior.

The official [MySQL 8.4 EXPLAIN FOR CONNECTION documentation](https://dev.mysql.com/doc/refman/8.4/en/explain-for-connection.html) states that the statement applies to a currently executing explainable statement, requires PROCESS to name another user's connection, and also requires sufficient privileges to explain the target query; prepared statements are unsupported. The [events_statements_current reference](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-events-statements-current-table.html) defines `(THREAD_ID, EVENT_ID)` as the unique event key and says `END_EVENT_ID` is NULL while an event is active. These documented facts do not explain the observed 1045 under the grants present in this lab.

### Decision

The real feasibility gate is **PARTIAL / BLOCKED**: Performance Schema event capture, same-account EXPLAIN, event stability, and `FORMAT=TRADITIONAL` passed on MySQL 8.4.11; cross-user EXPLAIN required for general monitoring did not. The denial's root cause remains unknown. No source, SQL Registry, permission definition, or product behavior was changed; no grants were applied. No MySQL 5.7 or 8.0 compatibility was tested. No pytest, Ruff, MyPy, or Registry validation was run because implementation did not start. PLAN-PD-MYSQL-001 is `BLOCKED` in Backlog pending DBA investigation of the 1045 or separate user approval for a narrower same-account-only contract. Software version remains `0.9.0`.

### Exact MySQL 8.4.11 authorization root cause and feasibility decision (2026-10-25)

This source review supersedes the preceding statement that the 1045 root cause was unknown. It is pinned to the MySQL Server `mysql-8.4.11` source, not inferred from 8.0 or trunk. In [`Sql_cmd_explain_other_thread::execute()`](https://github.com/mysql/mysql-server/blob/mysql-8.4.11/sql/opt_explain.cc#L2255-L2321), the observer is restricted to its own effective username when its main security context does not pass `check_access(GLOBAL_ACLS & ~GRANT_ACL, db_name)`, or when the main and active security contexts differ in privileged user/host. For a different target username, the later check raises `ER_ACCESS_DENIED_ERROR` (1045). [`GLOBAL_ACLS`](https://github.com/mysql/mysql-server/blob/mysql-8.4.11/sql/auth/auth_acls.h#L904-L918) contains the static global privilege mask, including data-changing and administrative privileges such as INSERT, UPDATE, DELETE, CREATE, DROP, RELOAD, SHUTDOWN, FILE, and SUPER; [`check_access()`](https://github.com/mysql/mysql-server/blob/mysql-8.4.11/sql/auth/sql_security_ctx.cc#L2696-L2714), whose default `match_any` is false ([declaration](https://github.com/mysql/mysql-server/blob/mysql-8.4.11/sql/auth/sql_security_ctx.h#L228-L240)), requires the full requested mask. Thus `PROCESS` permits naming another connection in the documented interface but does not pass this separate cross-username visibility gate. This explains why the observed monitor grants (`PROCESS` and global `SELECT`) were insufficient for the local cross-username EXPLAIN. This is a source-based explanation of the observed case, not a claim about MySQL 5.7/8.0.

The read-only local account review confirmed that the Toolkit monitor connection authenticated successfully as its monitor principal, had no active role, and had the observed `PROCESS` plus global `SELECT` grants. The separate test-driver target authenticated as a different principal (`root` matched through a wildcard Host account) and had broad administrative/write grants. Both accounts connected and returned `USER()`, `CURRENT_USER()`, `CURRENT_ROLE()`, and `SHOW GRANTS`; the 1045 arose from the server-side `EXPLAIN FOR CONNECTION` authorization check, not login authentication. Toolkit continued to classify the monitor account as `NON_PRIVILEGED`. No credential values were recorded. No GRANT/REVOKE, account/configuration change, or Toolkit code change occurred.

**Decision: NO-GO for a general cross-username MySQL active-session Plan Collector.** The 8.4.11 source path offers no least-privilege way for the separate monitor username to inspect arbitrary application usernames: satisfying the static global ACL mask would grant write/admin capabilities. Do not recommend or apply that grant set. A same-username EXPLAIN was observed to work, but making application sessions share the monitoring identity is not adopted as a general DBA monitoring design; any narrower same-username product contract needs separate approval. MySQL 5.7 and 8.0 remain untested. Existing Performance Schema statement identity/digest evidence is not an execution plan and does not provide a trustworthy alternative plan source without re-executing SQL or changing the permission boundary. No plan Collector was implemented. The feasibility task is closed as `DONE` in Backlog, not `VERIFIED`; this NO-GO does not block independent Phase 3 tasks. Software version remains `0.9.0`.

## 24. PostgreSQL pre-existing Plan evidence feasibility — PLAN-PD-PG-001 (2026-10-25)

### Assessment result

The assessment result is **CONDITIONAL GO** only if an existing plan log or extension evidence source is already available to the monitoring workflow and can be linked to the target statement with sufficient identity and time evidence. The Toolkit will not enable or configure a source for acceptance. There is no current PostgreSQL Plan Collector, and `pg_stat_statements` provides statement-level aggregate statistics, not an execution-plan tree. `auto_explain` is useful only when it was already loaded/configured before the relevant workload and emitted plan evidence; this project must not load it, change PostgreSQL settings, or re-execute captured SQL with `EXPLAIN (ANALYZE)`.

### Local environment and scope limits

The prior local PostgreSQL 16.15 connection attempt stopped at `CredentialSessionUnavailable` / named-pipe access denied before a database session was established. Therefore `auto_explain`, logging destinations, existing plan logs, extension availability, and monitor visibility were not inspected in the live database. This is a local credential-session access blocker, not evidence that PostgreSQL lacks the capability. No PostgreSQL settings, permissions, source, or database state changed. No other PostgreSQL version has real Plan E2E evidence.

No existing evidence source has been accepted for implementation. Any future source must prove database/user/session/time association, avoid ambiguous PID reuse or queryid-only joins, bound and redact imported log text, and distinguish an actual plan recorded during normal execution from an estimated plan regenerated later. The feasibility assessment is complete; no feature support is claimed. Backlog owns the task state. Software version remains `0.9.0`.

## 25. SQL Server Query Store historical-plan source feasibility — PLAN-QS-001 (2026-10-25)

### Roadmap scope and source review

The original Backlog scope is to assess Query Store as a separate, already-enabled historical source and record its state, access, retention, and identity contract. The user database's configuration is not inferred from server version. Query Store has existed since SQL Server 2016; 2016, 2017, and 2019 do not enable it by default, while SQL Server 2022 enables it in `READ_WRITE` for newly created databases. Query Store cannot be enabled for `master` or `tempdb`. Query Store is a persistent historical source distinct from the existing SQL Server cache/active-request plan route.

| SQL Server | Query Store support and default behavior | Capture/version notes | Read-only permission baseline |
|---|---|---|---|
| 2016 | Introduced; not enabled by default. | `ALL` is the documented default capture mode; interval runtime aggregation is available. | Query Store database catalog views require `VIEW DATABASE STATE`; `sys.query_store_query_text` separately documents server-level `VIEW SERVER STATE`. |
| 2017 | Supported; not enabled by default. | `ALL` default; Query Store wait-stat capture was introduced in 2017. | Same 2016–2019 permission split. |
| 2019 | Supported; not enabled by default. | `AUTO` default; custom capture policy introduced. | Same 2016–2019 permission split. |
| 2022 | Supported; enabled `READ_WRITE` by default only for newly created databases. | `AUTO` default; Query Store for secondary replicas is a distinct state/path and is not covered here. | Query Store database views require `VIEW DATABASE PERFORMANCE STATE` (or greater `VIEW DATABASE STATE`); query text separately requires server-level `VIEW SERVER PERFORMANCE STATE`. |

`sys.database_query_store_options.desired_state_desc` is the requested mode, while `actual_state_desc` is the effective mode and may be `OFF`, `READ_ONLY`, `READ_WRITE`, `ERROR`, or (on supported secondary-replica scenarios) `READ_CAPTURE_SECONDARY`. `readonly_reason` is meaningful when the desired state is `READ_WRITE` but actual state is `READ_ONLY`; its bit flags explain conditions such as database read-only/single-user/emergency, secondary replica, storage quota, memory pressure, pending flush, or database disk space. A read-only assessment should also record actual/current storage versus the configured maximum, capture mode, interval, retention/cleanup settings, and whether query capture is `NONE`. These settings explain evidence gaps; none proves that a particular statement was captured or retained.

The catalog relationships are `query_store_query_text.query_text_id` → `query_store_query.query_text_id`, `query_store_query.query_id` → one or more `query_store_plan.query_id` rows, and `query_store_plan.plan_id` → runtime-stat rows and their `runtime_stats_interval_id`. One query can have multiple plans. The same plan can have statistics over multiple time intervals and execution types. The current interval can expose multiple runtime-stat rows for the same `(plan_id, execution_type, interval_id)` because disk-flushed and in-memory values coexist; documented aggregation groups those keys. These are interval aggregates, not per-invocation measurements. Plans and statistics can be removed by retention or size-based cleanup. `query_store_plan.query_plan` is stored Showplan XML equivalent to an estimated compile plan, not an actual runtime row-source plan.

### Toolkit reuse and identity boundary

Current SQL Server Top SQL reads cache-resident `sys.dm_exec_query_stats`, exposing statement identity from `sql_handle`, statement offsets, database ID, and `query_hash`; its plan identity uses `plan_handle`, `query_plan_hash`, and `plan_generation_num`. Current Plan diagnosis reads current requests/cache through `plan_request` and `plan_cached`, joins the selected session to current DMV rows, and parses bounded Showplan XML. Query Store has no Registry script, Collector/Profile, permission route, or CLI identity path in the current source; SQL Server Plan CLI currently requires a session ID. The existing Showplan XML parser, bounded plan-node model, ReportModel, and HTML/JSON rendering are reusable candidates, but the source/evidence and identity model must remain distinct and report estimates/history explicitly.

Query Store `query_id` and `plan_id` are Query Store catalog identifiers, not DMV `sql_handle` or `plan_handle` values. `query_hash` and `query_plan_hash` describe query/plan shapes and can narrow candidates, but hashes alone are not exact execution identity. Query Store also separates the same query text across plan-affecting context settings and module/object contexts, can retain multiple plans for a query, and aggregates runtime measurements by interval. `sys.query_store_query_text.statement_sql_handle` is a potential statement-level bridge; however, the current Toolkit Top SQL Registry does not collect that field, and its existing result must not be retroactively described as an exact Query Store match. A future collector would need an audited bridge (database scope, statement handle where available, context/module and plan identity checks), unique-candidate enforcement, and `AMBIGUOUS`/`UNAVAILABLE` degradation whenever evidence is incomplete. A matching hash, similar text, or latest timestamp alone must not promote a historical plan to the exact plan of one execution.

### Local state, permissions, and decision

The only confirmed local SQL Server test asset targets `master`. The current read-only `dba test-connection sqlserver2022 --json` attempt returned `CredentialUnavailable` / “Interactive terminal required to unlock credential store” before database connection. No server/database Query Store state or contents were queried. The known `master` target cannot be used for Query Store plan E2E even after credential access is restored; no alternate database was guessed or scanned. This is an environment access limitation, not a claim about the SQL Server instance's other user databases.

The existing SQL Server Plan Permission Registry covers current plan/request DMVs (`VIEW SERVER STATE` on legacy versions and `VIEW SERVER PERFORMANCE STATE` for SQL Server 2022), not Query Store. A future Query Store route needs separate preflight for the per-database and query-text visibility permissions above; it must not require `sysadmin`, broad write grants, or automatic grants. Query text and Showplan XML can expose sensitive application SQL, so collection needs strict row/byte bounds, redaction, and protected reports. Disabled, empty, not-captured, retention-cleaned, permission-denied, and identity-ambiguous evidence must remain distinguishable and must never trigger automatic setting changes, cleanup, or plan forcing.

**Decision: CONDITIONAL GO for a separate minimal MVP only on a specifically selected user database where Query Store is already enabled and contains retained plans.** The source is operationally valuable for historical plan comparison and plan changes after cache eviction, but cannot guarantee a record for every query or bind interval aggregates to an individual execution. A future implementation should start with read-only status and bounded plan retrieval, use the shared Showplan parser only after identity checks, and report candidates/history rather than asserting an exact execution where the bridge is insufficient. No Collector, Registry, permission, database, or product code was changed. No real Query Store state was verified. SQL Server 2016/2017/2019/2022 behavior is based on official documentation and source review, not four live E2E runs. Backlog owns task state. Software version remains `0.9.0`.

### Reviewed source pointers

- Current adapter, active/slow evidence, Top SQL identity, cache Plan Registry, and Showplan parser: `dba/sqlserver.py`, `dba/slow.py`, `dba/top_sql.py`, `dba/top_sql_collectors.py`, `sql/sqlserver/top_sql.sql`, `sql/sqlserver/plan_request.sql`, `sql/sqlserver/plan_cached.sql`, `dba/execution_plan.py`, `dba/execution_plan_profiles.py`.
- Current version routing, permission preflight/registry, CLI Plan identity, and shared plan report: `dba/versioning.py`, `dba/permissions.py`, `dba/cli.py`, `dba/reporting/presenters.py`.

### Official references

- [Monitor performance by using the Query Store](https://learn.microsoft.com/en-us/sql/relational-databases/performance/monitoring-performance-by-using-the-query-store?view=sql-server-ver16)
- [Best practices for managing the Query Store](https://learn.microsoft.com/en-us/sql/relational-databases/performance/manage-the-query-store?view=sql-server-ver16)
- [How Query Store collects data](https://learn.microsoft.com/en-us/sql/relational-databases/performance/how-query-store-collects-data?view=sql-server-ver16)
- [sys.database_query_store_options](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-database-query-store-options-transact-sql?view=sql-server-ver17), [sys.query_store_plan](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-query-store-plan-transact-sql?view=sql-server-ver17), [sys.query_store_query_text](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-query-store-query-text-transact-sql?view=sql-server-ver16), [sys.query_store_runtime_stats](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-query-store-runtime-stats-transact-sql?view=sql-server-ver15).

## 26. SQL Server current Memory Grant Queue MVP — V091-P4-MEMORY-GRANT-SQLSERVER-001 (2026-10-25)

### User-approved conditional closure and deferred acceptance — 2026-10-28

The user accepted the implemented scenario and SQL Server 2022 basic empty-sample E2E within the recorded scope, and approved moving the specialized real-environment checks below to this independently tracked checklist. Canonical task status is in Backlog. `DONE` here does not mean full production verification, and none of the deferred items is a PASS. Before formal production release of the relevant capability, each gate requires its recorded real verification or a separate explicit user-approved risk decision identifying the affected scope.

Earlier statements in this section that the parent task remained `E2E_PENDING` describe the status at the time of those observations and are superseded by this decision; the individual outstanding observations remain unchanged.

Evidence already established: SQL Server 2022 16.0.4305.5 real connection and monitoring permission preflight, successful complete empty waiting/granted samples, and historical focused offline tests. One bounded real AdventureWorks query's actual plan showed Sort over 5000 rows, grant 1232 KB and max usage 344 KB. That plan is not a Toolkit nonempty grant sample. Previously recorded test results were not rerun for this documentation change.

| Deferred item and original state | Existing evidence and risk | Next test conditions | Reacceptance standard |
|---|---|---|---|
| Granted nonempty, `BLOCKED` | Simulated rows passed offline; actual plan grant exists but Toolkit captured no target row. Live collector behavior is unproven. | Authorized isolated lab, bounded workload and monitored interval with recorded overlap. | Same real Toolkit sample contains the workload grant, non-null grant time and valid granted KB; record version, timing, completeness and truncation. |
| Waiting nonempty, `BLOCKED` | Empty real sample and simulated waiting paths only; live waiting classification unproven. | A naturally occurring or separately approved safe controlled wait; no unsafe pressure merely to force it. | Real Toolkit waiting row with null grant time and correct reported waiting state, scope and evidence. |
| Nonempty session/request/handle identity, `BLOCKED` | Offline association and conflict cases only; wrong live association could mislead diagnosis. | A captured nonempty sample with independently observed session/request identity and available handles. | Same-sample IDs and each available handle agree; missing handles remain unknown and conflicts degrade safely. |
| Nonempty JSON/HTML parity, `BLOCKED` | Empty report E2E and offline rendering evidence only; output divergence could mislead. | One real nonempty collection rendered into both formats. | Shared fields and target rows agree for the same collection; document fields exclusive to JSON and omissions. |
| Real permission denial, `BLOCKED` | READY preflight observed; missing-permission path has source review but no dedicated diagnose-level regression identified. Failure clarity in a real denial is unproven. | Separately authorized least-privilege test account or existing safe denial; no automatic GRANT/REVOKE. | Correct missing capability, safe degraded state and manual-only minimum grant advice; no credential leakage. |
| Real timeout, `BLOCKED` | Deterministic timeout mapping only; driver/server cleanup and real classification unproven. | Authorized safe timeout test without harmful load or configuration change. | Real timeout is classified and reported, partial evidence retained correctly, and connections released. |
| Real truncation, `BLOCKED` | Offline 101-row sentinel and limit tests only; real boundary and flags unproven. | Safe lab with naturally available sufficient rows or separately approved bounded setup. | Real cap and truncation flag are correct in collector and reports without false completeness. |
| Other SQL Server versions, `BLOCKED` | Offline routing; real Memory Grant evidence is limited to SQL Server 2022 16.0.4305.5. Version/permission compatibility remains unproven. | Individually authorized supported-version instances and correct least-privilege profiles. | Record exact server/driver/profile/permissions and representative real collection per tested version; no extrapolation. |

The latest 5000-row attempt sampled before the workload actually started. This is a **test scheduling failure**, not a proven Collector defect. Any future nonempty re-test must establish monitor readiness and record precise start/end times for both workload and each relevant sample, demonstrating actual overlap; merely launching both processes is insufficient. No further load enlargement is authorized by this decision.

### Offline implementation scope

The approved Phase 4 scenario is limited to current SQL Server memory grant wait and granted-request evidence. `dba diagnose <database_id> memory-grant` issues two separate reviewed read-only Registry queries against `sys.dm_exec_query_memory_grants`, each left-joined in the same statement to `sys.dm_exec_requests` on `(session_id, request_id)`. Each query excludes the Toolkit's own session, has a five-second metadata timeout, and fetches at most 101 rows: 100 displayed rows plus one sentinel to prove truncation. The waiting and granted subsets are sampled separately, without an unnecessary sort, aggregation, SQL text, Showplan, cumulative Top SQL, polling, or remediation.

The report preserves raw KB values and displays requested, required, granted, used, and maximum-used values as separate measures. `grant_time IS NULL` is observed as a waiting grant; `RESOURCE_SEMAPHORE` is shown only when the same-sample current-request join supplies that wait type. Missing request context preserves the source grant but lowers completeness. Conflicting or duplicate `(session_id, request_id)` identity, query failure, timeout, or a truncation sentinel also lowers completeness. Session/request IDs are time-scoped and the two samples are sequential, not atomic. No conclusion attributes a unique root cause to a granted request.

Console output, JSON, and the existing HTML report use the same result data. Console output is bounded to 20 rows per sample; HTML/JSON contain at most 100 rows per sample and show per-sample timestamps, source row count, truncation and errors. Memory-Grant-only output reports `health_assessment=NOT_ASSESSED`; an empty complete wait sample means only that no wait was observed during that sample.

### Permission and version route

The versioned Permission Registry and Preflight contract uses `VIEW SERVER STATE` for SQL Server 2008 R2 through 2019 and `VIEW SERVER PERFORMANCE STATE` for SQL Server 2022. Reviewed Memory Grant Registry scripts are routed through the matching verified SQL Server profile. A SQL Server 2025 binding is retained as `UNKNOWN`, not claimed as supported. `dba permissions <database_id> --feature memory-grant` exposes the feature readiness; any suggested SQL is text for DBA review only. Toolkit has no grant execution path for this feature.

### Offline verification and remaining acceptance

The implementation-stage deterministic Memory Grant suite previously covered separate waiting/granted samples, multiple requests in one session, same-query identity association, missing and incomplete request context, handle conflicts, duplicate identity, timeout/error redaction, row-limit sentinel, empty samples, permission/profile/Registry alignment, shared JSON/HTML rendering, CLI routing, and the Plan-only/Memory-Grant-only non-health semantics. Historical gates from that implementation turn were: focused suite **13 passed**; full suite **1036 passed, 2 skipped**; Ruff **PASS**; strict mypy over `dba` **PASS (73 source files)**; `dba validate` **PASS (4 instances, 121 SQL scripts)**; `git diff --check` **PASS**. They are historical and are not represented as rerun for this closeout.

### Windows-local real E2E — SQL Server 2022 empty sample

**Evidence class: `WINDOWS_LOCAL_REAL_E2E`.** The user-provided result is from the project's Windows-local environment and the single `environment=test` Inventory target `sqlserver2022`, using project `.venv`; this turn did not reconnect or rerun E2E. Reported SQL Server version was **16.0.4305.5**. Permission readiness was `READY`. Waiting and granted DMV samples both succeeded with **0 rows**, `COMPLETE` completeness, no truncation, and no identity conflicts. JSON and HTML came from the same collection and matched; health remained `NOT_ASSESSED`. This verifies the normal empty-sample path only.

The initial JSON reported `elapsed_ms=0.0` for both queries despite nonzero client sample timestamp intervals: waiting `2026-10-25T14:57:21.669087Z`–`2026-10-25T14:57:21.674304Z` (5.217 ms by timestamp difference), and granted `2026-10-25T14:57:21.675330Z`–`2026-10-25T14:57:21.679382Z` (4.052 ms by timestamp difference). Those differences describe client sample intervals, not server-side SQL execution time. The monotonic high-resolution client timer and scope label were added to correct this defect; their subsequent live verification is recorded below.

The initial exported diagnosis JSON exposed the `report.instance.credential_alias` value. The export boundary now replaces it with `[REDACTED]` only in the serialized diagnostic JSON copy; the internal report and credential lookup retain the alias. No existing local report was edited. The post-fix live verification is recorded below.

### Post-fix Windows-local real E2E — SQL Server 2022 empty sample (2026-10-25)

**Evidence class: `WINDOWS_LOCAL_REAL_E2E`.** On Windows against SQL Server **16.0.4305.5**, the fixed build completed both empty samples successfully: Waiting returned 0 rows with `elapsed_ms=2.1261`; Granted returned 0 rows with `elapsed_ms=2.0110`. Both reported `elapsed_scope=CLIENT_END_TO_END`. JSON and HTML timing semantics matched. Permission was `READY`, completeness `COMPLETE`, identity conflicts `0`, snapshot consistency `SEQUENTIAL_BEST_EFFORT_NOT_ATOMIC`, and health `NOT_ASSESSED`. JSON/HTML evidence was consistent. The exported JSON contained `credential_alias=[REDACTED]`.

This post-fix run verifies both previously observed defects on the normal empty-sample path: elapsed time no longer appears as a hard-coded `0.0`, and the exported JSON no longer reveals the credential alias. Client elapsed values are not server-side SQL execution durations. `version_profile.version_status=VERIFIED` means only that the SQL Server version/profile route was verified; it does **not** mean the Memory Grant feature is fully verified.

Nonempty waiting/granted rows, live request identity association, unmatched/NULL-field behavior on real rows, actual timeout, and actual truncation remain unverified. No load was manufactured and no database permission/configuration was changed. The real empty-sample path is verified, but the feature remains `E2E_PENDING` and is not marked `VERIFIED`. Software version remains `0.9.0`.

### Current closeout offline checks

The preceding code closeout recorded `tests/test_memory_grant_sqlserver.py`: **14 passed**; Ruff: **PASS**; `mypy --strict dba`: **PASS (73 source files)**; and `git diff --check`: **PASS** (LF-to-CRLF working-copy notices only). These are prior offline results, not rerun for this documentation-only update. No full pytest, `dba validate`, database connection, or Docker operation was performed for this documentation update.

### Current targeted recheck — 2026-10-26

**Evidence class: `ISOLATED_OFFLINE_TEST`.** After omitting generic `impact` text for a READY Memory Grant permission result, `tests/test_memory_grant_sqlserver.py` passed **14 tests** (0.90 seconds); Ruff passed for `dba/cli.py` and that test module; strict mypy passed for `dba/cli.py`; `git diff --check` passed (working-copy LF-to-CRLF notices only). No full suite, Registry revalidation, database access, or Docker operation was run.

### Remaining E2E verification attempt — Windows access gate (2026-10-26)

**Database E2E status: `NOT_EXECUTED`.** This attempt verified Windows PowerShell, the project working directory and `.venv` paths, and the single Inventory target `sqlserver2022` (`127.0.0.1:1433`, `master`, `environment=test`, enabled). It did not establish a database session. `Test-NetConnection 127.0.0.1 -Port 1433` returned false; Docker context `desktop-linux` returned access denied on the Docker Desktop engine named pipe; Credential Store read returned `CredentialUnavailable` because an interactive terminal is required to unlock it. These are access/precondition observations from the current process, not evidence that SQL Server itself is faulty. No `test-connection` or Memory Grant SQL was run, and no credentials were read or bypassed.

**Offline evidence class: `ISOLATED_OFFLINE_TEST`.** The current targeted run of `tests/test_memory_grant_sqlserver.py` passed **14 tests** in 1.29 seconds. These tests use `FakeDriver` and are not real database evidence. They cover empty samples; simulated nonempty waiting/granted rows; same-sample `(session_id, request_id)` association; SQL/plan handle match and conflict; missing request context; timeout mapping to `QueryTimeout`; the 5-second cursor timeout; and the 101st-row truncation sentinel. The Registry is fixed read-only SQL with `TOP (101)`, five-second timeout, and 100 displayed rows. SQL text is intentionally not collected: the correlation evidence is DMV join identity and SQL/plan handles, not readable SQL text.

The existing focused suite checks Permission Registry/profile alignment and a READY permission listing, but has no dedicated `diagnose memory-grant` regression for the MISSING-permission branch. Source inspection shows that branch returns `UNAVAILABLE`/`UNKNOWN` evidence and renders a text-only grant suggestion from missing privileges; neither missing-permission behavior nor its suggested grant was verified against a real denied account in this attempt. Version routing is deterministically defined for SQL Server 2008 R2 through 2022, while the 2025 route remains `UNKNOWN`; real evidence is limited to SQL Server 2022 16.0.4305.5. No older-version E2E was performed.

The already recorded post-fix SQL Server 2022 empty-sample `WINDOWS_LOCAL_REAL_E2E` remains valid: both collectors succeeded with zero rows and Permission READY. Still blocked/unverified are real nonempty waiting and granted rows, live request/session/handle association, a genuine permission denial, an actual query timeout, and actual row-limit truncation. Waiting data will not be manufactured by changing server settings or creating memory pressure. The task remains `E2E_PENDING`.

### User-provided Windows-local rerun — SQL Server 2022 empty sample (2026-10-26)

**Evidence class: `WINDOWS_LOCAL_REAL_E2E` (user-provided).** The user reports a successful run from local PowerShell against the test asset `sqlserver2022`: SQL Server **16.0.4305.5**, Permission `READY`, Collection `COLLECTED`, Completeness `COMPLETE`, Waiting **0 rows**, Granted **0 rows**, `truncated=false`, and health `NOT_ASSESSED`. The HTML report is `reports/sqlserver2022_memory-grant_20261026_213521.html`. This adds a current normal empty-sample result; it does not establish nonempty Waiting/Granted collection or live request association. The report was not opened in this execution context, and no database connection was attempted here.

### Collector SQL and association review

Static review of `sql/sqlserver/memory_grant_waiting.sql`, `sql/sqlserver/memory_grant_granted.sql`, their reviewed metadata, and `dba/memory_grant.py` found no evidence of an accidental nonempty-row filter. The scripts use independent `grant_time IS NULL` / `grant_time IS NOT NULL` predicates, exclude only the Toolkit's own `@@SPID`, and left-join current requests on `(session_id, request_id)`. The parser retains a grant if its request join is absent, but marks context `REQUEST_NOT_FOUND`; mismatched IDs/handles and duplicate grant identities are flagged and lower completeness. `TOP (101)` is bounded and intentionally has no ordering; each side is sampled separately. The Collector does not fetch SQL text. Consequently, a matched row confirms same-sample request/session and available handle consistency, not a readable SQL statement identity or an atomic snapshot.

### Permission readiness presentation correction

Source review found that `diagnose ... memory-grant` copied the generic permission `impact` text into `permission_readiness` even when status was `READY`. The CLI now omits that impact field for `READY`; non-READY paths retain it. A deterministic CLI regression asserts the omission in both exported readiness locations. This is an offline code fix, not database evidence.

### Windows host connection recheck — 2026-10-28

**Bounded 5000-row execution, `WINDOWS_LOCAL_REAL_E2E`:** The revised user-approved boundary permits estimated reads above 5000 when real access is verified. The estimated plan placed the clustered scan under Top and Sort; a single `MAXDOP 1` SELECT then returned 5000 rows. Actual plan: scan `ActualRowsRead=5000`, `ActualRows=5000`, 62 logical and 0 physical reads; Top and Sort each output 5000 rows, confirming Sort input via its single Top child. `GrantedMemory=1232 KB`, `MaxUsedMemory=344 KB`; SQL Server elapsed/CPU 4/4 ms, client end-to-end 17.30 ms. Actual-plan grant establishes past grant only, not Toolkit live capture.

Workload interval was 15:35:05.552964–15:35:05.570211 UTC. The three Toolkit Granted samples were 15:34:56.294937–56.297005, 15:34:58.961524–58.963592, and 15:35:01.665860–01.667936 UTC; all returned zero and all ended before the workload started. The monitor was started first but did not sample during the workload. This explains the missed overlap and gives no conclusion about Collector behavior under a live grant. The existing helper produced three JSON/HTML pairs under `reports/sqlserver2022_memory-grant-acceptance_20261028_233455_701892_*`; no target row existed for per-row report parity or identity validation. Workload connection closed; no permission change occurred. The task remains `E2E_PENDING`.

Proposed acceptance adjustment, pending user decision: retain normal empty-path real E2E and deterministic nonempty/identity/timeout/truncation regressions as separately labeled evidence; retain real nonempty Granted and real Waiting as explicit deferred field-validation items, rather than representing them as PASS or indefinitely blocking unrelated work. Any closure or change to Phase 4 ordering requires user approval.

**Later bounded-plan review, `WINDOWS_LOCAL_REAL_E2E`:** The earlier three granted samples ran at 15:26:45.025117–45.028777, 15:26:47.660903–47.662988, and 15:26:50.303575–50.305647 UTC. The workload start/end timestamps and actual Sort input were not recorded, so sample overlap and the presence of a live grant cannot be established. The previous fixed `SalesOrderID=68511` predicate returned three matching rows; that is not proof of actual Sort input. The monitoring helper had reported it was started before the workload trigger, but exact overlap is unknown.

The newly proposed `TOP (5000)` ordered clustered-key subquery with outer `LineTotal` sort was examined using session-only `SHOWPLAN_XML` on the authorized test instance. Sort estimated 5000 input rows and 512/1232 KB required/desired memory; however, the clustered index scan estimated 121317 rows read. These estimates do not establish a physical 5000-row read cap. In accordance with the requested resource boundary the workload and new concurrent sampling were not run. This is not evidence of a Collector defect. Real nonempty grant and identity validation remain blocked; the task remains `E2E_PENDING`.

Subsequent authorized Windows-host preflight used the user-designated lab configuration in memory to authenticate as `sa`; server version `16.0.4305.5` and `AdventureWorks2022` database ID 5 were confirmed. Direct server grants to `dba_monitor` were `CONNECT SQL`, `VIEW ANY DATABASE`, and `VIEW SERVER STATE`; no GRANT or REVOKE was executed. A session-scoped `SHOWPLAN_XML` estimate for the fixed `SalesOrderID=68511` candidate showed Sort and Clustered Index Seek, estimated 2.63448 rows and estimated 512 KB required / 544 KB desired memory. These are estimates, not measured reads or proof of a granted sample. A subsequent single read-only execution returned three rows on a separate sa connection while the existing monitoring helper took three bounded samples. The helper reported `NO_MATCHING_GRANTED_SAMPLE`; it saved three JSON/HTML pairs under `reports/sqlserver2022_memory-grant-acceptance_20261028_232644_416139_*`. The test connection closed. No matching nonempty Granted sample or request identity was verified; do not enlarge the workload.

**Evidence class: `WINDOWS_LOCAL_REAL_E2E` (connection preflight only).** An authorized non-isolated Windows process used the project's `.venv`; the selected `sqlserver2022` Inventory entry was enabled, `environment=test`, and pointed to `127.0.0.1:1433` / `master`. The local port and existing monitor credential store were accessible. Toolkit `test-connection` succeeded against SQL Server `16.0.4305.5`, and reported monitor capability and permission preflight success. Its account classification was `UNKNOWN`, with no listed high-risk roles or permissions; this is not a complete account audit.

No accessible authenticated `sa` session was established for this run. Accordingly, administrator-side permission inventory, plan/access verification, and concurrent nonempty Granted acceptance were **not executed**. No GRANT or REVOKE was issued and no permission was changed; no rollback is applicable. The earlier user-observed empty Memory Grant samples remain the only real Memory Grant E2E evidence. The three-row candidate's Seek, Sort, actual reads and memory grant remain unverified; do not increase the workload to compensate. The task remains `E2E_PENDING`.

### User-provided AdventureWorks preflight — 2026-10-28

The user reported existing `AdventureWorks2022.Sales.SalesOrderDetail` metadata: approximately **121,317** rows and a unique clustered primary key with leading columns `SalesOrderID, SalesOrderDetailID`. A user-run, fixed-key `FORCESEEK` SELECT with a 501-row counting cap returned **3** rows for `SalesOrderID=68511`. This is a snapshot of matching rows, not a measurement of physical reads or a guarantee against concurrent data changes.

The user manually ran the candidate three-row SELECT and reported `dba diagnose sqlserver2022 plan --session 57 --json`: `plan_status=PLAN_NOT_AVAILABLE`, `plan_available=false`, `request_found=false`, and both SQL/Plan handles were null. The cached probe returned one connection row without a matching plan; this does not establish whether the plan was evicted or why the match was absent. Seek, Sort and actual rows read are **not verified**. Memory Grant Granted E2E remains `NOT_EXECUTED` / `BLOCKED` pending appropriate evidence; do not enlarge the workload.

The user-selected lab boundary is manual DBeaver `sa` workload and the existing `dba_monitor` Toolkit credential. No `sa` password or workload alias is given to the helper. `scripts/acceptance/inspect_sqlserver_memory_grant.py` prints fixed metadata SELECTs, while `scripts/acceptance/monitor_sqlserver_memory_grant.py` runs at most three ordinary Toolkit Memory Grant diagnoses during a 30-second sampling window after verifying the `sa` session. The monitor saves same-invocation JSON/HTML, checks common HTML fields and same-sample request identity, and labels plan/actual access and DBeaver session release unverified. It does not execute the workload or promote this task to verified.

Offline helper and existing Memory Grant tests were run separately from the lab: **29 passed**; Ruff and strict mypy passed for the two helper scripts. No database, Docker, or real Memory Grant E2E was accessed by the agent during this work.

| Acceptance item | Status | Evidence |
|---|---|---|
| Real nonempty Waiting and Granted sample collection | `BLOCKED` | User-provided 2026-10-26 PowerShell run and prior real run both returned zero rows for both samples; no nonempty record was observed. |
| Real grant ↔ request/session/SQL identity association | `BLOCKED` | No live rows to correlate. Offline tests verify `(session_id, request_id)` and matching SQL/plan handles; SQL text is intentionally not collected. |
| Empty/no-record result is successful, not an error | `PASS` | User-provided 2026-10-26 SQL Server 2022 run: both collectors succeeded with 0 rows, `COLLECTED` / `COMPLETE`, and no truncation. |
| Real permission-denied message and degradation | `BLOCKED` | Current live permission was previously READY; no denied account tested. Source has a `MISSING` → `UNAVAILABLE` path and missing-only grant suggestion, but no dedicated automated diagnose-missing-permission regression was found. |
| Real query timeout, 100-row cap, and truncation marker | `BLOCKED` | Offline tests cover 5-second timeout mapping and the 101st-row sentinel; no real timeout/truncation was induced. |
| SQL Server version compatibility | `BLOCKED` | Deterministic routing covers 2008 R2–2022 and leaves 2025 `UNKNOWN`; real evidence is SQL Server 2022 only. |
| Existing automated coverage | `PASS` | Current focused FakeDriver suite is 14/14. It covers simulated nonempty rows, association/identity conflicts, empty samples, timeout, and truncation; the specific diagnose-level missing-permission path lacks a focused regression. |

Next safe action: resolve the missing plan/access evidence for the fixed three-row AdventureWorks candidate, then use the bounded monitor only if the approved safety conditions can be met. If no Granted row is captured, do not enlarge the workload. Any Waiting sample must occur naturally. Software version remains `0.9.0`.

## 27. PostgreSQL WAL retention — V091-P4-WAL-RETENTION-POSTGRESQL-001 (2026-10-28)

Implementation in progress. Existing disk-growth slot and archive collectors are reused; role, WAL position and settings use one reviewed bounded query. The PG17/18 slot result name mismatch was reproduced by an offline deterministic regression and addressed in the analyzer. Slot `lost`/`unreserved` are observations requiring review; LSN distance is not actual or exclusive filesystem size. Samples are sequential.

`ISOLATED_OFFLINE_TEST`: focused disk-growth, replication, permissions and HTML suites: 134 passed; targeted Ruff and mypy passed; validate reported 122 SQL scripts. These results do not prove real nonempty slot or cross-version behavior.

`WINDOWS_LOCAL_REAL_E2E`: selected pg16 Inventory is test at local port 5432. Existing monitor credential worked; PostgreSQL 16.15 connection preflight reported read-all-stats and read-all-settings true. Final disk-growth returned successful empty slot evidence, primary role, settings and archive evidence. Same-run reports: `reports/pg16_wal_final_20261028_234642.json` and `.html`; selected common values (version, current LSN and three settings) matched, JSON alias was redacted. This does not verify nonempty slot rendering or all report fields. No database grants, slots, configuration or data were changed.

Remaining: complete evidence/status semantics and test coverage including denied/timeout/truncation, archive and complete JSON/HTML parity; verify nonempty physical and logical slots only when safely available, and other versions independently. Keep task in progress until implementation scope is complete; do not claim full feature verification or Memory Grant deferred-gate closure.

### Evidence contract follow-up — 2026-10-28

`ISOLATED_OFFLINE_TEST`: fixed `slot_count_observed=0` for failed or uncollected slots; these now return NULL while a successful empty collection returns 0. Truncated samples retain their observed count and explicit status. Preserved PostgreSQL setting strings without unsupported byte conversion; added notes for `-1` and safe-WAL NULL ambiguity. Focused disk-growth, replication, permission and HTML suites: 139 passed; targeted Ruff and mypy passed. New tests distinguish empty/uncollected/failed/truncated, preserve NULL, independent slot distances, and primary/standby source names. Prior status and version fixture tests remain applicable; not all denial/timeout or full nonempty JSON/HTML combinations were tested in this follow-up.

`WINDOWS_LOCAL_REAL_E2E`: after the fix, project venv and test-only pg16 monitor were used from the authorized Windows host; PG 16.15 was primary, slots EMPTY (0), settings and archiver AVAILABLE, and sampled common version/LSN/settings values matched JSON and HTML. JSON credential alias redacted. Reports: `reports/pg16_wal_contract_20261028_234939.json` and `.html`. No slot, database, configuration or permission changes. Nonempty physical/logical slots, standby, real denial/timeout/truncation and other versions remain unverified. Task remains IN_PROGRESS; conditional closure requires user approval after remaining quality checks.

Additional offline failure classification: PostgreSQL adapter maps SQLSTATE 42501 to `QueryDenied` and 57014 to `QueryTimeout`; WAL evidence now reports PERMISSION_DENIED and TIMEOUT respectively instead of generic FAILED. The subsequent final focused suite passed 142 tests. Real denial and timeout remain unverified; the Windows empty-path run above preceded this failure-only classification adjustment.

### Final focused review and proposed conditional acceptance — 2026-10-28

`ISOLATED_OFFLINE_TEST`: focused disk-growth, replication, permissions and HTML suites **157 passed**; targeted Ruff and mypy passed; Registry validate: **122 scripts**. Tests exercise physical/logical slot identities, four WAL states, null fields, truncated/failed/uncollected versus empty counts, error classification, source names, no distance summing, and PG14/15/17/18 routing. Report-contract fixtures compare structured values and presenter tables; no fixture is real E2E. Fixed HTML dropping entirely NULL slot columns, presenting zero slots when collection was unavailable, and omitting interpretation for `-1`, NULL safe WAL and unknown total after truncation. The fixed route selects one slots query per profile; replication regression suite passed. No write path or additional diagnosis command was added.

`WINDOWS_LOCAL_REAL_E2E`: after report changes, authorized project venv and pg16 monitor produced PostgreSQL 16.15 primary, slots EMPTY/0, settings and archive AVAILABLE. Checked common version, current LSN and three settings in same-run JSON/HTML; alias redacted. Reports: `reports/pg16_wal_closeout_20261028_235425.json` and `.html`. No permissions, slots or configuration were changed. This establishes the normal empty-sample path only; nonempty report parity is fixture evidence.

Proposed conditional closure, subject to user approval only: defer the following live evidence; none is PASS. Before formal production release of each affected capability, complete its gate or obtain separate explicit approval of the scoped risk.

| Deferred real E2E | Existing evidence / risk | Future acceptance condition |
|---|---|---|
| Nonempty physical slot | Fixture only; real slot fields and interpretation may differ. | Safe existing physical slot; same-sample fields, LSN and report parity verified. |
| Nonempty logical slot | Fixture only; confirmed flush and NULL handling may differ in a live slot. | Safe existing logical slot; verify identity, confirmed flush, NULL and reports. |
| Standby | Fixture and reviewed SQL only; receive LSN may be NULL or differ from primary. | Authorized standby and existing slots; verify role, source and NULL semantics. |
| Permission denial / timeout / truncation | Error and truncation fixtures only; actual driver/server degradation and cleanup unproven. | Separately approved safe lab conditions; confirm classified error, partial evidence, row bound and connection cleanup. |
| PG14/15/17/18 compatibility | Profile and field fixtures; no real run for these versions. | Individually authorized instances; verify exact version/profile, collection and reports. |

The task remains IN_PROGRESS in Backlog pending user decision. SQL Server Memory Grant deferred gates in §26 are unchanged.

### Conditional closure approved — 2026-10-28

The user accepted implementation and scoped PG16.15 empty-slot baseline and authorized Backlog `DONE`, with the preceding deferred checklist and production-release gates unchanged. No nonempty slot, standby, real fault or other-version E2E is promoted to PASS. The last HTML unavailable-collection wording fix has offline verification only; the previous real empty-path report preceded that final fix. SQL Server Memory Grant §26 remains unchanged. Four-engine integration regression is separately authorized; it does not imply production release approval.

## 28. V0.9.1 integration inventory and regression — 2026-10-28–29

See `docs/VERIFICATION_V0_9_1_INTEGRATION.md` for four-engine capability, scoped Windows-local E2E, same-run limited report parity, sandboxed full-suite failures, subsequent targeted reruns, scanner classification, and known defects. Full pytest has not passed; two inventory-show regressions reproduce credential IPC dependency, and eight original failed cases remain individually unadjudicated. PostgreSQL WAL conditional closure in §27 and SQL Server Memory Grant conditional closure in §26 retain their separate deferred production gates. This record does not approve a production release.

Follow-up: the eight remaining originally failed tests were individually reproduced as seven sandbox named-pipe access denials and one sandbox Temp WinError 5; the two SQL Server inventory-show failures remain a confirmed unrelated IPC dependency in that condition. Eight other original failures passed individually. The original 18-failure full run remains recorded; no fresh full-suite pass is claimed.

## Credential SAVE prototype and isolated IPC — 2026-10-29

ISOLATED_OFFLINE_TEST only. The credential integration tests now launch a disposable agent on a unique endpoint shared explicitly with the parent and lookup subprocess. The two credential unit modules use unused private endpoints and cannot implicitly launch the default user agent. No real user credential file, alias or session was accessed or modified.

A test-only SQLite/AES-GCM prototype exercised Windows file identity binding, a no-delete-sharing handle, serialized transactions, concurrent process saves, replacement attempts inside a transaction, pre/post-commit process exits, hot-journal recovery and authentication/corruption refusal. Focused results: 59 passed, 1 skipped (POSIX permissions on Windows); includes nine prototype cases and two isolated IPC cases. Targeted Ruff, strict MyPy for the prototype and git diff --check passed. No full-suite result or product SAVE fix is claimed. V0.9.1 RC remains blocked; Memory Grant and WAL deferred gates are unchanged. See docs/design/credential-sqlite-transaction-prototype.md for threat limits and the separately approved migration proposal required before integration.

## Credential SQLite Provider integration — 2026-10-30

User approved production-source integration and explicit legacy-to-SQLite migration development, with testing restricted to disposable Stores. Product version remains 0.9.0. No real user Store, new-alias, database account, permission or database was read, migrated, reset or modified. No commit/push occurred.

Implementation: dba/sqlite_credentials.py (opt-in Windows SQLite Provider, AES-GCM/Argon2id, private SID/SYSTEM ACLs, file-ID/UUID binding, DELETE journal and synchronous FULL transactions, mutation/rekey and quarantine-aware copy/verify migration); dba/credential_session.py (protocol 2, server-side target checks, bound SQLite GET/SAVE/SET/DELETE/metadata); dba/cli.py and dba/encrypted_credentials.py (existing command/Resolver routing, no automatic Provider switch). Migration publishes authenticated readiness through a transaction, not a post-validation rename. Old source bytes remain unchanged; failed/incomplete targets are private and rejected. See docs/design/credential-sqlite-provider.md for manual activation, verification, rollback restrictions and exact threat boundaries.

Targeted credential/repository suite: 145 passed, 1 skipped before the final full run; subsequent final-source full regression includes the last safety checks. Final Windows-host run, using C:\path\to\DBAToolKit\.venv\Scripts\python.exe: 1157 passed, 2 skipped, 0 failed, 43.17 seconds. Log: .tmp/credential-stabilization-full-pytest-final.txt. The skips are POSIX permission bits on Windows and the opt-in real database system-test (DBA_TOOLKIT_SYSTEM_TESTS not enabled). Both original failing credential tests now pass. Session IPC tests are isolated and run, not skipped due to an existing user Session. Credential file/IPC tests are ISOLATED_OFFLINE_TEST; no real database E2E was executed.

Product fixtures cover normal/new and legacy reads, unchanged aliases across four database IDs, cross-Store GET/SAVE/SET/DELETE/metadata refusal with unchanged wrong-target bytes, legal SAVE then GET, password/key and payload authentication failure, unsupported format, busy transactions, three concurrent process writers, external replacement attempts, interrupted pre/post-commit transactions and actual hot-journal recovery, rekey, migration interruption/readback failure quarantine and the temporary CLI lifecycle. Prototype fault tests remain separate historical supporting evidence.

Final gates: Ruff PASS; strict MyPy PASS (74 source files); dba validate PASS (4 configured instances, 122 SQL scripts); git diff --check PASS. Secret Scanner PASS on Git-index content, plus explicit current-working-tree scan of the 18 implementation/test/security-document files: zero findings. This is not a claim that every unrelated untracked/worktree file was audited. SQLite main and journal/WAL/SHM filenames are ignored and rejected by scanner tests; no whitelist expansion was made.

RC remains BLOCKED for unrestricted/default credential write use: legacy JSON mutation still has its known replacement window. SQLite is not default and currently rejects non-Windows use. Same-user arbitrary writes/process inspection/valid rollback, parent-directory replacement, power loss/hardware failures and network-filesystem behavior remain outside verified protection. A follow-up release policy/security decision is required; full pytest success does not settle these risks. SQL Server Memory Grant and PostgreSQL WAL conditional closures and all deferred gates remain unchanged. No production release is approved.

## 29. Credential Provider release-policy closure — 2026-10-30

The user approved a release-mode policy in which the old JSON encrypted Provider remains an authenticated, target-bound read/migration source only, while SQLite is the explicit writable encrypted-file backend. The SQLite Provider is not the default and is never discovered by `auto`; Windows Credential Manager behavior and Inventory `credential_alias` are unchanged. No automatic migration, Provider switch, real Store write, `new-alias` operation or database E2E was performed.

Legacy JSON write rejection is enforced at the Provider boundary for `initialize`, `set`, `set_if_absent`, `delete`, `rekey`, `persist_session_credentials`, `_atomic_write`, and `_write_changed`. The Session server independently rejects SAVE/SET/DELETE for legacy sessions; CLI init/set/delete/rekey with `--backend encrypted` is rejected before prompts. Resolver JIT now propagates `CredentialStoreReadOnly` directly instead of wrapping it or offering an ephemeral fallback after the user selected persistence. Legacy reads and migration remain authenticated and Store-bound. Disposable tests verify that denied operations leave source bytes unchanged, no fallback Store is created, and verified migration/new SQLite writes do not alter or alias-merge the source.

`ISOLATED_OFFLINE_TEST`: credential/IPC and old/new Provider focused set: **165 passed, 1 skipped**. This includes both previously failing credential tests, explicit SQLite CLI lifecycle, legacy read-only entry points, migration, source immutability, fail-closed errors, Session binding, crash/journal recovery, and SQLite-backed JIT SAVE followed by Resolver reuse. The one skip is a POSIX-only permission-bit test on Windows.

`WINDOWS_HOST_AUTOMATED_REGRESSION` (not database E2E): normal host context verified as Windows 11, project `.venv` Python 3.12.14, repository root `C:\path\to\DBAToolKit`; full pytest: **1175 passed, 2 skipped, 0 failed** in 44.40 seconds. The skips are POSIX permission bits unavailable on Windows and the opt-in real database system-test (`DBA_TOOLKIT_SYSTEM_TESTS` was unset). No database connection was attempted. Log: `.tmp/credential-readonly-full-pytest-final.txt`.

Quality gates: Ruff PASS; strict MyPy PASS for 74 source files; `dba validate` PASS (4 configured instances, 122 SQL scripts); `git diff --check` PASS (Git emitted existing LF-to-CRLF normalization warnings only). Secret Scanner PASS on the Git index. A separate current-working-tree scan of the 21 credential implementation, test, security and status files reported 0 findings; unrelated untracked files are outside that supplemental scan. No scanner exception or whitelist was broadened.

SQLite uses DELETE rollback journal and sets `synchronous=EXTRA` on each opened connection, verifying PRAGMA value 3. The [SQLite synchronous pragma](https://www.sqlite.org/pragma.html#pragma_synchronous) documents EXTRA as FULL plus a directory sync after rollback-journal unlink in DELETE mode. `ISOLATED_OFFLINE_TEST` microbenchmark (SQLite 3.53.1; 120 single-row transactions each): FULL median/mean 1.4550/1.4670 ms; EXTRA 1.5019/1.4983 ms; both integrity checks were `ok` and committed 120 updates. This tiny benchmark is not representative or a durability guarantee. Process-exit/hot-journal tests are not power-loss tests; SQLite atomicity depends on OS/filesystem/storage sync behavior ([SQLite atomic commit](https://www.sqlite.org/atomiccommit.html)).

Compatibility: existing legacy JSON aliases can still be read and explicitly copied to SQLite, but the old Store cannot be initialized, changed, deleted from or rekeyed by this release. Users must explicitly select SQLite for encrypted writes or use the existing OS credential provider. `auto` will not select SQLite. No default-path migration occurs. Windows Credential Manager remains unaffected. Product SQLite remains Windows-only; Linux/macOS SQLite binding is unsupported.

Unverified risks retained: an older Toolkit release can still write a legacy JSON Store; same-user malicious replacement/memory inspection, parent-directory replacement races, authenticated rollback to an older SQLite file, sudden power loss, underlying fsync/FlushFileBuffers failures, network filesystems and other platforms have not been fully tested. No real user Store, including existing aliases, was opened or modified. SQL Server Memory Grant and PostgreSQL WAL deferred acceptance entries are unchanged.

**Assessment:** the known writable legacy JSON replacement race is closed in this release because every current product write path rejects that backend. The changes and Windows automated evidence are eligible for a **SQLite-scoped RC acceptance review**, limited to explicit Windows SQLite/OS-store use and the listed threat boundaries. This is not approval to migrate real credentials or declare V0.9.1 production-ready. `CRED-MAINT-001` remains `IN_PROGRESS` pending the user’s RC decision; no commit or push occurred.

Final source recheck after the SQLite JIT Session regression: targeted credential/IPC/Provider suite **165 passed, 1 skipped**; normal Windows full pytest **1175 passed, 2 skipped, 0 failed**. The added regression uses an isolated temporary Store and IPC endpoint, verifies JIT SAVE followed by a new Resolver read, and checks the credential is absent from the SQLite file as plaintext. No product source changed after that full run; final static/security gates are recorded in the current Progress and integration verification entries.

## 30. SQLite-scoped RC review — 2026-10-30

Scope reviewed: Windows-only local SQLite Store, explicit Provider selection, existing read-only database diagnostics, and authenticated read-only compatibility for legacy JSON. Excluded: Linux/other platforms, network filesystems, automatic migration or activation, production deployment, and real user Store operations. No product code changed in this review; only disposable-store acceptance regressions and this evidence ledger were updated.

`ISOLATED_OFFLINE_TEST` credential RC set: **152 passed, 1 skipped**. Added direct regressions for same alias/different Store isolation, wrong-password and damaged-source migration refusal, explicit CLI migration with `provider_switched=false`, explicit SQLite unlock/read after migration, rejection of a stale re-migration over an existing target after a new target write, required explicit backend on initialization, and Windows DACL checks for the parent directory, main database and live rollback journal. Existing CLI dispatch lifecycle test covers init/unlock/status/set/list/show/test/delete/rekey/lock; JIT SAVE followed by a new Resolver read is covered over an isolated Session endpoint. The one skip is POSIX-only permission-bit behavior unavailable on Windows. CLI tests call the real `cli.main` dispatcher with prompt functions injected and a disposable subprocess Session Agent; they do not automate the packaged `dba.exe` console prompt.

Current-tree Windows offline full pytest: **1181 passed, 2 skipped, 0 failed** in 50.66 seconds, using the project `.venv` and a task-local `.tmp/pytest-temp-rc` because the default Codex temporary directory denied cleanup with WinError 5. The failed first attempt was only a sandbox Temp cleanup denial; rerun passed. Skips: POSIX permission bits unavailable on Windows and opt-in real DB tests (`DBA_TOOLKIT_SYSTEM_TESTS` unset). This is not database E2E. The previously recorded authorized Windows-host product full regression **1175 passed, 2 skipped** remains separate evidence; no database E2E was repeated here.

Ruff PASS; strict MyPy PASS (74 source files); `dba validate` PASS (4 instances, 122 SQL scripts); `git diff --check` PASS (existing LF/CRLF notices only). Repository Secret Scanner PASS on Git-index content. Supplemental current-worktree scan checked 21 credential implementation/test/security/status files and found 0 findings; unrelated untracked files were not scanned. No scanner exceptions were broadened.

Four-engine diagnostic evidence was reviewed from the prior `WINDOWS_LOCAL_REAL_E2E` matrix and same-run report checks in `docs/VERIFICATION_V0_9_1_INTEGRATION.md`; it was not rerun. The evidence remains valid for its original monitor-provider and feature scope, but does not prove a new SQLite-backed credential can connect to any live database. No authorized disposable monitor credential was available for that integration check, and real user credential files/configuration were not read. Prior reports provide limited shared-field parity, not universal full JSON/HTML equivalence. Existing Oracle/MySQL PARTIAL findings and SQL Server Memory Grant/PostgreSQL WAL deferred gates remain unchanged.

Migration/readback, interrupted-target quarantine, wrong password, damaged source, source-byte preservation, manual explicit SQLite selection, and refusal to overwrite an existing migrated destination after a new write passed with disposable Stores. There is no automatic provider switch or rollback command. An operator can still explicitly select the old JSON source for a read; after SQLite writes, avoiding stale credential use depends on following the documented reconcile-both-Stores procedure. This is an explicit operator gate, not a cross-Store freshness detector. The SQLite README/design continues to disclose same-user tampering, parent-directory replacement, authenticated old-file rollback, older Toolkit downgrade, power-loss/storage-sync failures, network filesystems, and non-Windows support limits.

**RC assessment:** no confirmed P0/P1 product defect remains within the approved Windows-local, explicit-SQLite scope. The scoped acceptance evidence is sufficient for a **conditional close recommendation** for `CRED-MAINT-001`, limited to this RC boundary and subject to the explicit operator migration/rollback procedure and listed threat limits. At the time of this review, Backlog remained `IN_PROGRESS`; the subsequent user approval and current `DONE` status are recorded in §31. This is not production approval. No real user Store, `new-alias`, local high-privilege test config, database, commit or push was accessed or changed. SQL Server Memory Grant and PostgreSQL WAL deferred real-E2E gates remain unchanged.

## 31. CRED-MAINT-001 formal conditional closure — 2026-10-30

The user formally approved conditional closure of `CRED-MAINT-001`. The Backlog is the canonical status source and now records `DONE`. This means the approved implementation and SQLite-scoped RC review are complete; it does not mean all credential-storage threats are eliminated or that V0.9.1 is approved for production.

Accepted scope: Windows-local use of the encrypted SQLite Provider only when explicitly selected; `auto` does not select SQLite. The legacy JSON Provider remains an authenticated, target-bound read-only source. Existing Inventory `credential_alias` behavior and Windows Credential Manager are unchanged. No real user Store was migrated, enabled, opened, or modified; real credential migration remains unapproved. SQLite-backed credentials connecting to live databases were not verified.

The evidence is the RC review in §30, including 152 focused tests passed / 1 skipped, current-tree Windows offline pytest 1181 passed / 2 skipped / 0 failed, and the recorded Ruff, strict MyPy, `dba validate`, diff-check, indexed Secret Scanner, and scoped worktree scan results. These are previously recorded results, not tests rerun during this documentation-only update. The skipped tests and scanner coverage limits remain as described in §30.

Unresolved boundaries remain explicit: a same-user process with file or memory access may tamper with the Store; parent-directory replacement, authenticated rollback to an older Store, sudden power loss and underlying storage-sync failure, and network filesystems are not fully verified; an older Toolkit version may still write a legacy JSON Store. Manual selection of a stale legacy source after SQLite writes remains an operator risk. No automatic migration, provider switch, or silent fallback is approved.

The four-database E2E matrix remains valid only for its previously recorded credential/provider and feature scope; it does not prove SQLite-to-database credential integration. SQL Server Memory Grant and PostgreSQL WAL deferred acceptance gates in §§26–27 are unchanged. Package version remains `0.9.0`; no production release, commit, or push is approved or performed.

## 32. LAB-CREDENTIAL-OUTPUT-001 implementation intake — 2026-10-31

The user authorized implementation; Backlog status is `IN_PROGRESS`. Package version remains `0.9.0`. This is an intake record, not implementation completion.

Repository review: `docs/PROJECT_RULES.md` permits authorized lab-only test-driver credentials to be consumed in-process while forbidding their output or persistence. Searches across `dba/`, `tests/` and `scripts/` found no consumer of an external local lab Python configuration, no corresponding field schema, and no safe configuration reader. The existing `dba.logging.redact` function is output redaction, not an allowlist read boundary. Secret Scanner tests cover scanner no-echo behavior; credential CLI tests cover stored-password output, but neither exercises a local-config reader's normal and error paths.

No real external Python configuration was read, imported, executed, copied, changed, or printed. No database, Docker, Credential Store, Inventory credential, or real test identity was accessed. No product source or tests were changed and no tests are claimed for this intake review.

Implementation is held at the field-contract boundary: the task explicitly prohibits guessing fields, but the repository contains no consumer interface or field/nesting schema from which to derive an allowlist. A sanitized synthetic Python assignment/tree example preserving field names and nesting (all values replaced with non-secret placeholders), plus the consumer entry point and required non-sensitive fields, is needed. Once supplied, implementation can use a restricted AST/literal-only parser and test with synthetic secrets; no import/exec/eval path will be added.

Documentation gates for this intake: the official Secret Scanner returned PASS for Git-index content; a supplemental worktree scan of the four updated documentation files also returned PASS; `git diff --check` returned exit code 0 (Git emitted existing LF-to-CRLF advisory notices). No pytest, Ruff, or MyPy run is claimed because no product source or tests were changed and the task-specific interface is not yet defined.

The task remains `IN_PROGRESS`. The following remain unverified: allowlist contents against an actual consumer contract, output/error paths of that consumer, and any external consumer adaptation. No real-config or database E2E is required or authorized for this intake.
## 33. LAB-CREDENTIAL-OUTPUT-001 implementation evidence — 2026-10-31

The task remains `IN_PROGRESS` in the canonical Backlog. Package version remains `0.9.0`; this is implementation evidence, not task closure.

`dba.lab_config` now statically parses only a single literal `DATABASES` dictionary and accepts exactly the four reviewed database entries and their fixed schema. The public API exposes only `host`, `port`, `database`, and `user`; callers cannot select arbitrary fields. The password is available only through the dedicated connection profile as a `Secret` whose `str`, `repr`, and formatting are redacted and which rejects serialization. Parse, schema, and driver errors use fixed sanitized messages. The parser does not import or execute the configuration and writes no copy.

The authorized external consumers `incident_lab.py` and `oracle_lab.py` now use the reader. `incident_lab` obtains public fields and its Secret from one parse snapshot; its generic connector path passes the value only for connection setup and suppresses driver exception text. The Oracle SYSDBA path supplies the unwrapped value only in the driver password argument. Existing CLI flags are unchanged. Static inspection found no `--password` option in the prior consumer; programmatic `config_password` overrides remain supported and take precedence when supplied. `local_config.py` itself was not read, executed, copied, or modified during implementation.

Synthetic regression evidence: `tests/test_lab_config.py` plus `tests/test_repository_safety.py`: **38 passed**. The external Oracle lab driver unit suite: **4 passed**. Synthetic CLI/connection callback and Oracle driver-argument smoke checks passed without a database connection. Repository Ruff passed; import/unused-import checks passed for the external consumers. Strict MyPy passed for 75 `dba` source files. The full Ruff check on the external lab scripts still reports 15 pre-existing `E701` compact-statement style findings outside this change.

`git diff --check` passed with existing Git LF-to-CRLF advisories. The official Secret Scanner passed for Git-index/tracked content. Supplemental `_line_findings` scanning of 8 task source, test, documentation and external-consumer files reported 0 findings; the real local configuration was excluded. Neither result covers the real local configuration file, which was deliberately excluded.

No database, Docker, Credential Store, Inventory, real configuration value, or database secret was accessed. No full pytest run is claimed. Remaining acceptance work: review this implementation, close any relevant output path gaps found in review, and decide task status; no subsequent Backlog task has started.

## 34. LAB-CREDENTIAL-OUTPUT-001 final security validation — 2026-10-31

The task remains `IN_PROGRESS` in Backlog pending formal user acceptance. Package version remains `0.9.0`. All evidence below is `ISOLATED_OFFLINE_TEST` run from the Windows-local project `.venv`; no database or Docker connection was made.

The fixed public allowlist is exactly these 16 fields: `DATABASES.{mysql,pg,oracle,sqlserver}.{host,port,database,user}`. The ordinary `LabDatabaseConfig` has no password field. The dedicated connection-profile API returns a redacted `Secret` from the same parsed AST snapshot. Dynamic expressions remain rejected; no configuration module is imported or executed. Synthetic tests confirm the source bytes/hash do not change and no copy is created. The actual `local_config.py` was not read, imported, executed, copied, changed, or scanned.

The actual consumers are `mysql_lab.py` → PyMySQL `connect(password=...)`, `pg_lab.py` → psycopg `connect(password=...)`, and `sqlserver_lab.py` → pyodbc `connect(pwd=...)`; all three are called through `incident_lab.run()`'s `connect_with_lab_secret` boundary. `oracle_lab.py` routes both ordinary Oracle and SYSDBA connections through the same connection-boundary helper and passes the unwrapped value only as the driver password argument. Its disposable-actor password remains a `Secret` in the argument object; the Oracle CREATE USER failure and connection-close paths suppress raw driver details. Fake Driver tests verify each adapter receives the configured synthetic password and that failing drivers cannot leak it through returned errors, exception context, traceback, stdout, stderr, or logging.

The external lab scripts do not generate JSON or HTML reports. Therefore report-path coverage is `NOT_APPLICABLE`; no report system was added. The existing JSON serialization and HTML escaping tests cover only the public non-secret config projection, not an actual lab report. A nested intentionally failing pytest process verifies that sanitized driver errors do not expose its synthetic password in pytest failure output. Configuration parse failures also leave no raw parser/path exception in the sanitized exception context.

Evidence: task-targeted project tests (`tests/test_lab_config.py` and `tests/test_repository_safety.py`) **39 passed**; external Fake Driver/Oracle consumer tests **14 passed**; Windows full pytest **1203 passed, 2 skipped, 0 failed**. The two existing skips are the Windows-inapplicable POSIX permission-bit case and the opt-in real-database system test, which was not enabled. Repository Ruff passed; strict MyPy passed for 75 `dba` sources; `dba validate` passed for 4 configured instances and 122 SQL scripts. External consumer Ruff `I,F401` checks passed; full external Ruff still reports the same 15 pre-existing `E701` compact-statement style findings, with no unrelated formatting cleanup performed.

The official Secret Scanner passed for Git-index paths/content only. A supplemental scan of exactly 10 task source, test and documentation files in the worktree reported 0 findings; unrelated untracked files and the excluded real local config were not scanned by that supplemental pass. `git diff --check` passed with existing LF-to-CRLF advisory notices.

No database, Docker, Credential Store, Inventory, real credential, or real configuration value was accessed. No commit, push, or subsequent task occurred. The task remains `IN_PROGRESS` awaiting user acceptance.

## 35. LAB-CREDENTIAL-OUTPUT-001 formal conditional closure — 2026-10-31

The user formally approved conditional closure. The canonical Backlog status is `DONE`. This is a task close within the approved lab-configuration output scope; it does not assert that every downstream or live database path has been exercised. Package version remains `0.9.0`.

The validation evidence is the final run recorded in §34 and was not rerun for this documentation-only approval update: project-targeted pytest **39 passed**; external lab-consumer Fake Driver tests **14 passed**; Windows-local full pytest **1203 passed, 2 skipped, 0 failed**; repository Ruff, strict MyPy (75 `dba` sources), `dba validate` (4 instances / 122 SQL scripts), and `git diff --check` passed. External consumer `I,F401` Ruff checks passed; the 15 pre-existing external-script E701 findings remain unmodified. The official Secret Scanner covered Git Index content and passed; the supplemental scan covered exactly 10 named worktree files and reported 0 findings. This does not claim that unrelated worktree files were scanned.

Acceptance boundaries: all four database password consumer paths were tested with synthetic configuration and Fake Drivers, not real database connections (`ISOLATED_OFFLINE_TEST`, not `WINDOWS_LOCAL_REAL_E2E`). The external lab scripts have no JSON/HTML report-generation path (`NOT_APPLICABLE`); tests cover only public-field JSON serialization and HTML-escaped projection. The real `local_config.py` was not read, executed, copied, modified, or scanned. No database, Docker, Credential Store, Inventory, or real credential was accessed. No commit or push occurred.

Roadmap task order and phase boundaries are unchanged. The next Backlog item is `INVENTORY-CONNECTION-001`; it has not started and remains subject to separate user approval. This conditional closure does not approve production release or expand the task scope.

## 36. INVENTORY-CONNECTION-001 first-phase version_family output fix — 2026-10-31

The approved first phase removes rejected `version_family` input values from validation errors while preserving database type, field name, source location, and supported canonical families. Regression coverage checks ordinary invalid strings, password/token-marked strings, a raw synthetic secret, a wrong-type value, exception string/repr/context/traceback, CLI human and JSON output, stderr, and logging. Inventory and Versioning targeted tests passed: **86 passed**. Ruff passed for the touched source/test modules; strict MyPy passed for `dba/versioning.py`; `git diff --check` passed. The official Secret Scanner passed for Git-index content; a supplemental current-worktree scan of the three reviewed source/test files found 0 findings. This evidence does not cover unrelated worktree files.

No database, Docker, Credential Store, or real Inventory asset was accessed. No full test suite was run. The task remains `IN_PROGRESS`; this records only the first approved security fix, not overall Inventory task completion. No other Inventory policy or path-handling issue was changed.

## 37. INVENTORY-CONNECTION-001 lightweight Inventory security policy — 2026-10-31

At evidence capture this implementation slice was `IN_PROGRESS`; the Backlog remains the sole status source. Package version remains `0.9.0`. The later formal conditional closure is recorded in §38.

Directory-mode Inventory discovery now uses non-following traversal, prunes symbolic-link directories, and skips symbolic-link `.yaml`/`.yml` files with a concise warning. Explicit single-file loading retains its direct-read path. Deterministic traversal tests verified that linked targets were not passed to the YAML loader and that the explicit-file route remains available. The native Windows symlink test was skipped because the process token returned the documented privilege limitation (`WinError 1314`); this is an environment limitation, not a product pass for native symlink creation.

For connection-oriented CLI commands, `enabled: false` is checked immediately after Inventory lookup and before Resolver construction or any `get_credential` call. Fake Resolver and Fake Driver tests cover `test-connection`, `diagnose`, `collect`, permission-script generation, `check`, and `status`; each is rejected with `InstanceDisabled` and performs zero credential or driver calls. `list` and `show` continue to expose the disabled asset's basic state without resolving credentials. Existing top-level password/secret/token rejection and nested/unknown connection-option rejection are covered without changing the legal Inventory field set.

Evidence (`ISOLATED_OFFLINE_TEST`): focused new policy regressions **14 passed, 1 skipped**; Inventory and connection/credential suites **99 passed, 1 skipped**; Windows-local full pytest **1231 passed, 3 skipped, 0 failed**. The three full-suite skips were: native symbolic-link creation unavailable to this process token; opt-in real local system tests not enabled; POSIX permission-bit test not applicable on Windows. Ruff passed on the four changed Python files; strict MyPy passed for `dba/inventory.py` and `dba/cli.py`; `dba validate` passed against a temporary synthetic Inventory (1 synthetic asset, 122 SQL scripts); `git diff --check` passed with existing LF-to-CRLF advisories. The official Secret Scanner passed for Git-index content. A supplemental scan of the exact eight changed source, test, and planning files reported 0 findings; unrelated worktree files and real Inventory were outside that supplemental scope.

No real Inventory values, Credential Store, database, or Docker were accessed. No database permissions, aliases, versions, or product behavior outside this slice were changed. Broader connection-precedence and local asset-preservation review remains open. Native Windows symbolic-link behavior could not be exercised under this process token. No commit or push was performed. At this evidence checkpoint the implementation was awaiting user review; formal conditional closure is recorded in §38.

## 38. INVENTORY-CONNECTION-001 formal conditional closure — 2026-10-31

The user formally approved conditional closure. The canonical Backlog status is now `DONE`. This approval covers the first-phase `version_family` error-output fix and the approved lightweight policy scope in §37; it does not claim that the broader connection-precedence or local asset-preservation review has been completed. At this 2026-10-31 checkpoint, `PERMISSION-PREFLIGHT-001` was still `BACKLOG`; the task was separately approved and started on 2026-11-01, as recorded in §39.

The approval relies on the evidence recorded in §37; no tests were rerun for this documentation-only update. Recorded results: Inventory/connection targeted pytest **99 passed, 1 skipped**; Windows full pytest **1231 passed, 3 skipped, 0 failed**; Ruff, strict MyPy for the two changed source files, synthetic-Inventory `dba validate`, `git diff --check`, indexed Secret Scanner, and the eight-file supplemental worktree scan passed. The native Windows symlink integration test remains unverified because this process token lacked symlink creation privilege (`WinError 1314`); the deterministic simulated-link traversal test passed. Other full-suite skips were the opt-in real local system tests (not enabled) and POSIX permission-bit validation (not applicable on Windows).

No real Inventory, Credential Store, database, or Docker was accessed. No source, tests, inventory values, aliases, credentials, or database permissions were changed in this closeout. No commit or push occurred. This is conditional task closure, not a claim that native symlink E2E or the broader Inventory task goal is fully verified.

## 39. PERMISSION-PREFLIGHT-001 — unified deployment permission guide and runtime simplification — 2026-11-01

At the implementation evidence checkpoint, the approved scope was complete and the canonical Backlog status was `IN_PROGRESS`. The user subsequently approved conditional closure on 2026-11-01; Backlog now records `DONE`. Package version remains `0.9.0`. The sole substantive permission guide is [`docs/DATABASE_PERMISSIONS.md`](../DATABASE_PERMISSIONS.md), linked from README. It documents reviewed read-only grant requirements for SQL Server, Oracle, MySQL, and PostgreSQL, with version-specific syntax where required, merged duplicate grants, `dba_monitor` examples, optional evidence notes, and explicit cautions against broad administrative roles. SQL statements are grounded in the current Registry/collector sources; the guide distinguishes required connection/diagnostic reads from optional evidence and configuration prerequisites.

Runtime Permission Registry, per-feature grant/readiness calculations, missing-grant results, generated GRANT SQL, and the `permissions` CLI command are removed. On database access denial, the runtime preserves sanitized vendor error evidence and points to the guide; it does not infer an unobserved missing grant or execute GRANT/REVOKE. Connection/version detection, reviewed read-only SQL enforcement, bounded collectors, and narrowly scoped dangerous-account/write-capability checks remain. The latter checks classify unsafe monitoring identities and are not feature-permission readiness.

Regression evidence (`ISOLATED_OFFLINE_TEST`): focused four-engine permission/adapter/preflight/diagnostic/report/plan suites **422 passed** after fixes. Final Windows-local offline full pytest: **1154 passed, 3 skipped, 0 failed**. Skip reasons: POSIX permission bits are unavailable on Windows; Windows symlink creation was unavailable to this process token; opt-in real local system tests were not enabled. No database E2E was attempted. Ruff passed on `dba` and `tests`; strict MyPy passed for 75 source files; `dba validate` passed against the example Inventory (11 assets, 118 SQL scripts); `git diff --check` passed with the worktree's existing LF-to-CRLF advisory notices. Secret Scanner passed for Git-index paths/content only; this scan does not cover all untracked or unstaged working-tree files. No expanded worktree scan is claimed.

The first full pytest attempt used the sandbox-managed system Temp location and encountered Windows access-denied errors along with stale tests after the approved API/CLI simplification. Tests were rerun with `TEMP`/`TMP` directed to the ignored project `.venv/test-tmp`; after aligning obsolete test calls and future SQL Server 2025 unverified routes with the current fail-closed contract, the final complete suite passed. No failing test was skipped or assertion weakened to obtain the result; the three existing platform/opt-in skips above remain.

Authorization text was statically reviewed against SQL Registry and version profiles. It has not been executed or independently accepted against every supported vendor release. Cross-version permission behavior and all live permission-denial scenarios remain unverified. No database, Docker, real Inventory, Credential Store, or credentials were accessed; no grants were changed. No commit or push occurred. Roadmap order is unchanged; `SQL-REGISTRY-SAFETY-001` remains `BACKLOG` and has not started pending separate approval.

### Formal conditional closure — 2026-11-01

The user approved conditional closure. The canonical Backlog status is `DONE`. This closeout only synchronized documentation and ran `git diff --check`; the recorded test and quality evidence above was not rerun. Authorization SQL remains statically checked against current source and version routing only, not executed against all supported database versions. No production release or blanket cross-version permission verification is implied.
## 40. SQL-REGISTRY-SAFETY-001 — reviewed SQL provenance and bounded execution — 2026-11-01

Implementation is in progress pending user acceptance; Backlog remains the canonical status source and records `IN_PROGRESS`. The Registry now validates bounded UTF-8 SQL and YAML source sizes, uses duplicate-key-safe metadata parsing, restricts timeout to 1–60 seconds, rows to 1–10,000, and decoded result payload to at most 16 MiB. Metadata includes an optional `max_result_bytes` with that default ceiling. Runtime authorization rereads the registered SQL and metadata, verifies the digest and parsed script still match the issued capability, and reruns the read-only static check. Issued script capabilities are weakly held and released when callers drop them, avoiding unbounded retention from repeated authorization checks.

The SQL static check now rejects a second SQL statement after a terminator while allowing semicolons in quoted literals/identifiers, supported PostgreSQL dollar quotes, Oracle alternative quoting, and trailing comments. SQL Server, MySQL, PostgreSQL, and Oracle adapters use the shared bounded fetch helper, record returned payload bytes and the configured byte ceiling in internal audit events, and retain cursor cleanup in their existing `finally` paths. The byte ceiling measures decoded cell payload returned to the Toolkit; it cannot prevent a driver from materializing a single large cell internally before the client-side check. This is a bounded-output control, not a wire-size or server-work guarantee. Static review remains an additional safeguard and does not replace least-privilege database accounts or the database's own access controls.

`ISOLATED_OFFLINE_TEST` evidence: `tests/test_toolkit.py` plus SQL Server, MySQL, PostgreSQL, Oracle, versioning, and Oracle Top SQL regression suites: **371 passed**. Ruff passed on the six changed source modules and six related test files. Strict MyPy passed on the six changed source modules. `dba validate` passed for the selected local Inventory: **4 assets, 118 SQL scripts**. No database or Docker was contacted. `git diff --check` is recorded after this documentation update. The initial Ruff pass found only import ordering in `tests/test_toolkit.py`; that import block was sorted and the final Ruff run passed. No assertions were weakened and no tests were skipped for this work.

The confirmed gaps addressed were the absence of a general one-statement gate (allowing multiple read-only statements in one reviewed script), missing universal upper bounds for Registry timeout/row/returned-byte budgets, and strong retention of every issued script capability. Remaining boundaries: the decoded-byte cap is applied after driver fetch/materialization; no claim is made about maximum server-side work or transport bytes. No new SQL or database permission was added, and the DATABASE_PERMISSIONS guide remains unchanged.

### Final acceptance verification — 2026-11-01

The user requested a current-source full-suite check. The first Windows run reported **1159 passed, 3 skipped, 5 failed**. One failure was a test writing under the sandbox-managed Windows Temp location (`PermissionError`); four assertions still expected the previous bulk `fetchmany(101/301)` call size. The latter covered Active SQL result ranking and the exact-300 boundary, Memory Grant waiting/granted rows, and SQL Server Top SQL. The shared fetcher intentionally requests one row per pull so it can apply the decoded-byte budget before retaining each subsequent row. Those four call-shape assertions were updated to require one-row pulls; the result counts, truncation/completeness, identity, ranking, and data assertions were retained.

The complete suite was rerun with `TEMP` and `TMP` set to `.venv/test-tmp`: **1164 passed, 3 skipped, 0 failed**. The three skips are the opt-in real local system test (not enabled), POSIX permission-bit validation (not applicable on Windows), and native Windows symlink creation unavailable to this process token. This is offline evidence; no database E2E was attempted. Ruff passed on the six Registry/security/adapter source modules and nine related test files; strict MyPy passed on the six source modules; `dba validate` passed (4 configured assets, 118 SQL scripts); and `git diff --check` passed. The validation process was Win32, ran from the project directory and used the project `.venv`; no database, Docker, Credential Store or production asset was accessed. The first-run TEMP failure did not reproduce with the project-local temp directory.

The four database adapters remain on reviewed Registry SQL, execute the same reviewed script text whose source and metadata digest were revalidated immediately before execution, and use the bounded fetch path. Static checks prevent multiple statements and reject known modifying tokens; they supplement the reviewed-script boundary and database-side least privilege rather than prove arbitrary SQL semantics. The runtime result rows are capped by row and decoded-payload budgets; a driver can still materialize one oversized cell before Toolkit checks it. No actual business-data or schema modification risk was observed in the current-source review or test run. Task state remains `IN_PROGRESS` pending user acceptance; no following Backlog task started and no commit/push occurred.

## V091-P5-WORKBENCH-001 — approved Slow Diagnose HTML integration — 2026-11-02

The user approved integrating `docs/templates/slow_diagnose_report_template.html` as the sole visual and interaction reference. Hallmark audited the approved template before implementation and the generated synthetic page afterward. The accepted deep navy incident banner, red/green status system, KPI cards, root assessment, blocking chain, manual reference area, collapsible evidence, searchable session appendix, copy, expand/collapse, print/PDF and responsive structure are retained. The approved source file is design input only; the packaged `dba/reporting/templates/slow_report.html` is a dynamic, self-contained runtime template. No demo instance, fixed session, sample timestamp or canned incident evidence is supplied by the renderer.

The shared `ReportModel`, `ReportPresenter`, `HumanReportPolicy`, and `HtmlReportRenderer` remain the reporting path. Slow rows get a red label only when their native session identity is in the verified blocker graph, green only when the relevant blocking evidence is complete and confirms no relation, and amber when collection, truncation, or identity leaves membership unknown. MySQL PROCESSLIST_ID and THREAD_ID, PostgreSQL PID, SQL Server session IDs, and Oracle INST_ID/SID/SERIAL# remain distinct. Current SQL and recent SQL stay separate. Reference commands are rendered as escaped text only; no execution route was added. Collectors and SQL Registry were not changed.

`ISOLATED_OFFLINE_TEST`: targeted HTML/report-presentation tests passed **29/29**; current full pytest passed **1175 passed, 3 skipped, 0 failed**. Ruff passed on the changed report and test files; strict MyPy passed for 75 `dba` source files; `dba validate` passed (4 configured assets, 118 SQL scripts). `git diff --check` was run after the evidence update. Generated HTML passed content/escaping, absence-of-demo-data, self-contained asset, responsive-CSS, action-text-only, and state-contract checks. A generated page was visually reviewed in Chrome at 1280px and compact 500px; semantic text/token color pairs meet WCAG AA contrast. Browser emulation at 320–414px was unavailable; the source breakpoints and narrow layout were inspected, but those exact widths are not claimed visually verified.

`WINDOWS_LOCAL_REAL_E2E`: **NOT EXECUTED for the integrated Renderer**. The selected lab assets were confirmed as enabled test assets, but Credential Session status was `LOCKED`; the managed execution context did not provide a completed authorized connection check. No database failure is inferred and the connection attempt yielded no valid E2E result. Existing four-database Slow Diagnose acceptance evidence remains historical evidence for its original code revision and does not verify this new HTML renderer. No simulator workload was started and no database, simulator object, Inventory, Credential Store, or permission was changed.

Remaining acceptance items: current-HEAD JSON/HTML parity from four real lab collectors; real four-database Slow report rendering under the authorized Toolkit monitor accounts; browser visual inspection below 500px; automated browser interaction checks for search/copy/expand/print; and any cases not represented by the current deterministic fixtures. Backlog status is `IN_PROGRESS`; the user approved the accumulated development checkpoint commit and push on 2026-11-02. No next task has started. Package version remains `0.9.0`.

## OFFLINE-RUNTIME-001 — Windows portable runtime and independent driver management intake (2026-11-02)

The user authorized implementation of a Windows x64, fully offline end-user ZIP with explicitly replaceable database drivers, protected user data, setup guidance, and manual Windows build workflow. This work is tracked under the existing OFFLINE-RUNTIME-001; Roadmap task order and package version 0.9.0 are unchanged. Initial source review found an existing local-only venv bootstrap and runtime manifest, dynamic `importlib` loading for all four relational drivers, no staged wheelhouse and no portable build workflow. An isolated offline probe copied the installed pure-Python PyMySQL module into a temporary external directory and verified it loads from that external path under Python `-S`. This is a module-path proof only, not portable-runtime, binary-driver, package-install, or database E2E evidence.

### Implementation checkpoint — 2026-11-02

The approved implementation adds an explicit local driver manager and CLI, routes all four database adapters through its selected package loader, and adds a CPython 3.13 Windows x64 portable build, verification, packaging, upgrade, driver bundle, setup guide, hash-pinned locks, and manual workflow. The Backlog remains `IN_PROGRESS`; package version remains `0.9.0`.

`ISOLATED_OFFLINE_TEST`: `tests/test_driver_manager.py` plus `tests/test_sqlserver.py` passed **102 tests**. After aligning the legacy SQL Server lazy-import test with the new shared loader, the Windows-local full offline pytest passed **1186 passed, 3 skipped, 0 failed**. Ruff passed for `dba`, `tests`, `app`, and the two portable Python utilities; strict MyPy passed for **76 source files**; `dba validate` passed against the example Inventory (**11 assets, 118 SQL scripts, 0 warnings**); the four PowerShell deployment scripts parsed successfully; and `git diff --check` passed. No database, Docker, real Inventory, Credential Store, or credential was accessed.

Portable artifact construction was attempted with the local CPython 3.13.17 embeddable runtime and the prepared Windows x64 wheelhouse. The official-runtime SHA check and offline core dependency installation passed, but the build safely stopped while creating the MySQL driver bundle: the PyMySQL wheel metadata reports `1.1.3` while its module reports `__version__ = 2.2.8`. The downloaded wheel SHA256 matches the [official PyPI artifact record](https://pypi.org/project/PyMySQL/1.1.3/), so this mismatch is in the published package contents, not a local wheel alteration. The package builder rejected the mismatch; no check was weakened. This matches the separately tracked `MYSQL-DRIVER-PROVENANCE-001` issue. Therefore a complete ZIP, package smoke test, and upgrade/rollback test are **not verified**. The first attempt also hit the restricted system TEMP directory; retrying with a project-local TEMP passed that stage and reached the driver provenance check.

`WINDOWS_LOCAL_REAL_E2E`: **NOT EXECUTED**; this packaging task does not require database access. Four-database diagnostic E2E evidence is unchanged. Historical review ZIPs, patch files, and Top SQL JSON outputs remain local-only and are excluded from the source commit. The portable work is a development checkpoint, not a completed offline deployment acceptance or release claim.

## OFFLINE-RUNTIME-001 — final Windows portable package evidence (2026-11-02)

The PyMySQL mismatch was reproduced with the exact wheel in a new CPython 3.13.17 x64 runtime and an isolated target. The wheel SHA256 is `8164ba62c552f6105f3b11753352d0f16b90d1703ba67d81923d5a8a5d1c5289`; its METADATA and `importlib.metadata.version("PyMySQL")` are `1.1.3`. Import resolves to that wheel's `pymysql` module, whose `VERSION`/`VERSION_STRING` identify release `1.1.3`, while `__version__` and `version_info` expose the documented mysqlclient-compatibility identity `2.2.8`. `packages_distributions()` maps `pymysql` to `PyMySQL`. The same dual identity appears in the project environment, so this was not a local module collision. The [official PyPI 1.1.3 release record](https://pypi.org/project/PyMySQL/1.1.3/) carries the matching wheel hash. The builder had compared the compatibility alias directly with the distribution release and rejected a valid wheel. The fix now validates the release fields against distribution metadata and separately validates the compatibility alias; it does not disable version checks.

Implementation files: `dba/driver_versions.py` (new shared release-identity validator); `dba/driver_manager.py`; `deployment/windows/write_driver_bundle.py`; `deployment/build_portable.ps1`; `deployment/windows/PORTABLE_README.md`; and `tests/test_driver_manager.py`. The Oracle driver range was represented as separate safe manifest labels so the bundle validator accepts and retains both compatibility notes. The build includes the portable verifier/upgrader and README markers for user data directories.

The final CPython 3.13.17 Windows x64 package is `dist/portable-final-20261102-r5/DBAToolkit-0.9.0-Windows-x64-Portable.zip`, **79,417,598 bytes**, SHA256 `13fdf95e0b054b6bb9165d552736d4fb3d27c30a7232127b05cb8097e4ac020d`; the adjacent `.sha256` sidecar matched. This artifact is a local build output, not committed or pushed. Its bundled driver check reported PyMySQL 1.1.3, psycopg 3.3.6, oracledb 3.4.2, and pyodbc 5.3.0 as managed and `READY`; the host's ODBC Driver 17 was selected. This is client package loading only, not database-version compatibility or database E2E. The package includes the full Python runtime, SQL Registry, examples, setup docs and four driver bundles. SQL Server's Microsoft ODBC Driver remains separately installed by the user; Oracle defaults to Thin mode, with Thick/Instant Client guidance documented. The README advises keeping the extracted folder path reasonably short because deep paths can exceed Windows native-module path limits.

`WINDOWS_LOCAL_REAL_E2E` (portable application smoke only; no database connection): the final r5 ZIP was extracted to a short path. `verify_portable.ps1` passed bundled runtime `--version`, `validate` (118 scripts, no warnings), and four-driver checks. The no-argument launcher path (the double-click entry point) displayed CLI help and exited successfully with EOF supplied to its final pause; `启动.bat --version`, sample Inventory `list --json` (four disabled synthetic demo assets), bundled `validate --json`, and `driver check --json` also succeeded with `PATH` restricted to Windows `System32`; `where.exe python` found no Python on that PATH, and launched commands used only the ZIP's `runtime/python.exe`. A synthetic SlowReport fixture generated a **38,013-byte** self-contained HTML report from this extracted runtime; it has inline CSS/JS and no external references. No internet-dependent operation was invoked. Build dependency installation used only the local wheelhouse with `--no-index`.

Driver lifecycle tests on the extracted package passed for all four drivers. For each database, a compatible synthetic local ZIP was installed, the newly selected driver loaded as `READY`, an intentionally inconsistent version bundle was rejected without changing active state, rollback restored the baseline version, and the other three driver states remained unchanged. Baselines were PyMySQL 1.1.3, psycopg 3.3.6, oracledb 3.4.2, and pyodbc 5.3.0. No real driver ZIP or database credentials were used.

The final r5 portable upgrade test used a short disposable installation root and synthetic files only. The upgrade replaced application/runtime launch components while preserving the hashes of six synthetic user files: two config files, a SQLite file containing only synthetic ciphertext marker data, two report files, and one log file. It also preserved all **5,331** files under `drivers/` and `driver-packages/`; a program backup was retained. An earlier staging attempt used an artificially deep `dist` path and failed driver imports because nested Windows paths exceeded the practical legacy path limit; it stopped before replacing the installation. The short-root retry passed. Avoid deeply nested install paths on Windows.

`ISOLATED_OFFLINE_TEST`: `tests/test_driver_manager.py` passed **14 tests**; the current Windows-local full pytest passed **1189 passed, 3 skipped, 0 failed** in 53.14 seconds. Skip reasons: POSIX permission-bit validation is unavailable on Windows; native symlink creation was denied to the process token; the real local system test is opt-in and was not enabled. Ruff passed for `dba`, `tests`, `app`, and `deployment`; strict MyPy passed for **77** `dba` source files; `dba validate` passed against the synthetic example Inventory (4 assets, 118 SQL scripts, zero warnings); PowerShell parser checks passed for all seven deployment PowerShell scripts; `git diff --check` passed. The project Secret Scanner passed for Git-index paths/content. A supplemental worktree scan passed for these nine changed task files: driver manager/version helper, portable build script, driver setup README, bundle writer, driver-manager tests, and Backlog/Acceptance/Progress. Neither scan covered unrelated untracked review archives or diagnostic JSON. No scanner allowlist was changed.

The host still has system Python installed. The PATH-restricted run proves the portable launch path did not resolve Python through PATH, but a genuinely Python-absent Windows machine/Sandbox was unavailable; that strict condition remains **NOT VERIFIED**. The host network was not forcibly disconnected; the tested build/runtime paths did not invoke network access, and build pip resolution was explicitly `--no-index`. `WINDOWS_LOCAL_REAL_E2E`: no database diagnostic E2E was run because this task did not require one. No database, Docker, Credential Store, real Inventory or real credentials were accessed or modified. No source artifacts were committed or pushed; pre-existing untracked review ZIPs and diagnostic JSON files were left untouched and are not part of the portable ZIP.

Backlog status is `E2E_PENDING`, not `VERIFIED` or `DONE`, because the strict no-system-Python acceptance condition is still unverified. Package version remains `0.9.0`; Roadmap order and other task states are unchanged.

## PORTABLE-UPDATE-001 — Full/Update packages and Chinese manuals (2026-11-02)

The approved release documentation is present in both Full and Update archives, the standalone `使用说明.md` asset, and the Windows Release workflow asset list. The five required UTF-8 manuals are: `使用说明.md`, `docs/用户操作手册.md`, `docs/DRIVER_SETUP.md`, `docs/UPDATE_GUIDE.md`, and `docs/故障排查.md`. The package verifier checks archive contents, manual presence/Chinese text, exact release checksums, and rejects bytecode caches. Local links and representative commands were checked against the bundled CLI help. The CLI's no-argument launcher, `--version`, help, sample Inventory listing, packaged validation, four driver checks, and a synthetic self-contained HTML report were exercised from the extracted Full package.

Current candidate artifacts in `dist/portable-release-20261102-r3/`:

| Artifact | Size | SHA256 |
|---|---:|---|
| `DBAToolkit-0.9.0-Windows-x64-Full.zip` | 99,929,060 bytes | `7fcc6c6027b9dffeb16ec3c636017345425394172101853aa954dae549217c74` |
| `DBAToolkit-0.9.0-Windows-x64-Update.zip` | 45,426,426 bytes | `e6c7bc9fc0c972d94ae93fc09e6e02fd6313db24cd158aacfd2fb92d53c97928` |
| `使用说明.md` | 2,929 bytes | `0be985858e1cbb4319dfce41a4b963ea1cd1e27cba7d85d0ba00f2d75d74bec9` |

`WINDOWS_LOCAL_REAL_E2E` (package-only smoke, no database): `verify_release.ps1` validated Full, Update, standalone manual, and SHA256SUMS; `verify_portable.ps1` used only the bundled CPython 3.13 runtime and reported 118 Registry scripts valid and all four Python drivers READY. With PATH restricted to Windows `System32`, `where.exe python` found none; the launcher, CLI version/help, and disabled example Inventory listing worked. This is PATH isolation only: the host has Python installed, so a genuinely Python-absent Windows host was not tested. A synthetic report rendered to 30,198 bytes with zero external asset references. No network was forcibly disconnected; build dependency resolution used the local wheelhouse with `--no-index`, and the tested runtime path made no network-dependent call. No GitHub Release/tag was created or published.

`ISOLATED_OFFLINE_TEST`: `tests/test_portable_update.py` passed **14 tests**. Current full Windows-local pytest passed **1203 passed, 3 skipped, 0 failed**. Ruff passed for the repository; strict MyPy passed for 79 source files; `dba validate` against the example Inventory passed (11 assets, 118 SQL scripts); all 15 deployment PowerShell scripts parsed; official Secret Scanner passed for Git-index paths/content; an additional worktree scan of the named portable source, test, and documentation files reported no findings. `git diff --check` passed with Git's existing LF-to-CRLF advisories. The three pytest skips remain the Windows-inapplicable POSIX permission check, native symlink creation unavailable to the current process token, and opt-in system test not enabled.

No database, Docker, real Inventory, Credential Store, `local_config.py`, or credential was accessed. Historical `dist` candidates were not deleted. The package's portable driver installation/rollback and synthetic user-data preservation evidence remains in the preceding OFFLINE-RUNTIME-001 §43 record; current r3 ZIP checks verify the current documentation and archive contents. Package version remains `0.9.0`. Backlog `PORTABLE-UPDATE-001` is `E2E_PENDING`; OFFLINE-RUNTIME-001 remains `E2E_PENDING`. Roadmap order is unchanged.

## 45. OFFLINE-RUNTIME-001 / PORTABLE-UPDATE-001 — final portable acceptance (2026-11-02)

This acceptance rechecked the requested r3 artifacts and, after finding an Update preflight defect, rebuilt a corrected r4 candidate. The r3 files remain untouched. The final candidate is r4; package version remains `0.9.0`. No database, Docker, real Inventory, Credential Store, or credential was accessed.

### Environment and artifact identity

The Windows host reports build `10.0.26200.9711`, PowerShell `7.6.5`, and a 64-bit process. Windows Sandbox was not available to this process; no usable Hyper-V/VirtualBox/VMware VM command was found. The read-only DISM feature query required elevation and was not elevated. The host has Miniconda Python installed. A PATH restricted to Windows `System32` was used for package smoke checks, but this is not a genuinely Python-absent environment.

| Artifact | Bytes | SHA256 | Result |
|---|---:|---|---|
| r3 Full ZIP (tested) | 99,929,060 | `7fcc6c6027b9dffeb16ec3c636017345425394172101853aa954dae549217c74` | PASS package structure and bundled-runtime smoke |
| r3 Update ZIP (tested) | 45,426,426 | `e6c7bc9fc0c972d94ae93fc09e6e02fd6313db24cd158aacfd2fb92d53c97928` | FAIL before replacement; staging validation wrongly depended on Inventory absent from Update payload |
| r4 Full ZIP (corrected candidate) | 99,926,205 | `afef502bfd915254b9d0ff176a8e2c908766b0a633b964aeab95fd1f546f4894` | PASS release verifier and package smoke |
| r4 Update ZIP (corrected candidate) | 45,425,278 | `792e16c0d0246016f345e6b7190393e1f8ca727dbd2dbe920463180777722524` | PASS release verifier and disposable install upgrade |
| r4 standalone `使用说明.md` | 2,929 | `0be985858e1cbb4319dfce41a4b963ea1cd1e27cba7d85d0ba00f2d75d74bec9` | PASS included in SHA256SUMS |

Both r4 manifests identify Full/Update `0.9.0`, build `manual-20261102-r4`, minimum supported version `0.9.0`, no maximum, CPython `3.13`, x64, and schema version 1. r2 Full (`0.9.0`, build `manual-20261102-r2`) was used only as a disposable same-version/different-build updater baseline. This does not verify a formal cross-version upgrade. The release verifier passed for r4 Full, Update, manuals, and checksums.

### Acceptance results

| Check | Result | Evidence / boundary |
|---|---|---|
| Truly system-Python-absent Windows | NOT_EXECUTED | No clean Sandbox/VM was available; host Python remains installed. System32-only PATH is not equivalent. |
| Fully disconnected network | NOT_EXECUTED | Host networking was left unchanged. Package smoke made no network-dependent call, but physical/network isolation was not proven. |
| r4 Full bundled runtime and launch path | PASS, host-only | `verify_portable.ps1`, no-argument `启动.bat` path, `dba.bat --version`, `driver check`, sample Inventory list/validate passed with PATH restricted to System32; 118 SQL scripts validated. Not a clean-machine acceptance. |
| `doctor` command | NOT_EXECUTED | Not run to avoid any possible access to the real user Credential Session. |
| Synthetic Slow HTML report | PASS | r4 bundled runtime rendered a synthetic report; on-disk file was 30,509 bytes with inline assets and no external HTTP(S) asset references. |
| Four packaged Python drivers | PASS, import/check only | MySQL, PostgreSQL, Oracle, and SQL Server driver checks were READY. This is not database connectivity evidence; SQL Server still requires the user-installed Microsoft ODBC driver. |
| Independent driver replacement/rollback | PASS, synthetic | On a clean r4 extraction, a synthetic MySQL package loaded READY, rollback returned the active state to the bundled baseline, and PostgreSQL/Oracle/SQL Server status/version did not change. No database was contacted. |
| r3 Update preflight | FAIL, diagnosed | `portable_entry.py` changes CWD to the staged payload; Update intentionally omits user `config/`, but preflight ran `validate` without an explicit Inventory. It therefore failed before program replacement. |
| r4 Update same-version build transition | PASS, internal only | Disposable r2 Full upgraded to r4 Update. Staged validation now uses a temporary empty synthetic Inventory outside the payload; no install Inventory is copied or read. Program backup was created. |
| Same-build update protection | PASS | Reapplying r4 to its installed r4 build was rejected as already installed; program and synthetic user-file hashes stayed unchanged. |
| Synthetic user data and custom driver preservation | PASS | Eight files (Inventory, site config, synthetic SQLite ciphertext-marker DB, HTML, JSON snapshot, custom MySQL driver state/package/metadata) had identical SHA256 before and after r4 update. |
| Manual rollback | PASS | Rollback restored r2 build and the CLI/Registry remained usable; synthetic user data and custom MySQL driver hashes were unchanged. |
| File-locked replacement recovery | PASS, disposable | An exclusive handle on the old entry point forced failure after runtime movement; the update retained a backup/quarantine, restored r2, and program/user-file hashes were unchanged. |
| Corrupt ZIP / missing manifest | PASS, actual r4-derived copies | Truncated ZIP and repacked copy without `update-manifest.json` were rejected; program and synthetic user hashes were unchanged. |
| Payload SHA mismatch | PASS, actual r4-derived copy | A valid repacked ZIP with one payload byte changed but the original file manifest was rejected before replacement; hashes stayed unchanged. The external SHA256SUMS comparison remains an operator preflight, as documented; it is not a publisher signature. |
| Unsupported version / required file missing / startup check failure | PASS, Windows PowerShell regression | Covered by `tests/test_portable_update.py` against disposable synthetic update packages; no test was skipped or weakened. |
| Chinese manuals | PASS, archive validation | Both r4 packages and standalone quick start passed release checks for required UTF-8 Chinese manuals and their packaging. The release verifier checks required files and representative package metadata. |
| Doctor, real credentials, real DB, Docker | NOT_EXECUTED | Explicitly excluded from this acceptance. |

The r4 Update correction is in `deployment/windows/update-tools/apply-update.ps1`: staged Registry validation receives an explicit temporary `databases: []` Inventory in the staging root and deletes it after validation. It never copies the user's Inventory into staging. `tests/test_portable_update.py` now enforces that the updater supplies this disposable Inventory. The r3 archive failed the first real-package attempt as described; r4 was rebuilt and its actual Update path passed.

## 46. Windows Actions pytest temporary-directory failure (2026-11-03)

The Windows package workflow's pytest failure was reproduced locally with the same `pytest.ini` behavior: `pyproject.toml` set `--basetemp=.tmp/pytest`, but a clean checkout has no `.tmp` parent. A test requesting `tmp_path` then failed while pytest attempted to create the nested base directory (`FileNotFoundError`, Windows `WinError 3`). A trivial test without `tmp_path` did not trigger the failure, matching the fixture-dependent CI symptom. `tests/conftest.py` did not set `TEMP`, `TMP`, or `basetemp`; the repository-relative path came from `pyproject.toml`.

The fixed configuration removes the repository-relative basetemp. The Windows Actions test step validates `RUNNER_TEMP`, creates dedicated pytest and process-temp directories beneath it, confirms both exist, sets `TEMP` and `TMP` in the PowerShell process before pytest (so child processes inherit them), and passes the prepared pytest directory via `--basetemp`.

Local verification: a minimal clean-checkout fixture reproduced the prior failure (`tmp_path` setup raised `FileNotFoundError [WinError 3]` when `.tmp` was absent); the same repro without `tmp_path` passed. After the fix, the new CI-contract regression and repository safety tests passed (**18 passed**), the full Windows pytest suite passed (**1204 passed, 3 skipped, 0 failed**), Ruff passed, strict MyPy passed for 77 source files, and the workflow's PowerShell test block parsed successfully. These are local results, not a GitHub Actions run. Fix Commit `ac813ab8f0c4c6639cb9a881de514a3735ded318` was pushed to `origin/main`. The Actions run was not verifiable in this session: the GitHub API request returned EOF, so no Actions pass/fail is claimed.

### Automated and static checks

`ISOLATED_OFFLINE_TEST`: `tests/test_portable_update.py` — **14 passed**; Windows-local full pytest — **1203 passed, 3 skipped, 0 failed**. The skips were the POSIX permission-bit check (not applicable on Windows), native symlink creation unavailable to this process token, and opt-in system/real-database test not enabled. Ruff passed repository-wide; strict MyPy passed for 77 `dba` files; `dba validate --inventory examples/inventory` passed (11 assets, 118 SQL scripts, 0 warnings); all 15 deployment PowerShell scripts parsed; `git diff --check` passed (Git emitted existing LF-to-CRLF advisory notices).

Secret Scanner was **NOT_EXECUTED**: no project scanner script or scanner executable was available in this execution context. No scanner PASS is claimed. The real GitHub Release, tag, external checksum distribution, no-Python host, disconnected-network test, and formal `0.10.0` cross-version Update test remain unverified. No version, Roadmap order, or task status was changed; no commit, push, or release was performed.

## 47. BUG-WINDOWS-CI-FAILURES-001 — 198-failure root-cause repair (2026-11-03)

### Failed-run identity and classification

Input evidence was `github_actions_failed.log` from GitHub Actions commit `6ff0fba0f7b629b5fb347c6c5fdad515b618b471`, Windows Server 2025, CPython 3.13.17 x64, PowerShell 7 workflow, and Windows PowerShell 5.1 updater subprocesses. The run reported **198 failed, 1007 passed, 2 skipped**. The failed-node list and tracebacks classify exactly as follows:

| Root cause | Failed tests | Evidence and causal chain |
|---|---:|---|
| Registry/Fake Driver newline mismatch | 170 | Git clean checkout supplied CRLF SQL. `SqlScriptRegistry` intentionally reads exact UTF-8 bytes and preserved CRLF, while SQL Server/MySQL/PostgreSQL Fake Drivers used `Path.read_text()`, which normalized Windows newlines to LF. Exact-string dictionary lookup raised `KeyError`; adapter redaction converted that test-double exception into the observed sanitized QueryFailed/Preflight messages. The error detail contained SQL text only, not a password, connection string, or credential value. Production Preflight and Registry authorization were functioning and were not bypassed. |
| SQLite Credential Store Owner initialization | 21 | Initialization protected the DACL but did not set Owner. The hosted Runner token could create the directory/file with a default Owner other than the current user or SYSTEM, so the immediately following unchanged strict check rejected it at `owner_text.value not in {sid, "S-1-5-18"}`. |
| Portable Update hash cmdlet availability | 5 | Windows PowerShell 5.1 inherited the workflow process environment/module path and could not resolve `Get-FileHash`; failure occurred before payload replacement. SHA256 policy itself was correct and remains mandatory. |
| Missing IANA timezone data | 1 | Standard Windows Python had no `Asia/Shanghai` data and the editable `.[dev]` install did not install `tzdata`, although the portable CPython lock already pinned it. |
| Local Inventory test dependency | 1 | `test_doctor_uses_inventory_and_runtime_info_does_not_load_it` referenced ignored local `config/inventory.yaml`, which is intentionally absent from a clean checkout. |
| **Total** | **198** | Five independent environment/fixture defects; no evidence supported weakening database, credential, update, or Registry safety policy. |

### Repairs and preserved boundaries

- The three Fake Drivers build their SQL lookup maps from `read_bytes().decode("utf-8")`, matching the Registry's exact source text. A deterministic regression copies each engine Registry to a temporary CRLF tree and proves the formal Registry-issued script matches the Fake Driver key. No Adapter, Preflight, permission policy, Registry digest, reviewed SQL, bind contract, timeout, row bound, or cleanup behavior changed.
- Windows SQLite initialization SDDL now includes `O:<current-user-SID>` and applies `OWNER_SECURITY_INFORMATION` together with the existing protected DACL. The accepted Owner set remains exactly current user or SYSTEM; DACL trustees remain current user and SYSTEM. It does not make ACL validation optional or accept Administrators/Users.
- `update-bootstrap.ps1`, `update-tools/apply-update.ps1`, and `upgrade-portable.ps1` compute SHA256 with `System.Security.Cryptography.SHA256` and compare the full 64-hex digest. No integrity comparison was removed. `restore-update.ps1` has no hash calculation to replace. Direct synthetic transitions `0.9.0 -> 0.10.0`, `0.9.0 -> 0.11.0`, and `0.10.0 -> 0.11.0` run under both Windows PowerShell 5.1 and PowerShell 7; failure recovery, manual rollback, user files, and custom drivers remain covered.
- `tzdata>=2026.1,<2027` is now a base dependency and generic offline lock entry, aligned with the existing Windows CPython 3.13 portable pin `tzdata==2026.5`.
- The doctor/runtime test uses committed disabled example Inventory rather than ignored site-local Inventory. No real Inventory was read or committed.
- The Windows workflow logs the current-user SID and the pytest/process-temp Owner and DACL trustee SIDs on its next execution. It continues to use separate directories under `RUNNER_TEMP` and passes an explicit pytest basetemp.

### Windows-local ACL evidence

`ISOLATED_OFFLINE_TEST`: the current Windows process SID was `S-1-5-21-3088435879-1396255872-2259687785-1001`. The retained synthetic ACL fixture's `acl-vault` directory and `credentials.db` both had that exact Owner SID, protected DACLs, and exactly two non-inherited FullControl trustees: the current-user SID and SYSTEM (`S-1-5-18`). The pytest base directory had broader test-runner ACLs, demonstrating that the Store initialization itself established the stricter boundary. The failed GitHub log did not record the hosted Runner's actual user/Owner SID, so that historical value is not guessed; the workflow diagnostic will capture it on the next run.

### Automated and static evidence

All evidence below is `ISOLATED_OFFLINE_TEST`; no database or Docker endpoint was contacted.

- Required first-test checks were executed separately with `pytest -vv -x`: SQL Server `test_connect_credential_options_cleanup`, MySQL `test_adapter_preflight_credentials_timeout_registry_and_cleanup`, and PostgreSQL `test_adapter_preflight_credentials_timeout_and_close` each passed locally. Local SQL files were LF, so these runs establish the local/CI divergence; the new forced-CRLF regression establishes the identified clean-checkout cause.
- Database/Preflight focused group: **485 passed, 1 skipped**. Credential Store focused group: **44 passed, 1 skipped**. Portable Update final focused group: **18 passed**. Timezone, Inventory, dependency and forced-CRLF checks: **6 passed**.
- Final Windows-local full pytest: **1211 passed, 3 skipped, 0 failed** in 76.91 seconds. Skips are unchanged: POSIX permission-bit validation is inapplicable on Windows, native symlink creation is unavailable to this process token, and the real database system test is opt-in and was not enabled. No skip, xfail, ignored exception, relaxed assertion, or disabled security check was added.
- Ruff passed repository-wide. Strict MyPy passed for **77 source files**. `dba validate --inventory examples/inventory` passed with **11 instances, 118 reviewed SQL scripts, 0 warnings**. All **15** deployment PowerShell scripts parsed. `git diff --check` passed with existing LF-to-CRLF advisory messages only.
- The official Secret Scanner passed for Git-index paths/content. A supplemental named-file worktree scan passed for the 17 task files (workflow, SQLite ACL implementation, three updater scripts, dependency metadata/lock, seven test modules, and Backlog/Progress/Acceptance); unrelated untracked review archives, the supplied failure log, and diagnostic JSON files were not scanned or modified. No scanner rule or allowlist changed.

### Final targeted acceptance follow-up — 2026-11-04

`ISOLATED_OFFLINE_TEST`; only the Credential Store ACL, tzdata runtime, and Portable Update areas were rechecked. The full suite was not rerun.

- Credential Store ACL: `test_sqlite_private_acl_covers_database_directory_and_journal` passed. Windows `Get-Acl` evidence asserts Owner separately from DACL: the directory and database Owner is limited to the current user or SYSTEM; DACLs contain only Allow/FullControl entries for the current user and SYSTEM, and the directory/database DACLs are protected. The live rollback journal is checked separately for Owner and DACL principals/rights. Production validation remains unchanged and fail-closed.
- tzdata: `test_dependency_extras_and_lock_files_are_present` and the existing Asia/Shanghai timezone regression passed. The Full builder installs the hash-pinned Windows CPython lock with `--no-index --require-hashes` into `app/vendor`, the embedded runtime `._pth` path includes `..\app\vendor`, and the Full package step archives the complete package tree. Read-only inspection of the existing r5 Full ZIP confirmed `app/vendor/tzdata/zoneinfo/Asia/Shanghai`; its bundled CPython resolved that zone after `zoneinfo.reset_tzpath([])` using tzdata 2026.5 (`2026-10-19T07:30:00+08:00`). No package was rebuilt in this follow-up.
- Portable Update: the focused selection passed **29 tests**. Both Windows PowerShell 5.1 and PowerShell 7 passed all three version transitions, external Full-package SHA256 mismatch rejection, payload SHA256 mismatch rejection, startup-failure automatic restoration, and manual rollback. The transition/rollback checks retained user files and custom-driver state. Exact host versions: Windows PowerShell 5.1.26100.9711 and PowerShell 7.6.5.
- A supplementary runtime-lock/timezone invocation passed **2 tests** (the timezone regression was repeated). Targeted Ruff passed for the two changed test modules; `git diff --check` passed with only Git's existing LF-to-CRLF advisory messages. No skip/xfail, assertion relaxation, or security-check removal was introduced.

### Boundaries and remaining verification

`WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**; this task deliberately used Fake Drivers and synthetic credential/update files only. No real database, Docker, production asset, real Inventory, real Credential Store, credential, or `local_config.py` was accessed. Package version remains `0.9.0`; no tag or GitHub Release was created. No commit or push occurred.

The post-fix GitHub Actions run is **NOT_EXECUTED** because the user requires review before Commit and Push. Therefore `BUG-WINDOWS-CI-FAILURES-001` is `CODE_COMPLETE`, not `VERIFIED`. The next task is the user-approved commit/push followed by the Windows Actions rerun; after remote verification, resume the paused `PORTABLE-UPDATE-001` closeout rather than starting a new feature.

## 48. Phase 2 Top SQL mainline recovery and integration scope audit — 2026-11-04

### Baseline and authoritative task state

The checkout is on branch `main` at `1c0274af1fea439ce93fa6e8abbb2a7134e8fe5f`, matching the user-specified baseline. No tracked modifications or staged changes were present before this documentation update. The seven existing untracked review/archive/diagnostic artifacts were retained without reading or changing them. Package version remains `0.9.0`.

Backlog is authoritative. `V091-P2-TOPSQL-CONTRACT-001`, `V091-P2-TOPSQL-SQLSERVER-001`, `V091-P2-TOPSQL-POSTGRESQL-001`, `V091-P2-TOPSQL-MYSQL-001`, and `V091-P2-TOPSQL-ORACLE-001` are all `VERIFIED` within their respective recorded scopes. The four collectors do not imply every supported database version or metric has live E2E; the exact boundaries remain in Acceptance §§17, 19, 20, and 21. Thus SQL Server is not an unfinished Collector task and must not be reimplemented or repeated.

The previous Progress pointer to `BUG-WINDOWS-CI-FAILURES-001` was stale relative to its own prior acceptance (code complete; remote Actions rerun pending), and deployment work is frozen by current user direction. Other existing Backlog items such as `V091-P5-WORKBENCH-001` and `SQL-REGISTRY-SAFETY-001` retain their recorded statuses; this scope recovery did not close, reopen, or modify them.

### Current source reuse and actual gap

- `dba/cli.py` has a standalone `diagnose ... top-sql` route that resolves the versioned Top SQL profile and invokes the existing SQL Server, PostgreSQL, MySQL, or Oracle Collector. It produces a `TopSQLResult` for one selected metric and requested Top N.
- The existing `slow` route separately runs staged, bounded Slow/P0 collection and triage. It does not invoke a Top SQL Collector. Therefore the missing capability is orchestration into the comprehensive report, not another engine Collector, Adapter, or SQL Registry implementation.
- The shared Presenter already accepts `details.top_sql` and renders the result as a bounded Top SQL section. It displays the metric contract and native identity; current Top SQL item/presenter paths do not include captured SQL text. Existing Slow SQL details remain separately bounded/redacted.
- Existing roadmap sequencing requires explicit integration approval after all four engine collectors are verified. It also requires readable human CLI output and safe SQL summary/detail handling without expanding sensitive SQL collection by default.

### Proposed next task

`V091-P2-TOPSQL-INTEGRATION-001` is defined in Backlog as `BACKLOG`, awaiting user review of the integration scope. The proposal keeps Top SQL explicit opt-in; leaves default Slow collection and first triage timing unchanged; runs one selected native cumulative metric once through the existing reviewed route only after core Slow evidence is complete; preserves per-engine metric, source, identity, scope, completeness, and limitation semantics; and marks optional failures PARTIAL/INCONCLUSIVE without converting missing evidence to zero or suppressing the core diagnosis. It prohibits unsupported attribution of cache/digest/cursor rankings to current blockers, adds no SQL source/permission/configuration change, and keeps Top SQL output text-free. The human CLI should show a readable summary and safe detail state; SQL detail may use only bounded/redacted text already returned by Slow collectors and exactly matched to a Top SQL row by native identity. Similar SQL text or a hash alone is not an association; when the exact match is unavailable, report that state without another query.

### Evidence and limits for this review

This is a static documentation/source audit only. No tests, database, Docker, Inventory, credential provider, real credentials, or local lab configuration were accessed in this review. No Top SQL integration implementation or runtime verification is claimed; integration E2E is `NOT_EXECUTED`. Approval of the proposed scope is a prerequisite to changing product code. No product version, Git history, or deployment/CI file was changed.

## 49. V091-P2-TOPSQL-INTEGRATION-001 — opt-in implementation and offline acceptance — 2026-11-04

### Implementation

- Added `dba diagnose <database_id> slow --include-top-sql`; the flag defaults off and is rejected on other scenarios. With the flag enabled, the existing version/profile resolution and one engine-specific Top SQL Collector call happen after the complete Slow core capture and after Slow priority/triage have been computed. The result is attached to the same report details used by JSON and the shared ReportModel/HTML renderer. Console output renders the Top SQL section from that ReportModel.
- SQL Server, PostgreSQL, MySQL, and Oracle dispatch to their existing Collector classes and native default metrics. No Top SQL SQL source, Registry script, permission profile, or Collector implementation was changed. The standalone `top-sql` route retains its prior output shape.
- Top SQL is a separate report section. Its warning identifies the ranking as cumulative database-statistics evidence, not a current root cause. Adding it does not alter Slow priority candidates, triage, `incomplete`, or `success`.
- SQL text is attached only from Slow `active_requests`/`all_requests` rows when every required native statement identity field matches exactly, and, where a Top SQL plan identity exists, every plan identity field matches too. SQL Server correlation requires plan handle, query-plan hash, and plan generation; PostgreSQL requires query ID/database/user/top-level; MySQL requires digest/schema; Oracle requires SQL ID/child/instance and container when supplied. Duplicate matches, missing identity, identity mismatch, or truncated source text produce `UNMATCHED` with no SQL detail. Matched text is redacted and bounded by `HumanReportPolicy`.
- Unsupported profiles, denied access, empty/partial results, and Collector exceptions retain their existing public collection statuses. A core-incomplete report records `NOT_COLLECTED` and makes no Top SQL call. Add-on failures do not convert successful core Slow evidence into a failed diagnosis.

### Automated evidence

- `ISOLATED_OFFLINE_TEST`: **PASS**. The Top SQL integration plus four Collector regression modules passed **170 tests**. These cover all four existing Collector routes, default no-call, incomplete-core no-call, exact identity matches and mismatches (including database/query/plan generation), truncation, long SQL redaction/bounds, permission/unsupported/empty/partial/failure statuses, and ReportModel CLI/HTML consistency. The PostgreSQL Fake Driver CLI integration verifies the collector runs after Slow core evidence, once, and leaves candidate/triage results unchanged (excluding their independent snapshot timestamps).
- Slow and HTML regression selection passed **342 tests**. The full Windows-local pytest run passed **1240**, with **3 skipped** and no failures. No skip/xfail was added and no assertion or security check was relaxed.
- Ruff repository-wide: **PASS**. Strict MyPy (`mypy dba`, 78 source files): **PASS**. `dba validate --json`: **PASS**, 4 configured Inventory entries, 118 SQL scripts, 0 warnings. `git diff --check`: **PASS**, with Git's LF-to-CRLF advisory notices only.
- Simulated database-server E2E: **NOT_EXECUTED**. The CLI/Fake Driver integration is reported only as `ISOLATED_OFFLINE_TEST`, not as a database E2E. `WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**; no single `environment=test` Inventory target was selected for a real connection. The explicitly required `dba validate --json` loaded the configured Inventory metadata and emitted only its aggregate instance count and warnings; no credential values were read, and no asset was selected for connection. No Docker or database was started or accessed.

### Status and boundaries

Backlog remains the status authority and keeps `V091-P2-TOPSQL-INTEGRATION-001` at `IN_PROGRESS` pending the scoped simulator/real-database E2E decision. Complete native identities are absent from some current Slow evidence, so those rows remain explicitly unmatched; no new query was added to force a text association. Software version remains `0.9.0`. No commit, push, tag, or release was created. The seven pre-existing untracked files were retained unchanged.

## 50. V091-P2-TOPSQL-INTEGRATION-001 — scoped real E2E attempt and simulator safety review — 2026-11-04

### Host, targets, and credential-session gate

`WINDOWS_LOCAL_REAL_E2E` preflight confirmed a native Windows process (`Win32NT`, host `[Windows lab host]`, user SID recorded only in the local command output), PowerShell 7.6.5 x64, working directory `C:\path\to\DBAToolKit`, and the repository `.venv` Python 3.12.14 plus `.venv\Scripts\dba.exe`. Only the four user-named assets were inspected using read-only `dba show` metadata: `sqlserver2022` (SQL Server, `environment=test`, loopback:1433, configured family 2022), `mysql84` (MySQL, `environment=test`, loopback:3306, family 8.4), `pg16` (PostgreSQL, `environment=test`, loopback:5432, family 16), and `oraclefree` (Oracle, `environment=test`, loopback:1521, service `freepdb1`, family 26ai). No other Inventory assets were enumerated or selected.

The read-only `dba credentials status --json` check returned `status=LOCKED`, `agent=STOPPED`. The configured aliases could not be served by an active credential session. No unlock, credential read, password prompt, connection attempt, or alternative credential source was used. This is a credential-session availability block, not a database login or database permission result.

### Per-asset result

| Asset | Connection / actual DB version | Slow core | Integrated Top SQL / metric | Native SQL association | CLI / JSON / HTML parity | Failure / permission evidence |
|---|---|---|---|---|---|---|
| `sqlserver2022` | **BLOCKED** before connection; actual server version **NOT_EXECUTED** (Inventory family is 2022) | **NOT_EXECUTED** | **NOT_EXECUTED**; metric values, units, and live semantics unavailable | **NOT_EXECUTED** | **NOT_EXECUTED** | Credential session `LOCKED` / agent `STOPPED`; no database permission check ran |
| `mysql84` | **BLOCKED** before connection; actual server version **NOT_EXECUTED** (Inventory family is 8.4) | **NOT_EXECUTED** | **NOT_EXECUTED**; metric values, units, and live semantics unavailable | **NOT_EXECUTED** | **NOT_EXECUTED** | Credential session `LOCKED` / agent `STOPPED`; no database permission check ran |
| `pg16` | **BLOCKED** before connection; actual server version **NOT_EXECUTED** (Inventory family is 16) | **NOT_EXECUTED** | **NOT_EXECUTED**; metric values, units, and live semantics unavailable | **NOT_EXECUTED** | **NOT_EXECUTED** | Credential session `LOCKED` / agent `STOPPED`; no database permission check ran |
| `oraclefree` | **BLOCKED** before connection; actual server version **NOT_EXECUTED** (Inventory family is 26ai) | **NOT_EXECUTED** | **NOT_EXECUTED**; metric values, units, and live semantics unavailable | **NOT_EXECUTED** | **NOT_EXECUTED** | Credential session `LOCKED` / agent `STOPPED`; no database permission check ran |

For every asset, the requested base Slow command, opt-in `slow --include-top-sql --top 10`, and independent `top-sql --top 10` were **NOT_EXECUTED** because the credential-session gate failed first. Consequently there is no live core-evidence comparison, report parity, identity-match result, Collector failure-isolation observation, or database permission conclusion. No database SQL ran; Toolkit writes, DDL, remediation, and database side effects were therefore **NOT_EXECUTED**, not inferred PASS.

### Simulator static review

The existing simulator documentation and script names support SQL Server, MySQL, PostgreSQL, and Oracle scenarios named ROOT, MIDDLE, LEAF, and SLOW. Static inspection found these are state-changing lab scripts: setup creates tables/data; simulations perform updates/inserts or transaction changes and synthesize row locks/waits or long sleeps; cleanup drops tables (and Oracle setup includes user/grant administration). They therefore violate this round's no-write/no-DDL/no-manufactured-blocker boundary. The scripts were **NOT_EXECUTED**; no local config or credential file was opened. This is static capability/safety evidence only, not simulator E2E.

### Status

Overall live database E2E is **BLOCKED** for all four selected assets at the credential-session gate. `V091-P2-TOPSQL-INTEGRATION-001` remains `IN_PROGRESS` in Backlog. Resume only after the already-authorized test credential session is available through the normal user-controlled process; no credential-store unlock was attempted. The previously accepted `ISOLATED_OFFLINE_TEST` evidence remains recorded separately in §49 and is not represented as live E2E. Version remains `0.9.0`; no commit, push, tag, or release occurred.

## 51. V091-P2-TOPSQL-INTEGRATION-001 — continuation blocked at Credential Session IPC — 2026-11-04

### Pre-connection gate

The current PowerShell process reports native `Win32NT`, host `[Windows lab host]`, user `[Windows lab host]\xieji`, PowerShell 7.6.5 x64, working directory `C:\path\to\DBAToolKit`; the repository `.venv` Python and CLI executables exist. This confirms process facts but does not establish that this process can access the Credential Session Agent.

The user reported that the session had been unlocked through the normal process. The required read-only `dba credentials status --json` check returned exit code 1 with `CredentialSessionUnavailable` and the sanitized message `Credential session pipe access was denied.` The session's current state therefore could not be confirmed by this process. I stopped before Inventory re-selection, credential resolution, or any database connection; this is not evidence of a bad password, database outage, or database permission denial. No credential was printed, no store was opened/unlocked, and no database SQL ran.

CLI help was safe to inspect and confirms the independent route is `dba diagnose <database_id> top-sql [--top N]` (with optional `--metric`). The supplied integrated route is `dba diagnose <database_id> slow --include-top-sql --top 10`. Help inspection does not count as runtime E2E.

### Four-asset result matrix

The latest continuation performed no target-specific command because the required session gate failed first. The exact asset metadata last verified in §50 is not represented as a fresh connection check here.

| Item | SQL Server (`sqlserver2022`) | MySQL (`mysql84`) | PostgreSQL (`pg16`) | Oracle (`oraclefree`) |
|---|---|---|---|---|
| Real connection | **BLOCKED** before connection | **BLOCKED** before connection | **BLOCKED** before connection | **BLOCKED** before connection |
| Actual DB version | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| Slow Diagnose | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| Integrated Top SQL | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| Independent Top SQL | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| Metric semantics and SQL identity match | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| JSON / HTML parity | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** | **NOT_EXECUTED** |
| Permission result | **NOT_EXECUTED**; no DB query | **NOT_EXECUTED**; no DB query | **NOT_EXECUTED**; no DB query | **NOT_EXECUTED**; no DB query |

No SQL Server, MySQL, PostgreSQL, or Oracle command was launched; there is no per-database PASS/FAIL or `PERMISSION_DENIED` evidence. No natural blocker/slow-SQL scenario was inspected, so those cases remain **NOT_COVERED**. No new database, data, table, transaction, or lock was created. No offline tests were repeated.

### Status and handoff

Overall real database E2E remains **BLOCKED** before connection because this execution process cannot read Credential Session status. Per the Windows E2E rule, do not retry the same denied IPC from this context or inspect credential files. Backlog stays `IN_PROGRESS`; resume only in the normal Windows PowerShell process where the user's session reports `UNLOCKED`. Version remains `0.9.0`; no commit, push, tag, release, or Top SQL Delta work occurred.

## 52. V091-P2-TOPSQL-INTEGRATION-001 — report presentation repair — 2026-11-05

### Changes and evidence

Presentation-only corrections were made in the report Presenter, HTML renderer/templates, and report display tests. MySQL Top SQL collection success is now separate from completeness/visibility; the Collection Quality row reports `PARTIAL` or `UNKNOWN` without promoting unknown evidence, and preserves the 214/15/15 statement-instrument counts and limitation reasons. MySQL recent-SQL empty/no-candidate output is distinct from a failed collector. PostgreSQL numeric version display is normalized to a readable major/minor (or legacy major/minor/patch) while the raw `server_version_num` remains visible. Slow-report IDs are unique and navigation anchors resolve. Standalone Top SQL has a statistics-specific summary; integrated Top SQL remains a separate evidence section whose quality does not alter Slow core completeness. MySQL current-wait visibility is reported separately from active-request collection, and a clear PostgreSQL snapshot is worded as a single-snapshot observation.

`ISOLATED_OFFLINE_TEST`: `tests/test_html_reports.py`, `tests/test_top_sql_integration.py`, and `tests/test_top_sql_contract.py` — **96 passed**. Synthetic report models exercised MySQL/PostgreSQL Slow and independent Top SQL HTML generation, COMPLETE/PARTIAL/UNKNOWN distinctions, empty and failed recent-SQL states, version formatting, unique IDs/navigation, current-wait visibility, output self-containment, and unmatched SQL-text suppression. Ruff passed for the three changed reporting modules and report test file. Strict MyPy passed for the three reporting modules. `git diff --check` passed (Git emitted only existing LF-to-CRLF normalization notices).

`WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED** for this presentation repair. No database connection, Inventory selection, credential resolution, Collector, Registry SQL, connection code, or database test data was accessed or modified. The four captured 2026-11-04 HTML reports remain unchanged evidence of the original presentation defect; this offline run does not claim that those live reports were regenerated. Section §51 remains the authoritative blocked live-E2E record, and Backlog remains `IN_PROGRESS`.

### Final repository regression audit — 2026-11-05

Full `.venv` pytest ran twice with existing opt-in system tests disabled to prevent real database access: each run reported **1263 passed, 1 failed, 3 skipped**. The repeated failure is `tests/test_portable_update.py::test_startup_failure_restores_program_and_keeps_user_files[...WindowsPowerShell...powershell.exe]`; in full-file and full-suite order it stops during the synthetic managed-MySQL-driver update path and the output lacks the expected `automatically`/`restored` phrase. The isolated case passed once. Its precise order-dependent cause is undetermined; it is outside this presentation-only repair and was not changed. Do not claim a green full suite.

Full Ruff (`ruff check .`) passed. Project-configured Strict MyPy (`mypy dba`) passed for 78 source files. `git diff --check` passed with only line-ending normalization notices. No corresponding JSON/model file exists for the four named 2026-11-04 HTML reports, so no HTML regeneration was performed; unrelated historical JSON files were not substituted.

The worktree already contained the §49 opt-in Top SQL integration changes when this final audit began, including the `dba/cli.py` call-through and untracked `dba/top_sql_integration.py`; this audit did not change them. The full diff therefore includes approved collection orchestration that calls the existing four collectors once when opted in. No Collector implementation, SQL Registry query, database connection/authentication, permission, Inventory, or Credential Store file is in the tracked diff. Static inspection of the existing integration helper found no database write statement or direct SQL execution.

### Portable Update failure follow-up — 2026-11-05

`ISOLATED_OFFLINE_TEST`: pytest collection confirmed the Windows PowerShell 5.1 startup-failure case follows all collected items in `test_performance_triage.py`, the three tests in `test_permissions.py`, and the first 12 collected items in `test_portable_update.py`. The exact test passed alone (1 passed); the Portable Update module passed (27 passed); the nearest predecessor-file combination (`test_performance_triage.py`, `test_permissions.py`, and `test_portable_update.py`) passed (47 passed). A subsequent full suite passed: **1264 passed, 3 skipped, 0 failed**. This run did not reproduce the two failures recorded above.

The earlier failing runs' original child-process stdout/stderr was not retained. Read-only inspection of their surviving synthetic pytest artifacts shows the installed manifest returned to `0.9.0`, the application entry file hash matches the original installed copy, the MySQL active driver remains at its original `1.0.0` identity, and the program backup plus staged failed-program quarantine exist. An instrumented successful Windows PowerShell 5.1 reproduction captured the expected `prior program was restored` message in stderr and exit code 1. This confirms restoration in the retained failure artifacts and the current reproduction, but it does not establish why the earlier assertion at `tests/test_portable_update.py:389` did not find its expected phrase.

Root cause remains **UNCONFIRMED**. No test assertion, updater script, or product code was changed; no skip/xfail was added. Preserve the earlier failure records and investigate further if the same failure recurs with child stdout/stderr captured. No database, Inventory, or credential was accessed.

## 53. V091-P2-TOPSQL-INTEGRATION-001 — SQL Server/Oracle E2E stopped at host-context gate — 2026-11-05

### Pre-connection gate and evidence

NOT_EXECUTED for WINDOWS_LOCAL_REAL_E2E. The current process reported PowerShell 7.6.5 Core with an executable under the Codex runtime; the project working directory and .venv paths were present, but that does not establish the authorized Windows host context. Get-CimInstance Win32_OperatingSystem failed with “cannot access CIM resources”, so the host identity/OS could not be verified under the project rule.

The host gate failed before reading Credential Session status or either selected Inventory asset. Current Credential Session, sqlserver2022/oraclefree host/port/environment, connection checks, and all database scenarios are therefore NOT_EXECUTED. No credential file or value was read. No database connection or query was attempted. Historical SQL Server 10054/08001 and Oracle ORA-12514 reports were not retried and are not current-HEAD results.

Only offline CLI help was inspected. It confirms the integrated route dba diagnose <database_id> slow --include-top-sql --top 10 and independent route dba diagnose <database_id> top-sql --top 10; top-level dba top-sql is not a valid command.

| Item | SQL Server (sqlserver2022) | Oracle (oraclefree) |
|---|---|---|
| Authorized Windows host and project .venv | BLOCKED — host context not established | BLOCKED — host context not established |
| Credential Session / asset environment | NOT_EXECUTED | NOT_EXECUTED |
| Connection and actual DB version | NOT_EXECUTED | NOT_EXECUTED |
| Slow baseline | NOT_EXECUTED | NOT_EXECUTED |
| Slow + Top SQL integration | NOT_EXECUTED | NOT_EXECUTED |
| Independent Top SQL | NOT_EXECUTED | NOT_EXECUTED |
| Native identity association / ambiguity | NOT_EXECUTED | NOT_EXECUTED |
| CLI / JSON / HTML parity | NOT_EXECUTED | NOT_EXECUTED |

The user-provided MySQL 8.4.11 and PostgreSQL 16.15 results were not repeated; their 10-row collections and UNMATCHED identity associations remain as previously reported evidence. No SQL-text matching rule was changed. No tests were run because no code changed and the requested real-DB checks could not safely start. Version remains 0.9.0; no commit, push, tag, release, database write, permission change, or Top SQL Delta work occurred.

### Status

Backlog is BLOCKED, not VERIFIED, pending execution from the authorized Windows host after Credential Session = UNLOCKED and confirmation that each selected asset is environment=test. No current-HEAD SQL Server or Oracle real-E2E pass is claimed.

## 54. Oracle Slow Collector error preservation — 2026-11-06

`ISOLATED_OFFLINE_TEST`: four Fake Driver regressions cover ordinary Slow required and optional Collector failures, plus staged Slow required and optional failures after the Oracle Adapter closes its connection. Before the fix, the ordinary required-Collector case retained its original `QueryDenied`/`ORA-01031`, while the other three cases reproduced a later `PreflightRequired` masking the Collector error. After the fix, all four preserve the original Collector result or error and report metadata from the snapshot captured while the connection was valid. Existing error cleanup and readiness guards remain enabled.

Final targeted Oracle/report suite (`tests/test_oracle.py`, `tests/test_oracle_plan.py`, `tests/test_top_sql_oracle.py`, `tests/test_slow_profiles.py`, `tests/test_html_reports.py`): **157 passed**. Ruff passed for the changed source and test; strict MyPy passed for all 78 `dba` source files; `git diff --check` passed with Git line-ending advisory notices. No Collector SQL, Registry, connection lifecycle, permissions, Inventory, or Credential Store code was changed.

`WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**. No database, Docker, Inventory asset, Credential Session, or credential was accessed. This offline regression is not Oracle database E2E and does not change the parent `V091-P2-TOPSQL-INTEGRATION-001` status: Backlog remains `BLOCKED`, not `VERIFIED`, pending the authorized Windows host gate and required live evidence.

## 55. V091-P5-WORKBENCH-001 — inline interaction regression checkpoint — 2026-11-06

The existing Slow Diagnose HTML tests checked report content, escaping, responsive CSS, and keyboard-oriented markup but did not execute the inline interaction script. Added `tests/test_slow_report_interactions.py`. It reads the production `slow_report.html` template, extracts its inline JavaScript, and runs that exact script in Node's built-in `vm` with a minimal synthetic DOM. The test verifies search filtering and the no-results state, expand/collapse labels and accessibility state, print-time expansion and restoration of the prior search/detail state, and clipboard fallback while keeping copied content as text marked “未执行”. No third-party browser or Python dependency was added, and the product template was not changed.

`ISOLATED_OFFLINE_TEST`: `tests/test_slow_report_interactions.py` and `tests/test_html_reports.py` passed **50 tests**. Ruff passed on the new test. Strict MyPy passed for **78 `dba` source files** and the new test file. `git diff --check` passed; Git emitted only its existing LF-to-CRLF working-copy advisories for previously modified files. The initial pytest attempt failed before test setup because the sandbox-managed Windows Temp path denied directory creation. The same focused suite was rerun with `.tmp/pytest-temp-p5-workbench-20261106` as basetemp and passed. No test was skipped or weakened.

The requested narrow-width visual review was attempted through the managed browser, but opening the local workspace file returned `ERR_BLOCKED_BY_ADMINISTRATOR`; no CSS or page layout loaded. This attempted route is superseded by the local-browser evidence in §56. At that checkpoint, 320px/414px visual behavior remained **NOT_EXECUTED**. No database, Docker, Credential Session, Inventory, Credential Store, or credential was accessed. `WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED** for the integrated report; four-database report rendering and JSON/HTML parity remain outstanding. Backlog remains `IN_PROGRESS` pending the remaining scoped acceptance.

## 56. V091-P5-WORKBENCH-001 — local Chrome narrow-viewport visual acceptance — 2026-11-06

### Browser and sample

Rendered the existing self-contained Slow Report HTML template through the installed local Google Chrome **157.0.8103.38** at **320×844** and **414×844** CSS viewport sizes. The sample is synthetic and reproducible from `tests/test_html_reports.py::_report()`, rendered into `.tmp/p5-visual-sample-20261106-e/index.html`; it contains no real database report or credentials. Python's standard-library `http.server` served only that directory's single `index.html`, bound to `127.0.0.1:8312` for the run. Chrome DevTools Protocol set and verified each CSS viewport; the screenshot pixel dimensions also match each requested viewport.

### Visual and interaction results

| Check | 320×844 | 414×844 |
|---|---|---|
| `window.innerWidth` / `document.documentElement.scrollWidth` | 320 / 320; no page horizontal overflow | 414 / 414; no page horizontal overflow |
| Page title and toolbar | Title readable; all three toolbar buttons visible within x=10…310 | Title readable; all three toolbar buttons visible within x=10…404 |
| Navigation | Seven links; `overflow-x:auto`, max `scrollLeft=239`; last link reached and fully visible | Seven links; `overflow-x:auto`, max `scrollLeft=145`; last link reached and fully visible |
| Core diagnosis evidence | Root session 57 and blocked sessions 59/67 present; no overlap or off-screen page element | Root session 57 and blocked sessions 59/67 present; no overlap or off-screen page element |
| Tables | Eleven table wrappers use local horizontal scrolling (276px wrapper for 650px table); page width remains 320px | Eleven table wrappers use local horizontal scrolling (370px wrapper for 650px table); page width remains 414px |
| SQL / code blocks | Six sample blocks (8–48 characters) use `pre-wrap` / `overflow-wrap:anywhere`; each `scrollWidth` equals `clientWidth` | Same; no code-block width overflow |
| Evidence expand/collapse | All 16 expandable details open and close through the page control; expanded evidence screenshot reviewed | Same |
| Search | `57` returns 1 of 4 displayed rows; no-match query shows 0/4 and the empty-state message | Same |
| Remaining layout | Main panels stay within 10px side gutters; no unexpected overlap or out-of-bounds element | Main panels stay within 10px side gutters; no unexpected overlap or out-of-bounds element |

The page-level width check intentionally distinguishes the horizontally scrollable navigation and table containers from document overflow. Their content remains reachable within those containers. Buttons, title, core diagnosis, evidence sections, search field, matching row, and empty-search state were visually inspected in Chrome screenshots. No responsive defect was found, so no CSS/template change or additional regression test was needed.

The reusable synthetic fixture contains no unusually long SQL or string value. The observed wrapping applies to the six included snippets; extreme-length content was not stress-tested.

### Screenshot and audit evidence

The 22 viewport-sized screenshots and structured DOM audit are local, ignored artifacts under `.tmp/p5-visual-evidence-20261106-r8/`; they are not report outputs or source changes. `dom-audit.json` records the browser version, exact viewport metrics, link reachability, button bounds, section bounds, table/SQL overflow behavior, core evidence, and interaction results. For each width, screenshots cover `page-top`, `summary`, `root-assessment`, `blocking-chain`, `manual-action`, `evidence`, `collection-quality-panel`, `session-appendix`, `evidence-expanded`, `search-match`, and `search-no-results`.

### Scope and remaining acceptance

This was local browser visual verification only. No database connection or SQL ran; no credential, Inventory, permission, Credential Store, or Docker state was read or changed; no dependency was installed. `WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**. Four-database real report generation and parity against real reports remain **NOT_EXECUTED**; the offline synthetic parity checkpoint is recorded in §57. No Top SQL Delta work was started. Backlog remains `IN_PROGRESS`; this visual checkpoint does not close P5.

## 57. V091-P5-WORKBENCH-001 — four-engine offline JSON/HTML report parity — 2026-11-06

### Same-snapshot report paths

The tests reuse the existing `SlowReport` fixture from `tests/test_html_reports.py::_report()`, the production `TopSQLResult` contract, `associate_slow_sql_text`, the CLI JSON redaction/serialization path (`asdict` → `_redact_diagnostic_json` → `render_json`), and the shared HTML path (`build_report_model` → `render_bounded(HtmlReportRenderer.render)`). JSON and HTML are generated from the same in-memory `SlowReport` snapshot and incident summary. No second report model or fixture schema was introduced.

### Four-engine status matrix

`ISOLATED_OFFLINE_TEST`: `tests/test_slow_report_json_html_parity.py` passed **25 cases**: 16 engine/state parity cases, four long-content boundary cases, four sparse/missing-field cases, and one long-string URI-redaction regression. The combined focused report regression run passed **124 tests**.

| Database | Metric / unit | Metric scope / collection scope | Complete + matched | Partial + unmatched | Collected, no rows | Collector failed |
|---|---|---|---|---|---|---|
| SQL Server | `total_cpu_time` / microseconds | `SQL_STATEMENT` / `INSTANCE` | PASS | PASS | PASS | PASS |
| MySQL | `sum_timer_wait` / milliseconds | `DIGEST` / `INSTANCE` | PASS | PASS | PASS | PASS |
| PostgreSQL | `total_exec_time` / milliseconds | `SQL_STATEMENT` / `INSTANCE` | PASS | PASS | PASS | PASS |
| Oracle | `cpu_time` / microseconds | `CHILD_CURSOR` / `DATABASE` | PASS | PASS | PASS | PASS |

All four engines preserve `CUMULATIVE` metric semantics. The JSON and HTML top-SQL fields agree on engine/version, collection status, completeness, data visibility, record count, metric name/unit/semantics/scopes, limitations, and SQL-text association. The collection-quality row also reports `PARTIAL` for partial Top SQL and `FAILED` for failed collection; partial data is not promoted to complete. A complete empty collection remains `COLLECTED`, reports zero rows, and renders the no-record message rather than a connection failure. A failed collection remains `FAILED` with unknown completeness, unavailable visibility, and `COLLECTION_FAILED`; it does not change the Slow report success/core incident summary.

For every engine, one exact native identity match attaches its SQL text and the HTML code block matches the JSON association content. A source row missing one required identity field remains `UNMATCHED`; its candidate SQL is absent from the Top SQL association and from the generated report JSON/HTML. The Slow core status, severity, primary problem, root-cause candidate, data completeness, and overall success remain equal to the same fixture without Top SQL.

### Boundary coverage and fixes

- **Long SQL:** a multiline SQL value exceeding the 16,384-character human-report limit remains bounded in both formats and carries the same omission marker. This caught and fixed a Presenter defect where HTML's second truncation removed the marker already present in JSON.
- **Long identifiers:** 40,000-character native identity values remain intact in structured JSON; HTML displays at most the 100-character native identity value and remains below the configured report-size limit.
- **Special characters and SQL safety:** `<script>`, ampersands, quotes, and multiline SQL are escaped in HTML source while preserving their literal text in the rendered code block. Unrendered SQL tail content is omitted.
- **Empty/missing fields:** empty result sets and snapshots without optional `source_metadata` or `database_error` remain renderable. Missing native identity fields prevent a SQL-text association.
- **Redaction performance:** a 40,000-character ordinary identifier followed by two credential-bearing URI values is handled without regex backtracking; both URI user-info values remain `[REDACTED]`, while a URI without a password is preserved.

The URI redactor in `dba/logging.py` now scans for `://` delimiters instead of applying a backtracking scheme regex to every position in arbitrary text. This keeps the existing URI credential-redaction behavior while making long JSON identity values practical. `dba/reporting/presenters.py` now preserves the SQL omission marker when the HTML report applies its own content limit. No Collector, SQL Registry, permission, connection, or database code changed.

Focused regression command covered the new parity tests, `tests/test_top_sql_contract.py`, `tests/test_top_sql_integration.py`, `tests/test_html_reports.py`, the logging-redaction regression, and the secret-form safety test: **124 passed**. Ruff passed on both changed modules and the new test file. Strict MyPy passed for **79 source/test files**. `git diff --check` passed with the existing LF-to-CRLF working-copy advisories. A local `tests` namespace alias was used for pytest because an installed `tests` package otherwise shadows this repository's namespace during collection; no dependency was installed.

`WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**. These are synthetic offline report snapshots, not evidence that any database was contacted or that captured real reports were regenerated. Real SQL Server, MySQL, PostgreSQL, and Oracle report generation and JSON/HTML parity on those real reports remain outstanding. Product version remains `0.9.0`; no commit, push, tag, or release occurred. Backlog remains `IN_PROGRESS`; P5 is not closed by this offline parity result.


## 58. SQL-REGISTRY-SAFETY-001 — final static safety audit — 2026-11-07

Final audit rechecked Registry loading and execution authorization, the four adapters, read-only checks, metadata budgets, query timeouts, bounded fetch, and cleanup paths. The static checker and runtime digest revalidation remain additional safeguards: execution still requires a Registry-issued reviewed script for the target database, and the database monitor account must remain least-privileged. Static SQL checks are not a proof against every vendor function or server-side workload.

The audit confirmed coverage for modifying statements, multi-statement input, PostgreSQL session-state mutation and advisory locks, PostgreSQL/MySQL locking reads, SQL Server locking hints and sequence allocation, query timeout configuration, row and decoded-result-byte caps, digest/source/metadata mutation, and adapter cleanup. The tests also model MySQL streaming cursor close draining remaining rows; when a streaming result is truncated or fails, the MySQL adapter now closes its connection before closing that cursor. This preserves the fetch bound under the PyMySQL unbuffered-cursor cleanup behavior.

A final parser probe found one actual bypass: the scanner treated any `--` as a MySQL line comment, although MySQL requires whitespace or a control character after the second dash. Consequently `SELECT 1--x; SELECT 2` was accepted by the scanner. `dba/security.py` now applies that MySQL-specific rule; the same multi-statement input is rejected, while `-- ` comments remain supported. SQL Server `#temp` identifiers are also parsed using their database context and cannot hide a following statement. MySQL's comment rule is documented in the [MySQL 8.4 comments reference](https://dev.mysql.com/doc/refman/8.4/en/comments.html); the rejected row-lock forms and SQL Server locking hints are documented in the [PostgreSQL SELECT reference](https://www.postgresql.org/docs/17/sql-select.html) and [SQL Server table hints reference](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver16).

`ISOLATED_OFFLINE_TEST`: `tests/test_toolkit.py` passed **88 tests**, including Registry size/duplicate-key/digest checks and dangerous SQL/parser regressions. The four-adapter timeout, Registry authorization, cleanup, bounded-fetch, and MySQL streaming truncation selection passed **26 tests** (`191 deselected`). Direct offline validation accepted **118 reviewed Registry scripts**. Ruff passed on the changed Registry/security/adapter/test files; strict MyPy passed for **78 source files**. The first pytest invocation could not create fixtures under the managed Windows TEMP path; rerunning with the existing project-local `.venv/test-tmp` completed successfully. `git diff --check` is recorded after this evidence update.

`WINDOWS_LOCAL_REAL_E2E`: **NOT EXECUTED**. No database, Docker, Inventory, Credential Store, or credential was accessed. No permission was changed and no KILL/terminate/cancel operation was issued. No version, commit, push, tag, or release was changed. The decoded-byte limit remains post-fetch/materialization and does not bound server work or wire bytes; MySQL `read_timeout` remains a socket-read timeout rather than a full-query wall-clock deadline. Backlog status is `VERIFIED`, pending formal user acceptance for `DONE`.

## 59. V0.9.1 Chinese presentation and release candidate — 2026-11-07

The user explicitly authorized the `0.9.0` to `0.9.1` product version change and a normal commit, push, tag, and GitHub Release in this request. The source version is synchronized in `pyproject.toml`, `dba/__init__.py`, portable build defaults, README, and release/update instructions. MongoDB DB-GPT, MCP, and Agent integration remain outside scope.

### Chinese presentation and report changes

Added a shared human-display mapping in `dba/reporting/normalizers.py` and reused it in terminal presentation, JSON human-readable message fields, HTML Presenter/Renderer output, statuses, report metadata, and fixed error guidance. Internal enums remain machine-readable in JSON. Native database names and identities, SQL, paths, protocol terms, and vendor error evidence are retained. The slow report keeps its diagnostic conclusion and source evidence while presenting localized headings, statuses, labels, search/interaction controls, and quality reasons. `tests/test_chinese_presentation.py` checks CLI help/errors, the slow report, four-engine synthetic report states, retained native terms, and untranslated UI phrases.

`ISOLATED_OFFLINE_TEST`: the complete suite passed **1324 tests**, with **3 skipped** and **0 failures**. The focused Chinese display and Slow Report interaction/parity run passed **29 tests**. Ruff passed; strict MyPy passed for **78 source files**; `dba validate --json` reported success, four example instances, 118 SQL scripts, and no warnings. All deployment PowerShell scripts and the seven inline workflow PowerShell blocks parsed successfully. `git diff --check` passed (Git emitted only its LF-to-CRLF working-copy notices).

### Prior GitHub Actions failure evidence

The latest historical workflow run available before this release attempt is [Actions run 42054877407](https://github.com/XieZaki/DBAToolKit/actions/runs/42054877407), at source `af3474558f28a236a1912435f0d133df1f61bbcc`. Its Windows pytest step reported **1263 passed, 2 skipped, 3 failed**. The three failures were the SQLite credential-store ACL cases `test_sqlite_private_acl_covers_database_directory_and_journal`, `test_product_concurrent_saves`, and `test_product_crash_recovery[before-73-False]`. The observed failure was that the hosted Windows runner's elevated token created a transient SQLite `-journal` with `BUILTIN\Administrators` as Owner; the owner validator allowed only the current user or SYSTEM, so the credential store rejected the journal despite its validated private DACL. This was a Windows pytest/SQLite ACL failure, not a Ruff/MyPy, dependency download, runtime download/hash, Full/Update build, artifact, Release creation/upload, or token failure: those later jobs/steps were skipped and produced no evidence.

The scoped fix validates the journal's private DACL, accepts the Administrators Owner only for the transient journal while running as an administrator, and repairs its Owner to the current user before the write transaction commits. Persisted credential-store files still require current-user/SYSTEM ownership. The SQLite regression tests cover journal inspection, the narrow Owner exception, and repair; no credential values were accessed. The earlier pytest temporary-directory issue was already fixed and was not repeated.

### Local package build and portable verification

`ISOLATED_OFFLINE_TEST`: `deployment/build_release.ps1` built and validated a local candidate from the existing pinned CPython 3.13.17 archive and local hash-locked wheelhouse. The first attempt was stopped when the managed system TEMP path denied pip's temporary-target creation. It did not proceed to archive creation. The retry used the existing project-local `.venv/test-tmp` and a new output directory, leaving the failed attempt and all pre-existing artifacts untouched. The successful candidate is `dist/release-0.9.1-codex-20261107-retry01`; Build ID is `local-v0.9.1-20261107`.

| Candidate asset | Size | SHA256 |
|---|---:|---|
| `DBAToolkit-0.9.1-Windows-x64-Full.zip` | 99,938,941 bytes (95.31 MiB) | `4a809c73a3f3d9a0f1af4db24c1307f81509131231fc9b87ea61c0dcbd1958e2` |
| `DBAToolkit-0.9.1-Windows-x64-Update.zip` | 45,444,289 bytes (43.32 MiB) | `ecdad107dc9d9b2ccd855f8616ff5bcf2957a2583f9308a4351486485a7a1c2f` |
| `使用说明.md` | 2,929 bytes | `6706c5c1cd1c74c6401610811c8fde46bc446f4376c3bdc4babfb0747167289d` |

`verify_release.ps1` confirmed the exact three-entry SHA256SUMS manifest and validated Full/Update archive contents. Full ZIP CRC and every ZIP entry read passed (5,504 entries); Update archive manifest and payload hashes passed (1,367 entries). `deployment/verify_portable.ps1` then ran the extracted Full package's bundled Python 3.13.17 runtime, version command, SQL Registry validation (118 scripts), and managed-driver checks. It reported success with zero configured instances and no warnings. This is portable offline smoke validation only; it is not a database compatibility claim.

### Release boundary

The local candidate build is not the public release. GitHub Actions and uploaded Release asset verification are pending the authorized commit, push, and `v0.9.1` tag. Cross-version Update on a disposable host without Python remains unverified, so `PORTABLE-UPDATE-001` remains `E2E_PENDING`. `V091-P5-WORKBENCH-001` remains `IN_PROGRESS`; four-database real report generation and real-report JSON/HTML parity remain `NOT_EXECUTED`. No database, Docker, Inventory, Credential Store, or credential was accessed in this work.

## 60. V0.9.1 GitHub Release publication and workflow repair — 2026-11-07

The user authorized the `0.9.1` release, including normal commit, push, tag, and publication. The existing tag `v0.9.1` was not moved or recreated. The recovery workflow checked that product source remained equivalent to the tagged release while allowing only the release workflow and its packaging/test helpers to differ. Main commit `790c0196cb8ecce2e21725dec65d0a452f6b9047` contains the release repairs. Recovery Actions run [#14](https://github.com/XieZaki/dbatoolkit/actions/runs/42345786728) built and published the existing tag. The public [v0.9.1 Release](https://github.com/XieZaki/DBAToolKit/releases/tag/v0.9.1) is marked Latest and exposes exactly four custom assets.

### Evidence-based failure analysis

- The first tagged workflow stopped in the pinned CPython step because it tested `$LASTEXITCODE` after `Invoke-WebRequest`. That PowerShell cmdlet does not set the native-process exit code. The faulty guard could therefore reject a successful download before the file existence and SHA256 checks; the observed evidence does not establish a network download or hash failure. The workflow now uses terminating web-request errors, checks the downloaded file, and validates its SHA256. The successful run completed this step.
- Recovery run [#10](https://github.com/XieZaki/dbatoolkit/actions/runs/42344241929) failed before tests because PowerShell expanded a duplicated tag path into `refs/tags//tags/v0.9.1`. The workflow now builds an explicit `refs/tags/v0.9.1:refs/tags/v0.9.1` refspec. The later source/tag gate passed.
- Recovery run [#11](https://github.com/XieZaki/dbatoolkit/actions/runs/42344441499) built the packages and uploaded a draft, then failed when `gh release view` had no repository context because the publish job did not check out source. The verifier now passes the explicit repository to `gh release view`, `gh release download`, and `gh release edit`.
- The earlier action upload represented the Chinese-named manual as `default.md`; this was visible in the failed draft asset list. The external asset now uses the ASCII name `DBAToolkit-0.9.1-User-Guide.md` while retaining Chinese content. Before retrying, the workflow checked the existing draft was still a draft and contained exactly the known four-asset set, then removed only `default.md`. The action uploaded the corrected name and the verifier confirmed the exact four-asset set.
- The failures above were workflow guard/refspec/repository-context/asset-name problems. Run #14 completed Windows pytest, Ruff, strict MyPy, dependency wheelhouse preparation, pinned runtime SHA256 verification, Full/Update packaging, candidate upload, Release upload, downloaded-asset size/hash verification, and publication. There is no evidence of a dependency download, runtime SHA256, Full/Update build, artifact transfer, or GitHub token permission failure in the successful run. The earlier Windows pytest ACL/fixture failures and their scoped repairs remain documented in §§46–47; they did not recur in run #14.

| Release stage | Observed evidence |
|---|---|
| Windows pytest | Earlier failures are separately recorded in §§46–47; run #14 passed 1325 tests with 2 skipped. |
| Ruff / Strict MyPy | Run #14 passed both; MyPy reported 78 source files. |
| Locked dependencies | Wheelhouse preparation completed successfully in run #14. |
| CPython runtime download / SHA256 | Initial failure was the PowerShell exit-code guard, not an evidenced network or hash mismatch; run #14 passed the pinned runtime step. |
| Full / Update build | Both packages and the local manifest validation completed successfully. |
| Workflow artifact transfer | Candidate artifact upload and publish-job download both succeeded. |
| Release creation / asset upload | The earlier run created a draft and uploaded files before the later verifier failed. Run #14 uploaded the corrected assets and passed verification. |
| GitHub token / permissions | Publish job had `contents: write`; its cleanup, upload, remote download, and publish operations succeeded. No permission failure was observed. |

### Published artifacts and verification

Run #14 reported `1325 passed, 2 skipped`, Ruff `All checks passed!`, and strict MyPy success for 78 source files. Full, Update, and the Chinese manual were built, the pinned runtime hash was checked, and the uploaded assets were downloaded and compared against their declared sizes and SHA256 values before the Release was made public.

| Published asset | Size | SHA256 |
|---|---:|---|
| `DBAToolkit-0.9.1-Windows-x64-Full.zip` | 98,072,636 bytes | `662680268ae3e5f8ef24bd4bdae2fb7b2e376cb140f691613eb6c1ae87c080cf` |
| `DBAToolkit-0.9.1-Windows-x64-Update.zip` | 44,513,423 bytes | `c8a9f5170661ca693931f0125feb96acf1cc2a259d66f6f9234661cbdea091bc` |
| `DBAToolkit-0.9.1-User-Guide.md` | 2,990 bytes | `e5f6943a5e15f0af88869c37a4b657f7a500c5b9758bd544801c560e08cdc981` |
| `DBAToolkit-0.9.1-SHA256SUMS.txt` | 310 bytes | Downloaded size and SHA256 matched the build output before publication. |

The four uploaded names matched exactly; remote asset sizes and SHA256 checks passed before the workflow changed the Release from draft to public. A separate local rebuild with the corrected ASCII manual filename passed `verify_release.ps1`; its local hashes differ because that candidate has a different build ID and is not the published artifact. The public Release page independently shows all four assets and marks the release Latest.

### Remaining acceptance limits

`PORTABLE-UPDATE-001` remains `E2E_PENDING` in Backlog because the formal cross-version Update transition on a disposable Windows host without Python remains unverified. `V091-P5-WORKBENCH-001` remains `IN_PROGRESS`; four-database real report generation and JSON/HTML parity on real reports are still `NOT_EXECUTED`. `OFFLINE-RUNTIME-001` still lacks acceptance on a genuinely Python-absent host and with a physically disconnected network. `WINDOWS_LOCAL_REAL_E2E`: **NOT EXECUTED**. No database, Docker, Inventory, Credential Store, or credential was accessed; no database permission was changed and no unverified database version was claimed.


## 61. SQL Server Top SQL identity linkage repair — offline implementation — 2026-11-08

The authorized scope repairs only the SQL Server identity chain between the existing Top SQL collector and Slow `active_requests`. Other database collectors and SQL were not changed. The existing shared report and native identity models remain in use.

`sql/sqlserver/top_sql.sql` continues to prefer `st.dbid` and falls back to `sys.dm_exec_sql_text(qs.plan_handle).dbid` only when it is NULL. `SQLServerTopSQLCollector` preserves a missing/non-integer `database_id` as incomplete identity, marks the collection PARTIAL with `IDENTITY_AMBIGUOUS`, and does not invent a value. The existing active-request Registry script now returns database ID, statement offsets, SQL/plan handles, query and plan hashes, and plan generation. A LEFT JOIN to `sys.dm_exec_query_stats` matches the existing request by native handles, hashes, and statement offsets; the outer LEFT JOIN retains the request even with no statistics match. The generation is populated only for exactly one matching statistics row. The row count counts all matching rows, so multiple rows with the same generation remain ambiguous rather than being collapsed as a false unique match. The downstream matcher also requires the match-count field itself to be present as a strict integer; missing metadata cannot be promoted to `MATCHED`.

SQL Server association still requires exact statement identity (SQL handle, both offsets, database ID, and any additional identity fields present) and exact plan identity (plan handle, query plan hash, and generation). It does not use SQL text similarity or query-hash-only matching. Synthetic tests distinguish `MATCHED`, `UNMATCHED`, `IDENTITY_INCOMPLETE`, and `NO_ACTIVE_REQUESTS`; incomplete or unmatched associations do not carry candidate SQL text into JSON/HTML. The HTML Presenter renders a localized SQL Server association reason. The shared report model is reused.

`ISOLATED_OFFLINE_TEST`: focused command `.venv\Scripts\python.exe -m pytest tests/test_top_sql_sqlserver.py tests/test_sqlserver.py tests/test_top_sql_integration.py tests/test_slow_report_json_html_parity.py -q --basetemp .tmp\pytest-sqlserver-identity-20261108-final` passed **170 tests**. Ruff passed on all changed Python modules and tests. Strict MyPy passed for **78 `dba` source files**. `.venv\Scripts\python.exe -m dba validate` passed for **4 example assets and 118 SQL scripts**. `git diff --check` passed; Git emitted only its LF-to-CRLF working-copy advisories.

The SQL Server permissions guide already documents the version-specific permission required for `sys.dm_exec_query_stats`; no permission guide change or database permission change was needed. `WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED** at the user's direction. No real database connection, Docker, Inventory, Credential Store, credential, or database permission was accessed or changed. Actual SQL Server runtime DMV values and driver scalar types remain unobserved on this HEAD; synthetic tests cannot establish live DMV behavior.

Backlog status is `E2E_PENDING`: offline code and regression gates are complete, while current-HEAD SQL Server live verification remains deferred until the authorized Windows host preflight and a later user instruction. No version, commit, push, tag, or release was changed.


## 62. SQL Server Top SQL identity E2E attempt — user-provided pre-login failure — 2026-11-08

Evidence source: user-provided Windows PowerShell output for `.venv\Scripts\dba.exe diagnose sqlserver2022 slow --include-top-sql --metric cpu_time --top 10 --json`. The command reported `ConnectionFailed` with ODBC Driver 17, SQLSTATE `08001`, vendor code `10054`, and a pre-login handshake failure / remote socket reset. The output reported effective TLS as `Encrypt=no; TrustServerCertificate=yes`; the credential alias is intentionally omitted here.

The connection did not reach login, so neither the Slow `active_requests` Collector nor the Top SQL Collector executed. This attempt supplies no live evidence for database ID fallback, DMV field types, query-stats matching, or JSON/HTML identity association. The output does not establish which transport, protocol, server availability, or resource condition caused the pre-login failure. No product or TLS configuration change was made in response.

Evidence label: `WINDOWS_LOCAL_REAL_E2E` — user-provided failed connection attempt, not independently verified. The output shows a PowerShell prompt and project-local executable path, but does not include the mandatory selected Inventory asset `environment=test` and credential-session preflight evidence; no independent host-preflight claim is made.

The SQL Server identity task remains `E2E_PENDING` in Backlog. Resume live verification only after the required authorized Windows host preflight and after the connection issue is resolved through the normal approved environment path. No further connection attempt was made by this agent.


## 63. SQL Server Slow normalized session identity enrichment — offline and SQL Server 2022 Docker acceptance — 2026-11-08

The user reported a successful pre-fix SQL Server E2E sample where `all_sessions` contained session identity values but corresponding `top_requests` / `all_requests` `normalized` identity fields were null. The concrete reported mismatch was non-null source session values versus null normalized request values; values are not copied into this acceptance record.

The gap was in `build_slow_report`: request normalization had already happened in the Collector, while report assembly only supplemented top-level request fields from `active_sessions`. It did not synchronize the four normalized identity fields. `dba/slow.py` now fills only missing/empty normalized `username`, `client_host`, `client_ip`, and `application` from the unique `all_sessions` row with the same integer `session_id`. A missing/ambiguous session or null/absent source column leaves the normalized value null. Existing non-empty normalized values are preserved. The report builder copies the nested normalized dictionary before filling it, so the source Collector row and its raw DMV fields remain unchanged. Since `top_requests` and `all_requests` are views of the same assembled request rows, the normalized values are equal in both. No SQL, Collector, identity matching, or diagnostic conclusion logic changed.

`ISOLATED_OFFLINE_TEST`: `tests/test_slow.py`, `tests/test_slow_report_json_html_parity.py`, and `tests/test_html_reports.py` passed **121 tests**. Regressions cover all four fields, unmatched session, missing source fields, existing-value preservation, unmodified source normalized data, top/all parity, and JSON/HTML display consistency. Ruff passed on all changed Python modules/tests. Strict MyPy passed for **78 `dba` source files**.

The pre-fix observation and post-fix acceptance evidence are distinct. The user supplied the following `WINDOWS_LOCAL_REAL_E2E` result for SQL Server 2022 in the Docker test environment: server version `16.0.4305.5`, asset `sqlserver2022`, `environment=test`, report `reports\sqlserver2022_slow_20261108_125142.html`. The report had one successful `active_requests` row for `session_id=55` in `running` state; SQL text was captured without truncation. The normalized values were `username=sa`, `client_host=[Windows lab host]`, `client_ip=[private client IP]`, and `application=Navicat`. `top_requests` and `all_requests` carried equal normalized identity fields. Top SQL rank 3 had `sql_text_association.status=MATCHED` and `source=slow.active_requests`; collection completeness was normal and the `active_requests` sample had `success=true`.

The first sample returned zero active requests due to sampling timing and is a normal empty sample, not a collection failure. A second sample used a sustained test SQL statement and verified the positive Top SQL association. This is user-provided real E2E evidence; the agent did not repeat the database connection. It verifies SQL Server 2022 `16.0.4305.5` only and does not establish real compatibility for SQL Server 2008 R2 or other versions/databases.

`ISOLATED_OFFLINE_TEST` remains separate: 121 targeted tests passed; Ruff and Strict MyPy (78 `dba` source files) passed; `git diff --check` passed. These automated checks are not counted as real E2E. The HTML report was generated, but no additional manual visual inspection was performed. No database connection, Docker action, Inventory or Credential Store access, credential read, or permission change was performed by the agent during this documentation closeout. The task is formally accepted as `DONE` in Backlog for the approved integration scope, with the live version scope limited as stated above.

## 64. Slow current active-request evidence and HTML grouping — offline checkpoint — 2026-11-08

This checkpoint extends the shared Slow report presentation. It does not change Top SQL collection, identity matching, findings, or database permissions.

The SQL Server `active_requests` Registry query now returns the request ID and a bounded `statement_sql_text` derived from `statement_start_offset` / `statement_end_offset` byte offsets in `sys.dm_exec_sql_text`. It keeps the original bounded batch text in JSON, marks statement truncation, and returns an explicit reason when the current statement offsets or text are unavailable. The `active_sessions` query already reads `sys.dm_exec_connections` once; it now also returns original login, Windows user, client interface, and client process ID. The Slow report fills only absent request-source fields from one unique row with the same `session_id`; duplicate session IDs are treated as ambiguous and are not used for identity enrichment.

The HTML report has a current-activity panel before blocker analysis. It presents each request separately with its SQL text, database/session/request identity, available execution-source fields, request-level time/resource metrics, wait, and blocker in one record. Multiple requests from one session remain separate. SQL Server batch text is not presented as the active statement when statement offsets exist but the statement projection is missing. An empty successful sample is distinguished from a failed or unknown sample. Other engines use only fields already exposed by their current collectors; no additional cross-engine Collector query was added. JSON retains the raw batch and native DMV fields alongside the statement projection.

`ISOLATED_OFFLINE_TEST`: focused Slow, SQL Server, HTML, and four-engine JSON/HTML Parity tests passed **221 tests**. Targeted Ruff passed; Strict MyPy passed for all **78 `dba` source files**. The complete default suite reported **1346 passed, 3 skipped, 9 failed**. All nine failures are in the pre-existing Top SQL HTML presentation worktree: those assertions still expect internal native identity labels in HTML, while the existing local presentation change omits them. This Slow checkpoint did not change that Top SQL presentation contract. No test failure was in the Slow/SQL Server current-request test set.

Real database evidence is `NOT_EXECUTED`. The shell reported Windows 10 and machine `[Windows lab host]`, but the PowerShell executable was under `[Codex-managed runtime path]`; this does not establish the authorized Windows host context. No Inventory asset was inspected for an E2E run, no credential-session status was queried, and no database or Docker connection was attempted. SQL Server 2022 live statement-offset behavior and active-request source values remain unverified on this worktree. `V091-P5-WORKBENCH-001` remains `IN_PROGRESS` in Backlog.

## 65. V091-P5-WORKBENCH-001 — separate current Slow diagnosis from cumulative Top SQL — 2026-11-09

`diagnose slow` no longer calls the Top SQL integration or emits its section in HTML or its payload in newly collected JSON. The retired `--include-top-sql` option and explicit `--metric` or `--top` on Slow return an argument error before Inventory access, with migration guidance in console and JSON output. The independent `diagnose top-sql` retains its ranking parameters and results. `active-sql` retains its row limit option.

The SQL Server `active_requests` Registry script no longer reads `sys.dm_exec_query_stats` or returns plan generation and match counts. It retains current DMV identities, statement offsets, statement and batch text, truncation indicators, and request runtime and wait evidence. Session identity and blocker analysis retain their existing rules. Top SQL Collectors, ranking SQL, and strict SQL/plan association rules for previously captured evidence were left in place. The other three engines retain their current Collector routes and incident context.

The nine earlier HTML failures reproduced together. Seven tests expected native identifiers in standalone HTML. The revised assertions verify that JSON preserves those identities, HTML keeps its statistics and container context, and native identities stay out of standalone HTML. The other two tested the retired Slow route and now verify that Slow does not collect or display cumulative Top SQL. Coverage also checks that rendering a legacy snapshot leaves its stored association evidence intact.

`ISOLATED_OFFLINE_TEST`: **489 focused tests passed**. Full pytest: **1359 passed, 3 skipped** with the real system test opt-in disabled. Ruff passed for tracked Python files. The broad `ruff check .` found five lint issues in the existing untracked load-test directory. Strict MyPy passed for 78 source files. `dba validate` passed for 4 example assets and 118 Registry scripts. `git diff --check` passed.

Real database E2E is `NOT_EXECUTED`. The PowerShell process was part of the Codex-managed runtime and did not establish authorized Windows host access. The unique test asset and credential-session gates were not attempted. The historical live evidence in §63 remains recorded for that checkpoint. Current-head live SQL Server behavior and four-engine real-report parity still require verification. Backlog retains `V091-P5-WORKBENCH-001` as `IN_PROGRESS`.

## 66. V091-P5-WORKBENCH-001 — SQL Server Slow session query and database error propagation — 2026-11-09

The reported SQL Server 2022 failure was native error 207 with SQLSTATE `42S22`. Both active session Registry variants now obtain `client_interface_name` from `sys.dm_exec_sessions`, including the missing-value check. `sys.dm_exec_connections` continues to provide the client network address. The SQL Server 2022 offline fixture asserts all ten requested fields with two distinct sessions and reversed request order.

The SQL Server query wrapper had omitted normalized driver details from general failures and timeouts. The four adapters now serialize the same sanitized error structure for Collector results and populate the existing JSONL fields from it. Tests exercise native SQL Server errors 207 and 229, PyMySQL numeric errors, psycopg SQLSTATE and diagnostic fields, and python-oracledb codes. Unknown codes and SQLSTATE values remain null.

The staged SQL Server, PostgreSQL and MySQL report builders use the version captured before any query can close the adapter. Oracle already captured its report context before collection. The CLI preserves successful samples and the first Collector error. JSON includes a separate report error when assembly or rendering fails. HTML and terminal output identify the failed Collector and show the sanitized vendor error. Tests also verify incomplete incident status and credential redaction.

`ISOLATED_OFFLINE_TEST`: **390 focused tests passed**. Full pytest reported **1371 passed and 3 skipped** with the real-system opt-in disabled. Ruff passed for tracked Python sources and the new regression test. Strict MyPy passed for 78 source files. `dba validate` passed for 4 example assets and 118 Registry scripts. `git diff --check` passed.

`WINDOWS_LOCAL_REAL_E2E`: **NOT_EXECUTED**. PowerShell ran from the Codex managed runtime, so the authorized host, unique asset and credential-session gates were not established. No database connection was attempted. P5 remains `IN_PROGRESS`.

### Windows SQL Server 2022 verification

Run the preflight in Windows PowerShell on the authorized host. Select the existing Inventory YAML for the one approved test asset. Confirm the actual host, project executables, approved Docker host and port, `environment=test`, and monitoring credential session before continuing.

```powershell
Set-Location C:\path\to\DBAToolKit
$repo = (Get-Location).Path
(Get-Process -Id $PID).Path
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
Resolve-Path .\.venv\Scripts\python.exe, .\.venv\Scripts\dba.exe
$dba = (Resolve-Path .\.venv\Scripts\dba.exe).Path
$sql = (Resolve-Path .\sql).Path
$testInventory = (Resolve-Path -LiteralPath (Read-Host 'Approved single-asset test Inventory YAML')).Path
& $dba --inventory $testInventory show sqlserver2022 --json
& $dba credentials status --json
```

Continue in the same PowerShell session after the gates pass. The unique output directory keeps reports and JSONL separate from earlier evidence.

```powershell
$verification = Join-Path $repo ('.tmp\slow-207-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $verification -ErrorAction Stop | Out-Null
Set-Location $verification
$connection = & $dba --inventory $testInventory --sql-root $sql test-connection sqlserver2022 --json |
    ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $connection.success -or $connection.version -ne '16.0.4305.5') {
    throw 'Test connection or expected SQL Server build did not pass.'
}
$check = & $dba --inventory $testInventory --sql-root $sql check sqlserver2022 --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $check.status -ne 'READY') { throw 'check did not report READY.' }
& $dba --inventory $testInventory --sql-root $sql diagnose sqlserver2022 slow --json --report slow.html |
    Set-Content -Encoding utf8 slow.json
if ($LASTEXITCODE -ne 0) { throw 'Slow returned a failure. Inspect slow.json.' }
$slow = Get-Content -Raw slow.json | ConvertFrom-Json
$sessions = $slow.report.details.samples | Where-Object collector -eq 'active_sessions'
if (-not $sessions.success) { throw 'active_sessions did not succeed.' }
```

Compare the request cards in `slow.html` to `all_requests` in `slow.json` by session and request ID. Compare source fields to the corresponding `all_sessions` row. A sample with no active request cannot verify live request/source parity.

To reproduce error 207 on the same verified asset, restore the invalid alias in a disposable copy of the read-only Registry query.

```powershell
$faultRegistry = Join-Path $verification 'registry-fault-207'
Copy-Item -LiteralPath $sql -Destination $faultRegistry -Recurse -ErrorAction Stop
$faultScript = Join-Path $faultRegistry 'sqlserver\active_sessions.sql'
$original = [IO.File]::ReadAllText($faultScript)
if ([regex]::Matches($original, '\bs\.client_interface_name\b').Count -ne 2) {
    throw 'Expected exactly two session aliases in the copied SQL.'
}
[IO.File]::WriteAllText($faultScript, $original.Replace('s.client_interface_name', 'c.client_interface_name'))
$example = Join-Path $repo 'examples\inventory\demo.yaml'
& $dba --inventory $example --sql-root $faultRegistry validate
if ($LASTEXITCODE -ne 0) { throw 'Fault Registry failed static validation.' }
& $dba --inventory $testInventory --sql-root $faultRegistry diagnose sqlserver2022 slow --json --report slow-207.html |
    Set-Content -Encoding utf8 slow-207.json
if ($LASTEXITCODE -ne 1) { throw 'Expected a failed Slow collection.' }
$fault = Get-Content -Raw slow-207.json | ConvertFrom-Json
if ($fault.collector_name -ne 'active_sessions' -or $fault.error_type -ne 'QueryFailed' -or
    $fault.error.sqlstate -ne '42S22' -or $fault.error.vendor_code -ne 207) {
    throw 'The original SQL Server error was not preserved.'
}
$fault.error | Select-Object error_type, database_type, driver, sqlstate, vendor_code, message
Get-Content .\logs\dba.jsonl | ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.sql_script -eq 'active_sessions' -and $_.vendor_code -eq 207 } |
    Select-Object sql_script, error_type, driver, sqlstate, vendor_code, sanitized_message
```

## 67. V091-P5-WORKBENCH-001 — SQL Server Slow WAITFOR classification — 2026-11-09

- Prior SQL Server 2022 evidence supplied by the user shows that `WAITFOR DELAY '00:00:30';` was captured with its SQL text and execution source. The prior diagnostic classified it as `WAITING_SQL` and reported `DEGRADED`. This evidence records the original behavior.
- `ISOLATED_OFFLINE_TEST` — SQL Server requests with both `command` and `wait_type` set to `WAITFOR` retain their SQL text, execution source, resource metrics and wait details. A standalone wait with sufficient evidence of no blocking or open transaction is excluded from the abnormal-wait and long-running findings. Missing or truncated blocking and transaction evidence keeps the result incomplete and the incident `UNKNOWN` when no independent issue is observed.
- Regression cases cover idle and short-running snapshots, WAITFOR with open transaction or blocking evidence, native lock, I/O and memory grant waits, the existing slow threshold, the blocking chain, and failed or incomplete collectors. A mixed snapshot retains the genuine abnormal wait in the finding, triage and incident summary while the WAITFOR stays in the current-request display. Unproven causes remain undetermined.
- Before changes, the focused baseline passed 181 tests. After changes, the focused suite passed 200 tests and full pytest passed 1390 tests with 3 skipped. Ruff, strict MyPy (78 source files), `dba validate` (4 example assets, 118 Registry scripts) and `git diff --check` passed.
- New `WINDOWS_LOCAL_REAL_E2E` — `NOT_EXECUTED`. This checkpoint used offline fixtures only. A live retest of the revised classification and the existing four-engine real-report and parity requirements remain open.

## 68. V091-P5-WORKBENCH-001 — SQL Server Slow mixed WAITFOR report consistency — 2026-11-10

- The supplied `sqlserver2022_slow_mixed_waitfor_blocking.html` records the pre-fix symptoms. The transaction table contains active rows while the incident KPI is blank. The root candidate has a transaction ID and confirmed identity quality but unknown observation and verification fields. The blocking graph shows a root and a victim while the priority table labels their blocking status unconfirmed.
- The SQL Server Slow incident KPI counts distinct transaction IDs in the existing unfinished user-transaction classification from the transaction collector. A complete empty sample yields zero. Failed, truncated or unidentifiable transaction evidence leaves the exact KPI unknown. Session open counts remain separate, and the transaction table retains the collected rows.
- The root candidate reuses the analyzer's observed and verified fields. Verification requires a complete session and transaction sample, a unique eligible transaction for the session, matching login time and a valid native transaction ID. An ambiguous or mismatched observation cannot establish ownership. Priority badges use the same observed blocking graph as the request and transaction sections. An observed edge establishes blocking participation; it does not establish transaction ownership or current identity for manual action.
- `ISOLATED_OFFLINE_TEST` — 191 focused baseline tests and 195 focused regression tests passed. Full pytest passed 1394 tests with 3 skipped. Coverage includes standalone WAITFOR, WAITFOR with an unfinished transaction, WAITFOR with downstream blocking, deduplicated transaction IDs, unavailable transaction evidence and JSON/HTML consistency. Ruff, strict MyPy, `dba validate` and diff check passed.
- `WINDOWS_LOCAL_REAL_E2E` — `NOT_EXECUTED` for this fix. The existing report was inspected without changing it. A fresh report from the authorized SQL Server 2022 test asset remains pending.

## 69. V091-P5-WORKBENCH-001 — Slow HTML workbench presentation — 2026-11-10

- `ISOLATED_OFFLINE_TEST` — Slow HTML now groups the incident overview, finding-backed diagnosis, active SQL, blocking, transactions, performance and advanced evidence. Request cards own current SQL and show a preview for longer text. The transaction table links to current activity, uses the collected transaction start and separates confirmed association from a same-session review link. Evidence paths, rules, sample windows and native details remain in the default-collapsed appendix. The independent diagnosis, CLI, JSON serialization, Collector, SQL Registry and manual-action safety contracts remain unchanged.
- SQL Server mixed-WAITFOR synthetic output is `reports/slow_workbench_synthetic_sqlserver_20261110.html`. It shows the fixture sessions 51 and 55, the 11-second downstream lock wait, transaction ID and actual fixture begin time. The diagnosis states that the statement which acquired the lock cannot be identified from the current WAITFOR. The original real HTML is unchanged. Edge opened the local fixture and produced a screenshot. The exact narrow-viewport probe did not complete.
- Focused pytest passed 330 tests across Slow, HTML, Incident, Triage, Oracle, MySQL and PostgreSQL. Full pytest passed 1403 tests with 3 skipped. Ruff, strict MyPy (78 source files), `dba validate` (4 example assets and 118 Registry scripts) and `git diff --check` passed. Automated parity checks verify that HTML mapping does not mutate the diagnosis or summary, and preserve native identities, transaction time and incomplete evidence.
- `WINDOWS_LOCAL_REAL_E2E` — `NOT_EXECUTED`. The terminal process was the Codex-managed PowerShell runtime. No local lab credential file, database or Docker endpoint was opened. P5 remains `IN_PROGRESS` while the new SQL Server 2022 real JSON/HTML acceptance and real-report parity across four engines remain open.

### Windows 本地复验命令

从已授权 Windows 宿主机打开 Windows PowerShell。准备既有隔离混合 WAITFOR 场景，并在下游请求处于锁等待时运行。诊断使用既有独立监控身份，测试驱动身份由实验室单独管理。

```powershell
Set-Location -LiteralPath 'C:\path\to\DBAToolKit'
$processPath = (Get-Process -Id $PID).Path
if ($PSVersionTable.PSEdition -ne 'Desktop' -or
    $processPath -notlike "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe") {
    throw 'Run from the authorized Windows host PowerShell.'
}
$dba = (Resolve-Path .\.venv\Scripts\dba.exe).Path
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$sql = (Resolve-Path .\sql).Path
& $python -c 'import sys; print(sys.executable)'
$testInventory = (Resolve-Path -LiteralPath (Read-Host 'Approved single-asset test Inventory YAML')).Path
$asset = & $dba --inventory $testInventory show sqlserver2022 --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $asset.enabled -or $asset.environment -ne 'test' -or
    $asset.db_type -ne 'sqlserver' -or $asset.host -ne '127.0.0.1' -or $asset.port -ne 1433) {
    throw 'The approved SQL Server 2022 test asset could not be confirmed.'
}
$session = & $dba credentials status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $session.status -ne 'UNLOCKED') {
    throw 'Confirm the existing monitoring credential session from this Windows host.'
}
$connection = & $dba --inventory $testInventory --sql-root $sql test-connection sqlserver2022 --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $connection.success -or $connection.version -ne '16.0.4305.5') {
    throw 'Connection or expected SQL Server build could not be confirmed.'
}
$check = & $dba --inventory $testInventory --sql-root $sql check sqlserver2022 --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $check.status -ne 'READY') { throw 'Test asset is not READY.' }
$output = Join-Path (Resolve-Path .\reports).Path ('slow-workbench-live-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $output -ErrorAction Stop | Out-Null
$html = Join-Path $output 'mixed-waitfor.html'
$json = Join-Path $output 'mixed-waitfor.json'
& $dba --inventory $testInventory --sql-root $sql diagnose sqlserver2022 slow --json --report $html |
    Set-Content -Encoding utf8 -LiteralPath $json
if ($LASTEXITCODE -ne 0) { throw 'Inspect the sanitized diagnostic JSON for the failure.' }
Get-Item -LiteralPath $html, $json | Select-Object Name, Length
```

在同一快照中核对真实会话、事务 ID、开始时间、根阻塞、受阻请求、锁等待时间和证据边界。HTML、JSON 与实验室产物只保存在本地。

## 70. V091-P5-WORKBENCH-001 — SQL Server Slow 事务分诊证据一致性 — 2026-11-10

- `ISOLATED_OFFLINE_TEST`。SQL Server 根会话事务分诊复用已有会话与事务关联结果，以及 SQL Server 空间诊断已有的 3600 秒活动长事务阈值。完整采样且关联已核验时，20 秒及 3599 秒为 `NOT_TRIGGERED`，达到 3600 秒为 `CONFIRMED`。持续时间缺失、关联歧义或事务采样截断时保留 `UNKNOWN`。
- 合成快照中的 Session 55 事务关联保持未核验。JSON 和 HTML 使用同一分诊结论，原始证据保持不变。主报告使用「根阻塞关联证据」，锁来源语句仍未确认。
- 串行定向测试 420 项通过，全量 pytest 1420 项通过、3 项跳过。Ruff、严格 MyPy、`dba validate` 和 `git diff --check` 通过。基准 HTML 的 SHA-256 保持 `1B238E24694E1370B3BB4DC8CB12EE303DDD58DAF595FDA690578B000E07D7FF`。
- `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。等待 DBA 在获准宿主机上验收。

## 71. V091-P5-WORKBENCH-001 — Slow HTML 第 06 节 SQL 资源消耗与等待分析 — 2026-11-11

- `ISOLATED_OFFLINE_TEST`。第 06 节按当前请求展示资源计数、等待和性能解释。SQL 摘要链接到第 03 节对应请求。SQL Server 使用请求级毫秒、读页和写入次数，逻辑读按 8 KiB/页换算。MySQL 使用采样语句耗时、检查行数、影响行数和可见等待。PostgreSQL 使用查询运行时间与可见等待。Oracle 单列请求运行时长估计和 `V$SQL` 子游标累计指标。零值保留，未取得的指标保持缺失。
- 脱敏样例为 `reports/slow_workbench_synthetic_sqlserver_resources_20261111.html`。会话 55 显示 `LCK_M_X` 等待 02:40:00，阻塞者为会话 51。会话 51 的 WAITFOR 运行 00:01:31，其已核验事务持续 02:40:00。取得锁的语句仍待核查。生成的 HTML 有两张资源卡，13 个页内链接均可定位。上一版合成报告与混合 WAITFOR 实机报告的 SHA-256 与修改前一致。
- 定向 pytest 340 项通过，全量 pytest 1424 项通过、3 项跳过。全量首跑的模拟 Top SQL 验收因沙箱临时目录权限失败，复跑把 Python 临时目录和 pytest basetemp 放在工作区内。跳过原因为 Windows 无 POSIX 权限位、当前进程令牌无法创建符号链接、实机系统测试需显式启用。Ruff、严格 MyPy（78 个源文件）、`dba validate`（4 个示例资产、118 个脚本）及 `git diff --check` 通过。
- `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。本轮仅验证 HTML 展示和同一诊断对象的 JSON/HTML 一致性。后续仍需 DBA 审阅和四库真实报告验收。

## 72. V091-P5-WORKBENCH-001 — Slow HTML 第 03–06 节展示收尾 — 2026-11-11

- `ISOLATED_OFFLINE_TEST`。第 03 节显示当前语句、执行身份、状态和请求运行时间，连接详情可展开。第 04 节显示会话角色、直接阻塞者、层级、状态和请求链接，原始阻塞边与等待资源可在附录查阅。第 05 节保留事务时间、标识、状态、身份核验和 SQL 链接。第 06 节按请求显示资源、等待和基于样本的中文解释，展示范围说明位于标题下。
- 脱敏样例为 `reports/slow_workbench_synthetic_sqlserver_p5_display_closeout_20261111.html`。会话 51 的写入采样值为 0 次，WAITFOR 请求运行 91 秒，事务已核验。会话 55 的写入未采集，CPU 为 0 ms，逻辑读为 2 页，物理读为 0 页，受会话 51 阻塞并出现 `LCK_M_X` 等待 02:40:00。样例的 13 个页内链接均有目标。Edge 157.0.4341.42 的桌面验证页显示两张资源卡。
- 定向 pytest 339 项通过，全量 pytest 1424 项通过、3 项跳过。Ruff、严格 MyPy（78 个源文件）、`dba validate`（4 个示例资产和 118 个 SQL 脚本）及 `git diff --check` 通过。原实机报告 `sqlserver2022_slow_mixed_waitfor_blocking.html` 的 SHA-256 保持 `D043F6DA2990BED74DDC7F4C1657837C928926AFD7471AB9DF548E7814CCFAE4`。
- `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。等待 DBA 审阅完整报告与四库真实报告验收。

## 73. V091-P5-WORKBENCH-001 — Slow HTML 展示冻结 — 2026-11-11

- `ISOLATED_OFFLINE_TEST`。第 06 节将 SQL Server CPU、逻辑读、物理读和写入标为当前请求自开始至采集时刻的累计值。当前等待时长沿用等待事件口径。会话 51 累计写入为 0 次，会话 55 的累计写入未采集。第 03、06 节普通 SQL 卡片省略通用提示徽标，异常徽标保留。第 05 节的「SQL Server 事务 DMV」链接至附录中的 `sys.dm_tran_active_transactions.transaction_begin_time` 来源说明。
- 新脱敏样例为 `reports/slow_workbench_synthetic_sqlserver_p5_final_presentation_20261111.html`。Edge 157.0.4341.42 检查了 1440×960、414×844 和 320×844 视口。含滚动条的浏览器视口宽度分别为 1440、414 和 320，页面内容宽度与可用宽度分别为 1425、399 和 305，折叠附录展开后仍无页面级横向溢出。字段和性能说明为 12px，表头与表格正文为 11px。Edge 生成的 7 页打印样张保留事务表、SQL 资源卡和完整来源路径，搜索控件和空结果提示不进入打印页。
- 定向 pytest 340 项通过，全量 pytest 1425 项通过、3 项跳过。回归覆盖四库指标口径和 JSON 原始对象不变。样例的 14 个页内链接均有目标，Edge 检查通过 SQL 跳转、来源跳转、复制文本和打印展开恢复。Ruff、严格 MyPy（78 个源文件）、`dba validate`（4 个示例资产和 118 个 SQL 脚本）及 `git diff --check` 通过。572 份既有 HTML 的 SHA-256 与执行前一致。原实机报告 SHA-256 为 `D043F6DA2990BED74DDC7F4C1657837C928926AFD7471AB9DF548E7814CCFAE4`。
- Slow HTML 第 03–06 节结构与视觉布局在本离线检查点冻结。后续优先验收 SQL Server 2022、MySQL 8.4、PostgreSQL 16、Oracle 23 的真实报告与 JSON/HTML 一致性。本轮 `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。

## 74. V091-P5-WORKBENCH-001 — SQL Server 2022 高并发报告定向修复 — 2026-11-11

- 既有实机证据来自 `reports/sqlserver2022_slow_20261111_193108.html`，SHA-256 为 `3a8af9a873f3cdf7378a083040a3f5e0138ee829ef99a648627131bb28e57251`。89 张活动请求卡与资源卡逐条对应。Q4 为 63 条、8,081 ms、305,776 页、48 条 RUNNABLE；Q2 为 18 条、473 ms、17,906 页、13 条 RUNNABLE；Q3 为 8 条、314 ms、13,156 页、6 条 RUNNABLE。共 67 条 RUNNABLE、22 条 RUNNING。原报告未找到配对 JSON。
- 原报告正文与复制文本逐条相同。静态读取三个 LoadTest 模板，89 条语句与模板相比分别只缺最后的右括号。旧采集 SQL 对非 `-1` 的结束偏移漏计包含的最后一个 UTF-16 码元。离线对照 Microsoft 的包含末尾示例，并用实际 Registry 截取表达式验证完整模板。新查询按字节切分，保留 `-1` 到批次末尾、语句偏移及 UTF-16 边界，显式标记超过 32 KiB 的文本。原始 SQL 字段结构保持原口径。 [sys.dm_exec_requests 示例 E](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-requests-transact-sql?view=sql-server-ver16) · [SUBSTRING](https://learn.microsoft.com/en-us/sql/t-sql/functions/substring-transact-sql?view=sql-server-ver16)
- 第 02 节新增有界高并发聚合。语句键由数据库 ID、批次句柄与起止偏移构成，缺少可信键的请求独立列示。指标为可见请求的累计值加总，缺失指标保留缺失及覆盖范围。RUNNABLE 指向待核验的 CPU 调度竞争，当前快照缺少实例 CPU 使用率和调度器运行队列。INDEX(0)、JOIN 条件中的 CONVERT、多表 JOIN、GROUP BY 与 ORDER BY 为人工复核线索。 [SQL Server 调度器 DMV](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-os-schedulers-transact-sql?view=sql-server-ver16)
- `ISOLATED_OFFLINE_TEST`。脱敏回放文件为 `reports/slow_workbench_synthetic_sqlserver_load_20261111.html`。请求数、状态与资源计数从旧报告重算，数据库、SQL 对象、会话 ID 和句柄为合成值。89 条 JSON、HTML 正文和复制文本逐条一致。三个真实模板的原始 DMV 偏移、采集后文本及真实 JSON/HTML parity 待新采样核验。
- 定向 pytest 466 项通过，全量 pytest 1440 项通过、3 项跳过。Ruff、严格 MyPy（78 个源文件）、`dba validate`（4 个示例资产、118 个脚本）及 `git diff --check` 通过。回归覆盖非 `-1` 包含末尾、`-1`、多语句、中文和代理对、长度上限、四库 HTML/JSON 语义及不完整样本。SQLite 仅执行移植的字节截取表达式，实际 SQL Server DMV 调用待实机验证。
- 修复后的 `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。当前进程为 Codex 管理的 PowerShell Core，宿主机门禁在连接前停止。验收脚本已通过 PowerShell 解析、宿主机门禁和 A–D 的合成场景断言。

### 授权 Windows 宿主机验收

在正常 Windows PowerShell 使用下列采集脚本。脚本只针对明确提供的单资产测试 Inventory 选择 `sqlserver2022`。它校验 loopback 测试目标、独立监控凭据会话、SQL Server 2022 指定构建和 READY 状态。每次诊断将同一快照的 HTML 与 JSON 写入独立本地目录。

```powershell
Set-Location -LiteralPath 'C:\path\to\DBAToolKit'
$approvedInventory = (Resolve-Path -LiteralPath (Read-Host 'Approved single-asset test Inventory YAML')).Path
$slowAcceptance = '.\scripts\acceptance\verify_sqlserver_slow_snapshot.ps1'
& $slowAcceptance -Inventory $approvedInventory -Scenario A -PreflightOnly
```

若资产有明确获准的运行时设置，在所有脚本调用中传入同一个 `-Settings <路径>`。

**A · 并发 SQL**。预检通过后在单独终端使用既有普通测试驱动账号。指定已经批准的现有配置路径并用静态读取器验证元数据，再启动已审阅的 LoadTest。每轮固定并发、持续时间与超时。先以 10 会话试跑，下列 60 会话采样限于已批准的实验室预算。未采到三个模板或未触发高并发规则时保留本轮证据。

```powershell
# 负载终端，同一授权 Windows 宿主机
Set-Location -LiteralPath 'C:\path\to\DBAToolKit'
$env:DBA_TOOLKIT_CONFIG = (Resolve-Path -LiteralPath (Read-Host 'Approved existing load-test config')).Path
& .\.venv\Scripts\python.exe -c 'import sys; from dba.lab_config import read_lab_database_config; c=read_lab_database_config(sys.argv[1], ''sqlserver''); assert c.host==''127.0.0.1'' and c.port==1433 and c.database==''AdventureWorks2022''' $env:DBA_TOOLKIT_CONFIG
if ($LASTEXITCODE -ne 0) { throw 'Load-test target did not match the approved lab.' }
& .\.venv\Scripts\python.exe .\DBAToolkit-LoadTest\run_sqlserver_load.py --sessions 60 --duration 25 --pause-ms 150 --connect-timeout 5 --query-timeout 20
```

```powershell
# 诊断终端，压测运行期间
$a = & $slowAcceptance -Inventory $approvedInventory -Scenario A
$a
```

**B · 非主动等待长 SQL**。用一个普通测试会话执行已审阅的业务型 SELECT，设置客户端查询超时并记录 SPID。在执行超过 10 秒且仍在运行时采集。验收检查其超过阈值、无上游阻塞、非 WAITFOR、语句文本完整。核对 CPU、逻辑读、当前等待和运行时长。若预算内未观测到超过 10 秒的业务请求，记录 `NOT_OBSERVED` 并保留现场结果。

```powershell
$workloadSpid = [int](Read-Host 'B test workload SPID')
& $slowAcceptance -Inventory $approvedInventory -Scenario B -WorkloadSessionId $workloadSpid
```

**C · 锁阻塞**。复用已审阅的实验室事务夹具。根会话在有界 WAITFOR 期间保留其未提交事务，下游 UPDATE 使用有限锁等待。记录两条会话的 SPID，在等待发生后采集，按原夹具路径结束并回滚测试事务。核对根身份、事务 ID、下游锁等待，以及当前 WAITFOR 与实际取得锁语句的区别。

```powershell
$rootSpid = [int](Read-Host 'C root test SPID')
$victimSpid = [int](Read-Host 'C victim test SPID')
$c = & $slowAcceptance -Inventory $approvedInventory -Scenario C -RootSessionId $rootSpid -VictimSessionId $victimSpid
$c
```

**D · 解除异常**。等待压测正常结束和测试事务回滚后重新采集，分别对照 A 和 C 的基线。确认活动请求数下降、测试 SQL 消失，旧阻塞根和事务 ID 不残留。

```powershell
& $slowAcceptance -Inventory $approvedInventory -Scenario D -BaselineJson $a.Json
& $slowAcceptance -Inventory $approvedInventory -Scenario D -BaselineJson $c.Json
```

在 DBA 原生客户端可补充以下只读调度器样本。记录多个时点的运行队列与宿主机 CPU 指标。SQL Server 2022 要求已有的 `VIEW SERVER PERFORMANCE STATE`，由 DBA 审核监控权限。

```sql
SELECT scheduler_id, cpu_id, current_tasks_count, runnable_tasks_count, work_queue_count
FROM sys.dm_os_schedulers
WHERE status = N'VISIBLE ONLINE'
ORDER BY runnable_tasks_count DESC;
```

## 75. V091-P5-WORKBENCH-001 — SQL Server 2022 实机门禁与 SQL 文本边界 — 2026-11-11

- 开始时为 `feature/top-sql-readable-report-20261108`、HEAD `f02b621b0e5c95d724dd89238d28c8170ed3faa3`。原有未提交修改与未跟踪验收脚本已保留。旧实机报告和 §74 脱敏回放的 SHA-256 与开始时一致。
- `WINDOWS_LOCAL_REAL_E2E` 为 `NOT_EXECUTED`。宿主机验证为 `BLOCKED`，因为当前进程来自 Codex 管理的 PowerShell Core。脚本在读取 Inventory、查询凭据元数据或建立 SQL 连接之前停止。本轮 A 基线、B 高并发、C 长 SQL 与主动等待、D 混合阻塞与解除均未执行。16.0.4305.5、`sqlserver2022`、`127.0.0.1:1433`、`master` 和 `dba_monitor` 是待宿主机核验的预期值。实机计数、聚合、采集完整性、同次报告和遗留会话均无本轮数据。
- `ISOLATED_OFFLINE_TEST` / `OFFLINE_PASSED`。补充四个精确上限回归。以 32 KiB 和多一个 BMP 码元为输入，各测试显式包含式结束偏移和 `-1`，同时覆盖零与非零起始偏移、后续语句隔离、中文与 HTML 转义。32 KiB 的末字符完整，32 KiB + 2 字节只保留前 32 KiB，JSON、HTML 正文、复制文本与截断标记一致。既有用例覆盖右括号、UTF-16 代理对、跨上限代理对、空文本和无效偏移。SQLite 执行现有 Registry 字节表达式的离线移植，SQL Server DMV 原始偏移和实际执行仍待宿主机核验。
- 定向 pytest 294 项通过。Ruff、Strict MyPy（78 个源文件）、`dba validate`（4 个示例资产、118 个脚本）及 `git diff --check` 通过。PowerShell 脚本通过解析和宿主机门禁验证。六份标记为离线的同对象 JSON/HTML 样本通过比较，覆盖空闲基线、高并发、长 SQL 与正常 WAITFOR、文本边界、混合阻塞、解除阻塞。保留旧测试会话的负向样本被拒绝。证据位于 `.tmp/p5-sqlserver-boundary-evidence-20261111/`，以及同目录层级的 `p5-sqlserver-boundary-pytest-20261111.log`、`p5-sqlserver-pair-verifier-20261111.log` 和 `p5-sqlserver-windows-host-gate-20261111.log`。
- 本轮改动限于验收脚本、边界测试和本地记录。采集 SQL、诊断规则、权限策略及冻结的 03–06 节布局保持原样。单次 RUNNABLE 仍仅作为调度竞争线索，持续 CPU 瓶颈待核验。请求累计 CPU 和逻辑读按样本加总。P5 保持 `IN_PROGRESS`。

### Windows 宿主机续跑命令

本节采用本轮的 A–D 场景名称。脚本沿用 §74 的参数值并增加 `Baseline`。只有在获准 Windows 宿主机的正常 Windows PowerShell 中运行。先验证本地测试资产、基础连接数据库、现有监控凭据的用户名与 SQL Server 构建。诊断一次同时生成 JSON 与 HTML，验证通过后在同一目录写入 `verification.json`。验证失败时保留已经生成的报告。

```powershell
Set-Location -LiteralPath 'C:\path\to\DBAToolKit'
$slowAcceptance = '.\scripts\acceptance\verify_sqlserver_slow_snapshot.ps1'
$labArgs = @{ Inventory = (Resolve-Path -LiteralPath (Read-Host 'Approved single-asset test Inventory YAML')).Path }
# 如果资产需要已有获准的运行时设置，追加 $labArgs.Settings 为该设置文件路径。
& $slowAcceptance @labArgs -Scenario Baseline -PreflightOnly

# A · 基线。测试负载未运行。
$baseline = & $slowAcceptance @labArgs -Scenario Baseline
$baseline
```

**B · 高并发**。A 通过后，在同一宿主机的另一终端用批准的普通测试驱动账号启动既有 LoadTest。先确认本轮并发和时长符合批准的实验室预算。驱动配置只通过现有机制使用，元数据检查不输出配置。

```powershell
Set-Location -LiteralPath 'C:\path\to\DBAToolKit'
$env:DBA_TOOLKIT_CONFIG = (Resolve-Path -LiteralPath (Read-Host 'Approved existing load-test config')).Path
& .\.venv\Scripts\python.exe -E -c 'import sys; from dba.lab_config import read_lab_database_config; c=read_lab_database_config(sys.argv[1], ''sqlserver''); assert c.host==''127.0.0.1'' and c.port==1433 and c.database==''AdventureWorks2022'' and c.user.casefold() not in (''sa'', ''dba_monitor'')' $env:DBA_TOOLKIT_CONFIG
if ($LASTEXITCODE -ne 0) { throw 'Load-test target or identity did not match the approved lab.' }
& .\.venv\Scripts\python.exe .\DBAToolkit-LoadTest\run_sqlserver_load.py --sessions 100 --duration 45 --pause-ms 100 --connect-timeout 5 --query-timeout 20
```

```powershell
# 诊断终端，负载稳定时采集。请求数取自快照。
$busy = & $slowAcceptance @labArgs -Scenario A
$busy
```

**C · 长 SQL 与主动等待**。在批准的测试库使用有限查询超时，执行一个已审阅的、预计超过 10 秒的业务型 SELECT。在另一普通会话运行独立有界 WAITFOR，保持两者同时可见。记录实际 SPID。无符合条件的样本时保留证据并记录未验证，按采集结果复核请求运行时间与累计 CPU。

```powershell
$longSpid = [int](Read-Host 'Business SQL test SPID')
$waitSpid = [int](Read-Host 'Independent WAITFOR test SPID')
$long = & $slowAcceptance @labArgs -Scenario B -WorkloadSessionId $longSpid -WaitforSessionId $waitSpid
$long
```

**D · 混合阻塞与解除**。复用已审阅且归属明确的隔离事务夹具。根会话在有界 WAITFOR 期间保留事务，下游更新使用有限锁等待。按夹具流程回滚并正常关闭测试会话，待 LoadTest 退出后再次采集。旧 Windows 模拟器含长时间 WAITFOR 及删除同名测试表的路径，当前未验证其运行对象归属。使用已经批准的有界夹具。

```powershell
$rootSpid = [int](Read-Host 'Blocking root fixture SPID')
$victimSpid = [int](Read-Host 'Blocked fixture SPID')
$blocked = & $slowAcceptance @labArgs -Scenario C -RootSessionId $rootSpid -VictimSessionId $victimSpid
$blocked

# 正常回滚并关闭测试会话后，分别核对阻塞与并发基线。
& $slowAcceptance @labArgs -Scenario D -BaselineJson $blocked.Json
& $slowAcceptance @labArgs -Scenario D -BaselineJson $busy.Json
```

保留每次采样的完整结果。对照已提交给驱动的已知 SQL 文本核对 Q2、Q3、Q4 的末尾右括号和偏移。实际 DMV 长文本边界只有在可稳定构造并核对原始字节时记录实机通过。若未能在授权宿主机验证指定资产或既有凭据，实机状态保持 `NOT_EXECUTED`。

## 76. V091-P5-WORKBENCH-001 — 四库双会话事务阻塞夹具 — 2026-11-12

`DBAToolkit-LoadTest` 本地新增四库 `run_*_blocking.py` 入口，共用事务回滚与连接关闭流程。SQL Server 对 `AdventureWorks2022.Production.ProductCategory` 的同一行执行可回滚更新，持锁会话在有界 `WAITFOR` 内保留事务。MySQL、PostgreSQL 和 Oracle 对各自样例表的同一行执行 `SELECT FOR UPDATE`。README 第 8 节记录单资产预检、负载与诊断双窗口操作、会话 ID 核对和解除阻塞复查。

`ISOLATED_OFFLINE_TEST`：四个入口的 `--dry-run` 成功，未访问配置或数据库。夹具和 `tests/test_lab_config.py` 定向 pytest 共 34 passed，其中新增 12 项覆盖场景预览、无效资产门禁、回滚顺序与中断关闭。新增 Python 文件 Ruff、Strict MyPy 通过，README 的 11 个 PowerShell 代码块语法检查通过。

`NOT_EXECUTED`：四库阻塞关系和解除后的真实采样仍待获准 Windows 宿主机验证。本轮未连接数据库、读取实验室凭据或更改产品诊断。§75 SQL Server A–D 实机验收仍待执行。

## 77. V091-P5-WORKBENCH-001 — SQL Server 请求状态与诊断耗时 — 2026-11-12

**既有实机报告复核。** `sqlserver2022_slow_20261111_211100` 的 HTML 中存在 `runnable`，并发概述也直接使用 `RUNNABLE`、`RUNNING`。同次 JSON 的采集时间戳间隔为 438.829 ms，原 `collection_ms` 为 438，`full_collection_ms` 为 1766，`total_report_ms` 为 2250。原完整流程的起点在 Inventory 加载前，早于应急采集，已包含连接准备和版本探测。`diagnosed_at` 来自诊断对象组装，至 `report_written_at` 的 537.081 ms 包含后续诊断处理和 HTML 生成，无法用作文件写入耗时。原 `report_write_ms` 固定为 null，`report_write_duration_ms` 已测量打开、写入和关闭文件，但受时钟分辨率与整数舍入影响。当前 Windows Python 的 `monotonic()` 分辨率为 15.625 ms，`perf_counter()` 为 0.0001 ms。

**修复口径。** SQL Server 状态统一显示为可运行、运行中、挂起、空闲，未知原生状态按原值展示，诊断 JSON 保留数据库原始状态。`collection_ms` 从应急采集开始到采集阶段结束，含交错的数据处理和分诊。`full_collection_ms` 从 Inventory 加载前计到诊断组装结束。`report_write_duration_ms` 从打开 HTML 文件到正文刷新完成，`report_write_ms` 保留为同值兼容字段。`total_report_ms` 从 Inventory 加载前计至正文刷新完成，计入 HTML 组装。计时使用单调高分辨率时钟，正耗时不足 1 ms 显示为 1 ms。计时字段回填、文件关闭、最终 JSON 序列化及标准输出在总耗时终点之后。`report_written_at` 仍记录文件成功关闭后的业务时间。没有采集的耗时使用 null 或「未测量」。Slow 的计时说明位于高级诊断附录，`disk-growth` 复用同一计时口径。

**历史文件核验。** 参考 HTML SHA-256 为 `5edcaeee9e185771806e3b8c8806378e00b8897e562558f41ee57bee65ec1e53`，JSON 为 `2ae98e371f8d0349215437342c89073fa119d11e32ea87a42cc1cbf3052cf856`，均与修改前一致。离线兼容性回归覆盖旧数值、null、缺失字段以及历史 0 ms。

`ISOLATED_OFFLINE_TEST`：修改前定向 pytest 284 passed，修改后 298 passed。新增用例覆盖四种状态、大小写、未知状态及转义、原始 JSON 状态不变、初始化与采集时间区间、短写入、写入失败清理、覆盖保护和 HTML/JSON 计时一致性。全量 pytest 1458 passed、3 skipped、0 failed。跳过原因分别为 Windows 缺少 POSIX 权限位、当前令牌无法创建符号链接、真实系统测试未启用。全量运行将临时目录设在工作区 `.tmp`，避开隔离环境默认临时目录的写入限制。Ruff、Strict MyPy、`dba validate`（示例 Inventory，118 个 SQL 脚本）、`git diff --check` 通过。

`NOT_EXECUTED`：本轮修复后的真实数据库复验。现有报告只作为问题复现依据，P5 状态以 Backlog 为准。

## 78. V091-P5-WORKBENCH-001 — Slow 离线报告按 V1 工作台原型适配 — 2026-11-12

**范围。** 以 `docs/design/DBAToolkit_Incident_Workbench_V1_Final_Prototype.html` 为界面基线，只修改 `slow_report.html`、Presenter 与共享 Renderer。报告仍为离线 HTML：页签、会话详情抽屉、人工处置参考弹窗、展开、检索、复制和打印均在页内完成，不连接数据库，不自动刷新，不切换样本。未修改任何 Collector、Registry SQL 或 JSON 结构；`ReportModel`、`HumanReportPolicy`、finding/evidence 关联与 ReferenceCommand 纯文本机制保持不变。原有 DOM 锚点顺序与 `#current-requests`、`#blocking-chain`、`#session-appendix` 等 ID 保留。

**口径。** SQL Server 请求级 CPU、逻辑读、物理读、写入标注「自请求开始累计」，并注明单次采集、不是采样区间增量；MySQL 检查行数和影响行数标注「当前语句截至采集」。Oracle 当前请求不再展示 V$SQL 子游标累计 CPU、Elapsed、Buffer Gets、Disk Reads 和 Executions，改为「未采集」并说明原因；JSON 中的原始 `sql_cumulative_*` 字段和 Top SQL 功能不变。PostgreSQL 请求级资源计数显示「不支持」。客户端源端口：PostgreSQL 展示 `client_port`，SQL Server 与 Oracle 显示「未采集」及原因，MySQL 说明端口包含在 `PROCESSLIST_HOST` 原值中。新增「执行计划状态」：每条当前请求按原生标识关联，计划状态均为「未获取」，并给出独立 `dba diagnose … plan` 命令；没有当前请求时不展示历史计划。新增「资源证据采集范围」，说明采样区间增量、实例级资源压力和主机资源均未采集，不显示为 0。版本缺失时实例标签显示「（版本未知）」。

`ISOLATED_OFFLINE_TEST`：定向 pytest（`test_html_reports.py`、`test_slow.py`、`test_slow_report_interactions.py`）180 passed。新增四库参数化用例覆盖计划状态、计划命令、端口状态、资源范围、连接地址与页签；无当前请求时的计划状态单独覆盖。Node VM 交互用例实际执行，覆盖页签切换、跳转时展开所在折叠块、会话抽屉、Esc 与遮罩关闭、处置参考克隆去除 ID、委托复制、检索和打印。全量 pytest 1452 passed、3 skipped、0 failed；HEAD `a84812c` 收集 1450 项，本轮收集 1455 项。跳过原因同 §77。Ruff、Strict MyPy、`dba validate`（4 个资产，118 个 SQL 脚本）、`git diff --check` 通过。

`ISOLATED_OFFLINE_TEST`（人工查看用样例）：用合成数据生成 `reports/offline-samples/slow_workbench_{sqlserver,oracle,postgresql,mysql}_synthetic.html`（目录被 `.gitignore` 忽略）。数据全部为合成夹具，不是数据库采样。在浏览器中检查了 SQL Server 总览、执行计划页、会话抽屉和 Oracle 资源页。

`NOT_EXECUTED`：真实数据库报告复验，包括 §75 SQL Server 2022 A–D 和 `scripts/acceptance/verify_sqlserver_slow_snapshot.ps1` 对新模板 DOM 的宿主机解析。

## 79. V091-P5-WORKBENCH-001 — Slow HTML 回归 V1 Demo 六页工作台 — 2026-11-12

**范围。** 在 §78 基础上，以 `docs/design/DBAToolkit_Incident_Workbench_V1_Final_Prototype.html` 为唯一界面基线，重写 `slow_report.html`。报告分为诊断总览、活跃会话、阻塞分析、当前执行 SQL、执行计划、资源与引擎诊断六页。本轮修改 `slow_report.html`、`presenters.py`、`html_renderer.py` 和相关测试，并在 `docs/TODO.md` 登记待开发项。Collector、Registry SQL、诊断规则、JSON 契约、权限与凭据体系均未改动。Backlog 状态未改。已保留的锚点包括 `#summary`、`#root-assessment`、`#current-requests`、`current-request-NNN`、`#blocking-chain`、`#manual-action`、`#transactions`、`#evidence` 和 `#session-appendix`，以及验收脚本依赖的 status-pill、hero-description、请求卡片首个 `<code>`/`data-copy` 和截断标记。§78 的「资源证据采集范围」(`resource-context`) 已由「资源概况」(`wb-resources`) 取代；「执行计划状态」改为按影响排序的 TOP 5，状态显示为「待开发」或「不支持」，不再使用「未获取」。

**已实现（仅使用已采集证据）。**
- **诊断总览**：KPI 卡、首要结论与优先级、业务影响 TOP 3（点击打开会话抽屉）、关键资源指标、实例与采集信息。总览不重复 SQL、事务或来源。
- **活跃会话**：列表（Session、状态、用户、主机、客户端、程序、运行时间、CPU、逻辑读、物理读、等待事件、阻塞者），支持检索与分类筛选；行点击打开抽屉，展示完整来源、事务与 SQL。
- **阻塞分析**：根阻塞横幅、分层阻塞关系图、根阻塞者详情（事务、来源、当前 SQL 及可靠来源的上一条 SQL、原始锁等待资源）、下游受阻会话表和人工处置参考弹窗。
- **当前执行 SQL**：按影响排序的列表，可检索；行点击切换右侧请求详情和资源卡。
- **执行计划**：左侧 TOP 5、右侧 SQL、计划标识与计划树占位，并附独立 `plan` 命令及复制按钮。
- **资源与引擎诊断**：CPU、内存、I/O、并发、采样方式、区间增量六张卡，以及按引擎的专项信号。

上一条 SQL 只取会话绑定的可靠来源：SQL Server 根阻塞者 `last_sql`、Oracle 根阻塞者 `previous_sql`、PostgreSQL 根阻塞者 `last_query` 和非 active 会话的 `query`。其他会话显示「待开发」或「未采集」。

**状态口径。** 只使用「待开发」（功能未实现）、「未采集」（功能存在但本次无数据）、「不支持」（引擎或版本不提供）三种状态，0 只用于真实采集到的 0。
- 显示「待开发」的项目：实例与主机 CPU/内存/I/O、区间增量、锁对象（库/表/索引）、锁模式、内嵌计划与运行统计（SQL Server、Oracle）、SQL Server/Oracle 非根会话及 MySQL 的上一条 SQL、Oracle 当前执行 CPU/读取、MySQL 单语句 CPU、高并发无主导慢 SQL 诊断和各引擎专项信号。
- 显示「不支持」的项目：PostgreSQL/MySQL 的计划，PostgreSQL 的 CPU/读取，MySQL 的逻辑读/物理读。

这些项目已登记在 `docs/TODO.md`「Slow HTML 工作台中显示「待开发」的能力」，区间增量和资源契约只引用 V091-P2-TOPSQL-DELTA-001 与 V091-P2-RESOURCE-CONTEXT-CONTRACT-001。

`ISOLATED_OFFLINE_TEST`：全量 pytest 1457 passed、3 skipped、0 failed，跳过原因同 §77。
- **更新的测试**：21 个原有用例按新结构更新断言，即 KPI 取值、计划表结构、资源概况、SQL 详情与资源卡位置和导航标题；数据不变式保持不变。
- **新增的用例**：
  - PostgreSQL、MySQL、Oracle 三个参数化用例，覆盖上一条 SQL 来源、计数器状态、资源与专项信号状态、总览不含 SQL、抽屉明细数量与会话筛选；
  - SQL Server 根阻塞者有、无 `last_sql` 两个用例，覆盖上一条 SQL 只出现一次 `<code>`、锁对象与锁模式为「待开发」以及受阻会话表。
- **Node VM 交互用例**：实际执行并已重写，覆盖页签与锚点跳转、展开全部、会话检索与分类筛选组合、SQL 行选择、键盘操作与检索、计划选择、抽屉克隆去除 ID、TOP 3 打开会话、抽屉内链接关闭并跳转、Esc 与遮罩关闭、处置参考弹窗、复制和打印前后状态恢复。
- **静态检查**：Ruff、Strict MyPy（78 个源文件）、`dba validate`（4 个资产，118 个 SQL 脚本）、`git diff --check` 通过，仅有行尾提示。
- **验收脚本**：静态核对 `scripts/acceptance/verify_sqlserver_slow_snapshot.ps1` 的 DOM 解析依赖，status-pill、hero-description、`current-requests` 至 `blocking-chain` 区间内的请求卡片顺序、首个 `<code>`/`data-copy` 和截断标记均保留；未在宿主机运行该脚本。

`ISOLATED_OFFLINE_TEST`（合成样例）：重新生成 `reports/offline-samples/slow_workbench_{sqlserver,oracle,postgresql,mysql}_synthetic.html`，大小分别为 89,679、68,028、67,943、68,291 字节，SHA-256 前 16 位为 `85190E69F81EAB37`、`5D6A450F79D37189`、`8CC78CD610980BA1`、`C9425658600B5671`。数据全部为合成夹具。本地浏览器检查了 SQL Server 六页与会话抽屉、MySQL 资源页和 PostgreSQL 执行计划页（「不支持」状态）。浏览器中按 Esc 关闭抽屉未能在自动化中确认，改由 Node VM 用例覆盖。

`NOT_EXECUTED`：真实数据库报告复验，§75 SQL Server 2022 A–D，以及验收脚本在宿主机上对新模板的实际解析。

## 80. V091-P5-WORKBENCH-001 — 资源诊断边界：数据库内部指标与主机指标分离 — 2026-11-12

**范围。** 按用户确认的资源边界，只调整资源诊断的展示和文档；六页布局、颜色、组件、Collector、Registry 和数据契约均未改动，Backlog 状态未改。主机 CPU、MEM、IO 不在 Toolkit 范围，不开发 Zabbix API、操作系统 Agent 或主机资源采集，报告中也不再显示为「待开发」。`docs/TODO.md` 删除了「实例与主机 CPU、内存、I/O 资源卡」和泛化的「数据库引擎专项信号」两项，「高并发无主导慢 SQL」一项收窄为只依据数据库内部证据，并新增资源指标边界说明。§79 中关于主机资源、引擎专项信号和高并发诊断显示「待开发」的描述，以本节为准。

**展示。** 资源页和总览改为「数据库内部资源」，卡片按当前请求的数据库等待计数：
- **CPU 调度等待**：SQL Server 为可运行或 SOS_SCHEDULER_YIELD，Oracle 为 Scheduler 等待类；
- **内存授予等待**：SQL Server 为 RESOURCE_SEMAPHORE；
- **I/O 等待**：SQL Server 为 PAGEIOLATCH_*/WRITELOG/IO_COMPLETION，PostgreSQL 为 wait_event_type=IO，MySQL 为 wait/io/*，Oracle 为 User/System I/O 且正在等待；
- 原有的并发、采样方式和区间增量（待开发，归属 V091-P2-TOPSQL-DELTA-001）三张卡保留。

引擎视图不提供某类等待时显示「不支持」，活动请求采样不完整时显示「未采集」，采样完整时 0 为真实计数。

**资源判断规则。** 同类等待的请求不少于 2 个时，显示「数据库侧观测到资源竞争迹象」，并提示结合 Zabbix 或主机 CPU、MEM、IO 监控人工核实，同时说明单次采样不能确认容量瓶颈。未达到该条件时只显示「数据库侧未观测到足以判断资源瓶颈的竞争证据」；采样不完整时不给出判断。任何情况下都不给出扩容建议。引擎专项信号只保留有真实值或已有独立命令的项目，即 SQL Server 内存授予（memory-grant 命令）、PostgreSQL idle in transaction 计数和 WAL/复制槽（已有诊断命令）。其他引擎显示「本报告未提供该数据库的专项信号」。

`ISOLATED_OFFLINE_TEST`：全量 pytest 1460 passed、3 skipped、0 failed，跳过原因同 §77。新增 SQL Server 参数化用例覆盖三种情况：I/O 竞争迹象、证据不足和采样不完整。断言包括字段值、判断文本在总览和资源页均出现、不出现主机指标卡、不出现「扩容」。已有的四库用例更新为新卡片状态。Ruff、Strict MyPy（78 个源文件）、`dba validate`（4 个资产，118 个 SQL 脚本）、`git diff --check` 通过。重新生成的四个合成样例中，SQL Server 为「0 个请求」及「证据不足」；其余三库的合成夹具不含采样元数据，显示「未采集」且不给出判断。各样例均不含主机指标卡或「扩容」。样例大小分别为 88,990、67,407、67,635、67,603 字节，SHA-256 前 16 位为 `CCA9484AD35D9B29`、`5F09DB20E1C8A1FC`、`7BDF779D8010069A`、`11B0090216FAB558`。

`NOT_EXECUTED`：真实数据库复验；本轮未做浏览器视觉复查（仅文本与 DOM 断言）。

## 81. V091-P5-WORKBENCH-001 — 独立并发事务阻塞脚本

`DBAToolkit-LoadTest` 的四个阻塞入口现在从同目录 `local_config.py` 读取本机样例库的连接信息。启动负载无需 Toolkit CLI、Inventory、项目设置或监控凭据会话。`--sessions 100 --duration 45` 启动一个未提交的持锁事务及 99 个等待会话。`--role holder` 和 `--role waiter` 可在多个 PowerShell 窗口分开运行。持锁方回滚后，等待方完成冲突语句并各自回滚。README 第 8 节提供两种运行方式。

`ISOLATED_OFFLINE_TEST`：四库 100 会话预览及 PostgreSQL 两种分离角色预览均通过，使用 `python -S` 验证入口无需安装 Toolkit 即可启动预览。阻塞脚本与静态配置读取器定向 pytest 40 passed，覆盖仅使用合成 `local_config.py`、拒绝非本机或非样例库目标、并发等待及中断回滚。Ruff、Strict MyPy、README 的 PowerShell 语法检查和 `git diff --check` 通过。

`NOT_EXECUTED`：真实数据库阻塞与解除验证。实际本地配置和凭据未读取。

## 82. V091-P5-WORKBENCH-001 — SQL Server 请求状态分类与高并发/阻塞去重 — 2026-11-12

**问题来源。** 真实报告 `reports/sqlserver2022_slow_20261112_221142.html`（高并发）和 `reports/sqlserver2022_slow_20261112_221745.html`（阻塞）没有对应 JSON，本节据 HTML 分析。逐请求卡片已正确显示「挂起」，但并发聚合只统计可运行和运行中，其余 100 条显示为「其他或状态未采集」。`dba/slow.py` 只做原始小写字符串比较，没有 SUSPENDED 或 UNKNOWN 的计数。HIGH_CONCURRENCY 仅按请求数不小于 `high_concurrency_threshold` 触发，与阻塞图无关，所以在阻塞堆积中与 BLOCKING 重复出现。

**修复。**
- `sqlserver_request_status` 只规范化请求的 `status` 列：running、runnable、suspended、sleeping、background 映射为大写状态，NULL、缺失或无法识别的值记为 UNKNOWN，不使用 `wait_type` 推断状态。
- `details.concurrency` 新增以下字段，原有字段保持不变：
  - `request_status_counts` 和 `wait_type_counts`（LOCK、WAITFOR、OTHER、NONE）。两者分别统计，各自之和等于请求数；
  - `running_requests`；
  - `requests_in_blocking_graph`、`blocking_graph_complete` 和 `high_concurrency_explained_by_blocking`。
- 仅当同时满足以下条件时，不再生成 HIGH_CONCURRENCY，请求堆积改为计入 BLOCKING 的影响范围（在 BLOCKING 证据中追加活动请求数、图内请求数和阈值）：
  - 存在被阻塞请求；
  - 活动请求采样完整，且阻塞图没有异常；
  - 每条活动请求都在阻塞图中；
  - 请求数达到原有阈值。
- 未新增阈值，Finding ID 与 WAITFOR 和根阻塞可信度规则均未改动。
- 阻塞图不完整、存在异常，或有不在图中的请求时，保留 HIGH_CONCURRENCY，并在其证据中记录图内和图外请求数。
- HTML 的并发聚合、当前 SQL 列表摘要和资源页并发卡读取与 JSON 相同的计数，未知状态显示为「状态未知」。
- 其他引擎的逻辑未改动。

**行为变化。** 在场景 B（完整阻塞图覆盖全部请求）中，「高并发 SQL 聚合分析」小节和高并发问题不再出现。请求状态与等待类型计数保留在当前 SQL 列表摘要和资源页中。

`ISOLATED_OFFLINE_TEST`（合成夹具，非真实采集）：新增 `tests/test_slow_status_concurrency.py`，共 18 个用例。
- **A**：85 条请求（可运行 69、运行中 16），无阻塞，CPU 调度等待 69，101 个会话不计为请求。
- **B**：100 条请求全部挂起，根阻塞者为 55，被阻塞 99，LCK_M_X 99 条，WAITFOR 1 条，无重复 HIGH_CONCURRENCY。
- **C**：分别为另有 60 条独立可运行请求、活动请求截断、阻塞图异常三种情况，均保留 HIGH_CONCURRENCY。
- **状态规范化**：9 种取值。
- **D**：状态缺失记为 UNKNOWN，不推断状态，采样完整与截断两种情况下完整性均正确。
- **E**：在 A 和 B 中核对 HTML 与 JSON 的总数、状态、等待、根阻塞与被阻塞数、问题与严重度、结论和完整性是否一致。

`test_concurrency_and_ranking` 的精确期望字典只追加了新字段，原有断言未删改。全量 pytest 1478 passed、3 skipped、0 failed。Ruff、Strict MyPy（78 个源文件）、`dba validate`（4 个资产，118 个 SQL 脚本）和 `git diff --check` 通过。

生成的合成报告位于 `reports/offline-samples/`，JSON 已对 `credential_alias` 脱敏：

| 文件 | 字节 | SHA-256 前 16 位 |
|---|---|---|
| `slow_status_fix_high_concurrency_synthetic.html` | 537,204 | `476CF063664E3B76` |
| `slow_status_fix_high_concurrency_synthetic.json` | 56,950 | `163BE31C29699959` |
| `slow_status_fix_blocking_synthetic.html` | 674,290 | `F9F35BE79ABC4432` |
| `slow_status_fix_blocking_synthetic.json` | 202,190 | `65B97F87D4AAB5C8` |

`NOT_EXECUTED`：在 SQL Server 2022 上重新采集两种真实场景，并核对同次采集的 HTML 与 JSON。原两份真实报告没有 JSON，无法离线重渲染。

## 83. V091-P5-LOCK-OBJECT-SQLSERVER-001 — SQL Server 锁对象解析 — 2026-11-12

**基线。** 分支 `feature/top-sql-readable-report-20261108`，HEAD `a84812c`，开始时保留了原有未提交修改与未跟踪文件。Backlog 中没有同类任务，因此新登记为 `V091-P5-WORKBENCH-001` 的子任务，与资源上下文契约任务没有冲突。

**根因。** Slow 只从 `sys.dm_exec_requests.wait_resource` 取得等待方的原始资源字符串，没有采集 `sys.dm_tran_locks`。因此无法得到对象名，也无法区分持有方和等待方的锁模式，HTML 中这两项显示「待开发」。

**实现。**
- 新增经审查的只读 Registry 脚本 `lock_resources`，`max_rows` 2000，超时 10 秒。
  - 只读取存在 WAIT、CONVERT 或低优先级等待请求的资源，以及这些资源上的全部请求。
  - 资源身份包括资源类型、数据库 ID、关联实体 ID、资源描述和锁分区。
- 对象映射规则：
  - OBJECT 的实体 ID 就是 object_id，名称来自 `OBJECT_NAME`/`OBJECT_SCHEMA_NAME(id, resource_database_id)`，这两个函数接受数据库 ID，不需要动态 SQL。
  - KEY、PAGE、RID、HOBT、OIB 通过 `sys.partitions.hobt_id` 精确关联。
  - ALLOCATION_UNIT 先查 `sys.allocation_units`：type 1、3 按 hobt_id 关联分区，type 2 按 partition_id 关联。
  - 再由分区关联 `sys.objects`、`sys.indexes` 与 schema。
  - 所有目录视图的关联条件都限定 `resource_database_id = DB_ID()`。连接数据库以外的 HoBT 或分配单元资源明确降级，不切换数据库，不扫描实例。
- 两个 SQL Server Slow 配置（2008 R2 与 2012–2022）都把它路由为最后一个可选采集器，仅在完整阶段采集，不进入应急首轮。
- 结果写入 `details.lock_resources`：
  - 记录状态，以及原生资源字段、对象、解析结果与原因；
  - 列出每条请求的会话、模式、状态与角色（持有、等待、转换中、未知）；
  - 对等待方，记录其直接阻塞者是否持有同一资源；
  - 记录未匹配的锁等待。
- 每个根阻塞者增加 `held_lock_resource_ids`。HTML 阻塞页的「锁对象与影响范围」卡片和 CLI 根阻塞候选使用同一组文本，原有的「锁等待资源（原始值）」保留。
- 锁证据单独记录完整性：失败、截断或缺失只影响锁对象字段，不改变原有阻塞、事务、根阻塞、人工处置和总体完整性结论。CLI 出错时也不再用锁采集失败替代真正的错误。
- 部署权限文档补充了锁 DMV 与元数据可见性边界，未新增任何授权。

**测试调整。** 两项已有断言原先把 SQL Server 锁对象和锁模式固定为「待开发」，现改为「未采集」并附原因；这些夹具没有锁 DMV 样本。CLI 测试中允许执行的脚本清单加入了 `lock_resources`。其余已有断言没有改动。

`ISOLATED_OFFLINE_TEST`（合成夹具，非真实采集）：
- 新增 `tests/test_sqlserver_lock_resources.py`，共 40 个用例。
  - T1–T14 全部覆盖：OBJECT、KEY、PAGE/RID、HOBT/OIB、ALLOCATION_UNIT 的 5 种类型值、堆表、分区表、跨数据库（含 SQL 中每个目录关联都受数据库限定的静态检查）、元数据不可见、HoBT 缺失、8 种锁状态与持有/等待/转换分离、多资源不合并、未知或非对象资源类型。
  - 同一份 JSON 生成的 HTML 与 CLI 文本一致。
  - 锁证据缺失、失败或为空时，发现项、根阻塞、阻塞图、事务、可见性与完整性都与无锁证据的基线一致。
  - 截断和未匹配的锁等待都会标记关联不完整。
  - 版本路由校验通过，且只路由到 SQL Server。
- 全量 pytest 1518 passed、3 skipped、0 failed。Ruff、Strict MyPy（79 个源文件）、`dba validate`（4 个资产，119 个 SQL 脚本）、`git diff --check` 通过。
- 本地浏览器查看了已解析样例的阻塞页卡片。

合成样例位于 `reports/offline-samples/`，JSON 已对 `credential_alias` 脱敏：

| 文件 | 字节 | SHA-256 前 16 位 |
|---|---|---|
| `slow_lock_object_resolved_synthetic.html` | 89,089 | `EDB7D7F51D718B29` |
| `slow_lock_object_resolved_synthetic.json` | 48,298 | `8A8F47B24F3AB249` |
| `slow_lock_object_resolved_synthetic.txt`（CLI） | 3,952 | `164541605F0FF997` |
| `slow_lock_object_unresolved_synthetic.html` | 89,400 | `1A7431581367C5B5` |
| `slow_lock_object_unresolved_synthetic.json` | 50,150 | `7DBDC437F50123F7` |
| `slow_lock_object_unresolved_synthetic.txt`（CLI） | 4,263 | `F38C9DA7653FD1E7` |

**版本与权限边界。** 2008 R2–2019 仅为语法与路由层面的兼容目标，没有实机证据。§75 记录的待核验资产连接数据库为 `master`，而实验室阻塞负载位于 `AdventureWorks2022`。按本节规则，该负载产生的 KEY 锁会显示「资源位于其他数据库」，不会给出表名。只有资产连接到资源所属数据库，且监控账号在该库具备元数据可见性时，才能解析到表和索引。是否调整资产或授权由用户决定，Toolkit 未做任何更改。

`NOT_EXECUTED`：SQL Server 2022 真实阻塞 E2E，包括解析到具体库、表和索引，持有锁与等待锁，跨库或元数据不可见时的降级，以及同次采集的 HTML、JSON 与 CLI 一致性。

## 84. SQL-TIMEOUT-CONFIG-002 — 全局诊断 SQL 超时配置与有效超时计算 — 2026-11-13

**证据类型：** `ISOLATED_OFFLINE_TEST`（Windows 本机 `.venv`，Fake 驱动与单元测试；未连接任何数据库）。基线 HEAD `a84812c`，工作树含此前未提交的 P5 修改。

**范围。** 依用户 2026-11-13 批准的 C-11：新增 `diagnostic_sql_timeout_seconds`（默认 30、范围 1..60，仅 `diagnostics:` 段）；有效超时 = min(脚本 timeout_seconds, 全局值[, 可选的 query_timeout/call_timeout 上限])；`SqlDeadline` 绝对期限基础实现（未接入 Fetch）。四个 Adapter 改用共享解析；本机 `config/runtime.yaml` 删除 10 秒 query_timeout/call_timeout（用户选择；该文件被 git 忽略，新部署由代码默认值 30 秒生效）。

| 检查 | 结果 |
|---|---|
| `tests/test_sql_timeout.py`（新增） | 74 passed |
| 四引擎 Adapter 超时接入测试（新增） | 12 passed |
| 完整 pytest | 1604 passed，3 skipped |
| Ruff | All checks passed |
| MyPy strict（80 个源文件） | 无问题 |
| `dba validate` | 4 个资产，119 个 SQL 脚本通过 |
| `git diff --check` | 无空白错误 |

**覆盖的断言。** 默认 30 秒；较短脚本限制保留；全局值为上限；配置的旧上限只能缩短；非法值（0、61、布尔、字符串、null、浮点）被拒绝；引擎段和 Inventory 不能重定义全局值；`diagnostics:` 段可单独或与 slow 阈值一起配置；代码默认设置下 119 个脚本有效超时均为 min(脚本, 30)；本机 `config/runtime.yaml`（被 `.gitignore` 忽略，不随仓库发布）经一次性加载核对，四引擎全局值均为 30 且无旧上限，该核对不属于自动化测试；Deadline 在 Execute 与后续 Fetch 间共享，不重新获得完整时长；SQL Server/Oracle 按脚本下发，PostgreSQL/MySQL 连接级值与审计 `timeout_seconds`、`effective_timeout_seconds` 一致。

**测试调整。** `tests/test_sqlserver_top_sql_acceptance.py` 的设置替身由 `SimpleNamespace` 改为真实 `SQLServerSettings(query_timeout=10)`，因为验收脚本现在调用共享解析方法；超时值不变。

**行为变化。** 默认部署下 SQL Server 与 Oracle 的 3 个 Top SQL 脚本（声明 15 秒）实际下发值由 10 秒变为 15 秒。PostgreSQL/MySQL 连接级值仍为 5 秒。

`NOT_EXECUTED`：任何真实数据库执行；超时分类、Fetch 期限接入、PostgreSQL 网络保护、MySQL `max_execution_time` 与 `KILL QUERY`、数据库端取消验证（后续 `SQL-TIMEOUT-*` 任务）。

**人工验收决定（2026-11-13）。** 用户正式接受 `SQL-TIMEOUT-CONFIG-002` 的上述实现与配置决定：全局默认 30 秒；有效超时取单脚本、全局及可选更严格上限中的最小值；SQL Server/Oracle Top SQL 保持 15 秒；不恢复本地 runtime.yaml 的 10 秒限制；PostgreSQL/MySQL 当前 5 秒限制暂时保留。CONFIG-002 状态依 Backlog 规范更新为 `DONE`，父任务 `SQL-TIMEOUT-001` 仍为 `IN_PROGRESS`。本人工验收只依据已记录的实现和历史证据，不表示本轮重新执行了 §84 中的测试；§84 的 `1604 passed, 3 skipped` 等结果继续标记为原有 `ISOLATED_OFFLINE_TEST` 证据。

## 85. SQL-TIMEOUT-CLASSIFY-003 — 四种数据库错误与取消分类 — 2026-11-13

**证据类型：** `ISOLATED_OFFLINE_TEST`（Windows 本地 `.venv`，Fake Drivers/合成异常；未连接真实数据库）。

**实现范围。** 在现有 `DatabaseErrorDetail` / `ToolkitError.database_error` 中增量添加 `error_category` 和 `timeout` 证据对象；未创建并行错误体系，未修改 `SqlDeadline` 或全局有效超时算法。超时证据包含 Execute/Fetch 阶段、已应用/有效/脚本超时秒数、实际耗时、取消状态、连接处置、相对 SQL 脚本路径及适用的取消机制和原因。原有数据库类型、驱动、原生错误码、SQLSTATE、分类、消息、detail/hint/context 字段保留。相同的错误对象由 HTML、JSON、CLI 与 JSONL 路径呈现；固定机密与凭据继续脱敏，数据库驱动原始消息以清理后的形式保留。

**分类规则。**

- SQL Server：查询阶段 HYT00 → `TIMEOUT`，记录实际 Execute/Fetch 阶段及驱动报告；连接阶段 HYT01 → `TIMEOUT`，记录 `execution_phase=Connection`、连接超时机制，取消状态为 `NOT_APPLICABLE`。两者均不宣称已确认数据库停止；HY008 → `CANCEL_STATUS_UNKNOWN`；SQLSTATE 08 类 → `CONNECTION_LOST`；已知权限拒绝原生码 → `PERMISSION_DENIED`；其余查询错误 → `SQL_EXECUTION_ERROR`。
- PostgreSQL：57014 始终表示服务端确认 query_canceled，但不单独说明原因。服务端原始诊断消息明确报告 `statement timeout` / `statement_timeout` 时，才归类为 `TIMEOUT` 并保留已确认取消；明确报告用户请求或恢复冲突时保留对应原因。其余情况保持 `CANCELLED_CONFIRMED`、原因未知并保留脱敏后的原始错误，不根据配置阈值和耗时推断来源。08 类 → `CONNECTION_LOST` + 取消未确认；客户端网络超时且无服务端 57014 时 → `TIMEOUT` + `CANCEL_STATUS_UNKNOWN`。
- MySQL：3024 → `TIMEOUT` + 服务端 `max_execution_time` 确认；1317 → `CANCELLED_CONFIRMED`（服务端报告查询中断，取消来源未知；不归因于 Toolkit，也不声称执行了 KILL）；2013/2006 → `CONNECTION_LOST` + 取消状态未知；1205 → `TIMEOUT`；客户端 socket timeout → `TIMEOUT` + 服务端停止未确认。没有执行 KILL 或新增取消机制。
- Oracle：DPY-4024 → `TIMEOUT` + `DRIVER_REPORTED`；DPY-4011/DPY-1001/驱动明确报告 session dead → `CONNECTION_LOST` + 取消未确认；ORA-01013 → `CANCELLED_CONFIRMED` 且取消来源未知；已知权限错误 → `PERMISSION_DENIED`；code=0 不会单独推导超时/取消。
- `UnsupportedVersion` 映射为 `VERSION_UNSUPPORTED`；普通未识别数据库执行错误映射为 `SQL_EXECUTION_ERROR`。已应用适配器错误路径会记录连接是否已丢弃；关闭失败记为 `UNKNOWN`。保留当前适配器遇到查询错误时关闭连接的既有生命周期行为。

**测试与验证。**

| 检查 | 结果 |
|---|---|
| 初始分类测试轮次 | 34 passed；该结果早于本节末尾的最终验收前核对 |
| 最终验收前针对性核对 | 49 passed；该结果早于本轮 PostgreSQL 来源判定修正 |
| 全量 pytest（本轮最终验证） | **1650 passed，3 skipped，0 failed** |
| 完整 pytest（此前实现检查点） | 1640 passed，3 skipped；保留为历史结果 |
| Ruff（`dba`、`tests`） | All checks passed |
| Strict MyPy | 80 个源文件，无问题 |
| `dba validate` | 4 个资产、119 个 SQL 脚本通过 |
| `git diff --check` | 通过；仅有 Git 既存 LF→CRLF 提示 |

检查属于 Fake/合成离线验证，不是真实数据库端取消验证。原有 **1640 passed，3 skipped** 和先前 **49 passed** 均属于本轮最终验证之前的检查点；§84 的 **1604 passed，3 skipped** 仍是 CONFIG-002 的历史结果。此次最终复核发现 PostgreSQL 57014 曾在仅配置阈值与耗时达到时被推断为 `statement_timeout`；现已改为要求服务端诊断消息提供该原因证据，否则保留 `CANCELLED_CONFIRMED`、原因未知。最终全量 pytest **1650 passed，3 skipped**；Ruff（`dba`、`tests`）、Strict MyPy（80 个源文件）、`dba validate`（4 个资产、119 个 SQL 脚本）和 `git diff --check` 全部通过。没有连接数据库，系统测试 opt-in 已关闭；没有读取真实凭据、执行 GRANT/REVOKE/KILL、提交、推送或发布。此前工作区未提交内容均保留。

**未实现与边界。** 在本节实现检查点，`SqlDeadline` Fetch 接入和 PostgreSQL 客户端网络保护仍属 `DEADLINE-004`；MySQL `max_execution_time`/受控 `KILL QUERY` 仍属 `MYSQL-005`；各引擎真实服务端停止确认仍属后续取消验证任务。HYT00 与 DPY-4024 记录为驱动报告；MySQL 2013、网络错误和 socket 超时均不证明数据库端查询停止。未做真实 E2E，标签为 `NOT_EXECUTED`。CLASSIFY-003 代码实现时在 Backlog 标为 `CODE_COMPLETE`；其后用户已正式验收，Backlog 现为 `DONE`。父任务 `SQL-TIMEOUT-001` 继续为 `IN_PROGRESS`。

## 86. SQL-TIMEOUT-DEADLINE-004 — 四种数据库 Execute+Fetch 共享绝对 Deadline — 2026-11-13

**证据类型：** `ISOLATED_OFFLINE_TEST`（受控单调时钟、Fake Drivers 与合成错误；未连接真实数据库）。

**实现范围。** 在已经验收的 CONFIG-002 `SqlDeadline` 和 CLASSIFY-003 `database_error` 基础上增量接入 SQL Server、Oracle、PostgreSQL、MySQL 的单条诊断 SQL 执行流程。一条 SQL 从 Execute 开始到所有 Fetch 完成共用同一绝对 deadline；每次 Fetch 前检查剩余预算，不重新获得完整超时。Execute 后已耗尽时不 Fetch；Fetch 超时会通过现有 shared error 结构记录 `TIMEOUT`、阶段、有效/执行超时证据、取消状态未知和连接处置，并关闭/丢弃状态不确定的连接。未重构 Collector 或错误体系。

**四库行为和边界。**

- SQL Server：在新建 statement cursor 前应用本条 SQL 有效时间预算；Execute 和 Fetch 共享逻辑 deadline，Fetch 前检查剩余量。HYT00 仍按驱动报告处理；本地 deadline 耗尽不声称服务端已停止。ODBC 规范说明 SQLFetch 也可返回 HYT00，且该超时与 `SQL_ATTR_QUERY_TIMEOUT` 关联，故保留 Fetch 阶段的驱动超时分类。[SQLFetch Function — ODBC API Reference](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlfetch-function?view=sql-server-ver17)
- Oracle：Execute 前及每次 Fetch 前根据同一 deadline 的剩余毫秒数动态设置 `call_timeout`，避免多次 round trip 重置完整预算；本地 deadline 到期时关闭连接，取消状态保持未确认。
- PostgreSQL：连接保留现有 `statement_timeout` 上限（取 REQUIRED 脚本配置的最严格值）；若单条 SQL 的有效 Deadline 更短，则执行前通过固定 `pg_catalog.set_config` 将服务端阈值收紧到同一个值，并用 Deadline 限制 psycopg 同步网络等待。没有实现协议级 CancelRequest；服务端返回 57014 才算服务端确认取消，本地等待到期则 `CANCEL_STATUS_UNKNOWN` 并丢弃连接。现有 5 秒连接级限制保留。
- MySQL：对客户端 socket 读写按共享 deadline 重新设定剩余等待上限，Fetch 阶段通过同一个 deadline 检查；超时为客户端等待到期，不能证明 MySQL 停止查询，连接会关闭/丢弃。保留现有 5 秒连接级限制；未实现 `max_execution_time`、控制连接或 `KILL QUERY`，这些仍属于 MYSQL-005。

**自动化测试覆盖。** 新增受控 fake-clock/fake-driver 测试，覆盖正常 Execute、Execute 消耗部分预算后 Fetch 仅使用余量、多次 Fetch 不重置、Execute 完成时 deadline 已耗尽、Fetch 和多批次累计耗时耗尽、脚本上限低于全局及全局低于脚本的有效值、四个 Adapter 的剩余时间应用和超时连接丢弃，以及超时后 HTML/JSON/CLI/JSONL 保留先前有效结果并一致输出分类/脱敏信息。没有用 sleep 作为唯一的驱动机制验证，也未连接真实数据库。

| 检查 | 结果 |
|---|---|
| 全量 pytest | **1663 passed，3 skipped** |
| Ruff (`dba tests`) | All checks passed |
| Strict MyPy (`dba`) | 80 个源文件，无问题 |
| `dba validate` | 4 个资产、119 个 SQL 脚本通过 |
| `git diff --check` | 通过；Git 报告既有 LF→CRLF 规范化提示 |

全量测试的 pytest 临时目录被限定在工作区下，避免既有 SQL Server acceptance 测试写入隔离环境不可写的系统 `%TEMP%`；在该配置下完整重跑通过。此次修改保留所有既有未提交内容，没有修改 Inventory、执行真实数据库连接、KILL、GRANT、REVOKE、提交、推送或发布。真实数据库执行和数据库端停止行为观测为 `NOT_EXECUTED`；Fake Driver 结果只证明离线逻辑和等待上限，不证明服务端停止。

**遗留边界。** PostgreSQL 没有协议级 CancelRequest；MySQL 服务端 `max_execution_time`/受控 `KILL QUERY` 留给 MYSQL-005；四引擎真实服务端停止验证留给对应取消验证任务。若 MySQL 所用真实驱动不暴露可安全包裹的 socket/read 路径，deadline 保护会 fail closed 并返回错误，而不会静默执行无界等待。Collector 模块隔离及独立模块超时后重连仍属于后续任务。DEADLINE-004 在 Backlog 标记 `CODE_COMPLETE`，等待人工验收；`SQL-TIMEOUT-001` 父任务保持 `IN_PROGRESS`。

## 87. SQL-TIMEOUT-MYSQL-005 — MySQL 服务端 SELECT 超时与 SHOW 取消边界

用户接受 DEADLINE-004 的 PARTIAL 交付并授权本任务。DEADLINE-004 最终复核的历史证据为 1667 passed / 3 skipped，Oracle 的驱动调用累计上限、ODBC 的累计上限和物理连接丢弃仍有未验证边界。

**SELECT。** 首次受审查 Preflight 读取 VERSION()、@@version_comment 和 CONNECTION_ID()，校验后把 ID 与当前 Adapter 连接对象绑定。通过账号安全检查后，识别到的 MySQL 5.7.8 至 5.7 系列末版、8.0 和 8.4 使用固定、参数化的 Adapter 内部 SESSION SET。旧版 5.7 和产品未知时仍用客户端保护，MariaDB 走现有拒绝路径。维持 Registry 的 SQL 检查和原脚本文本。服务端值按 SET 前所剩 Deadline 向下取整至整数毫秒，小于 1 ms 直接超时。SET 往返会进一步消耗客户端预算，发送 SELECT 前复核；SELECT 和全部 Fetch 仍共享原客户端 Deadline。服务端相对计时从语句执行开始，不能扣除 SET 本身的网络往返。

**SHOW 与连接身份。** 四条 SHOW 保留客户端上限。KILL 仅以当前数字 ID 在服务器查找线程；连接断开后的 ID 复用可能发生于核验和发送之间，且同账号权限也可能覆盖其他会话。当前没有能把目标身份与 KILL 原子绑定的受审查机制，故不创建控制连接或提交取消。超时和连接丢失按 CANCEL_STATUS_UNKNOWN 处理并丢弃连接。3024 是服务端超限确认，1317 是服务端中断但来源未知，2006/2013 不能确认停止。CANCEL_REQUEST_ACCEPTED 和 CANCEL_FAILED 无执行路径，相关控制连接测试不适用。独立查询可通过新连接和完整 Preflight 执行；自动调度属于 ISOLATION-006。

**证据。** ISOLATED_OFFLINE_TEST 覆盖版本门控、MariaDB 识别、ID 绑定及清理、毫秒取整、SET 耗尽预算、3024/1317/2006/2013、SHOW 超时不创建控制连接、重连后的独立查询，以及 HTML/JSON/CLI/JSONL 一致性和错误脱敏。真实 MySQL、控制连接实际授权、KILL 和服务端停止观测均为 NOT_EXECUTED。未执行 GRANT/REVOKE。

最终全量 pytest **1682 passed，3 skipped**。Ruff、Strict MyPy（80 个源文件）、dba validate（4 个资产、119 个脚本）和 git diff --check 通过。

## 88. Real database acceptance preflight — 2026-11-14

MYSQL-005 and V091-P5-LOCK-OBJECT-SQLSERVER-001 remain NOT_EXECUTED for this run. The Codex-managed PowerShell Core process could not access the Windows host CIM provider. No asset lookup, Credential Session lookup, database connection, workload, permission change or cancellation was attempted. Existing historical evidence remains recorded above.

## 89. MySQL 8.4.11 timeout acceptance tooling — 2026-11-14

Scope: SQL-TIMEOUT-CANCEL-VERIFY-009, MySQL tooling only, on baseline e41fbb2b867d4cf08fd652b95cf3a91c19f8f86c. Real MySQL execution is NOT_EXECUTED. MYSQL-005 SHOW cancellation is still BLOCKED. This checkpoint does not close MySQL runtime acceptance or any other engine cell.

The standalone verifier requires the native Windows PowerShell Desktop parent, host CIM access, the repository virtual environment, the designated single test Inventory and the existing credential session. A temporary Registry overlays three reviewed, bounded test-only SELECT pairs onto copies of the formal MySQL scripts. The production Adapter executes the no-hint SESSION scenario and a separate 3024 hint positive control when feasible. The harness records client execute and socket-send boundaries, remaining budget and the value sent to SET. The observer correlates the exact fixture text and native connection/thread/event IDs, requiring an active observation and an explicit ended observation of the same event. Missing visibility, consumers or permissions remain insufficient evidence. history_long is optional. No new read grants were found necessary by this offline review; live access is unverified.

The existing Adapter selects streaming by formal script name. Fixture-based live Fetch coverage is BLOCKED. The verifier checks detach, driver socket state, one SELECT attempt, explicit reconnect through production preflight, a fresh identity query and retained prior evidence. The four output formats derive from the same CollectorResult and its original safe audit event. The result does not infer server session disappearance from driver cleanup. A client timeout, a successful hint control, and a confirmed SESSION 3024 are separate outcomes.

ISOLATED_OFFLINE_TEST: 1691 passed and 3 skipped in the full suite, with 124 targeted tests passed, including asset gates, Registry and fixture integrity, fake-driver SESSION and 3024 behavior, controlled timing, Execute/Fetch classification, observer identity and permission negatives, recovery, output parity and redaction. Ruff passed for dba, tests and the verifier. Strict MyPy passed for 81 source files. dba validate passed for 4 assets and 119 formal scripts. git diff --check passed.

### Revision v2 — 2026-11-14

The verifier preserves the Inventory database and defaults an omitted value to `information_schema`. It checks the Adapter's current-user and role evidence and accepts only reviewed read-only grants from the account's `SHOW GRANTS` result. The existing credential session supplies the Inventory-selected credential.

The unchanged test Registry fixtures exercise a one-second SESSION limit without a hint and a separate 600 ms hint under a four-second script limit. The verifier records the SET result, the monotonic Deadline shared by SET and SELECT, the sent limit, remaining budget, and the time the SELECT write completed. A socket expiration, local Deadline expiration, connection loss, and native 3024 have separate results. SET can consume the budget before SELECT starts. A native 3024 and independent event proof can verify one SESSION run. The summary retains the production race as PARTIAL when the CLIENT_MAY_EXPIRE_FIRST timing comparison applies, even if the separate hint control verifies.

The observer checks `threads`, `events_statements_current`, `events_statements_history`, `setup_consumers`, and `setup_instruments` in Performance Schema. It binds the target CONNECTION_ID to its THREAD_ID and requires an active exact-text event and a valid END_EVENT_ID for that same thread and event. Accessible `events_statements_history_long` can retain the proof after disconnect. When end evidence is missing, the stop result is UNKNOWN. A denied required read reports the object and sanitized native error. Actual grants remain unverified, so the optional permissions patch was excluded and the deployment permission guide is unchanged.

The serial target runs on the production Adapter. The verifier checks one SELECT attempt, local connection detach, the driver socket state and fresh successful Preflight audit entries before an independent identity query on the replacement connection. Database session disappearance is NOT_EXECUTED. The four output formats use one result and its sanitized audit event. Live streaming Fetch is BLOCKED because the reviewed timeout fixtures cannot enter the production streaming cursor path. MySQL 8.4.11 live E2E remains NOT_EXECUTED.

ISOLATED_OFFLINE_TEST for revision v2: 38 acceptance-tool tests passed, 115 MySQL and error-classification regression tests passed, and full pytest reported 1720 passed and 3 skipped. Ruff passed for `dba tests scripts`. Strict MyPy passed for 81 source files, including the verifier. `dba validate` passed for 4 assets and 119 formal SQL scripts. `git diff --check` passed.

## 90. MySQL acceptance verifier CredentialRejected diagnosis — 2026-11-14

The earlier verifier created a session-only provider. It called `CredentialSessionClient.get(alias)` against the default Encrypted Local Store binding and did not query Windows Credential Manager. When that lookup returned no credential, the verifier raised `GateError("Inventory-selected credential is unavailable")`. `MySQLAdapter.connect()` at the credential acquisition/validation block then caught every provider exception and replaced it with `ToolkitError("CredentialRejected", "Monitoring credential unavailable or prohibited.") from None`. This discarded the original exception. Since the previous invocation did not record that inner exception, its exact runtime branch cannot be recovered. The given successful `test-connection` result is consistent with its resolver finding the alias in Windows Credential Manager before checking the Session.

`dba test-connection` constructs the existing `CredentialResolver` in `auto` mode, which checks Windows Credential Manager first, then an active Session bound to the selected encrypted Store, then an existing encrypted file Store. It resolves the Inventory alias once, assigns a cached provider, and lets the Adapter apply its normal monitoring account validation. An `UNLOCKED` Session only establishes Session availability; the alias must also be present under the exact Store path/backend binding. Runtime readiness labels for Windows Credential Manager and Encrypted Local Store describe distinct providers and may both be ready.

The verifier now uses that resolver and order, with the same default `auto` mode and matching optional `--credential-backend` / `--credential-store-path` selection. It resolves once and shares the cached credential with target and observer Adapters. Interactive enrollment is disabled for this automated tool. A resolver failure is reported at the credential stage by its safe Toolkit error type before Adapter initialization. Database error payloads, when present, continue through the existing sanitized Adapter payload path. The read-only account and server-version gates are unchanged.

ISOLATED_OFFLINE_TEST: regression tests cover an unlocked Session alongside a credential available from the Inventory-selected alias in Windows Credential Manager, a credential returned from a path-bound unlocked Session, absence from all selected sources without prompting, and reuse of one resolved credential object by both adapters. Targeted acceptance tests: 41 passed. Full pytest: 1723 passed, 3 skipped. Ruff passed for `dba tests scripts`. Strict MyPy passed for 81 source files. `dba validate` passed for 4 assets and 119 formal SQL scripts. `git diff --check` passed. No real database connection or permission operation was performed.

After separate authorization, run in native Windows PowerShell Desktop with the existing credential session unlocked and a new directory under `reports`.

```powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_mysql_timeout `
  --inventory .\config\inventory\mysql\mysql.test.yaml `
  --output .\reports\mysql-timeout-8411-review-v2
```

## 91. MySQL SESSION server-timeout race and observer follow-up — 2026-11-14

Scope: `SQL-TIMEOUT-CANCEL-VERIFY-009`, MySQL Adapter SESSION timeout budgeting and the acceptance tool's Performance Schema observer. Baseline HEAD remains `e41fbb2b867d4cf08fd652b95cf3a91c19f8f86c`. No real database operation was performed during this follow-up.

### User-provided first real run (`WINDOWS_LOCAL_REAL_E2E`)

- SESSION case: `max_execution_time=1000 ms` and client Deadline `1000 ms`; client `ExecuteTimeout` arrived first, `vendor_code` was empty, cancellation was `CANCEL_STATUS_UNKNOWN`, observer stop evidence was `UNKNOWN`, and `END_EVENT_ID` was null. This did not verify server-first stopping.
- Independent hint control: `MAX_EXECUTION_TIME(600)` returned native MySQL error `3024` after 625 ms; cancellation was `CANCELLED_CONFIRMED`; the old connection was discarded and a fresh connection completed Preflight. This verified the hint control only, not the SESSION case.

These are user-provided results from the earlier Windows run. They were not rerun or independently reproduced in this offline session.

### Implementation and observer evidence

The Adapter retains the existing per-statement absolute `SqlDeadline`. After creating the SESSION setup cursor it floors the actual remaining budget in milliseconds, then computes:

```text
candidate_server_limit_ms = client_remaining_before_SET_ms
                            - 250 ms SET reserve
                            - 250 ms server-response margin
```

It never sends a value below 1 ms or zero. It records the candidate and sent value separately. After `SET SESSION` returns and the SELECT cursor is created, it checks the same Deadline again and sends the SELECT only when `client_remaining_before_execute_ms > server_limit_ms + 250 ms`. If that reserve is unavailable, it returns a TIMEOUT result with cancellation `NOT_APPLICABLE` because the diagnostic SELECT was not sent, and discards the connection. A Deadline/socket timeout during an operation remains `CANCEL_STATUS_UNKNOWN`; client waiting is not reported as server cancellation. Audit fields include the pre-SET and pre-Execute remaining budgets, candidate/sent server cap, both reserves, SET elapsed time, and execution phase.

The 250 ms reserves are a finite race-reduction policy, not a mathematical guarantee under arbitrary network delay. The acceptance tool checks the recorded pre-Execute and post-send margins; only a server `3024` or valid lifecycle evidence can confirm server-side stop.

The observer is bound to the target's recorded `CONNECTION_ID` and its preflight `THREAD_ID`. Its independent lifecycle status now distinguishes `RUNNING`, `ENDED`, `CONNECTION_DISAPPEARED`, `CONNECTION_ID_REBOUND`, `HISTORY_NOT_VISIBLE`, and `INSUFFICIENT`. Only an exact fixture event first observed active and later found with a valid `END_EVENT_ID` for the same `(THREAD_ID, EVENT_ID)` is `ENDED`. Current-event disappearance by itself is not treated as an end. The result's native 3024 evidence is stored separately as `server_error_evidence`; it does not overwrite the observer lifecycle result. No new database read permission was identified, so `DATABASE_PERMISSIONS.md` was not changed.

### `ISOLATED_OFFLINE_TEST`

- Focused MySQL Adapter and acceptance-tool tests: **116 passed**.
- Full pytest: the first attempt reached 1730 passed / 3 skipped before an unrelated SQL Server acceptance test failed to write under the sandbox-managed default Windows Temp directory. Rerun with process-scoped `TEMP` and `TMP` pointing to the repository `.tmp`: **1731 passed, 3 skipped**.
- Full `ruff check dba tests scripts`: passed.
- Strict configured MyPy: `mypy dba` passed for 80 source files; the explicit-package run including the acceptance verifier passed for 81 source files. A supplemental ad hoc run that also type-checks test modules reported 36 diagnostics in the test files (test import resolution, exports and test-double typing); tests are not included in the repository's configured `mypy dba` gate, and no source/script diagnostics were reported.
- `dba validate`: passed for 4 assets and 119 SQL scripts.
- `git diff --check`: passed; Git emitted only its existing LF-to-CRLF working-copy advisories for `dba/mysql.py` and `tests/test_mysql.py`.

### Remaining evidence

Current-HEAD MySQL 8.4.11 real rerun is `NOT_EXECUTED`; the user-provided first run remains the only `WINDOWS_LOCAL_REAL_E2E` evidence. The SESSION case must be rerun to verify native 3024 and the newly recorded margin. Streaming Fetch remains blocked because the existing Adapter chooses streaming cursors from formal script names, so the test fixture cannot exercise that path without a separate scoped change. No real database, GRANT, REVOKE, KILL, commit, or push occurred. Stop for human acceptance.

## 92. MySQL 8.4.11 SESSION/HINT verification and Fetch acceptance path — 2026-11-14

Scope: `SQL-TIMEOUT-CANCEL-VERIFY-009`, based on user-provided MySQL Community 8.4.11 real-run evidence. Results below were supplied by the user and were not rerun in this offline development turn.

### User-provided `WINDOWS_LOCAL_REAL_E2E` results

| Case | Result | Connection / recovery | Output parity |
|---|---|---|---|
| SESSION `max_execution_time` | `SERVER_3024`; native code 3024; Execute; client Deadline 1000 ms; server limit 500 ms; elapsed 500 ms; 500 ms client budget remained on server response; `CANCELLED_CONFIRMED`; one SELECT; SESSION timing and audit value matched | Old connection `DISCARDED`; Adapter detached it and Driver Socket closed; new connection ID 15 passed full Preflight and an independent read-only query; earlier successful collection retained | HTML, JSON, CLI, JSONL consistent |
| Hint positive control | `MAX_EXECUTION_TIME(600)` returned native 3024 after 610 ms in Execute; `CANCELLED_CONFIRMED` | Old connection `DISCARDED`; new connection ID 16 passed Preflight and an independent read-only query | All four outputs consistent |

Both independent observer runs reported `CONNECTION_DISAPPEARED`, not `ENDED`; `end_event_id` remained null. Database-side session disappearance confirmation is `NOT_EXECUTED`. The native 3024 response is direct server timeout evidence, kept separate from the observer's incomplete event-lifecycle evidence. This record does not claim a complete Performance Schema event lifecycle.

The run recorded `adapter_modified_for_timeout_race=true` and `session_timeout_race=KNOWN_LIMITATION_IN_PRODUCTION_ADAPTER`. The 250 ms setup/response margins reduce the race but cannot guarantee server-first behavior under arbitrary network delay. Fetch remains unverified until a real streaming Fetch run; SHOW automatic cancellation remains `BLOCKED`. `SQL-TIMEOUT-MYSQL-005` is not DONE and this evidence does not close the umbrella `SQL-TIMEOUT-CANCEL-VERIFY-009`.

### Fetch acceptance entry point

Static review confirmed that the production Adapter selects PyMySQL `SSCursor` only when a script name is in `MySQLAdapter.STREAMING_SCRIPTS`; `dba/mysql_slow.py` invokes the existing formal Collector/Registry path, and the formal streaming names remain unchanged. The earlier acceptance fixtures were outside that name set, so they always received buffered cursors. The acceptance harness now adds only the reviewed `timeout_fetch` name to the target Adapter instance's set after Registry re-authorization. The class-level default, existing Collectors, formal SQL whitelist and normal report behavior are unchanged.

The temporary Registry fixture is a reviewed, bounded, read-only `SELECT 1 ... UNION ALL SELECT 2 + SLEEP(3)`, with a 2-second script deadline and four-row bound. `TimedCursor` records the actual requested cursor class and each bounded `fetchmany(1)` call against the same socket-installed absolute `SqlDeadline`. The verifier requires at least one row to have reached the client before a later Fetch fails, then requires the failed `CollectorResult` to expose no partial rows, the uncertain streaming connection to be discarded, a fresh full Preflight, and a separate read-only recovery query. It records a native 3024/FETCH outcome separately from a client socket timeout with cancellation still unknown. The live Fetch behavior and whether this SELECT reliably yields its first row before the SLEEP row are not asserted without the authorized Windows run.

### `ISOLATED_OFFLINE_TEST`

- MySQL Adapter plus timeout acceptance verifier targeted tests: **119 passed** after the Fetch fixture and single-instance streaming opt-in were added.
- The Fetch fake-driver test requests the installed PyMySQL `SSCursor` class, returns one row, then raises either native 3024 or a client socket timeout during a later `fetchmany`; it verifies distinct classifications, discarded connection, empty failed result, retained prior success and full Preflight on recovery.
- Full pytest: **1734 passed, 3 skipped** (`TEMP`/`TMP` pointed to the repository `.tmp` directory).
- Ruff (`ruff check dba tests scripts`): passed.
- Strict MyPy (`mypy dba scripts/acceptance/verify_mysql_timeout.py`): 81 source files passed.
- `dba validate`: 4 assets and 119 SQL scripts passed.
- `git diff --check`: passed; Git printed its existing LF-to-CRLF advisory for the pre-existing modified `dba/mysql.py` and `tests/test_mysql.py`.

### Next authorized-host command

After human review, run from Windows PowerShell Desktop in the repository's `.venv`. The output directory must be new. This command performs the real MySQL cases; it was **not run in this development turn**:

```powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
$runId = Get-Date -Format 'yyyyMMdd-HHmmss'
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_mysql_timeout `
  --inventory .\config\inventory\mysql\mysql.test.yaml `
  --output ".\reports\mysql-timeout-8411-fetch-$runId"
```

No real database connection, permission change, KILL, DDL/DML, commit or push was performed for the Fetch entry-point work. No additional Performance Schema permission is requested; if the designated test account cannot observe its existing granted objects at runtime, the observer must remain insufficient/unknown rather than changing permissions.

## 93. MySQL 8.4.11 Execute/Fetch results and cleanup review — 2026-11-14

### User-provided `WINDOWS_LOCAL_REAL_E2E` results

This evidence was provided by the user for the current MySQL 8.4.11 run; it was not executed or reproduced during this source review.

- SESSION: native MySQL error `3024` arrived after `500 ms`.
- Hint control: native MySQL error `3024` arrived after `610 ms`.
- Fetch: PyMySQL `SSCursor` Execute completed successfully; Fetch returned one row, and a later Fetch received native error `3024`.
- The incomplete result was discarded. The Adapter detached the old connection and the Driver Socket closed. A new connection completed Preflight.
- JSON, JSONL, HTML and CLI output were consistent.

The prior supplied observer payload still records `CONNECTION_DISAPPEARED`, `END_EVENT_ID=null`, and `database_session_disappearance=NOT_EXECUTED` (Acceptance §92). The current result summary did not provide a refreshed observer lifecycle payload. These fields are not replaced by the direct 3024 results: the server error confirms MySQL reported a statement timeout; it does not establish a complete Performance Schema event lifecycle.

### Code-path review and limited reporting correction

The production Adapter's SESSION path computes `floor(remaining_before_SET_ms) - 250 ms setup reserve - 250 ms response margin`; it refuses non-positive server caps and checks the original Deadline again after SET and cursor allocation. The real 500 ms result is consistent with this code path. The post-SET check prevents a delayed SET from sending a SELECT without the required remaining budget. The two 250 ms reserves are finite guards: a longer setup delay blocks the SELECT, while network/response delay after dispatch can still exceed the response margin. The real result validates this run, not an arbitrary-network guarantee. No Adapter logic change was needed.

For PyMySQL 2.2.8, source review found that a server error packet received while fetching clears the unbuffered-result active flag before raising. The Adapter then calls connection close before `SSCursor.close()`. For the reported 3024 Fetch path, this avoids draining the rest of the result; the connection close sends best-effort QUIT and force-closes the underlying socket. The Adapter drops its connection reference and readiness state before closing; it has no connection pool, and `execute_readonly` rejects use before a fresh Preflight. If physical close cannot be confirmed, the shared error payload must retain connection state `UNKNOWN`; it is not safe to reuse.

The observer reports `CONNECTION_DISAPPEARED` because after the target receives 3024 the Adapter closes the target session; the independent `threads WHERE PROCESSLIST_ID = ...` lookup then no longer finds that server thread. MySQL 8.4 documents that per-thread `events_statements_history` rows are discarded when their thread ends, while `events_statements_history_long` rows persist separately; `history_long` is optional and cannot be enabled by the verifier. Thus current-event disappearance plus absent thread does not produce the event's `END_EVENT_ID`. Neither state overrides the direct 3024 evidence. See the [Performance Schema event-table lifecycle](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-event-tables.html) and [`events_statements_history` reference](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-events-statements-history-table.html).

Review found that `database_session_disappearance` was hard-coded to `NOT_EXECUTED` even though the lifecycle observer already makes a separate `threads` query. The acceptance harness now performs one additional bounded, read-only `threads` query after the target result and records `ABSENT`, `PRESENT`, `CONNECTION_ID_REBOUND` or `UNKNOWN`, plus whether the Adapter had detached at probe time. It explicitly emits `query_stop_confirmed=false`: a missing thread row is session-visibility evidence only, not proof that the server stopped because of the timeout. This uses the same already-checked `performance_schema.threads` SELECT; no permission change or additional grant is proposed. The earlier raw value remains preserved above.

### `ISOLATED_OFFLINE_TEST`

- Focused MySQL Adapter and acceptance tests: **125 passed**.
- New controlled observer tests cover absent/present/rebound/multiple-row/error outcomes and verify that session absence never becomes query-stop confirmation.
- Fetch regression checks confirm the old connection is unusable before re-preflight (`PreflightRequired`), the query was attempted once, the failure result stays empty, and successful pre-timeout evidence remains intact.
- Full pytest: **1740 passed, 3 skipped** (`TEMP`/`TMP` set to a workspace-local temporary directory).
- Ruff (`ruff check dba tests scripts`): passed.
- Strict MyPy (`mypy dba scripts/acceptance/verify_mysql_timeout.py`): 81 source files passed.
- `dba validate`: 4 assets and 119 SQL scripts passed.
- `git diff --check`: passed; Git emitted only existing LF-to-CRLF working-copy advisories for prior modifications in `dba/mysql.py` and `tests/test_mysql.py`.

No real database, KILL, DDL/DML, GRANT, REVOKE, commit or push was performed during this review. `SQL-TIMEOUT-CANCEL-VERIFY-009` remains open; `SQL-TIMEOUT-MYSQL-005` SHOW cancellation remains BLOCKED.

## 94. MySQL 8.4.11 final host run and session visibility — 2026-11-14

`WINDOWS_LOCAL_REAL_E2E` — new run on the authorized Windows PowerShell Desktop host with the project `.venv` and Credential Session `UNLOCKED`. The single enabled `mysql84` test Inventory matched the loopback target; the verifier accepted MySQL Community 8.4.11 and the non-privileged read-only account through its normal preflight. HEAD was `e41fbb2b867d4cf08fd652b95cf3a91c19f8f86c` with the existing working tree changes. Exit `0`, verifier `PASS`. Original artifacts are preserved in `reports/mysql-timeout-8411-final-20261114-223323/` (`summary.json` and four outputs per case).

| Case | Server timeout and phase | Timing and result | Independent session visibility |
|---|---|---|---|
| SESSION | 3024 / TIMEOUT / Execute | SET succeeded with a 500 ms server limit under a 1000 ms client Deadline; trace recorded 1000 ms before/after SET at its clock resolution. SELECT shared the Deadline and received 3024 after 500 ms with 500 ms client budget remaining. SET/SELECT timing and audit limit checks passed. | `ABSENT`, after Adapter detach; `query_stop_confirmed=false` |
| Hint | 3024 / TIMEOUT / Execute | 600 ms hint returned 3024 after approximately 609 ms; client budget remained. | `ABSENT`, after Adapter detach; `query_stop_confirmed=false` |
| SSCursor Fetch | 3024 / TIMEOUT / Fetch | 1500 ms SESSION limit under a 2000 ms client Deadline. Execute succeeded and the first Fetch returned one row. A later Fetch received 3024; the failed result contained no rows. Case elapsed approximately 1515 ms, timeout payload 1500 ms. | `ABSENT`, after Adapter detach; `query_stop_confirmed=false` |

All three cases recorded `CANCELLED_CONFIRMED` from native 3024 and `DISCARDED` with Adapter detach and closed driver socket. Each attempted the target SELECT once, retained the earlier successful result and passed recovery through fresh Preflight and the identity query. JSON, JSONL, HTML and CLI parity checks passed for all three, including error projection and credential alias redaction. A client-first timeout was not observed. The fixed response margin remains a guard against a timing race and does not bound arbitrary network latency.

The lifecycle observer reported `CONNECTION_DISAPPEARED` in all three cases, with `END_EVENT_ID=null`. The distinct `threads` probe verified that the target session was not visible at probe time. Complete statement lifecycle evidence remains unavailable. SQL timeout is established by the server error, while a client-only timeout would leave server stop unconfirmed.

The user-provided earlier real evidence remains in §§91–93. `ISOLATED_OFFLINE_TEST` results in §93 remain historical and were not rerun. Client-first timeout on this final run was not observed, and real tests of other engines or SHOW cancellation were `NOT_EXECUTED` in this checkpoint. Overall `SQL-TIMEOUT-CANCEL-VERIFY-009` stays `E2E_PENDING` for the remaining per-engine scope and incomplete lifecycle evidence. No permission, consumer, Adapter or Registry changes were made.

## 95. PostgreSQL 16.15 standalone timeout acceptance tooling — 2026-11-15

The user supplied the earlier authorized Windows connection precheck for the `pg16` test asset, PostgreSQL 16.15, psycopg 3.3.6, Windows Credential Manager and a non-privileged account. This is connection evidence. PostgreSQL timeout `WINDOWS_LOCAL_REAL_E2E` remains `NOT_EXECUTED` in this development checkpoint.

The standalone verifier uses the CLI CredentialResolver and holds one resolved credential in process for target, observer and reconnect. It preserves the Inventory database. A temporary formal Registry copies the Adapter's REQUIRED files and adds four bounded, reviewed fixtures with pinned file digests. The observer uses only PID, backend start, state and wait event. Initial visibility and the matching backend start guard against false absence and PID reuse. An observer denial retains its sanitized SQLSTATE and does not imply query stop or trigger any grant.

The verifier uses a two-second diagnostic ceiling in memory and a one-second timeout on the bounded three-second sleep fixture. The Adapter starts its client Deadline before its own session `set_config`. Server `statement_timeout` starts when PostgreSQL receives the statement. Equal nominal limits can therefore favor the client. The trace records the original Deadline, SET timing and returned setting, libpq dispatch timestamp and remaining budget, and result or exception. The dispatch timestamp does not measure server receipt. An English server diagnostic explicitly identifying statement timeout with `57014` can confirm that mechanism. Client Deadline, client socket timeout and connection loss leave server stop unconfirmed. No CancelRequest, permission change, Adapter change or Runtime YAML change is needed to run the tool.

The verifier checks a complete normal result, failure cleanup, rejection before re-Preflight, a new backend and independent SELECT, preserved normal data, and four rendered outputs from the same timeout result. Network Fetch timeout remains `BLOCKED` because the Adapter uses a default psycopg client-buffered Cursor. The normal case still records local Fetch timing. Raw fixture SQL is excluded from tracing and observations.

Authorized Windows PowerShell Desktop run command (from the repository root):

```powershell
$runId = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$output = ".\reports\postgresql-timeout-1615-$runId"
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_postgresql_timeout `
  --inventory .\config\inventory\postgressql\postgresql.test.yaml `
  --output $output
$runExit = $LASTEXITCODE
"ExitCode = $runExit"
"Output = $output"
```

The directory contains `summary.json`, the normal CollectorResult and, when Execute reaches an outcome, four timeout report formats. Exit `0` requires the confirmed server-timeout path, observed target activity and final session visibility, clean reconnect and report parity. Exit `1` preserves partial evidence, including a client-first outcome. Exit `2` records an incomplete run when the tool has created the output directory. For a reproducible client-first outcome, a possible follow-up for review is a strictly smaller per-statement server timeout with configuration and response time reserved inside the original Deadline. This checkpoint does not implement that change or establish that it is needed on the lab host.

`ISOLATED_OFFLINE_TEST` — 82 focused PostgreSQL Adapter, classification and verifier tests passed. Full pytest with real system tests disabled and the short repo-local pytest base directory `.tmp/pgf` passed with **1750 passed, 3 skipped**. Two earlier full runs with different temporary directories each reported one failure in the existing Windows PowerShell portable-update rollback test (1749 passed, 3 skipped). Focused reruns of that test passed on both shell variants. The exact cause of the difference was not established and no updater code changed. Ruff passed for `dba tests scripts`, Strict MyPy passed for 81 files, `dba validate` passed for 4 assets and 119 formal SQL scripts, and `git diff --check` passed.

## 96. PostgreSQL 16.15 equal-budget race and Adapter correction — 2026-11-15

`WINDOWS_LOCAL_REAL_E2E` — original, pre-fix lab report: `reports/postgresql-timeout-1615-20261115-002519-457/summary.json`. Normal SELECT and Preflight passed. The server setting and client Deadline were both 1000 ms. The observer still saw activity at approximately 985 ms. Execute ended at the client deadline with no SQLSTATE and `CANCEL_STATUS_UNKNOWN`. The observer subsequently reported `ABSENT`; this records session visibility only. Driver close, Adapter detach, fresh Preflight and independent SELECT, prior data retention, and four-format parity passed. The run is `PARTIAL`; native 57014 from statement_timeout was not observed.

The Adapter now computes the server threshold as floor of the remaining client milliseconds before SET minus 250 ms for setup and 250 ms for response. It applies only a positive value and checks the original Deadline again after SET and cursor creation. If the remaining budget cannot accommodate the server threshold plus the response reserve, it returns `ServerTimeoutBudgetUnavailable` and does not send the target SELECT. If the Deadline expires during SET, the resulting client timeout retains unknown cancellation and identifies the SessionSetup phase. The session value is cached per physical connection and the numeric server threshold is audited independently of the client Deadline. Execute and Fetch still share that same client Deadline.

Native 57014 with an explicit primary statement-timeout message confirms the mechanism. A hint or context mentioning the setting cannot establish the cause. A client deadline alone leaves server cancellation unknown. The existing close/discard and fresh Preflight path applies without retrying the failed SQL.

Post-fix lab timeout E2E is `NOT_EXECUTED`. The fixed margins reduce the documented race but cannot guarantee return of a server error under arbitrary network delay. Reuse the Windows PowerShell command from §95 with a new output directory. Network Fetch remains `BLOCKED`; no cursor routing or privileges changed.

`ISOLATED_OFFLINE_TEST` — 119 focused tests passed across PostgreSQL Adapter, verifier, timeout classifications and report errors. The counting Fake Clock checks 500 ms, fractional rounding to 499 ms, a 1 ms minimum and refusal before SET or SELECT as budget is consumed. Full pytest: **1757 passed, 3 skipped**, with real system tests disabled. Ruff passed, Strict MyPy passed for 81 source files, `dba validate` passed for 4 assets and 119 formal SQL scripts, and `git diff --check` passed.

## 97. PostgreSQL 16.15 server-side Execute timeout verification — 2026-11-15

| Evidence | Result |
|---|---|
| Source | WINDOWS_LOCAL_REAL_E2E. Original user-provided report: reports/postgresql-timeout-1615-fixed-20261115-004245-409/summary.json. PostgreSQL 16.15, psycopg 3.3.6. |
| Server-side Execute timeout | VERIFIED. The verifier reported PASS / SERVER_STATEMENT_TIMEOUT. PostgreSQL returned native SQLSTATE 57014 and the primary message “canceling statement due to statement timeout”. Category TIMEOUT, mechanism POSTGRESQL_STATEMENT_TIMEOUT, cancellation CANCELLED_CONFIRMED. |
| Budget and timing | Server statement_timeout 500 ms, client Deadline 1000 ms. SET succeeded in approximately 16 ms, the single SELECT returned the server error in 500 ms, and the Collector recorded approximately 516 ms total. |
| Result and recovery | Normal SELECT passed and its result was retained. The failed query returned zero rows. Old connection DISCARDED, Adapter detached and driver connection closed. The Adapter required Preflight before reuse. Fresh connection Preflight and independent SELECT passed. |
| Report parity | JSON, JSONL, HTML and CLI checks all passed. |
| Independent observation | Target activity was observed, followed by ABSENT. The report retains query_stop_confirmed=false. Independent statement lifecycle evidence is incomplete. Native 57014 and its primary message establish server-side timeout. |
| Network Fetch timeout | BLOCKED. The default psycopg Cursor buffers the server result during Execute. |

The pre-fix PARTIAL real run and its original report remain in §96. This verification covers PostgreSQL 16.15 server-side Execute timeout. SQL-TIMEOUT-CANCEL-VERIFY-009 remains E2E_PENDING for the remaining scope, and SQL-TIMEOUT-001 remains IN_PROGRESS.

## 98. Oracle call timeout standalone verifier — 2026-11-15

The designated Inventory is config/inventory/oracle/oracle.test.yaml, asset oraclefree at loopback port 1521 and service freepdb1. The installed python-oracledb 3.4.2 defaults to Thin in the project venv. Thick Oracle Client is not active. Earlier Oracle Free 26ai (23.26.3.0.0, with V$INSTANCE reporting 23.0.0.0.0) and NON_PRIVILEGED account evidence remains historical. Current server/version and account Preflight have not been independently sampled in this checkpoint. The older Oracle integration script issues workload UPDATEs, so it was not used for this verifier.

The Oracle Adapter starts a monotonic SqlDeadline after Registry authorization. Before Execute and each bounded Fetch it sets call_timeout to ceil(remaining seconds × 1000), with a positive minimum of 1 ms. The same deadline is checked after each call. On expiry no further Fetch starts. The driver applies call_timeout within a round-trip and may make multiple round-trips inside one Execute or Fetch call, with one threshold for that call. Recovery work can add latency. A call can exceed the client deadline before control returns; the Adapter detects the overrun on return and discards the connection. This is a driver timeout, not a database statement_timeout or independent proof of server stop. See the [python-oracledb connection API](https://python-oracledb.readthedocs.io/en/v3.4.2/api_manual/connection.html#oracledb.Connection.call_timeout), [prefetch and array fetching](https://python-oracledb.readthedocs.io/en/v3.4.2/user_guide/tuning.html#tuning-fetch-performance) and [Oracle OCI call timeout](https://docs.oracle.com/en/database/oracle/oracle-database/21/lnoci/handle-and-descriptor-attributes.html).

In Thick mode a call timeout with a usable session can carry DPI-1067; DPI-1080 indicates the session was lost. Oracle Client 18c+ is required for that setting in Thick mode. The installed 3.4.2 error wrapper maps these to DPY-4024 and DPY-4011 and retains the native codes in the message. Thin uses DPY-4024 for call timeout and can report DPY-4011 when the session is lost. Toolkit reports DPY-4024 as TIMEOUT / DRIVER_REPORTED and DPY-4011 as CONNECTION_LOST with cancellation unknown. Offline injection also identified a classification gap: bare DPI-1067 or DPI-1080 without a session-dead flag or driver mapping is classified as SQL_EXECUTION_ERROR. The verifier records codes separately without changing the production normalizer.

The standalone verifier uses the production Adapter and Preflight and one resolved CLI credential for the target, observer and recovery. The temporary formal Registry stages required Oracle files and three small digest-pinned read-only fixtures. A one-row baseline and a 101-row probe test normal Execute and Fetch. The probe exceeds the Adapter's 100-row prefetch size without a heavy workload; the trace records driver call boundaries and timeout values, with estimated remaining time. It does not count wire round-trips. If an incidental probe failure occurs, the verifier saves trace and report evidence, checks that no retry occurred, and attempts to observe discard and reconnect through full Preflight under a new session identity. Four report formats are compared from the same failure result, and the earlier one-row result is retained.

Forced live Execute and Fetch timeout are BLOCKED. Existing privileges and reviewed SQL do not provide a reliable, safely bounded delay. The tool does not call sleep packages, increase privileges, generate expensive Cartesian products or force a timeout. Observer identity is checked separately and independent server query lifecycle evidence remains NOT_EXECUTED. Internal multi-round-trip behavior and discard/recovery are covered by controlled-clock Fake Driver tests. Current WINDOWS_LOCAL_REAL_E2E is NOT_EXECUTED. The older live reports are preserved.

Authorized Windows PowerShell Desktop command for the normal and multi-batch Fetch probes:

~~~powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
$runId = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$output = ".\reports\oracle-timeout-$runId"
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_oracle_timeout --inventory .\config\inventory\oracle\oracle.test.yaml --output $output
$runExit = $LASTEXITCODE
"ExitCode = $runExit"
"Output = $output"
~~~

Exit 1 is a completed PARTIAL report, including BLOCKED timeout scenarios. Exit 2 is an incomplete run. The parent remains IN_PROGRESS and SQL-TIMEOUT-CANCEL-VERIFY-009 remains E2E_PENDING.

`ISOLATED_OFFLINE_TEST` — 91 focused Oracle verifier, Adapter and timeout classification tests passed. Full pytest passed **1767 tests with 3 skipped** and real system tests disabled. Ruff passed for `dba tests scripts`. Strict MyPy passed for 81 source files, `dba validate` passed for 4 assets and 119 formal SQL scripts, and `git diff --check` passed.

## 99. Oracle Thin DPY/DPI timeout error classification follow-up — 2026-11-15

Scope: corrective offline review of Oracle timeout/error normalization for `SQL-TIMEOUT-CANCEL-VERIFY-009`. No Oracle connection, credential lookup, SQL execution, permission operation, Adapter, Inventory, runtime configuration, or formal Registry SQL change was made.

The project `.venv` contains python-oracledb 3.4.2 in Thin mode. Offline inspection of its actual `oracledb.errors._Error` object shows structured `full_code`, `code`, `is_session_dead`, `isrecoverable`, and `message` fields. For driver errors, `code` can be zero; classification therefore uses the structured `full_code` and the session-dead flag rather than treating code zero as a classification. In this driver build a DPY-4024 call timeout has `is_session_dead=false`; DPY-4011 has `is_session_dead=true`. Constructed error objects using DPI-1067 and DPI-1080 messages are wrapped as `full_code=DPY-4024` and `full_code=DPY-4011` respectively, while retaining the DPI text in the message. No Thick client was loaded or exercised.

The shared normalizer now recognizes structured DPY-4024 and DPI-1067 as Oracle single-call `TIMEOUT` with `DRIVER_REPORTED` / `ORACLE_CALL_TIMEOUT`; it does not claim the server stopped the SQL. DPY-4011 and DPI-1080, plus a true `is_session_dead` field, classify as `CONNECTION_LOST` with `CANCEL_STATUS_UNKNOWN`. Connection-dead evidence takes precedence over a timeout alias. The Adapter’s own absolute `SqlDeadlineExpired` remains a separate client deadline path with unknown server-stop status. Execute versus Fetch continues to come from the Adapter’s current operation phase.

On any query error the existing Adapter clears partial rows, closes and detaches the connection, and records `DISCARDED` only when close succeeds (otherwise `UNKNOWN`). Thus even DPY-4024’s reusable-session driver flag does not lead Toolkit to reuse the connection. DPY-4011 additionally reports the driver session-dead flag. This is verified with offline fakes only; physical connection behavior against Oracle remains unverified.

`ISOLATED_OFFLINE_TEST`: the focused Oracle Adapter, Oracle acceptance verifier, and shared timeout-classification suite passed **94 tests**. The full suite passed **1770 tests, 3 skipped**. An initial full run exposed a real-clock-sensitive Oracle timeout assertion and a sandbox Temp permission failure in an unrelated SQL Server acceptance test; the Oracle assertion now injects the existing Fake Clock, and the final rerun placed process temporary files under the repository `.tmp` directory. Ruff passed for `dba tests scripts`; Strict MyPy passed for **81 source files**; `dba validate` passed for **4 assets and 119 SQL scripts**; `git diff --check` passed (Git printed existing LF/CRLF advisories only).

`WINDOWS_LOCAL_REAL_E2E`: `NOT_EXECUTED`. The Oracle live timeout scenarios from §98 remain BLOCKED / NOT_EXECUTED; no Thin/Thick database behavior is upgraded to VERIFIED by these tests. `CLASSIFY-003` remains at its accepted status with this corrective offline regression recorded; `SQL-TIMEOUT-CANCEL-VERIFY-009` remains `E2E_PENDING` and parent `SQL-TIMEOUT-001` remains `IN_PROGRESS`.

## 100. Oracle Thin loopback TCP-delay acceptance infrastructure — 2026-11-15

Scope: implement an independent, standard-library TCP response-delay proxy and stage-gated Oracle acceptance path for python-oracledb Thin mode. No Oracle database connection, credential resolution, SQL, permission operation, formal Adapter/error-model/Registry/Inventory/runtime/fixture change, or server configuration change was performed in this task.

`CODE_COMPLETE`: `scripts/acceptance/oracle_tcp_delay_proxy.py` binds only to `127.0.0.1`, accepts only a verified loopback upstream, relays opaque bytes in both directions, and never records payload. It supports a bounded server-to-client response gate for `Execute` and `Fetch`, a watchdog release, one active client at a time, monotonic byte/state events, exclusive trace creation, and cleanup reporting for sockets, worker thread, and listener port. A failed proxy remains `FAILED`; cleanup cannot turn it into a successful `CLOSED` state.

The existing Oracle acceptance harness now has an opt-in `--tcp-delay-proxy` path. The target adapter is routed through the proxy only after its Inventory endpoint is checked; the independent observer remains direct. Authentication, Preflight, and the baseline query run with the gate disarmed. For Fetch, the harness arms only before `timeout_normal` Fetch call 101, after recording one successful Execute and 100 one-row Fetch calls. It also requires post-arm client-to-server bytes, server-to-client bytes, held response bytes, and a driver-reported call timeout before a timeout case can pass. The quiet-window evidence is explicitly limited to local proxy socket observations; it does not prove absence of future in-flight traffic or server work. `SERVER_QUERY_STOP_CONFIRMED` remains false for all proxy-induced timeouts.

`ISOLATED_OFFLINE_TEST`: the proxy, harness, Oracle Adapter and timeout-classification targeted suites passed **109 tests**. The full suite passed **1785 tests, 3 skipped**. One initial full run hit a pre-existing SQL Server acceptance test failure because Python's temporary directory resolved outside the writable sandbox; rerunning the full suite with process-local `TEMP`/`TMP` and pytest basetemp under the repository `.tmp` passed. `ruff check dba tests scripts` passed. Strict MyPy passed for **82 source files**. `dba validate` passed for **4 assets and 119 SQL scripts**. `git diff --check` passed. No real system tests were enabled.

`WINDOWS_LOCAL_REAL_E2E`: `NOT_EXECUTED`. The proxy has only been exercised with local socket peers and Fake Drivers. Whether Oracle Thin emits the expected Execute and later Fetch round-trips under this proxy, which DPY/DPI error is raised, and how the live Oracle session behaves remain unverified. No proxy-induced client timeout is evidence that Oracle stopped the SQL. The separate `DRIVER_REPORTED`, `CONNECTION_DISCARDED`, and `SERVER_QUERY_STOP_CONFIRMED` evidence fields must remain distinct in a live report. `SQL-TIMEOUT-CANCEL-VERIFY-009` remains `E2E_PENDING`; no parent task state changed.

Authorized-host run command (requires the approved Windows PowerShell Desktop session, valid Credential Session, and revalidated `oraclefree` test Inventory asset):

~~~powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
$runId = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$output = ".\reports\oracle-timeout-$runId"
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_oracle_timeout `
  --inventory .\config\inventory\oracle\oracle.test.yaml `
  --tcp-delay-proxy `
  --output $output
$runExit = $LASTEXITCODE
"ExitCode = $runExit"
"Output = $output"
~~~

Do not interpret a `PARTIAL` proxy report as server-side cancellation confirmation. Review `oracle_proxy_trace.json`, the case-level evidence, and separate live driver/connection fields before accepting either Execute or Fetch. The existing formal Oracle Adapter and its configured array/prefetch sizes were not changed.

## 101. Oracle Thin proxy report review and bounded response-release follow-up — 2026-11-15

The supplied prior `WINDOWS_LOCAL_REAL_E2E` report is `reports/oracle-timeout-proxy-20261115-202942-639/summary.json`; its overall status remains `PARTIAL`.

Execute recorded `DPY-4011` / `CONNECTION_LOST`, `CANCEL_STATUS_UNKNOWN`, `call_timeout=2000 ms`, and 4109 ms elapsed. The proxy held 462 server-to-client bytes and forwarded none. It observed an additional 11 client-to-server bytes about 2000 ms after arming. At driver failure, the gate was released in `discard` mode (`driver-operation-error`); the trace records 473 total server response bytes discarded. The proxy did not block client-to-server traffic, but it withheld the server-to-client response stream through the driver failure. This is consistent with delayed timeout-recovery traffic contributing to the connection-loss result; the 11-byte message and its protocol meaning are unknown because payload is neither parsed nor recorded.

Fetch recorded `DPY-4011` / `CONNECTION_LOST`, `CANCEL_STATUS_UNKNOWN`, and 4141 ms elapsed with a 2000 ms call timeout. The same trace establishes the Fetch network path: Execute completed, 100 one-row Fetch calls returned, the gate armed before Fetch call 101, and the gate recorded client-to-server bytes, 107 server-to-client bytes, 96 response bytes held, zero forwarded, and all 107 received bytes discarded after the operation error. The pre-gate quiet window is local Socket evidence only. It does not identify the Oracle Net messages or prove server-side SQL stop.

Both cases recorded `DRIVER_REPORTED` as false for call-timeout confirmation because DPY-4011 is a connection-loss report, not DPY-4024/DPI-1067. Both cases separately confirmed `CONNECTION_DISCARDED`: Adapter detached, Driver close returned, and proxy connection closed. Recovery passed for both: full Preflight, new session identity, independent SELECT, earlier baseline retained, and JSON/JSONL/HTML/CLI parity all passed. `SERVER_QUERY_STOP_CONFIRMED` remained false.

The acceptance path now also offers `--proxy-release-after-client-data`. In that experiment the proxy still forwards every client byte immediately and records only byte counts. After it holds a server response, it releases the held response in the forward direction once it observes at least one later client byte and the minimum hold reaches the configured 2-second SQL timeout plus 100 ms. A 3.5-second hard gate lifetime forwards the response if the byte trigger does not arrive. This allows the next run to test whether server return traffic was being withheld during Thin timeout recovery. It does not assert that the extra client bytes mean a cancellation request. If the driver later reports DPY-4024/DPI-1067, the proxy records the timeout even though the response was already released; DPY-4011 remains `CONNECTION_LOST`. In all outcomes `SERVER_QUERY_STOP_CONFIRMED` remains false.

`ISOLATED_OFFLINE_TEST`: targeted Oracle proxy, acceptance harness, Adapter and classification suites passed **113 tests**. The full suite passed **1789 tests, 3 skipped** when process-local `TEMP`/`TMP` and pytest basetemp were directed to repository `.tmp`. The run without the process-local temp override reproduced one unrelated SQL Server acceptance-test sandbox permission failure; no such project test or source was changed. Ruff passed for `dba tests scripts`; Strict MyPy passed for **82 source files**; `dba validate` passed for **4 assets and 119 SQL scripts**; `git diff --check` passed.

No new real Oracle test was run in this turn. The available shell is PowerShell Core 7.6.9 from the Codex runtime package, not the required authorized Windows PowerShell Desktop host. Thus the controlled-release behavior against Oracle is `NOT_EXECUTED`; this checkpoint remains `PARTIAL`, with no `VERIFIED` result and no task-state change. The next run must preserve the existing report and use a new output directory with both proxy flags:

~~~powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
$runId = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$output = ".\reports\oracle-timeout-$runId"
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_oracle_timeout `
  --inventory .\config\inventory\oracle\oracle.test.yaml `
  --tcp-delay-proxy `
  --proxy-release-after-client-data `
  --output $output
$runExit = $LASTEXITCODE
"ExitCode = $runExit"
"Output = $output"
~~~

## 102. Oracle Thin controlled response release and DPY-4024 — 2026-11-15

The original Windows-host evidence is in `reports/oracle-timeout-release-20261115-215049-419/`. Oracle Free 23.26.3.0.0 and python-oracledb 3.4.2 Thin reported DPY-4024 in both phases, with driver limits of 2000 ms (Execute) and 1985 ms (Fetch), and 2235 ms collector elapsed in both. Fetch recorded a successful Execute, 100 consumed rows, and request and response traffic for Fetch call 101. Both cases discarded the connection and passed fresh Preflight and an independent SELECT. Server SQL stop remains unconfirmed.

Both original gate predicates failed only because the zero-forwarding check used the cumulative count after arming. The trace records release, forwarding the 462-byte Execute or 96-byte Fetch held chunk, and the proxy recording DPY-4024, in that order at the same monotonic tick. Later sends account for the remaining 122 or 121 bytes in the respective totals of 584 and 217. The synchronous Thin driver handles the initial socket timeout before its recovery receive and raises DPY-4024 after that receive. See [python-oracledb 3.4.2 protocol source](https://github.com/oracle/python-oracledb/blob/v3.4.2/src/oracledb/impl/thin/protocol.pyx#L405-L424). The precise internal timeout instant and the meaning of the additional 11 client bytes are unobserved.

The independent verifier now reports driver timeout and proxy gate verification separately. The proxy records send attempts before release, completed sends after release, and bytes flushed from the held chunk. The controlled policy requires its specified trigger and full held-chunk forwarding. The report records hold, release and driver exception observation times, an estimated driver timeout deadline, and explicit order for trace events even when timestamps tie. The estimate does not measure the internal socket timeout.

`ISOLATED_OFFLINE_TEST`: 117 targeted tests passed, including before/after/tied or absent error observations, premature forwarding, incomplete forwarding and watchdog release. Ruff and Strict MyPy passed. No new Oracle run was performed. Keep the original report PARTIAL, `SERVER_QUERY_STOP_CONFIRMED=false`, and `SQL-TIMEOUT-CANCEL-VERIFY-009` open.

## 103. Oracle Thin controlled release, separate Execute and Fetch runs — 2026-11-15

`WINDOWS_LOCAL_REAL_E2E`, supplied reports reviewed in place. Both runs used the `oraclefree` lab, Oracle Free 23.26.3.0.0, python-oracledb 3.4.2 Thin, and a NON_PRIVILEGED monitoring account.

| Selected case | Original report directory under `reports/` | Native error / driver limit / collector elapsed | Gate evidence | Other case |
|---|---|---|---|---|
| Execute | `oracle-timeout-release-r2-execute-20261115-223727-638` | DPY-4024 / 2000 ms / 2234 ms | 462 bytes held and flushed, zero before release, no overflow | Fetch NOT_EXECUTED |
| Fetch | `oracle-timeout-release-r2-fetch-20261115-223742-084` | DPY-4024 / 2000 ms / 2233 ms | 96 bytes held and flushed, zero before release, no overflow. Execute succeeded, 100 rows were consumed, and Fetch call 101 produced request and response traffic. | Execute timeout NOT_EXECUTED |

Each selected case is PASS, with `DRIVER_TIMEOUT_VERIFIED`, `PROXY_GATE_VERIFIED`, and `CONNECTION_RECOVERY_VERIFIED` all true. Both errors are TIMEOUT / ORACLE_CALL_TIMEOUT in the selected phase. The trace records release, forwarding of the held chunk, and then driver-error observation in order. Release and observation share a clock tick. Both runs discarded the old connection and incomplete result, performed no SQL retry, recovered through full Preflight on a new session, and passed the independent SELECT, baseline retention, four-format parity and proxy cleanup checks.

The top-level PARTIAL applies to the complete acceptance scope. The unselected case is marked NOT_EXECUTED in each report and server stop remains unconfirmed. Oracle Thin client timeout, Execute, Fetch, proxy gate and connection recovery are VERIFIED for this lab. `SERVER_QUERY_STOP_CONFIRMED=false` in both original reports. The observer confirmed an independent session and did not record the target SQL lifecycle. `SQL-TIMEOUT-CANCEL-VERIFY-009` remains open. The earlier report in §102 and both separate-run reports are preserved.

## 104. Oracle V$SESSION acceptance observer prototype

`ISOLATED_OFFLINE_TEST`: `--observe-v-session` adds a separate direct observation worker to the independent acceptance verifier. Each selected probe has its own evidence in `session_observation`. Fake Driver, Fake Clock and integration cases cover binding the target, matching a fresh SQL execution, active/inactive transitions, SID reuse and disappearance, incomplete keys, another execution, permission and version errors, connection loss, sampling deadline, worker exit, post-error sample timing and redaction. All paths keep `query_stop_confirmed=false`. An initial test reproduced Windows CRLF in the temporary Registry read. The verifier now normalizes line endings only for the comparison against the fixed observer SQL, after normal Registry authorization.

Final targeted pytest **134 passed**. Full pytest **1810 passed, 3 skipped** (POSIX permissions, unavailable Windows symlink privilege, and opt-in real system test). Ruff passed, Strict MyPy passed for **83 source files**, and `dba validate` passed for **4 assets / 119 formal SQL scripts**. `git diff --check` passed. Offline integration verifies observer failure isolation and omits raw error messages and binds from the observation report.

`WINDOWS_LOCAL_REAL_E2E` for the observer is `NOT_EXECUTED`. No real database connection, credential resolution, grant or cancel operation occurred. Existing §103 client-side evidence is preserved. Deployed V_$SESSION and V_$SQL visibility and target execution sampling remain to be verified on the authorized Windows host. Server-side SQL stop remains NOT_CONFIRMED.

## 105. Oracle observer automatic target tagging and exact child cursor checks — 2026-11-16

`ISOLATED_OFFLINE_TEST`: for each opt-in probe the independent verifier sets a unique CLIENT_IDENTIFIER on the target Thin connection and completes the reviewed identity round trip before starting the direct observer. It binds the tag first, checks the existing target identity, and includes the pinned SID only in later samples to detect replacement or tag changes. The cursor sample retrieves candidates for the observed SQL_ID and checks child number, container and SQL text independently. The expected text uses the outer whitespace strip applied by python-oracledb 3.4.2, retaining all internal line endings. Ambiguity, SID reuse, tag mismatch, execution change and candidate overflow cannot promote an execution to an exact match. Reports store candidate metadata and comparison outcomes without SQL text.

Targeted Oracle pytest passed **138 tests** covering the automatic tag and identity round trip ordering, independent observer preparation, SID reuse, duplicate tags, child and container differences, matching outer CRLF and rejecting internal CRLF differences, candidate ambiguity/overflow, and sampling around driver errors. Ruff passed. Strict MyPy passed for **83 source files**, and `dba validate` passed for **4 assets / 119 formal SQL scripts**. `git diff --check` passed.

Corrected observer `WINDOWS_LOCAL_REAL_E2E`: `NOT_EXECUTED`. First run the direct normal fixture with `--observe-v-session` and review `session_observation.normal`. The run should show PREPARED with complete tagged session identity and record per-candidate results if the current SQL is sampled. A fast query may finish before a complete ACTIVE sample. Existing Windows reports are unchanged. `SERVER_QUERY_STOP_CONFIRMED=false` and the verification task remains open.

## 106. Oracle observer READY, timing and previous execution evidence

Historical host report `oracle-timeout-observe-direct-20261116-193624-410` completed the normal control with 101 rows. The ACTIVE sample and Execute/collector markers shared a monotonic tick. The sample lacked a complete current execution key. Later PREV snapshots did not include PREV_CHILD_NUMBER or exact server cursor text. The historical report remains unchanged.

The independent observer now uses perf_counter_ns and event sequences for thread, readiness, actual Execute, completion and sample boundaries. It reports both clocks' declared resolutions and measured minimum positive transitions. It blocks opted-in Execute until a valid tagged baseline releases READY. Only samples wholly inside Execute with the existing exact match checks can produce ACTIVE_VERIFIED. After a successful call, a strictly later stable, new PREV key with the actual PREV_CHILD_NUMBER and a unique exact cursor can produce COMPLETED_BEFORE_SAMPLE. Observed intervening SQL, missing identity, boundary ties and ambiguity prevent promotion. Neither verdict confirms server cancellation.

Registry, driver-stripped and server SQL fingerprints report character and UTF-8 byte counts, SHA-256 and the first differing byte offset. Difference context exposes whitespace escapes and masks other bytes. The observer uses a bounded relevant-child CLOB read when full text is needed. A SQL_TEXT prefix alone cannot establish equality.

`ISOLATED_OFFLINE_TEST`: targeted Oracle pytest **155 passed**. Full pytest **1808 passed, 3 skipped, 23 failed**. The failures are Windows ACL checks in the existing encrypted credentials, legacy read-only migration, and SQLite credentials suites. A separate run with a fresh short temporary directory reproduced the same 23 failures. The SQLite store's DACL check rejected an unexpected trustee in the temporary test directory. No credential code, ACL checks or tests were changed to bypass them. Ruff passed, Strict MyPy passed for **83 source files**, `dba validate` passed for **4 assets / 119 formal SQL scripts**, and `git diff --check` passed.

`WINDOWS_LOCAL_REAL_E2E` for this revision is `NOT_EXECUTED`. Use the direct `oraclefree` control with `--observe-v-session` on the authorized Windows PowerShell Desktop host, and inspect `session_observation.normal` for READY, sample boundaries, fingerprints, and the two verdicts. `SERVER_QUERY_STOP_CONFIRMED=false`. The verification task remains E2E_PENDING.

## 107. Oracle independent observer full-text and phase-boundary fixes

Historical `WINDOWS_LOCAL_REAL_E2E` evidence reviewed from `reports/oracle-timeout-observe-timing-20261116-200214-789`. READY and the normal 101-row control passed, but ACTIVE_VERIFIED and COMPLETED_BEFORE_SAMPLE were false. For the target cursor, the captured 85-byte SQL_FULLTEXT fingerprint matched driver_strip. The bounded SQL_TEXT differed at byte offset 28, where the LF of an internal CRLF appeared as a space. The pre-fix predicate rejected the PREV cursor. The first regular sample started 2.2049 ms before Execute and completed 21.7698 ms after Execute began. Execute itself returned after 0.8048 ms. A corrected text comparison cannot turn that sample into a verified execution.

The reference observer snapshot and extended tests were compared with the checkout, together with the test patch and handoff. The named `oracle_observer_fix_and_todo.patch` was absent from the reference directory. The integration uses complete, exact SQL_FULLTEXT when available and verifies CLOB length and read completeness within the existing bound. Reads are attempted for the relevant candidate even if short SQL_TEXT already matches. A complete full-text mismatch vetoes the match. An incomplete, failed or over-limit read is UNVERIFIED and cannot authorize correlation. A non-truncated SQL_TEXT can be used when no CLOB value was supplied and no read failed. The SQL_ID, child, container, uniqueness and session/execution guards remain in force. Completion now rejects samples that cross or tie Execute start, Execute return or target completion. No existing assertion was removed or skipped.

`ISOLATED_OFFLINE_TEST` commands, run in order from the project directory:

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_oracle_session_observer.py tests/test_oracle_timeout_acceptance.py tests/test_oracle_tcp_delay_proxy.py tests/test_oracle.py tests/test_timeout_classification.py --basetemp .tmp\ora107-target
$tmp=(Resolve-Path -LiteralPath '.tmp').Path
$env:TEMP=$tmp
$env:TMP=$tmp
$env:DBA_TOOLKIT_SYSTEM_TESTS='0'
.\.venv\Scripts\python.exe -m pytest -q -rs --tb=short --basetemp .tmp\ora107-full -o cache_dir=.tmp/ora107-cache
.\.venv\Scripts\ruff.exe check dba tests scripts
.\.venv\Scripts\mypy.exe --strict --explicit-package-bases dba scripts/acceptance/verify_oracle_timeout.py scripts/acceptance/oracle_tcp_delay_proxy.py scripts/acceptance/oracle_session_observer.py
.\.venv\Scripts\dba.exe validate
git diff --check
~~~

| Check | Exit | Actual result |
|---|---:|---|
| Oracle targeted pytest | 0 | 177 passed, 0 failed |
| Full pytest | 1 | 1830 passed, 3 skipped, 23 failed |
| Ruff | 0 | All checks passed |
| Strict MyPy | 0 | 83 source files passed |
| dba validate | 0 | 4 assets and 119 formal SQL scripts validated |
| git diff --check | 0 | Passed, with existing LF/CRLF notices |

The current isolated pytest cache has exactly the same 23 failing node IDs as the §106 credential rerun: SQLite credentials 18, encrypted credentials 3, legacy read-only migration 2. The failure path is `CredentialStoreUnsafe` at the Windows DACL trustee check. Read-only Get-Acl inspection of corresponding synthetic test directories in both runs found two inherited trustees outside the accepted current-user/SYSTEM set. The tests and ACL security check were kept intact. The full suite remains failing in this environment.

Host validation of the corrected observer is `NOT_EXECUTED`. Repeat the direct normal `oraclefree` probe with `--observe-v-session` on the authorized Windows PowerShell Desktop host. Exact cursor text can verify while the short sample remains timing-ambiguous. `SERVER_QUERY_STOP_CONFIRMED=false`. The task remains E2E_PENDING.

## 108. Oracle observer first-poll schedule and crossing samples

Historical `WINDOWS_LOCAL_REAL_E2E` evidence comes from `reports/oracle-timeout-observe-fulltext-20261116-205137-866`. READY and the normal 101-row control passed. Relative to Execute start, READY occurred at −2.6356 ms, Execute returned at +0.9048 ms, and the target call finished at +2.3667 ms. Sample 2 ran from −2.6239 ms to +25.1781 ms and returned the unchanged PREV baseline without a current execution key. Samples 3–5 began at +189.3108, +374.1640 and +560.5551 ms and agreed on the new complete PREV key and exact, unique SQL_FULLTEXT match. The archived verdict remains UNKNOWN with `AMBIGUOUS_EXECUTION_WINDOW`. The original report was preserved.

The worker acquires the baseline before READY, waits for Execute start, and polls after either the target call finishes or a 10 ms grace period expires. The ordinary 150 ms sampling interval is retained. The first-poll marker records which condition released it. ACTIVE_VERIFIED requires the full sample interval strictly inside Execute. Samples crossing or tying Execute start, Execute return or target completion remain UNKNOWN. They cannot establish a completed execution. Incompatible current or previous execution fields, cursor ambiguity or unverified target text, observer failures, and session identity changes still block completion attribution.

COMPLETED_BEFORE_SAMPLE requires the successful target result, unchanged pinned session, fresh complete PREV key including the actual child number, and exact unique matching cursor. At least two strictly ordered, nonoverlapping post-call samples must independently agree. The supplied timeline replay keeps sample 2 UNKNOWN and supports completion from samples 3–5. This is offline attribution of a normally completed control. `SERVER_QUERY_STOP_CONFIRMED=false`.

Commands for the `ISOLATED_OFFLINE_TEST` and local checks:

~~~powershell
$env:DBA_TOOLKIT_SYSTEM_TESTS='0'
$env:TEMP=(Resolve-Path .tmp).Path
$env:TMP=$env:TEMP
.\.venv\Scripts\python.exe -m pytest -q tests/test_oracle_session_observer.py tests/test_oracle_timeout_acceptance.py tests/test_oracle_tcp_delay_proxy.py tests/test_oracle.py tests/test_timeout_classification.py --basetemp=.tmp/ora108-target -o cache_dir=.tmp/ora108-target-cache
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp=.tmp/ora108-full -o cache_dir=.tmp/ora108-cache
.\.venv\Scripts\ruff.exe check dba tests scripts
.\.venv\Scripts\mypy.exe --strict --explicit-package-bases dba scripts/acceptance/verify_oracle_timeout.py scripts/acceptance/oracle_tcp_delay_proxy.py scripts/acceptance/oracle_session_observer.py
.\.venv\Scripts\dba.exe validate
git diff --check
~~~

Oracle targeted pytest exited 0 with **186 passed**. Full pytest exited 1 with **1839 passed, 3 skipped, 23 failed** in 109.52 seconds. The failing node IDs match §107 exactly. Windows DACL validation for the synthetic credential store returned `CredentialStoreUnsafe` in 18 SQLite, three encrypted credentials and two legacy read-only tests. The credential checks and test configuration were kept intact.

Ruff, Strict MyPy (83 source files), `dba validate` (4 assets and 119 SQL scripts), and `git diff --check` each exited 0. The Git check emitted line-ending warnings.

The authorized-host run of these changes is `NOT_EXECUTED`.

## 109. Oracle Free SYS lab Execute and Fetch timeout

The supplied normal-control report `reports/oracle-timeout-observe-scheduling-20261116-210922-045` verified the revised observer on Windows. Preflight, the 101-row control, and READY passed. Four post-call samples agreed on the complete PREV key and exact unique full text. `COMPLETED_BEFORE_SAMPLE=true`, `ACTIVE_VERIFIED=false`, and `SERVER_QUERY_STOP_CONFIRMED=false`. The control was reviewed from its archived report.

`WINDOWS_LOCAL_REAL_E2E`: Windows PowerShell Desktop identified the `oraclefree` container publishing port 1521. The fixed test Inventory and static LoadTest profile matched the local FreePDB1 endpoint. Actual connections verified Oracle Free 23.26.3.0.0, python-oracledb 3.4.2 Thin, CDB with PDB FREEPDB1, service `freepdb1`, and SYS with `ISDBA=TRUE`. `SYS.DBMS_LOCK` was VALID and `SLEEP(0.01)` succeeded using existing SYS privileges. The preflight evidence is `reports/oracle-sys-timeout-preflight-20261116-212435-953`. The first Execute attempt (`reports/oracle-sys-timeout-execute-20261116-212508-791`) stopped at observer readiness because a bind name collided with the driver method's statement parameter. No long test SQL was sent in that attempt. The bind was renamed before rerunning.

The independent lab script uses a six-second sleep and a 2,000 ms Thin call timeout. Execute uses a fixed anonymous PL/SQL block. Fetch uses a statement-local `WITH FUNCTION` on two rows with `arraysize=1` and `prefetchrows=0`. Only row 2 calls SLEEP. Both scenarios use an independent SYS observer and an exact SQL text and child match. The script gives the observer time to sample after the driver error before closing the local target handle. No database objects, grants or revocations were needed. No explicit cancel, kill, DDL or DML was sent. The production Registry, Adapter, permission model, and ordinary observer were outside this experiment.

- Execute, `reports/oracle-sys-timeout-execute-20261116-212608-720`. The driver returned DPY-4011 at +4020.422 ms. SID 228 / serial 17339 / CON_ID 3 stayed ACTIVE with SQL_ID `4xnf0c78541y4`, child 0, execution ID 16777216 and unchanged execution start. Samples bracketed the configured 2 s threshold at +1975.770 and +2053.500 ms. The first complete post-error sample began at +4083.173 ms. The last exact ACTIVE sample began at +5954.573 ms. The independent observer first sampled the session absent at +6032.741 ms and continued to sample absence through roughly +7984 ms.
- Fetch, `reports/oracle-sys-timeout-fetch-20261116-212617-410`. Execute succeeded in 233.695 ms and the first Fetch returned row 1 in 1.091 ms. The next Fetch returned DPY-4011 in 4007.391 ms. Relative to that Fetch start, samples bracketed the 2 s threshold at +1952.320 and +2031.840 ms. SID 228 / serial 36603 / CON_ID 3 remained ACTIVE with SQL_ID `arqvjg9zqxdn9`, child 0, execution ID 16777216 and unchanged execution start. The first complete post-error sample began at +4052.811 ms. The last exact ACTIVE sample began at +5923.503 ms. The first absent sample began at +6078.286 ms and samples continued through roughly +7949 ms.

The exact ACTIVE matches were in `PL/SQL lock timer`, wait class `Idle`. A call can be ACTIVE while waiting on that event. In both runs the execution continued after the driver reported connection loss. Absence around the configured six-second sleep is consistent with natural completion and session cleanup. The observer did not capture the same live session transitioning to INACTIVE with a stable matching PREV key or any direct server cancellation result. Exact stop time and cause are unconfirmed. `SERVER_QUERY_STOP_CONFIRMED=false`. The old connections were closed and not probed with SELECT after DPY-4011. Both observer threads joined. Fresh connections had distinct SID/serial pairs, passed independent lab identity checks and returned 1 from `SELECT 1 FROM dual`. No residual target session was visible in the final samples. The task remains `E2E_PENDING`.

To reproduce after review, inside the authorized Windows PowerShell Desktop host:

~~~powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
if ($PSVersionTable.PSEdition -ne 'Desktop') { throw 'Use Windows PowerShell Desktop.' }
foreach ($phase in 'preflight','execute','fetch') {
    $out = "reports/oracle-sys-timeout-$phase-" + (Get-Date -Format yyyyMMdd-HHmmss-fff)
    .\.venv\Scripts\python.exe -m scripts.acceptance.verify_oracle_sys_timeout --phase $phase --output $out
    if ($LASTEXITCODE -ne 0) { throw "Oracle lab phase $phase failed. Review $out/summary.json." }
}
~~~

Offline validation commands, with the real-database system tests disabled:

~~~powershell
$env:DBA_TOOLKIT_SYSTEM_TESTS='0'
$env:TEMP=(Resolve-Path .tmp).Path
$env:TMP=$env:TEMP
.\.venv\Scripts\python.exe -m pytest -q tests/test_oracle_sys_timeout_acceptance.py tests/test_oracle_session_observer.py tests/test_oracle_timeout_acceptance.py tests/test_oracle_tcp_delay_proxy.py tests/test_oracle.py tests/test_timeout_classification.py --basetemp=.tmp/ora109-target2 -o cache_dir=.tmp/ora109-target2-cache
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp=.tmp/ora109-final2 -o cache_dir=.tmp/ora109-final2-cache
.\.venv\Scripts\ruff.exe check dba tests scripts
.\.venv\Scripts\mypy.exe --strict --explicit-package-bases dba scripts/acceptance/verify_oracle_timeout.py scripts/acceptance/oracle_tcp_delay_proxy.py scripts/acceptance/oracle_session_observer.py scripts/acceptance/verify_oracle_sys_timeout.py
.\.venv\Scripts\dba.exe validate
git diff --check
~~~

`ISOLATED_OFFLINE_TEST`: targeted pytest exited 0 with **193 passed**. Full pytest exited 1 with **1846 passed, 3 skipped, 23 failed** in 109.53 seconds. The failing node IDs are unchanged from §108 and reproduce Windows DACL `CredentialStoreUnsafe`. Ruff, Strict MyPy (84 files), `dba validate` (4 assets and 119 SQL scripts), and `git diff --check` each exited 0. The Git check emitted LF/CRLF warnings.

## 110. Oracle Thin PING recovery experiment, phase A

The independent SYS harness now has a PING-only phase. The direct control uses no relay. The relay is restricted to one accepted loopback connection and uses the existing verified Inventory and static lab profile. Authentication is forwarded without gating. A bounded frame reader tracks the Oracle Net length transition at ACCEPT and distinguishes BREAK (1), RESET (2), and INTERRUPT (3). Only a complete client INTERRUPT, observed after the armed PING and a held response and successfully forwarded upstream, can trigger release. No wire payload is logged. The harness records configured `disable_oob`, the source-inferred OOB state and the actually observed Marker separately.

The release branch requires DPY-4024 and successful response release after the forwarded INTERRUPT. A subsequent individually timed PING confirms connection usability only if it succeeds. The hold branch requires DPY-4011 with a recovery timeout reason, no response release, no proxy failure or earlier upstream EOF, and client transport termination observed before harness cleanup. A watchdog expiry, malformed frame or failed connection is inconclusive. The experiment always sets `SERVER_QUERY_STOP_CONFIRMED=false`. A1 and A2 real Oracle runs are `NOT_EXECUTED` for this implementation. The task remains `E2E_PENDING`.

For authorized Windows PowerShell Desktop use after review. Run one scenario at a time and review its report before the next scenario.

~~~powershell
Set-Location -LiteralPath 'D:\DBA\DBAToolKit'
if ($PSVersionTable.PSEdition -ne 'Desktop') { throw 'Use Windows PowerShell Desktop.' }
$scenario = 'direct' # A1, or after A2 approval: transparent, release, hold
$out = "reports/oracle-ping-$scenario-" + (Get-Date -Format yyyyMMdd-HHmmss-fff)
$arguments = @('--phase', 'ping', '--ping-scenario', $scenario, '--output', $out)
if ($scenario -ne 'direct') { $arguments += '--approved-ping-relay' }
.\.venv\Scripts\python.exe -m scripts.acceptance.verify_oracle_sys_timeout @arguments
~~~

The relay limits held bytes to 64 KiB, the gate to six seconds and the relay lifetime to 15 seconds. Closing the context joins the relay worker, closes the listener and both sockets, and drops the in-memory buffers. The run has no database objects or privileges to reverse. The original Execute and Fetch reports in §109 are preserved.

`ISOLATED_OFFLINE_TEST`: Oracle-focused pytest **208 passed**. Full pytest **1861 passed, 3 skipped, 23 failed**. All 23 failing node IDs match §109's Windows DACL failures. Ruff, Strict MyPy (85 source files), `dba validate` (4 assets and 119 SQL scripts), and `git diff --check` passed. The CLI rejected an A2 request without the relay approval argument before it created an output directory or opened a connection.

## 111. A2.2 post-release Oracle Net framing

The archived Windows report `reports/oracle-ping-release-20261116-222701-785` remains `INCONCLUSIVE`. It recorded ACCEPT protocol 319, a 16-byte held response, a forwarded 11-byte client INTERRUPT (3), a 16-byte release, and DPY-4024 on the target PING. The relay then rejected upstream traffic with `unsupported_tns_frame`. The independent follow-up PING returned DPY-4011 after the relay shutdown. The report lacks the rejected frame's type, declared length, flags and read boundaries. Its exact form and TCP segmentation cannot be reconstructed from the original evidence.

The old parser applied the fixed client writer's Marker length and zero header flag restrictions in both directions. The 3.4.2 Thin receive path reads the server packet type and flags separately, then reads the recovery Marker subtype at the third byte after the header. The relay now applies that distinction while keeping the client INTERRUPT trigger strict. Unknown types, invalid lengths and unsupported state transitions still stop the relay. Response release also waits for a validated server frame boundary. Relay failures log only safe framing metadata, including the direction, declared length, length field width, state and count of frames completed in the current read. Partial send failures cannot count as a successful forward. No application payload is retained in the report.

`ISOLATED_OFFLINE_TEST`: **215 targeted pytest tests passed**. Synthetic coverage includes post-release server Marker and DATA sequences, fragmentation and coalescing, ACCEPT framing transition, unknown type and invalid length rejection, partial forwarding failure, and original byte ordering. Ruff, Strict MyPy (85 source files), `dba validate` (4 assets and 119 scripts), and `git diff --check` passed. The full suite was not rerun. The revised A2.2 Oracle run and A2.3 were not executed. `SERVER_QUERY_STOP_CONFIRMED=false`; the task remains `E2E_PENDING`. See §110 for the approved-host command using scenario `release` and a fresh output directory.

## 112. V0.9.1 four-engine development closeout

The current source audit reviewed Adapter connection settings, preflight and least-privilege checks, reviewed Registry entry points, driver error and deadline handling, cursor teardown, connection discard and output evidence. Public Incident, Finding, HTML workbench, report models, runtime and portable driver management remain in the existing product architecture. This checkpoint includes the previously uncommitted MySQL and PostgreSQL session-timeout budgeting and diagnostics, Oracle driver error classification, their regression coverage, and the three independent acceptance harnesses with reviewed fixtures. The SQL Server Adapter, Oracle Adapter, production SQL Registry and portable release machinery require no source changes for this checkpoint.

- **Oracle.** Sections 98–103 record the standalone harness and scoped Oracle Free 23.26.3.0.0 / python-oracledb 3.4.2 Thin client-side Execute and later network Fetch timeout, failed-result discard, connection disposal, fresh Preflight and report agreement. The Adapter passes a bounded TCP connect timeout and reapplies the remaining budget before each controlled Execute or Fetch. It detaches failed connections and uses a fresh health/preflight path for recovery. Per-round-trip timeout and driver recovery can outlast the application deadline in a single call. §109 independently observed the same SQL still ACTIVE after both DPY-4011 errors. The archived direct PING and transparent A2.1 completed normally. Two later A2.2 reports recorded a forwarded INTERRUPT, a released 17-byte response, both RESET directions, target DPY-4024, and ORA-01013 on the subsequent PING. This establishes `RECOVERY_RECEIVE_COMPLETED_CONNECTION_UNVERIFIED`. The historical DPY-4011 source branch, A2.2 error attribution and same-connection usability, and A2.3 remain non-blocking research. `SERVER_QUERY_STOP_CONFIRMED=false`.
- **MySQL.** Existing active/slow diagnostics, locks and waits, and SQL-source and resource evidence retain the documented capability gates. §§93–94 confirm native 3024 for the 8.4.11 SESSION, hint and streaming Fetch scenarios, discard, fresh Preflight and output agreement. The committed changes reserve setup and response time before attempting a reviewed SELECT. SHOW automatic cancellation remains BLOCKED, and independent execution lifecycle evidence still lacks END_EVENT_ID. No broader version or server stop claim follows.
- **PostgreSQL.** Existing active sessions, blocking, transactions, waits and Top SQL retain their existing gates. §97 confirms native 57014 with explicit statement_timeout for the PostgreSQL 16.15 Execute control, discard and fresh Preflight. This commit retains the session setup and response reserve and classifies the timeout cause from the server's primary diagnostic. Network Fetch remains BLOCKED on the default buffered cursor. The product does not enable extensions or gather plans by replaying captured SQL; PLAN-PD-PG-001 is a feasibility assessment for pre-existing plan evidence.
- **SQL Server.** Active SQL, blocking, lock-object resolution, Memory Grant, cached/current request plans and resource waits were reviewed in the existing source and offline suites. The Memory Grant nonempty live evidence remains subject to §26. SQL Server timeout/server-stop E2E in this task is NOT_EXECUTED. No standalone Ghost/Version Ghost diagnosis was found in the audited source. General SQL Server 2008 R2+ scope does not certify each feature or version.

The three database acceptance harnesses and Oracle Net relay remain outside the regular CLI/Adapter runtime. No real database, permission, or production configuration was changed or exercised in this closeout. Local raw reports and prior review bundles are preserved outside this commit. The server-stop verification task retains its Backlog status, and the portable no-Python, disconnected-network and cross-version update gaps remain open.

Quality gates for the 2026-11-17 checkpoint:

- `ISOLATED_OFFLINE_TEST`: Oracle-focused pytest **272 passed**. The 34-module four-engine and shared-feature selection, covering report rendering, Incident, registry checks, timeout and connection safety, and portable update, passed **1183 tests**.
- The isolated full suite reported **1869 passed, 3 skipped, 23 failed**. Its failing pytest node IDs exactly match the earlier DACL baseline and reproduced `CredentialStoreUnsafe` in Windows credential-store validation. Security checks and test selection were preserved.
- The complete Windows host offline rerun reported **1892 passed, 3 skipped, 0 failed** with the real-database system-test switch disabled. This is offline regression evidence.
- Repository Ruff and Strict MyPy (87 product and acceptance source files) passed. Local `dba validate` validated four configured assets and 119 formal SQL scripts. Working-tree and staged Git whitespace checks are part of the checkpoint.

## 113. SQL Server Baseline JSON file failure and offline correction

`WINDOWS_LOCAL_REAL_E2E`: SQL Server 2022 Baseline at `af2d858` completed five collectors and produced HTML and JSON in the archived local run `slow-sqlserver-e2e-5ebd11dce6d04803aa7b7fd2cc0e8be7`. Python 3.12 decoded the JSON file as UTF-8 but rejected an unescaped newline at line 121, column 79 (character 3597 with newline normalization). The Baseline acceptance remains **failed** pending a new valid and verified live report pair. The original artifacts are preserved.

The broken field is the fixed Chinese note in `report.details.lock_resources.note`. It originates in the lock-evidence builder, outside the raw DMV strings. The product renders HTML with the same collected report model and serializes JSON with the shared redaction/localization and `json.dumps` path. In a local offline PowerShell 5.1 reproduction, the UTF-8 serialized note was valid before the pipe. Decoding that native stdout stream as CP936 and writing it with `Set-Content -Encoding UTF8` reproduced the exact damaged note line, including private-use characters and the missing closing quote. The archived BOM is independent of the corruption.

The common `diagnose --json-report` option writes the sanitized diagnostic payload without a native-shell text pipe. It serializes UTF-8 without a BOM, validates a temporary file in the destination directory, publishes it via atomic replacement, and reparses the published file. JSON write or verification errors return a failed diagnosis exit code. The Baseline verifier now uses this direct file path. The report uses the same capture as HTML.

No database was connected and no load was started during this correction. The next authorized Windows host run must use a fresh Baseline directory and pass the Python and PowerShell JSON checks, same-capture HTML comparison, and `verification.json` gate before starting the later P5 scenarios.

Offline regression: the four-engine and shared-report selection passed **1069 tests**, including native PowerShell 5.1 readback under CP936, Chinese and private-use characters, every U+0000–U+001F code point, quote and backslash escaping, multi-line SQL, and failed JSON publication evidence. Full Windows host offline pytest passed **1898 tests, 3 skipped** with real database tests disabled. Ruff, Strict MyPy (87 sources), `dba validate` (4 assets and 119 SQL scripts), PowerShell syntax validation and `git diff --check` passed. SHA-256 verified both archived artifacts were unchanged.

## 114. SQL Server Baseline same-capture HTML comparator

The archived live run `reports/slow-sqlserver-e2e-552ef663c4094fecb975eec507bf9e6d` contains parseable Baseline JSON and an HTML report with `aria-label` after the `current-requests` ID. The prior verifier assumed the ID was immediately followed by `>` and raised `IndexError`. The embedded Python now identifies real HTML elements by ID, requires exactly one of each region in the expected order, and accepts zero cards for the idle snapshot. The count for nonempty captures still follows the renderer's configured card limit. Request ordering, SQL text, copy text, truncation, and summary comparisons remain enforced.

`ISOLATED_OFFLINE_TEST`: Replayed the exact embedded comparator on the archived JSON/HTML pair. Its exit code was **0** for **0 requests**. The older §113 JSON still fails parsing. SHA-256 checks confirmed that both pairs were unchanged. The newer archive has no `verification.json`. Full live Baseline verification is `NOT_EXECUTED` in this correction and remains pending before case B. No database connection or load run was started.

Offline verification passed **13 comparator tests** and **1082 tests** in the four-engine and shared-report selection. Full Windows host offline pytest passed **1911 tests, 3 skipped** with real database tests disabled. Ruff, Strict MyPy (88 source files), `dba validate` (4 assets and 119 SQL scripts), PowerShell syntax validation, and `git diff --check` passed.

## 115. CONFIG-003 diagnostic policies and instance overrides

The user authorized all existing workspace changes at af2d858 as the development
baseline. CONFIG-003 adds nested settings diagnostics, separate Inventory
diagnostics with field-level defaults merging, and bounded resolution with
provenance. Explicit CLI Top N overrides instance diagnostics, Inventory defaults,
global diagnostics, legacy engine fields and program defaults. The four engine
Slow settings retain their native filtering/counting rules. SQL Server long
transactions remain independent of other engines' idle transactions. The original
minimum-based SQL timeout resolver and absolute Execute/Fetch deadline are retained.

JSON records applicable values, source, overridden values and hard-limit equality.
HTML and CLI use the same effective values and sources. A direct CLI regression
found that Top SQL's dedicated HTML summary suppresses generic metadata; the
Presenter now includes a diagnostic configuration evidence section in that report.
Manual plans retain their existing routes and protections.

Automatic plan collection is **NOT_IMPLEMENTED**. Enabling it is rejected before
credential resolution or connection. Its default is false. The reserved per-report
plan count accepts 1..5 and explicitly carries AUTO_COLLECTION_NOT_IMPLEMENTED.
Batch plan identity, deduplication and bounded automatic collection have no
implementation or E2E claim. MySQL/PostgreSQL gain no plan route from this change.
The complete mapping and range audit is in docs/DIAGNOSTIC_CONFIGURATION.md.

All evidence in this section is offline. Real database verification of the new
configuration is **NOT_EXECUTED**. Existing SQL Server Baseline and Oracle/MySQL/
PostgreSQL evidence remains scoped to its original reports.

The initial full regression found six disk-growth test doubles without settings;
the call now preserves the prior default for those existing callers. A subsequent
full run found a repository example-name constraint; the diagnostics example was
merged into the existing disabled SQL Server example. Safety assertions were
retained. No security checks were relaxed.

Workspace preservation was checked against a local pre-change snapshot of all
24 existing modified/untracked files. All files remain present. Unchanged files
were verified by SHA-256. The CLI retains all 13 prior added lines; the original
JSON publication module, Baseline verifier and its regression files are identical
to their pre-CONFIG-003 contents. Historical Backlog table rows and the original
Acceptance/Usage byte prefixes are retained. Branch main and HEAD af2d858 remain
unchanged, with an empty staging area.

The CONFIG-003 policy/CLI suite passed 125 tests. The four-engine, configuration,
timeout, Inventory, credential, Incident and report selection passed 1455 tests
with 1 skipped. These are offline regressions.

Final full Windows host offline pytest completed with **2036 passed, 3 skipped,
0 failed**, exit code 0, with DBA_TOOLKIT_SYSTEM_TESTS=0. No Windows DACL failures
occurred in this approved-host run. Ruff passed. Strict MyPy passed across 88
product/acceptance source files. dba validate passed for 4 existing assets and
119 scripts; the disabled example Inventory/settings also validated. Git diff
whitespace checks passed.

The policy/CLI tests execute the real CLI with Fake Drivers and synthetic
Inventory files, including Top N precedence and same JSON/HTML evidence. They
verify that auto_collect=true never reaches credential resolution or driver
connect. No live database or actual credential was accessed. Evidence category
is offline regression; this does not extend any WINDOWS_LOCAL_REAL_E2E claim.

## 116. CONFIG-003 human-review configuration and plan-scope audit

This review supersedes section 115's automatic-plan placeholder contract.
plans.auto_collect and plans.max_plans_per_report served no implemented runtime
capability. They are removed from the formal schema, example and current usage
guide. Both keys, including auto_collect=false, now fail as unknown settings
before credential acquisition or connection. Historical section 115 is retained.

SQL Server's independent Plan Analyzer still consumes plan_top_operators,
plan_large_scan_rows and both cardinality ratios. plan_max_xml_size is bounded
against the version-profile max_xml_bytes. The 50000 XML element and 10000
operator protections remain. Main diagnosis performs no plan acquisition and
embeds no complete XML. Its plan guidance and commands remain engine-specific.
Disclosure of plans.sqlserver settings as configuration metadata does not invoke
the independent analyzer. Deep plan analysis remains separate from realtime
diagnosis; the review adds no EXPLAIN or other plan query.

The six-policy priority matrix uses distinct synthetic values, in this order
of increasing priority, and checks the effective field and recorded source.

- SQL timeout uses default 30, global 19, Inventory defaults 17, instance 13.
  Legacy engine placement of this global policy remains forbidden. Registry
  script and connection caps continue to shorten the effective SQL deadline.
- Slow uses default 10, legacy 11, global 21, Inventory defaults 31, instance 41.
- Top N uses default 10, legacy 11, global 21, Inventory defaults 31, instance 41,
  and explicit CLI 3. Separate CLI tests use instance 7 versus explicit CLI 3.
- Concurrency uses default 50, legacy 11, global 21, Inventory defaults 31,
  instance 41.
- Idle transactions use default 60, legacy 11, global 21, Inventory defaults 31,
  instance 41 for MySQL, PostgreSQL and Oracle.
- SQL Server long transactions use default 3600, legacy 3611, global 3621,
  Inventory defaults 3631, instance 3641.

Only Top N has a corresponding explicit CLI option in the current product.
CLI priority for the other policies is not applicable; no new flags were added.
The matrix covers each applicable engine and each layer independently. It also
checks hard-limit equality and rejects values above the maximum. SQL Server
critical/warning ratios retain the additional ordering constraint.

Four real Collector classes with Fake Drivers filter at an instance-derived
17-second threshold, excluding 16.999 seconds (16 seconds for Oracle's native
integer unit) and including 17 seconds. Source audit confirms SQL Server
active_requests, MySQL active_statements, PostgreSQL active_queries and Oracle
active SQL requests drive concurrency, rather than total connected sessions.
Idle transaction state/identity checks remain engine-specific. SQL Server Slow
and disk-growth both receive the effective independent long-transaction threshold.

Top SQL and Active SQL CLI regressions verify bound query limits, console and
JSON file evidence, and HTML values/sources for instance defaults and CLI overrides.
HTML uses the diagnostic report's resolved evidence. No template reads settings.
Existing legacy Inventory, timeout/deadline, readonly Registry, credential safety
and report tests remain part of the offline regression selection.

ISOLATED_OFFLINE_TEST / offline verification on 2026-11-18:

- Configuration suite: 232 passed (previous delivery 125, net increase 107).
- Same four-engine/shared selection: 1562 passed, 1 skipped (previous 1455,
  1 skipped). The full suite completed 2143 passed, 3 skipped, 0 failed,
  exit 0 (previous 2036 passed, 3 skipped). Real database tests were disabled
  with DBA_TOOLKIT_SYSTEM_TESTS=0. No DACL failures occurred on the approved host.
- Ruff passed. Strict MyPy passed across 88 product/acceptance files.
  dba validate passed for 4 existing assets / 119 scripts and for the disabled
  SQL Server example / shared settings. git diff --check passed.
- The 36 pre-review working-tree files remain present. SHA-256 comparison
  confirmed 27 were unchanged. The 9 amendments are diagnostic_config.py,
  its test, the settings example, current configuration/usage/TODO documents,
  and the three Backlog/Progress/Acceptance files. In particular CLI, atomic
  JSON publication, Baseline comparator, Adapters, Registry and Deadline
  implementations were unchanged in this review.

Commands used project .venv executables. The configuration selection was
pytest -q tests/test_diagnostic_config.py. The four-engine selection includes
oracle/mysql/postgresql/sqlserver, incident/html_reports/slow, diagnostic_config,
sql_timeout/inventory_scale/connection_credentials/disk_growth modules, excluding
integration entrypoints. Full pytest used -q --tb=short with a unique local
basetemp/cache and retained logs under .tmp/config003-human-*. No real database
connection or actual credential was used. Current database E2E remains
NOT_EXECUTED. CONFIG-003 remains CODE_COMPLETE awaiting human acceptance.

## 117. CONFIG-003 four-engine live acceptance attempt

On 2026-11-18 the user authorized read-only live configuration acceptance.
The actual launcher was explicitly verified as Windows PowerShell Desktop
5.1.26100.9818 at System32/WindowsPowerShell/v1.0/powershell.exe. Project Python
was the Windows .venv executable, version 3.12.14, platform win32. The encrypted
Credential Session was LOCKED, while the OS credential store was available and
contained each selected test asset's credential. The existing CLI auto resolver
was used; no credential values were printed or copied.

Each exact single-asset Inventory was checked as enabled, environment=test,
host=127.0.0.1 before connecting. Original database/service targets were preserved.
WINDOWS_LOCAL_REAL_E2E evidence here covers connection attempts only:

- mysql84, port 3306, original database mysql: test-connection exit 1,
  native 2003 with WinError 10061 connection refused.
- pg16, port 5432, original database postgres: test-connection exit 1,
  psycopg connection timeout expired, no SQLSTATE returned.
- oraclefree, port 1521, original service freepdb1: test-connection exit 1,
  DPY-6005 with WinError 10061 connection refused.
- sqlserver2022, port 1433, original database master: test-connection exit 1,
  ODBC Driver 17 returned SQLSTATE 08001 / native 258 login/network timeout.
  Existing TLS options were retained; no weaker retry was attempted.

The readonly local listener enumeration succeeded and found no listeners on
1433, 1521, 3306 or 5432. No Docker Desktop/backend processes were found.
docker context was desktop-linux; docker ps exited 1 because the local
dockerDesktopLinuxEngine named pipe did not exist. This establishes unavailable
local test endpoints in the observed host context. It does not establish
incorrect passwords, database grants or a CONFIG-003 policy failure.

Evidence is preserved in
reports/config003-fourdb-20261118-191510-403019. Each asset has preflight.json,
preflight.cli.txt and preflight.stderr.txt. summary.json retains the run results;
assessment.json adds host checks, sanitized native errors and limitations.
comparison.csv covers all four assets and default/global/instance modes.
Its policy values are explicitly intended test inputs; observed values are empty.
Actual server versions and account classifications could not be verified.

All three diagnostic modes, Collector behavior, Top N, transaction/concurrency
effects and JSON/HTML/CLI parity are NOT_EXECUTED for this live attempt.
Diagnostic JSON/HTML reports were not generated because preflight failed.
No database diagnostic query, plan query, load, permission/configuration change,
explicit cancellation, container/service startup or database modification was
performed. Restore the existing local lab services before another preflight and
use a new output directory. CONFIG-003 remains CODE_COMPLETE pending human review.
The full offline gate from section 116 was not rerun or presented as live evidence.
git diff --check passed for this documentation update.

## 118. CONFIG-003 four-engine live retry after lab startup

The user confirmed the containers had previously been stopped and authorized
retry. All four existing containers were running at the recheck. The actual
launcher was again Windows PowerShell Desktop 5.1 from System32, with Windows
project .venv Python. Each exact Inventory remained enabled, loopback and test.
The CLI auto resolver used the existing OS store; the encrypted session being
LOCKED did not reject those available credentials.

WINDOWS_LOCAL_REAL_E2E, retained separately from section 117:

- mysql84 preflight passed, reported version 8.4.11, NON_PRIVILEGED.
- pg16 preflight passed, reported server_version_num 160015 (16.15),
  NON_PRIVILEGED.
- oraclefree preflight passed, reported version 23.0.0.0.0, NON_PRIVILEGED.
  This preflight did not return a full patch version, so no new 23.26 patch
  verification is inferred from the older reports.
- sqlserver2022 preflight passed, reported version 16.0.4305.5,
  NON_PRIVILEGED.

Thirty diagnostic invocations used the existing formal CLI: Slow and Top SQL
for each engine, plus SQL Server Active SQL and disk-growth, each under default,
global and instance policies. There were 27 exit-0 invocations and three exit-1
Oracle Slow invocations. All 30 produced JSON and HTML and retained human CLI
output. Effective policy values and sources were checked independently against
the intended inputs, and all 30 JSON/HTML/CLI configuration comparisons passed.
This is configuration evidence parity, not a claim that every diagnosis succeeded.

The policies were SQL timeout 30/19/13 seconds, Slow 10/17/23 seconds, Top N
10/4/2, concurrency 50/37/29, idle transactions 60/47/53 seconds, and independent
SQL Server long transactions 3600/2700/1800 seconds (default/global/instance).
Sources were DEFAULT / SETTINGS_GLOBAL / INVENTORY_INSTANCE. Original Inventory
files were unchanged; instance overrides existed only in this run's local
report directory.

All four Top SQL sources actually returned 10, 4 and 2 items. SQL Server Active
SQL reported top_n 10/4/2, but its empty rankings do not demonstrate real result
truncation. Slow samples had no active request or transaction rows. They retained
native concurrency units separately from total connections (MySQL 3 connections
versus 0 active statements; the other engines 1 session/connection versus 0
active requests). Slow/idle/long-transaction/high-concurrency threshold triggers
were not observed and must not be marked verified from configuration display.
SQL Server Slow and disk-growth carried identical effective long-transaction
values and retain the audited common settings path; no old transaction existed
to exercise the classification boundary.

The retained native SQL audit observed the shorter MySQL/PostgreSQL 5-second
limits, Oracle 10-second Slow script limits, and Oracle Top SQL at 15 or 13
seconds. No SQL timeout was triggered. This confirms bounded values on the normal
path; it does not provide a new live Execute/Fetch-expiry test. Audit timestamps
have second precision and are retained as run-window evidence.

Oracle Slow was incomplete in all three modes because blocking.sql received
ORA-00942 naming SYS.V_$LOCK. The error and connection-discard evidence were
retained in the generated reports. Object absence and insufficient visibility
are not distinguishable from this error alone. The existing permissions guide
already documents direct SELECT on SYS.V_$LOCK. Ask the DBA to confirm the
view and current direct grant in the selected PDB; no new permission requirement,
GRANT, role escalation or alternative account was introduced.

Evidence directory:
reports/config003-fourdb-20261118-192427-690967.
Each asset retains preflight.json and the mode/scenario .json, .html, .cli.txt
and .stderr.txt files. assessment.json records the PARTIAL result, limits and
failed samples. comparison.csv contains the twelve observed asset/mode rows.
sql_audit.jsonl retains the bounded run-window native audit; artifact_sha256.json
records artifact hashes. Section 117's failed attempt remains untouched.

No product code was changed. No workload, plan query, permission change,
business-data change, explicit cancellation or KILL was executed. Offline suites
were not rerun or relabeled as real evidence. git diff --check passed.
CONFIG-003 remains CODE_COMPLETE awaiting human review of the partial live scope.

## 119. CONFIG-003 Oracle retry after user-applied permission

On 2026-11-18 the user reported completing Oracle authorization and requested
another test plus a permissions-guide update. Only the original oraclefree
loopback test asset in freepdb1 was selected. Desktop PowerShell 5.1, project
Windows Python and the normal auto/OS CredentialResolver path were rechecked.
No permission statement or database change was executed by Toolkit.

WINDOWS_LOCAL_REAL_E2E: preflight passed with NON_PRIVILEGED and reported version
23.0.0.0.0. Default, global and instance Slow/Top SQL cases generated six new
JSON/HTML pairs and CLI captures. All six configuration value/source comparisons
passed. Top SQL succeeded and returned 10, 4 and 2 items. All three Slow runs
remained incomplete, with blocking.sql now returning ORA-00942 naming
SYS.V_$LOCKED_OBJECT, replacing the prior SYS.V_$LOCK error.

The existing reviewed oracle/preflight_object_grants.sql was executed through
the formal OracleAdapter and Registry after normal Preflight. Its complete,
untruncated user_tab_privs_recd result verified direct SELECT on SYS.V_$LOCK,
GRANTABLE=NO. No direct grant on SYS.V_$LOCKED_OBJECT was present. This confirms
the user's first permission is effective; it does not prove access to the second
view. The DBA must confirm that second view exists in the selected PDB and apply
only its missing object-level SELECT if appropriate.

DATABASE_PERMISSIONS.md now explains that both views are dependencies of the
current blocking collector, includes their separate verification/rollback SQL,
and distinguishes user-applied authorization, verified access and pending access.
It records no administrator execution timestamp or transcript that was not
actually collected. The existing required grant examples were retained.

New evidence is in reports/config003-oracle-regrant-20261118-194715-180952,
including oracle_direct_grants.json, assessment.json, comparison.csv and artifact
hashes. Original Inventory hashes are unchanged. Previous attempt directories
are preserved. No product code or SQL was changed and no grant/revoke, workload,
plan query, explicit cancel or KILL was executed. No full offline suite was
rerun for this evidence/documentation-only update. git diff --check passed.
CONFIG-003 remains CODE_COMPLETE; Oracle Slow and nonempty threshold-trigger
acceptance remain incomplete pending the separately recorded conditions.

## 120. Oracle lock-object permissions verified and Slow restored

On 2026-11-18 the user confirmed granting the second Oracle object permission.
The retry used only the original oraclefree loopback test Inventory, freepdb1,
Windows PowerShell Desktop 5.1 and project Windows Python. Existing auto
CredentialResolver and formal OracleAdapter/Registry paths were reused.

WINDOWS_LOCAL_REAL_E2E: normal Preflight passed with NON_PRIVILEGED. The complete,
untruncated reviewed preflight_object_grants result verified both direct SELECT
permissions, SYS.V_$LOCK and SYS.V_$LOCKED_OBJECT, each with GRANTABLE=NO.
User-issued authorization and Toolkit readonly verification are distinct.
Toolkit issued no GRANT/REVOKE or other database change.

All six diagnostic invocations passed (exit 0): default/global/instance Slow
and Top SQL. Six configuration value/source JSON/HTML/CLI comparisons passed.
Top SQL returned 10/4/2 rows. The prior blocking ORA-00942 no longer occurred.
This resolves the object-visibility blocker for these Oracle normal-path runs.
Empty activity/transaction samples still do not verify nonempty Slow,
concurrency or transaction threshold-trigger boundaries.

Evidence is retained separately in
reports/config003-oracle-regrant2-20261118-195344-421055, including original
report pairs, CLI captures, oracle_direct_grants.json, assessment.json,
comparison.csv and artifact hashes. The original Inventory hash is unchanged.
Prior failed reports are preserved. DATABASE_PERMISSIONS.md now records both
verified permissions, their scope and the existing grant/verification/revoke SQL.

Only documentation and local acceptance artifacts were updated. Product code
was unchanged. Full offline tests were not rerun or relabeled as real evidence.
git diff --check passed. CONFIG-003 remains CODE_COMPLETE pending human acceptance.

## 121. CONFIG-003 nonempty threshold-trigger live acceptance

The user authorized this final scoped lab test on 2026-11-18. No earlier
thirty-mode configuration matrix or Oracle permission-remediation test was
repeated. The launcher was Windows PowerShell Desktop 5.1, using project Windows
Python and the same four enabled loopback test Inventories. Formal CLI Preflight
reported NON_PRIVILEGED for each monitoring account. Versions reported were
MySQL 8.4.11, PostgreSQL 160015 (16.15), Oracle 23.0.0.0.0 and SQL Server
16.0.4305.5. Oracle's complete patch version is not inferred from that result.

WINDOWS_LOCAL_REAL_E2E: one temporary shared settings file per experiment set
specified Slow 3 seconds, active-request concurrency 2, idle transactions 5
seconds, and independent SQL Server long transactions 5 seconds. The effective
source is SETTINGS_GLOBAL. Original Inventories, runtime.yaml, credentials and
monitor grants were unchanged. Monitoring always used the existing CLI,
CredentialResolver, reviewed Registry, Adapter and report path. Existing lab
connectors and the static dba.lab_config reader were used only for workload
connections, isolated from the normal monitoring identity.

### Slow and concurrency

Safe bounded SELECTs produced the threshold observations. MySQL used
SELECT 1 WHERE SLEEP(12)=0; PostgreSQL used SELECT 1, pg_catalog.pg_sleep(12).
Oracle used a statement-local WITH FUNCTION calling DBMS_LOCK.SLEEP(12), with
no permanent function or object. These are induced waits for threshold testing;
they do not establish CPU/I/O bottlenecks. SQL Server used a readonly SELECT
waiting on a dedicated global temporary table lock. It did not use ordinary
WAITFOR as its slow-SQL test.

- MySQL: observed SQL age 567 ms below / 4885 ms above the 3-second threshold.
- PostgreSQL: 684 ms below / 4944 ms above.
- Oracle: 1 second below / 4 seconds above, using its native integer duration.
- SQL Server: 647 ms below / 4921 ms above.

All four had no target long-running result below the threshold and the target
request was in long_running with LONG_RUNNING_SQL above it. Request IDs/native
sessions and displayed durations matched between JSON and the actual HTML
request cards. MySQL/PostgreSQL/Oracle HTML problem sections also matched the
Slow finding transition. SQL Server intentionally retained blocking as its
primary human diagnosis for this blocked SELECT; it preserved the same request
and runtime instead of promoting the raw Slow finding into a separate root cause.

The low snapshots above are execution-age samples of a longer running request.
A separate genuinely short query was therefore run once for each engine.
Actual call durations were MySQL 2.0012 s, PostgreSQL 2.0036 s, Oracle 2.0066 s,
SQL Server 2.0015 s. Each was sampled as an active sub-threshold request, excluded
from long_running, and returned naturally. The SQL Server short SELECT waited
on its own temporary-table lock until the holder rolled back after 2 seconds.

At concurrency threshold 2, each one-active-request snapshot lacked
HIGH_CONCURRENCY. With three independent active requests, each engine observed
all three target identities and produced HIGH_CONCURRENCY, with matching HTML
problem evidence. Total connections/sessions were tracked separately, including
idle controls. SQL Server used bounded WAITFOR only for this concurrency control,
where it retained its intentional-wait semantics; it was never the slow-SQL test.
High concurrency is not treated as evidence of CPU saturation.

### Idle and long transactions

MySQL and PostgreSQL used the existing lab sample's single-row SELECT FOR UPDATE
and owner ROLLBACK. Their idle transaction ages were 1 s below / 7 s above 5 s.
The respective IDLE_TRANSACTION and IDLE_IN_TRANSACTION findings appeared only
above the threshold. MySQL native transaction 19981 and PostgreSQL PID 105 /
backend_xid 1137 / backend_start / xact_start remained stable across samples.

The original Oracle SH.CUSTOMERS fixture had no row and that first idle attempt
is preserved as incomplete. No row or permanent object was created to replace it.
The existing SYS lab connection instead invoked
DBMS_TRANSACTION.LOCAL_TRANSACTION_ID(TRUE), establishing a local transaction
without row writes. Oracle then observed SID 210, SERIAL# 23395, XID 6:9:1644
at 1 s / 8 s. IDLE_TRANSACTION appeared only at the high sample; JSON/HTML
transaction identity/age and finding evidence matched. Owner ROLLBACK was
followed by LOCAL_TRANSACTION_ID(FALSE)=NULL. Method reference:
[Oracle DBMS_TRANSACTION documentation](https://docs.oracle.com/en/database/oracle/oracle-database/26/arpls/DBMS_TRANSACTION.html).
This package call belongs solely to the already authorized SYS lab driver; the
monitoring account gained no permission or new runtime path.

Ordinary idle control connections for all three engines were absent from both
the target transaction results and idle-transaction results. The monitor did not
infer uncommitted transactions from an idle connection alone.

SQL Server used a unique global temporary test table in tempdb, with its own
fixture row and an UPDATE that the originating test connection rolled back.
No sample business-table row was modified. A readonly blocked reader established
a verified root/transaction relationship for the existing Slow triage rule.
Native transaction 303469 was observed at 0 s / 7 s. Slow recorded
TRIAGE-LONG-TX-01 NOT_TRIGGERED / CONFIRMED; HTML showed the same rule status,
age and 5-second threshold. disk-growth excluded that exact transaction below
the threshold and included it above. Other transactions were not mistaken for
the target merely because a report had an old-transaction finding.

A further isolated disk-growth pair bracketed collection with direct reads of
the same test transaction 359005. Its age was 0–1 s in the low collection and
6–7 s in the high collection. The matching transaction was absent/present in
SQLSERVER_OLD_ACTIVE_TRANSACTION as expected; HTML finding state matched. Both
Slow and disk-growth used the same effective 5-second configuration.

### Cleanup and evidence

All delayed SQL calls returned naturally. Workload connections issued their own
ROLLBACK and closed. SQL Server's original ODBC pool still exposed sleeping
physical connections and the global temporary table before the workload process
exited; the original cleanup snapshot is preserved. After natural process exit,
a separate readonly probe confirmed zero matching sessions/transactions and the
temporary object absent. Supplementary SQL Server probes disabled pooling only
inside the acceptance process, never in the formal Adapter, and confirmed zero
remaining locks as well.

Final independent probes for MySQL/PostgreSQL/Oracle found zero matching
sessions, transactions and locks using exact run tags and the recorded MySQL
transaction ID. Oracle's supplementary transaction cleanup also passed. Dedicated
global temporary tables disappeared after their owner/reference connections
closed. No KILL, explicit cancel, monitor grant change, business-data change,
workload retry, plan acquisition or EXPLAIN ANALYZE was executed.

Evidence roots, all preserved with artifact hashes:

- reports/config003-threshold-20261118-201609-387969
- reports/config003-threshold-supplement-20261118-202155-839398
- reports/config003-threshold-disk-20261118-202629-259566
- reports/config003-threshold-short-20261118-202925-953883

There are 28 new threshold-only JSON/HTML report pairs with CLI captures.
All 28 configuration value/source output comparisons passed. The first root
contains assessment-final.json, threshold_matrix.csv, checks.csv,
configuration_output_check.json, source_sha256.json and final_cleanup.json.
The final saved-live-evidence evaluator passed 161 assertions, zero failed.
These are assertions on real artifacts, not pytest/Fake Driver results.
Original experiment errors and pool-lifetime snapshots remain in the raw reports.
Earlier configuration/permission acceptance reports are unchanged by hash.

No formal configuration, Collector, Adapter or Presenter was changed and no
product regression fix was required. Offline suites were not rerun or relabeled
as current live evidence. git diff --check passed. The tested threshold scope
is suitable for formal human acceptance recommendation. CONFIG-003 remains
CODE_COMPLETE until the user accepts it; no parent or P5 task is closed.


## 122. CONFIG-003 formal human acceptance and project closeout — 2026-11-18

The user explicitly accepted CONFIG-003, the four-engine configuration runs,
the nonempty threshold-trigger tests and the Oracle V_$LOCK / V_$LOCKED_OBJECT
permission recovery. Backlog now records DONE and Progress returns to
V091-P5-WORKBENCH-001, whose IN_PROGRESS state is unchanged.

This acceptance references section 121 and the configuration/permission evidence
in sections 118–120: 28 threshold report pairs, 161 saved-real-evidence assertions
with zero failures, and the documented final cleanup. Those assertions are
WINDOWS_LOCAL_REAL_E2E artifact checks, not an additional pytest run. Earlier
failed attempts and raw reports are retained. No database was contacted during
this closeout.

The accepted scope preserves engine semantics, shared SQL deadlines, the
CLI / Inventory instance / Inventory defaults / global / legacy / default
precedence, bounded Top N and the independent SQL Server long-transaction
threshold. Main diagnosis does not automatically collect plans.

P5 scenario acceptance remains open. SQL-TIMEOUT-CANCEL-VERIFY-009 remains
E2E_PENDING; Oracle Net recovery research is nonblocking, A2.2 remains
RECOVERY_RECEIVE_COMPLETED_CONNECTION_UNVERIFIED, A2.3 is NOT_EXECUTED and
SERVER_QUERY_STOP_CONFIRMED remains false.

Publication review distinguishes existing committed four-engine/acceptance/
portable-runtime foundations at af2d858 from the newly staged configuration,
report-writer, Baseline-comparator, regression and documentation changes.
The old MySQL review bundle, ZIP and its identical README2.md are local input
references, not additional completed implementations: six SQL/YAML files already
match the formal tracked fixtures, while runner/test copies predate the accepted
formal implementation. They remain untouched locally and are excluded from this
commit, together with ignored credentials, Inventory, environments and raw
reports. Their presence must be reported as retained untracked files, rather
than hidden or removed to claim a clean workspace.

### Closeout quality gates (executed in this turn)

All following checks are ISOLATED_OFFLINE_TEST: project .venv on Windows,
DBA_TOOLKIT_SYSTEM_TESTS=0 for pytest, with no real database connection.

- Full: python -m pytest -q --tb=short --basetemp=.tmp/final-closeout-pytest
  -o cache_dir=.tmp/final-closeout-cache. Exit 0; 2143 passed, 3 skipped,
  0 failed in 130.25 s. Local log: .tmp/final-closeout-pytest.log.
  The prior 23 Windows credential DACL failures did not recur on this authorized
  host run; no credential/security implementation or assertion was relaxed.
- Focused: python -m pytest tests/test_diagnostic_config.py
  tests/test_sqlserver_slow_snapshot.py tests/test_slow_report_json_html_parity.py
  tests/test_mysql.py tests/test_postgresql.py tests/test_oracle.py
  tests/test_sqlserver.py tests/test_timeout_classification.py -q --tb=short
  --basetemp=.tmp/final-closeout-focused
  -o cache_dir=.tmp/final-closeout-focused-cache. Exit 0; 589 passed,
  0 failed in 19.48 s. Local log: .tmp/final-closeout-focused.log.
- ruff check dba tests scripts: exit 0, all checks passed.
- mypy --strict --explicit-package-bases dba plus the MySQL/PostgreSQL/Oracle
  timeout verifiers, Oracle TCP proxy, session observer, SYS verifier and PING
  recovery proxy: exit 0, 88 source files, no issues.
- dba validate: exit 0, 4 local asset definitions and 119 SQL scripts.
  This validation does not connect to those assets.
- dba --inventory examples/inventory/sqlserver.example.yaml
  --settings examples/diagnostics.settings.yaml validate: exit 0,
  1 disabled example asset and 119 SQL scripts.
- Windows PowerShell Desktop 5.1 ParseFile over all 20 tracked .ps1 files:
  exit 0, zero syntax errors; no script body or database test executed.
- git diff --check: exit 0. Explicit candidate content scan found zero
  likely credential literals; index-wide scanning is repeated before commit.

Before documentation edits, all 37 dirty/untracked file hashes were saved
locally. Only the five intended status/configuration documentation files changed
in this closeout; every pre-existing source/test/example and local input remained
byte-for-byte unchanged. No tracked deletion or rename was introduced.
The initial explicit submission list contained 24 files. The index-wide scan
then identified a pre-existing literal in the Fake Driver setup of
tests/test_oracle_timeout_acceptance.py:438. Static tracing confirmed that the
connect call only reaches the in-memory Driver/FakeConnection and never a
credential store or real endpoint. Only that simulated password is normalized
to the existing scanner-approved <test-only> placeholder; no scanner, DACL
check or security assertion is changed. The final submission list contains
25 files: 20 modifications and 5 new files.

Final rerun after the Fake Driver placeholder correction:

- Oracle timeout acceptance: python -m pytest
  tests/test_oracle_timeout_acceptance.py -q --tb=short
  --basetemp=.tmp/final-closeout-oracle
  -o cache_dir=.tmp/final-closeout-oracle-cache: exit 0, 27 passed in 9.41 s.
- Full pytest with the same disabled-system-test gate and options above, using
  .tmp/final-closeout-final-pytest / .tmp/final-closeout-final-cache: exit 0,
  2143 passed, 3 skipped, 0 failed in 122.77 s.
  Log: .tmp/final-closeout-final-pytest.log. No DACL failure recurred.
- Ruff, Strict MyPy (88 sources), both Registry/example validations, staged and
  working-tree diff checks were repeated successfully, each exit 0.
- python scripts/check_repository_secrets.py: exit 0, no tracked/indexed local
  artifacts or likely literal secrets. The scanner itself is unchanged.

All listed results are offline evidence, not a new real-database acceptance.
The fetch before submission confirmed origin/main still at af2d858 with zero
ahead/behind. Git publication outcome is reported in the final handoff rather
than inferred from a prepared commit.


## 123. SQL Server Scenario A Chinese status-count verifier and archive replay — 2026-11-18

Task: V091-P5-WORKBENCH-001, retained IN_PROGRESS. Baseline HEAD: 6c93f05.
The user supplied the WINDOWS_LOCAL_REAL_E2E capture
reports/slow-sqlserver-e2e-d53aab8974ef4cb6b16c5fcd22c0847f/.
This turn performed ISOLATED_OFFLINE_TEST replay of those real artifacts;
no new connection, credentials lookup, SQL or load test was executed.

The capture has COMPLETE collection, 81 active requests, Q2_ORDER_JOIN=8,
Q3_DETAIL_SELF_JOIN=11 and Q4_CUSTOMER_AGG=62. JSON retains native status
codes/counts. HTML has Chinese display labels: RUNNABLE / 可运行 = 68,
RUNNING / 运行中 = 13, SUSPENDED / 挂起 = 0, UNKNOWN / 状态未知 = 0.
The old verifier searched for English labels in HTML and rejected a consistent
report. No Collector, Adapter, Presenter, Registry or configuration defect
was found or changed.

The embedded Python verifier now scopes parsing to the unique concurrency
section, counts native request statuses using the existing normalization
contract, verifies any stored JSON status tally against the request rows,
and checks exact numeric counts using the existing Chinese display labels.
Zero counts, unknown statuses and optional sleeping/background counts remain
explicit. Missing/duplicate regions or summaries, missing status entries and
count mismatches fail. English raw codes in JSON are not rewritten.

The PowerShell entry now supports -ReplayDirectory with -Scenario A. Replay
requires existing A.json/A.html and rejects Inventory/Settings/PreflightOnly
combinations before any asset or credential lookup. Live collection retains
its original environment, credential, account and version gates and requires
Inventory. Replay executes the same completeness, per-Collector, SQL text/order/
truncation, template, native grouping, representative, CPU/logical-read sum and
per-group runnable assertions. It returns an offline PASSED object and never
writes verification.json or any source report. This does not retroactively
create a live preflight or workload cleanup transcript.

Windows PowerShell Desktop complete archive replay exited 0: PASSED,
81 requests, Running=13, Runnable=68, COMPLETE, BEST_EFFORT, VisibleSqlParity=PASS.
Collector counts: active_requests=81, active_sessions=102, transactions=0,
connections=102. All original Scenario A checks passed. The first sandbox
invocation failed AuthorizationManager before execution; the authorized host
retry passed. No execution policy or security check was changed.

Original artifacts remained byte-for-byte unchanged, with no added files:

- A.json SHA-256: 9d7bbb696e3ef29981b4bcff2f9f18d348f370724fc89f710e98d5fbbec68ed1
- A.html SHA-256: ad2ca342b007da0d42f3f47d63d5d2a3a35bd892207db2099b57bafaa5ea07d7

Targeted offline tests: python -m pytest tests/test_sqlserver_slow_snapshot.py
tests/test_slow_report_json_html_parity.py tests/test_slow.py -q --tb=short
--basetemp=.tmp/sqlserver-a-regression -o cache_dir=.tmp/sqlserver-a-regression-cache:
exit 0, 179 passed in 4.12 s. Comparator coverage grows from 13 to 27 cases,
including zero/nonzero/mismatched status counts, malformed regions, stored
JSON discrepancies, and a Desktop subprocess replay that proves source files
are unchanged and conflicting Inventory input is rejected.

Ruff check dba tests scripts: exit 0. Strict MyPy using the established
dba plus seven acceptance entry modules: exit 0, 88 sources, no issues.
dba validate: exit 0, 4 asset definitions / 119 SQL scripts, no connections.
Desktop ParseFile on the changed PowerShell script: exit 0, zero syntax errors.
Full regression and final preservation/diff results are recorded below.

Final full offline regression: python -m pytest -q --tb=short
--basetemp=.tmp/sqlserver-a-full -o cache_dir=.tmp/sqlserver-a-full-cache
with DBA_TOOLKIT_SYSTEM_TESTS=0 on the authorized Windows host: exit 0,
2157 passed, 3 skipped, 0 failed in 128.44 s. This adds 14 comparator/replay
regressions to the prior 2143-pass baseline; the same three skips remain.
No prior Windows DACL failure recurred. Logs and independent replay output:
.tmp/sqlserver-a-status-fix/targeted.log, full.log and replay-result.json.
Final git diff --check passed. Original archive hashes and its two-file
listing were rechecked after the complete replay, with no changes. Formal
Adapter, Collector, Presenter and status-normalizer files remain unchanged.
Only the verifier, its regression test and the four existing tracking documents
were modified; the existing untracked reference inputs remain untouched.
HEAD stays 6c93f053a1729cfa63f0cd208b9a00bedb4c4a18; index remains empty.
No commit, push, database connection or pressure run occurred.


## 124. SQL Server instance locks and resource-database resolution — 2026-11-19

Task: V091-P5-LOCK-OBJECT-SQLSERVER-001 under V091-P5-WORKBENCH-001.
The user approved master-connected instance diagnosis with per-resource-database
resolution. This supersedes the historical connection-database-only boundary in
section 83; it does not erase that earlier acceptance. The lock child remains
E2E_PENDING and P5 remains IN_PROGRESS pending the full matrix and human review.

### Root cause, proven separately from the enrichment limitation

The previous SQL used a second sys.dm_tran_locks read and required equality of
resource_lock_partition for each pending/held pair. In a controlled live KEY
wait, both rows returned SQL NULL for that column (Python NoneType). SQL equality
of those NULL values does not match. The exact committed query returned zero
rows while the same holder continued owning its lock. Changing only partition
equality to a NULL-safe comparison returned two rows; changing only description
equality still returned zero. Raw columns and controls are in
previous_query_predicate_controls.json and native_lock_control.json in the
second successful run below. This reproduces the zero-row mechanism without
assuming it was merely a serial-timing failure.

A separate defect restricted catalog joins by resource_database_id=DB_ID(), so
a master connection could not resolve the business database's HoBT/partition.
The final Slow completeness calculation also intentionally excluded lock-object
gaps. It could therefore present COMPLETE while native lock waits had no lock
association or object resolution. These are independent defects. The user's
approximately 100-request / root-55 observation is supplied historical evidence;
the new controlled root/victim identities below belong to separate live runs.

### Implemented bounded path and failure behavior

lock_resources.sql now reads instance lock rows for lock-waiting requests and
their blockers, keeping GRANT, WAIT and CONVERT rows and native task address
linkage. It does not depend on the nullable pending-resource self-comparison.
It is still a bounded sequential snapshot, never an atomicity guarantee.

The collector groups native database IDs/names and resource type/entity pairs.
A separate reviewed READ_ONLY lock_metadata SQL/YAML template reads that
database's sys.partitions/allocation_units/objects/schemas/indexes. Only its fixed
identifier marker is rendered by the Adapter with bracket escaping equivalent
to QUOTENAME; every resource remains an XML-bound value and DB_ID(name)=ID is
checked in the query. Registry issuance, digest/review checks, row/byte limits,
version safety and the original Execute/Fetch Deadline remain in force. Neither
Registry nor the general SQL checker was loosened. No USE or arbitrary SQL path
is exposed. The original/template and rendered SQL hashes plus resource DB ID
are audited without recording credentials or payloads. Inventory stays master.

Each module enriches at most 8 encountered databases and 256 unique resource
pairs per database. Larger inputs retain raw rows and explicit NOT_EXECUTED_LIMIT;
no completeness is claimed. Raw SQL retains its 10 s / 2000-row bounds; catalog
SQL has 5 s / 2000-row bounds, additionally constrained by global/connection
limits and normal byte caps. These are per-SQL budgets, not an unbounded module.
No query is issued separately for each lock row.

KEY/HOBT and available PAGE/RID/OIB HoBT values join the resource database's
partition. OBJECT uses object_id. Allocation types 1/3 use a rowstore HoBT, type 2
uses partition_id. Missing optional PAGE/RID HoBTs, unsupported allocation paths
(including unmatched columnstore delta-store identities), metadata invisibility,
missing names, ID/name changes, duplicate candidates, and query/Registry errors
remain unresolved with raw IDs and causes. No table/index is inferred from SQL
text or a session's current database. Compatibility uses catalog/XML constructs
available in the declared 2008 R2–2022 families, but only 2022 was run live.

Per-database metadata failure preserves the raw DMV result and other databases.
A failed transport is discarded; continuation uses adapter.connect with full
Preflight, without replaying the failed database query. Structured sanitized
database errors stay attached to the affected resources. Overall lock evidence
now distinguishes DMV acquisition, raw row count, wait association, native task
address matches and object resolution. A real lock wait with no matched row is
PARTIAL; no blocking plus a valid empty sample remains COMPLETE. Incomplete lock
evidence makes the final Slow report PARTIAL while retaining the blocking graph
and all earlier samples. HTML adds a bounded lock table with database/schema/
object/index/partition, resource/mode/status, holder/waiter IDs, raw ID and cause.
JSON, HTML and root display use the same evidence.

### WINDOWS_LOCAL_REAL_E2E — two independent successful dual-session runs

Reports, all new and preserved:

- reports/sqlserver-lock-crossdb-20261119-201849-238690/
- reports/sqlserver-lock-crossdb-20261119-202049-145077/

Windows PowerShell Desktop and project Windows Python were checked before
connecting. Only config/inventory/sqlserver/test.sqlserver.yaml / sqlserver2022
was selected: 127.0.0.1:1433, environment=test, master, SQL Server 16.0.4305.5.
Credential Session was UNLOCKED, normal auto CredentialResolver was used, and
monitor Preflight classified NON_PRIVILEGED. A separate readonly permission
probe of the approved AdventureWorks2022 database confirmed database_user
dba_monitor, CONNECT=1 and VIEW DEFINITION=1. No permission was added.

The workload reused the existing run_sqlserver_blocking FIXTURE and transaction
lifecycle: sa, two sessions, Production.ProductCategory, 25-second holder and
owner ROLLBACK. The Toolkit capture used dba_monitor through the unmodified
master Inventory. It did not borrow sa credentials. The actual database mapping
was queried: ID 5=AdventureWorks2022, object_id=402100473, KEY HoBT=
72057594050052096, index_id=1, PK_ProductCategory_ProductCategoryID, partition=1.
These values were independently checked against the monitor-visible catalog;
the different object ID in offline synthetic fixtures was not used as live truth.

Both new captures returned exit 0 / COMPLETE with 8 raw lock rows grouped into
6 resources; the exact shared KEY showed holder session 57 with X/GRANT and
waiter 58 with X/WAIT, direct_blockers=[57], blocker_holds_resource=true. Session
IDs were reused between runs but login_time identities were separately captured;
no cross-run SID-only matching was used. Each capture recorded one waiting-task
match with equal lock_owner_address/resource_address; each report retains its
own native address values.

The current Scenario C archived comparator passed all existing checks in both
runs, including graph/root/WAITFOR/waiter and SQL-text same-capture parity.
An additional offline HTMLParser check compared every one of the 6 lock-table
rows to its source JSON: exact resource ID/raw identity, database/schema/object,
index/partition, holder/waiter identities and native mode/status. Results are
lock_table_parity.json in each report, marked ISOLATED_OFFLINE_TEST over real
artifacts rather than a new capture.

Both workload processes exited 0 naturally. Independent cleanup found zero
remaining matching workload sessions and zero locks for those recorded session
IDs. Each owner's transaction context rolled back before closing. No KILL,
CANCEL, grant/revoke, schema/object creation, Inventory or runtime change occurred.

Failed attempts also retained:
reports/sqlserver-lock-crossdb-20261119-201721-334134/ and
reports/sqlserver-lock-crossdb-20261119-201823-486745/. Permission preflight passed
but the workload exited before a stable wait. Safe exception capture identified
UnicodeEncodeError: the host child stream used cp950 and could not print the
fixture's Chinese status line. The existing transaction context rolled back on
exit. Only the acceptance child process was given UTF-8 output encoding; no
product encoding or safety rule changed. An earlier local orchestrator import
error occurred before any connection and was corrected in the ignored wrapper.

### Offline verification and remaining scope

Initial full ISOLATED_OFFLINE_TEST: 2172 passed / 3 skipped / 0 failed in 122.72 s;
targeted suites passed before live execution. Additional Registry/error isolation
and NULL-predicate regressions were then added; the final results follow below.
Ruff passed; Strict MyPy passed for 89 sources (dba plus the established seven
acceptance entry modules); validate passed 4 asset definitions / 120 SQL scripts.

Live evidence covers one resource database from master, not simultaneous
blocking in several databases. Multi-database isolation, the same HoBT value
in two databases, catalog invisibility/rebound/ambiguity, allocation mappings,
CONVERT, raw NULLs, missing rows and reconnect/full Preflight have Fake Driver
coverage only. Multi-database live blocking, PAGE/RID/HOBT/ALLOCATION_UNIT
nonempty live cases, live permission-denial isolation, older SQL Server versions
and the rest of P5 remain NOT_EXECUTED or E2E_PENDING. Do not mark them VERIFIED.

Final quality gates in this turn (ISOLATED_OFFLINE_TEST, no database access
inside pytest):

- python -m pytest tests/test_sqlserver_cross_database_locks.py
  tests/test_sqlserver_lock_resources.py -q --tb=short
  --basetemp=.tmp/locks-last-targeted -o cache_dir=.tmp/locks-last-cache:
  exit 0, 61 passed in 1.01 s. The earlier combined lock/Slow selection passed
  172 tests before the last six isolation/NULL regressions were added.
- Final full pytest, DBA_TOOLKIT_SYSTEM_TESTS=0, -q --tb=short
  --basetemp=.tmp/locks-final-full -o cache_dir=.tmp/locks-final-cache:
  exit 0, 2178 passed / 3 skipped / 0 failed in 113.63 s. No Windows credential
  DACL failures occurred. Local log .tmp/locks-final-full.log.
- ruff check dba tests scripts: exit 0.
- Strict MyPy with the existing dba plus seven acceptance entry modules:
  exit 0, 89 sources, no issues.
- dba validate: exit 0, 4 asset definitions / 120 SQL scripts; local validation
  only, not a connection test.
- git diff --check: exit 0; staged area empty and HEAD unchanged at 6c93f05.

The master-declared families pass Registry/profile/static validation; no
2008 R2/2012/2014/2016/2017/2019 real-server compatibility is claimed.
Production Adapter/resource limits and credential/read-only checks were not
relaxed. The generic Fake SQL Server driver now supplies a valid empty raw
lock result by default: earlier unrelated CLI tests had silently relied on an
unconfigured optional query failing without affecting completeness. Dedicated
error tests remain, and explicit failure now correctly produces PARTIAL.

Before editing, all 20 existing dirty/untracked paths and the existing diff
were recorded in memory. Every original non-document source/test/reference
path remained identical by SHA-256; the prior A comparator and its tests were
not touched. All 26 existing permission SQL blocks were compared and preserved
exactly, while their descriptive scope was updated for the approved master
instance design. The entire prior Acceptance content was reconstructed from
HEAD plus the original diff and compared line-for-line: 3728 existing lines
retained, with no content difference. Only authorized status/hand-off prose
was updated in overlapping Progress/Backlog/TODO. No other database Adapter,
Registry/security implementation, Inventory or runtime configuration changed.
No commit/push was performed; existing local reports and reference bundles stay
local. The small ignored acceptance wrappers reuse the existing workload and
normal CredentialResolver; they are not new product runtime capabilities.

Vendor references: [native lock fields and waiting-task address association](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-tran-locks-transact-sql?view=sql-server-ver16) and [allocation-unit container semantics](https://learn.microsoft.com/en-us/sql/relational-databases/system-catalog-views/sys-allocation-units-transact-sql?view=sql-server-ver16). Native PAGE/RID HoBTs can be unavailable; unavailable or unsupported mappings remain raw/unresolved.


## 125. SQL Server simultaneous two-database blocking — 2026-11-19

Task: V091-P5-LOCK-OBJECT-SQLSERVER-001 under V091-P5-WORKBENCH-001.
This turn accepts only the simultaneous multi-database blocking evidence cell.
The cell is VERIFIED by the measurements below; the child remains E2E_PENDING
for its remaining matrix and the parent remains IN_PROGRESS. No user closure,
other-resource live verification or old-version verification is implied.

### WINDOWS_LOCAL_REAL_E2E preflight and fixture review

Windows PowerShell Desktop and the project Windows .venv Python were verified.
Only config/inventory/sqlserver/test.sqlserver.yaml / sqlserver2022 was used: an
enabled environment=test asset at 127.0.0.1:1433, database master, SQL Server
16.0.4305.5. The ordinary auto CredentialResolver supplied the existing
dba_monitor credential; no password/alias was written to artifacts.
The existing local_config loading path supplied sa only to the workload
processes; the file was not imported, copied or modified.

Readonly preflight report:
reports/sqlserver-multidb-preflight-20261119-204820-133029/summary.json

The actual mapping was AdventureWorks2022=5 and AdventureWorksDW2022=6, both
ONLINE and writable. Independent monitor-context probes in each approved
database confirmed database_user=dba_monitor, CONNECT=1 and VIEW DEFINITION=1.
The later workload gate also confirmed no db_owner/db_datawriter membership in
either database. No grant, account creation or permission repair was needed.
These separate permission probes do not change the product Inventory or its
master connection context.

The existing BlockingFixture, _run and _transaction lifecycle were reused in
two bounded child processes (2 sessions each, 35-second hold). The original
AdventureWorks2022 fixture locks Production.ProductCategory. For the expressly
approved DW database, only the acceptance fixture's in-memory database/table/
fixed SQL were selected: dbo.DimDate, sample MIN(DateKey), then UPDATE DateKey =
DateKey WHERE DateKey = ?. The column was verified to exist, be int, nonnullable
and not identity. It is a single-row same-value lab update, not a new load
framework or product SQL. Every actor confirmed the actual SUSER_SNAME=sa and
DB_NAME before fixture work. APP tags distinguished AW/DW and holder/waiter.
Existing owner-finally ROLLBACK/close behavior remained intact. Child stdout
used UTF-8 to avoid the previously diagnosed cp950 issue.

### One Slow capture with both blocking pairs present

Report directory:
reports/sqlserver-multidb-blocking-20261119-205136-413460/

An independent monitor observed both LCK_M waits in one bounded DMV read before
collecting; all four session IDs/login times and sa identities were captured.
The one and only diagnostic command was dba diagnose sqlserver2022 slow with
the same Inventory, --quiet, --report slow.html and --json-report slow.json.
slow_invocations=1, exit_code=0, report.instance.database=master.

The same report contains two blocking roots, [57,58], and two blocked requests:

- AdventureWorks2022 (database_id=5): holder 58, waiter 59, resource LR-002.
  Production.ProductCategory, object_id=402100473,
  HoBT=72057594050052096, index_id=1,
  PK_ProductCategory_ProductCategoryID, partition_number=1.
  Independent catalog partition_id=72057594050052096.
- AdventureWorksDW2022 (database_id=6): holder 57, waiter 60, resource LR-006.
  dbo.DimDate, object_id=1045578763, HoBT=72057594045399040,
  index_id=1, PK_DimDate_DateKey, partition_number=1.
  Independent catalog partition_id=72057594045399040.

For each pair, the raw resource database ID matches the actual database map;
the HoBT is independently matched to exactly one catalog partition; Object ID,
Index ID, schema/table/index names and partition number match that same row.
The exact waiter identifies only its own holder in direct_blockers, with
blocker_holds_resource=true. Neither database's metadata was reused for the
other. Raw mode/status and holder/waiter roles are retained.

Partition-ID provenance is explicit: the unchanged product schema publishes
partition_number, not a separate partition_id field. The actual 64-bit
partition_id values above were independently collected and verified by the
unique database/HoBT plus Object/Index/partition-number relationship, and saved
in catalog_truth.json and two_database_identity_checks.json. The latter records
partition_id_in_product=false. Do not describe those values as direct JSON or
HTML product fields, or confuse the number 1 with a partition ID. No product
field was added merely for this acceptance.

The raw lock collector returned 26 rows grouped into 18 resources. DMV status,
wait association and object resolution were COMPLETE, with 2 native task-address
matches and no unmatched lock waits; overall report completeness was COMPLETE.
No Collector, Adapter, Registry, Presenter, formal SQL or configuration was
modified in this turn.

### Same-capture JSON/HTML checks and cleanup

The existing embedded pair verifier passed on slow.json / slow.html from that
one capture. A bounded HTMLParser additionally compared all 18 lock-table rows
to the same JSON: resource identity/raw IDs, database/schema/object/index,
partition number, holder/waiter IDs, and native mode/status.
json_html_parity.json records PASS and all 18 rows checked. This comparison is
ISOLATED_OFFLINE_TEST over WINDOWS_LOCAL_REAL_E2E artifacts, not another capture.

Both workload processes naturally exited 0 after their owners rolled back and
closed. A fresh independent readonly check found sessions=[], transactions=[]
and locks=[] for the recorded four workload identities. cleanup.json records
PASS and exit codes [0,0]. No KILL, explicit cancel, GRANT/REVOKE, database/object
creation, production change, Inventory change or runtime change occurred.
Raw reports and workload logs were preserved in the new directory.

### Current offline gates and historical evidence boundary

- Related pytest: tests/test_sqlserver_cross_database_locks.py,
  tests/test_sqlserver_lock_resources.py, tests/test_sqlserver.py,
  tests/test_slow_report_json_html_parity.py and
  tests/test_sqlserver_slow_snapshot.py, -q --tb=short, host basetemp
  .tmp/multidb-host-targeted and cache .tmp/multidb-host-cache:
  exit 0, 234 passed in 7.23 s. Log .tmp/multidb-host-targeted.log.
- The initial isolated run had 233 passed and one failure in
  test_archive_replay_does_not_write_reports_or_access_credentials because
  AuthorizationManager refused the Desktop subprocess. The same tests passed
  on the authorized Windows host; no assertion or execution policy was changed.
- Ruff check dba tests scripts: exit 0. Strict MyPy using dba plus the established
  seven acceptance entry modules: exit 0, 89 sources. dba validate: exit 0,
  4 asset definitions / 120 SQL scripts, without database access.
- Acceptance section 124's full 2178-pass / 3-skip run remains historical
  evidence for the unchanged product code. Full pytest was not rerun in this
  acceptance-only turn and is not relabeled as a new result.

The preflight and live wrappers are ignored local acceptance artifacts under
.tmp, reuse the existing framework and contain no literal credentials. No new
product test framework, driver behavior or permissions policy was introduced.
Other resource-type live cases, live metadata-denial isolation and old-version
compatibility remain deferred; this result does not close P5 or its lock child.

Final preservation checks: every pre-existing non-tracking-document path was
identical by SHA-256, including the entire product implementation, test code,
permission document and local reference inputs. The test Inventory SHA-256 was
unchanged. Prior Acceptance bytes through section 124 were retained exactly.
No new Git-visible source paths appeared; only the four requested tracking
documents changed in this turn. The new report's 12 source artifacts have an
artifact_hashes.json manifest; the product JSON credential alias was verified
as [REDACTED]. Final git diff --check exited 0; index empty, branch main and
HEAD 6c93f053a1729cfa63f0cd208b9a00bedb4c4a18 unchanged. No commit or push.


## 126. P5 blocking propagation, concurrency and native plan guidance — 2026-11-19

### Scope and evidence boundary

Parent V091-P5-WORKBENCH-001 remains IN_PROGRESS in Backlog. This bounded
implementation is CODE_COMPLETE, with OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST
evidence below; post-change real-report acceptance remains E2E_PENDING.
CONFIG-003 stays DONE. No database connection, credentials read, permission
change, Inventory/runtime edit, automatic plan collection, KILL/CANCEL, commit
or push occurred. Sections 124–125 and all preceding Acceptance bytes are
retained exactly. No old live evidence is promoted to a new E2E result.

Input report: reports/sqlserver2022_slow_20261119_205901.html, preserved, SHA-256
8f4fef4a9ed936f0dd94710032bd8986746031c50cac833aa0195a02e67b5c02.
The user supplied the 100-request / 99-blocked / 56→57→98-waiter shape,
transaction 205972, 400 raw locks / 34 resources and COMPLETE. This turn does
not recollect that snapshot or rewrite its HTML. Regression uses synthetic
rows with the same topology; it is not WINDOWS_LOCAL_REAL_E2E.

### Findings and implementation

- Complete blocking participation previously suppressed HIGH_CONCURRENCY.
  The native active-request count now independently triggers at >= the effective
  threshold, including suspended requests. BLOCKING and HIGH_CONCURRENCY can
  coexist; connected sessions and resource saturation remain separate concepts.
  The legacy overlap field is retained for compatibility, not suppression or
  proof of a causal resource bottleneck.
- The graph now carries per-session unique direct/downstream/indirect counts,
  parent/root candidate IDs, waiter scope and evidence status. The observed
  edges, roots and anomaly handling are retained. 56 directly blocks 1 and
  affects 99 descendants; 57 directly blocks and affects 98. Middle propagators
  rank ahead of leaf waiters. Cyclic input remains UNKNOWN, without recursion.
  Duplicate/diamond paths do not inflate per-session influence.
- Multiple roots could previously duplicate a victim table row and overwrite
  its root with the last candidate. Rows now deduplicate by session and retain
  UNKNOWN when more than one candidate root exists; no edge is discarded.
- SQL Server most_recent_sql_handle text is labeled 最近批处理 SQL（上下文参考）.
  Current SQL remains separate. Source and raw last_sql data remain; the report
  explicitly says this does not identify the SQL that acquired a lock.
- The final HTML renderer previously had no path for four-engine native plan
  guidance. It now renders text-only native commands, permission/type caveats
  and identity limitations: SQL Server cached-plan SELECT; Oracle exact
  DISPLAY_CURSOR; MySQL EXPLAIN FORMAT=JSON; PostgreSQL EXPLAIN (FORMAT JSON).
  Missing/unsafe/truncated SELECT text and missing exact Oracle cursor identity
  produce UNKNOWN. No command is executed, no plan is fetched/parsed by Slow,
  no auto-plan configuration is introduced. Existing explicit SQL Server Plan
  Registry/Profile/Showplan/manual diagnosis is unchanged. Future file-based
  analysis stays independent of the original realtime report.
- Client TCP source port is feasible via nullable client_tcp_port, but its
  reviewed collection/identity propagation is deferred under the same P5
  parent. Current output continues to disclose it as uncollected; no value
  is invented and no sampling SQL is changed.

### Tests and actual quality gates

44 new tests in tests/test_p5_blocking_report.py cover the exact 100-row shape,
unique descendants, branching/duplicate/diamond/cycle inputs, middle-node rank,
multiple-root ambiguity, direct versus downstream waiters, all native request
statuses and request counts 1/49/50/51/100 at threshold 50, four native command formats,
actual four-engine HTML rendering, readonly/identity/truncation gates, CTEs,
no-network generation, source semantics, original-result preservation and
JSON/HTML influence parity. Existing tests were updated only where the newly
authorized coexistence/label/plan guidance contracts supersede old assertions.

All following results are offline, exit 0 unless explicitly stated:

- python -m pytest tests/test_p5_blocking_report.py -q --tb=short:
  44 passed in 0.70 s.
- The nine-module focused run includes the new file plus test_slow,
  test_slow_status_concurrency, test_html_reports, test_sqlserver_cross_database_locks,
  test_sqlserver_lock_resources, test_sqlserver, test_slow_report_json_html_parity
  and test_sqlserver_slow_snapshot: 483 passed in 12.64 s.
  Log .tmp/p5-report-delivery-focused.log.
- Full pytest, system database tests disabled, Windows Desktop project .venv:
  2222 passed / 3 skipped in 114.70 s. Final command was
  python .tmp/p5-sqlite-diagnostic.py -q --tb=short
  --basetemp=.tmp/p5-report-sequential-final-temp
  -o cache_dir=.tmp/p5-report-sequential-final-cache.
  That ignored wrapper invokes pytest.main, retains the normal project import
  path, and only logs sanitized stderr if a synthetic concurrent-store child
  fails; return codes and assertions are unchanged.
  Log .tmp/p5-report-sequential-final.log, exit 0.
- Preserve the earlier final-code run's anomaly: 1 failed / 2221 passed /
  3 skipped, test_sqlite_credentials.py::test_product_concurrent_saves,
  child exit 1. Original stderr was closed by that unchanged test and is not
  recoverable. Isolated reproduction passed (1 passed in 0.46 s), and the
  sequential full diagnostic run above passed. Exact intermittent cause is
  UNKNOWN; do not call it a proven environment fault or silently erase it.
  Log .tmp/p5-report-delivery.log retains the failure. No credential security
  implementation, assertion, ACL or DACL gate was modified or skipped.
- ruff check dba tests scripts: exit 0.
- mypy --strict --explicit-package-bases dba plus the established seven
  acceptance entry modules: exit 0, 89 source files. A local variable naming
  collision discovered during review was fixed without changing semantics.
- dba validate: exit 0, 4 asset definitions / 120 SQL scripts, no connection.
- dba --inventory examples/inventory/sqlserver.example.yaml
  --settings examples/diagnostics.settings.yaml validate: exit 0,
  1 example asset / 120 SQL scripts.
- git diff --check: exit 0, no whitespace errors.

### Preservation and remaining acceptance

Before editing, hashes for all 33 pre-existing modified/untracked files and
an exact binary Git diff were saved under ignored .tmp. All paths outside
explicitly authorized overlapping report/tracking documents retain SHA-256.
Every prior source-diff addition in slow.py and presenters.py remains present.
The SQL Server Adapter, raw lock SQL, batched cross-database resolver, lock
models, all existing lock tests, Baseline comparator, permission document and
local review-package inputs are unchanged this turn. JSON atomic publication,
Inventory/configuration and independent plan implementation are unchanged.

Existing sections 124–125 verify KEY single-/multi-database cases. The current
brief mentions other live resource types, but corresponding artifact references
are not available in those records; no broader lock/version matrix is promoted.
Remaining P5 work includes review of this offline delivery, scoped post-change
real JSON/HTML validation, retained A/B/C/D and cross-engine report cases,
source-port collection and outstanding lock/version evidence. No real test is
started automatically. Main/HEAD remain unchanged, index empty; all historical
reports and user modifications are retained.


## 127. P5 SQL Server report optimization live retest — 2026-11-19

### Scope, environment and replay decision

WINDOWS_LOCAL_REAL_E2E, SQL Server 2022 16.0.4305.5, asset sqlserver2022,
config/inventory/sqlserver/test.sqlserver.yaml, environment=test, 127.0.0.1:1433.
The host was Windows PowerShell Desktop at the System32 WindowsPowerShell path,
with Windows project .venv Python. Credential Session was UNLOCKED. The existing
verify_sqlserver_slow_snapshot.ps1 -Scenario Baseline -PreflightOnly returned
READY, master and dba_monitor. Effective CONNECT / VIEW DEFINITION on
AdventureWorks2022 were both 1; db_owner and db_datawriter were both 0.
No rights were added. Workload identity was separately checked as sa.

The original reports/sqlserver2022_slow_20261119_205901.html has no corresponding
JSON. A bounded local report review found no matching 100-request/root-56 JSON.
The existing ReplayDirectory compares an already-saved JSON/HTML pair; there is
no approved CLI that reruns Analyzer from that HTML or regenerates this missing
snapshot. No reconstruction from HTML, invented replay command or report-format
change was used. The original HTML hash remains
8f4fef4a9ed936f0dd94710032bd8986746031c50cac833aa0195a02e67b5c02.
The original 99/98 impact numbers are not claimed as newly live-reverified.

### Bounded test method and retained setup evidence

Reused DBAToolkit-LoadTest/run_sqlserver_blocking.py connection and fixed-row
fixture plus transaction_blocking_common._transaction/_prepare/_lock_row.
The ignored .tmp/p5_report_retest.py coordinates these existing pieces, with
no formal product or fixture modification. At most 52 workload connections:
one root holds ProductCategory row 1, one middle holds row 2 and waits for row 1,
50 further sessions wait for row 2. This provides more than 50 active requests
without repeating the old 100-session workload. The root owner has a 30-second
hard holding bound; all owners ROLLBACK/close themselves. No KILL or explicit
cancel, grant, schema/object creation or permanent data change occurred.

Retain these unsuccessful setup artifacts without calling them product failures:
- sqlserver-p5-report-retest-20261119-220345-474802: precondition failure before
  any Slow capture; original assertion location was not logged. All 52 owners
  rolled back/closed and independent cleanup was empty.
- sqlserver-p5-report-retest-20261119-220444-672675: deliberate three-session
  diagnostic probe only (PROBE_ONLY), not a product acceptance run. Native
  56→57→58 KEY waiting edges were recorded; cleanup empty.
- sqlserver-p5-report-retest-20261119-220548-736357: native DMV revealed an
  additional waiting intermediary: 56→57→59→49 further waiters. The assumption
  that the middle directly blocks all 50 was false; no Slow capture occurred.
  All owners rolled back/closed and cleanup was empty.

The final checker calculates unique descendants independently from the native
DMV edges, then compares the entire captured graph and every blocking node's
counts. It does not rewrite edges or force the SQL Server waiting topology into
a two-level shape. These corrections affect only ignored acceptance coordination.

### New single-capture results

Report directory: reports/sqlserver-p5-report-retest-20261119-220637-978339/.
Product command, invoked once after native wait readiness:

    .venv/Scripts/dba.exe --inventory config/inventory/sqlserver/test.sqlserver.yaml
      diagnose sqlserver2022 slow --quiet --report <new-dir>/slow.html
      --json-report <new-dir>/slow.json

Exit 0, COMPLETE; 51 native active requests, all 51 blocked. The sleeping root
is not counted as an active request. Connected-session count was 55 and was not
used as the concurrency numerator. Native graph: 56→57→60→49 leaf waiters.

A. Blocking propagation: VERIFIED for this new 52-session case.
- 56 ROOT_BLOCKER: direct=1, downstream total=51, indirect=50.
- 57 INTERMEDIATE_BLOCKER: direct=1, downstream total=50, indirect=49.
- 60 additional intermediary: direct=49, downstream total=49.
- Exact native edge map matches JSON; all blocking-node direct/unique-descendant
  counts match independent calculation. HTML TOP ordering is 56 then 57 then 60;
  first two displayed labels/counts match JSON and the independent native data.
  No duplicate descendant counting was accepted.

B. Concurrency: VERIFIED for this case.
- concurrency.active_requests_threshold value=50, source=DEFAULT in JSON.
  HTML metadata is exactly 50 (DEFAULT), checked through HTMLParser detail cells.
- HIGH_CONCURRENCY evidence active_requests=51 / threshold=50.
  BLOCKING and HIGH_CONCURRENCY coexist. HTML active/blocked KPI values are both
  51 and status tally is 挂起 51 条. Neither total connections nor a CPU/memory
  saturation inference substitutes for the native request count.

C. Recent batch context: VERIFIED for this case.
- JSON retains roots[].last_sql and sources[].last_sql; native values match.
- HTML label is 最近批处理 SQL（上下文参考）, with most_recent_sql_handle provenance
  and the explicit statement that this is not proof of the SQL acquiring locks.
- The captured batch text is present in escaped HTML and matches the JSON value.
  Root 56 has no current request, so its recent batch is not presented as a
  current statement. Other active SQL remains in its own current-request fields.

Artifacts include permissions.json, workload_identities.json (SID plus logon
identity/role), before_capture_waits.json, native_influence.json, slow.json,
slow.html, json_html_checks.json, owner_cleanup.json, cleanup.json and summary.json.
artifact_hashes.json validates the ten original saved artifacts; later readonly
checks are separate supplements rather than changes to those raw files.
configuration_check.json records exact JSON/HTML effective value/source parity.

### Cleanup, offline regression and preservation

All 52 owners returned rollback_and_close=PASS. An independent dba_monitor
connection found sessions=[], transactions=[] and locks=[] for the recorded
workload identity set. No residual test sessions, transactions or locks were
observed. This is explicit live cleanup evidence, not an inference from a
successful CLI exit. sa was never used for product diagnostic collection.

ISOLATED_OFFLINE_TEST: python -m pytest tests/test_p5_blocking_report.py
 tests/test_slow_status_concurrency.py tests/test_sqlserver_lock_resources.py
 tests/test_sqlserver_cross_database_locks.py -q --tb=short, exit 0,
123 passed in 1.96 s; log .tmp/p5-retest-offline.log. This artifact comparison
and regression is separate from the new Windows-local database capture.
Full pytest/Ruff/MyPy/Registry gates from section 126 remain historical evidence;
no product/test source changed and they were not relabeled as newly rerun.
Final git diff --check: exit 0.

Before any changes, 41 hashes protected the existing dirty/untracked work,
original HTML and selected Inventory. All product/test/SQL/permission/config
and local reference inputs retain those hashes; only the four tracking documents
are updated. No Adapter, Collector, Presenter, Renderer, Registry, lock resolver,
formal fixture or Inventory changed. All prior Acceptance bytes are preserved.
No new product defect was identified in the three scoped checks. There was no
browser visual/manual layout acceptance or broader P5/plan/version-matrix claim.
V091-P5-WORKBENCH-001 remains IN_PROGRESS; await human review, no commit/push.


## 128. SQL Server cross-database metadata permission isolation — 2026-11-20

### Scope and result

WINDOWS_LOCAL_REAL_E2E. The VIEW DEFINITION metadata-visibility failure subcase
under V091-P5-LOCK-OBJECT-SQLSERVER-001 is VERIFIED within this recorded scope.
Parent V091-P5-WORKBENCH-001 remains IN_PROGRESS; the wider lock child remains
E2E_PENDING for its other resource/access-error/version cells. No product code,
formal SQL/fixture, Inventory, runtime configuration or permissions guide changed.
This does not verify CONNECT failure, native SELECT-denied errors or other lock
resource types. No commit/push or automatic KILL/CANCEL occurred.

Report: reports/sqlserver-permission-isolation-20261120-185944-899082/.
Readonly preflight: reports/sqlserver-permission-preflight-20261120-185524-690409/.
Database version 16.0.4305.5; selected asset sqlserver2022, environment=test,
127.0.0.1:1433, Inventory config/inventory/sqlserver/test.sqlserver.yaml remains
master. Windows PowerShell Desktop and Windows project .venv were verified.
The encrypted session agent was LOCKED/STOPPED, but the normal auto Resolver
successfully used Windows Credential Manager. No forced unlock, alternate
credential parsing or authentication bypass was introduced. dba_monitor alone
performed product collection; existing sa lab credentials remained in memory
through the static allowlisted lab loader and the approved workload connector.

### Permission baseline and authorized temporary restriction

permissions_before.json records, for both databases: online state, login/user
existence and exact SID mapping, ownership, actual monitor effective permissions,
user/login security tokens, database/server permissions with grantor and state,
and effective role membership edges including inherited/public token sources.
Fixed-role implied privileges are not falsely described as sys.database_permissions
rows. Actual fresh dba_monitor connections confirmed the effective permissions.

- AdventureWorks2022: actual database ID 5, CONNECT=1, VIEW DEFINITION=1.
- AdventureWorksDW2022: actual database ID 6, CONNECT=1, VIEW DEFINITION=1.
- Both had direct dbo GRANT CONNECT and GRANT VIEW DEFINITION to dba_monitor;
  no explicit DENY or explicit role membership. The implicit public token was
  retained separately. sysadmin=0, db_owner=0, database-owner flag=0, and no
  owned schema/object for the monitoring user. Both database owners were sa.
- Restore plan was saved before change. Since the original direct permission
  was GRANT without grant option by dbo, restoration required REVOKE of the
  temporary DENY followed by that same original GRANT, not REVOKE alone.

Only in the authorized local AdventureWorksDW2022, sa executed:

    DENY VIEW DEFINITION TO [dba_monitor];

permission_actions.jsonl records actual start/completion and monotonic timestamps.
The DENY completed at 2026-11-20T18:59:45.256959+08:00. New monitor connections
confirmed AW2022 remained (CONNECT,VIEW DEFINITION)=(1,1), while DW2022 became
(1,0); SID and role state remained unchanged. A master monitor SELECT against
sys.dm_tran_locks succeeded after DENY (dmv_access_after_deny.json).
No workload would start if that restricted effective state was not proven.
These experimental statements are not product startup SQL or default deployment
grants and were not added to DATABASE_PERMISSIONS.md as a default recipe.

### One product capture over the existing dual-database blocking fixture

Reused .tmp/locks_multidb_load.py from the prior verified two-database test,
which delegates to the existing rollback fixture/common runner: two processes,
two sa sessions per database, bounded 35-second hold, existing ProductCategory
and DimDate rows only, no test objects created. Catalog truth was obtained by
sa before restriction; it was not injected into product resolution results.
SID/logon identities, native database IDs and both waiting edges were recorded.

One actual product call used the current CLI:

    .venv/Scripts/dba.exe --inventory config/inventory/sqlserver/test.sqlserver.yaml
      diagnose sqlserver2022 slow --quiet --report <new-dir>/slow.html
      --json-report <new-dir>/slow.json

The product CLI exit was 1, honestly signaling success=false/incomplete=true
for PARTIAL evidence. Both report files were nevertheless generated normally.
This is the existing CLI incomplete-report contract (cli.py), not a crash,
missing report or a test made to pass by requiring exit 0.

Both native blocking chains survived: 57→58 in AW2022, 56→59 in DW2022.
Raw evidence total 28 rows / 21 resources, with per-database row counts matching
an independent native DMV snapshot and the grouped report entries:

- AW2022: 10 raw rows / 5 resources; 3 RESOLVED, 2 NOT_APPLICABLE. The waiting
  KEY resource HoBT 72057594050052096 resolved to object_id 402100473,
  Production.ProductCategory, index_id 1 / PK_ProductCategory_ProductCategoryID,
  partition_number 1, all matched to independent catalog truth. Native partition
  ID is in catalog_truth.json; the product still exposes partition number, not
  a fabricated partition_id field.
- DW2022: 18 raw rows / 16 resources; 4 PARTIAL, 10 UNRESOLVED and 2 NOT_APPLICABLE.
  The waiting KEY HoBT 72057594045399040 and database ID 6 remained intact.
  Its schema/table/object ID/index name were null; still-visible index_id 1 and
  partition_number 1 were retained. Resolution was PARTIAL, with the exact
  message 已定位分区，但对象名称不可见。 No table/index name was fabricated or
  inferred from captured SQL. The independently known DimDate catalog identity
  remains separate test truth, not substituted into the product report.

Cause: the controlled database-level DENY made effective VIEW DEFINITION=0.
Catalog queries did not return a native SQL error in this case; metadata names
became invisible. metadata_error=null is retained honestly; do not invent error
229, SQLSTATE or a query failure. The effective-permission restriction and exact
restore comparison independently establish why visibility was lost, while the
product conservatively reports the actual metadata limitation.

### Completeness and JSON/HTML checks

capture_status.json preserves distinct states: DMV=COMPLETE, waiting association
=COMPLETE, object resolution=PARTIAL, lock evidence=PARTIAL, incident completeness
=PARTIAL. The working database's evidence and both blocking chains were retained.
The existing same-capture embedded pair verifier exited 0. A supplementary parser
checked all 21 rows and all 13 columns against the same JSON, including raw IDs,
actor mode/status, database/object/index/partition fields, localized PARTIAL badge
and the degradation reason. json_html_parity.json and strict_cell_parity.json
are ISOLATED_OFFLINE_TEST over the Windows-local capture, not separate database
collections. Original report JSON/HTML and all raw artifacts remain unchanged.

### Restoration and cleanup

All four sa sessions rolled back and exited naturally (two process exit codes
[0,0]). workload_cleanup.json independently confirms sessions=[], transactions=[]
and locks=[] for the recorded identities. No KILL, explicit cancel or new object
was used. The catalog identity snapshot was unchanged after the test.

Restoration was attempted in finally regardless of test outcome. Before restore,
permissions_before_restore.json and before_restore_comparison.json confirmed
that only the intended permission changed, with SID mapping and roles unchanged.
In the same local DW database sa then executed:

    REVOKE VIEW DEFINITION FROM [dba_monitor];
    GRANT VIEW DEFINITION TO [dba_monitor];

The original grant completed at 2026-11-20T19:00:21.075151+08:00. Fresh actual
monitor connections then confirmed both databases at CONNECT=1 / VIEW DEFINITION=1.
permissions_after.json and permission_restoration.json show exact before/after
snapshot equality for both databases: SID, grantor/state/permission rows, user/
login tokens, database/server role memberships and ownership. No temporary DENY
remains, and no inherited permission was replaced with a new direct grant.
No rights were added relative to the baseline.

### Regression and preservation

ISOLATED_OFFLINE_TEST: Windows Desktop project .venv, system DB tests disabled,
python -m pytest tests/test_sqlserver_cross_database_locks.py
 tests/test_sqlserver_lock_resources.py tests/test_sqlserver.py
 tests/test_slow_report_json_html_parity.py tests/test_p5_blocking_report.py
 -q --tb=short, exit 0, 251 passed in 8.45 s.
Log .tmp/p5-permission-regression.log. No formal source/test change required a
new full-quality run; section 126 full/Ruff/MyPy/Registry evidence remains
historical and is not relabeled as a result from this experiment.
Final git diff --check: exit 0. No new product defect was found in this scoped
case. A CONNECT refusal or native catalog-execution error still needs its own
separate evidence; successful silent-metadata degradation does not verify those.

The main report's 23 original artifacts have a verified artifact_hashes.json.
The strict-cell supplement is separate. Before this resumed run, 40 hashes
protected all existing modified/untracked files plus the selected Inventory;
only Backlog/Progress/Acceptance/TODO change. Other source, SQL, tests, permissions
and local reference inputs retain SHA-256. Previous Acceptance bytes remain
intact. Main HEAD 6c93f053a1729cfa63f0cd208b9a00bedb4c4a18 and empty index remain;
no commit or push. Stop for human review; do not close P5 or the broader lock task.


## 129. SQL Server PAGE/RID live coverage and unobserved lock types — 2026-11-20

### Scope and result boundary

Parent V091-P5-WORKBENCH-001 remains IN_PROGRESS and the existing lock child
remains E2E_PENDING. Within this SQL Server 2022 experiment: PAGE=VERIFIED,
RID=VERIFIED, HOBT=NOT_OBSERVED, ALLOCATION_UNIT=NOT_OBSERVED. The four-type
coverage is PARTIAL, not all PASS. NOT_OBSERVED is an evidence outcome, not a
new Backlog task-state enum. No Sleeping-transaction, old-version or four-engine
final acceptance was started. KEY/OBJECT had no repeated dedicated baseline run.

Aggregate report: reports/sqlserver-lock-resource-types-20261120-193559-003790/.
Discovery report: reports/sqlserver-lock-type-discovery-20261120-192340-165513/.
Windows PowerShell Desktop, Windows project .venv, asset sqlserver2022,
environment=test, 127.0.0.1:1433 and SQL Server 16.0.4305.5 were verified.
Normal auto CredentialResolver used Windows Credential Manager; no credential
contents or aliases were output. Inventory stayed master. Actual diagnostic
collection used only dba_monitor; sa was limited to independent catalog/page
truth and the bounded laboratory lock workload. No new rights or permissions
changes occurred, and no target-database Inventory was created or substituted.
Product resolution continued through the existing master/cross-database path.

### Read-only discovery and workload safety

The existing Lab permission inspector and standalone transaction fixture were
reused from prior acceptance. Catalog reads inspected both already-approved lab
databases' heap/clustered base indexes, HoBT/partition identities, row/page lock
settings, lock escalation and row estimates. Six nonempty heaps were found;
two met the small, non-log/version, no-enabled-trigger selection constraints.
No partition-scheme or multi-partition base-table rows appeared in that catalog.
The selected objects were:

- PAGE: AW2022 Production.ProductCategory, object_id 402100473, clustered
  index 1 / PK_ProductCategory_ProductCategoryID, partition_number 1,
  HoBT/partition ID 72057594050052096, approximately four rows.
- RID: DW2022 dbo.NewFactCurrencyRate, object_id 1413580074, heap index 0
  (index_name=null), partition_number 1, HoBT/partition ID 72057594044940288,
  approximately 50 rows. No index/table or test row was created.

Before each case, allocation/page layout was read only for the selected existing
object/index. Two sa sessions used SELECT TOP (1) 1 with explicit index/granularity
hints and MAXDOP 1. Only a constant was returned, not business data. The holder
used XLOCK and the waiter UPDLOCK. PAGE used PAGLOCK/HOLDLOCK; the successful RID
case used ROWLOCK without HOLDLOCK. The holder used a bounded 15-second WAITFOR
inside the transaction; both owners then ROLLBACK/close via the existing common
transaction context. No DML, DDL, grant, DENY, allocation-changing operation,
large scan/sort, forced escalation, automatic KILL or CANCEL was executed.
These sa fixture hints are not admitted into the formal readonly Registry.

### PAGE: actual native identity and same-capture output

Source: reports/sqlserver-lock-type-page-20261120-193043-460923/.
Native PAGE: database_id 5, associated HoBT 72057594050052096, description
1:6480, lock_partition=null. Holder SID 55 had X/GRANT; waiter SID 56 had U/WAIT.
Separate SID/logon/app identities are saved, not inferred from reused SPID
numbers in another case. Product resource LR-006 resolved to Production.
ProductCategory, object_id 402100473, index_id 1 and its exact PK name, partition
number 1. sys.dm_db_page_info independently verified file 1/page 6480 belongs
to that object/index/partition, alloc_unit_id 72057594057916416. That page-header
allocation ID is not an ALLOCATION_UNIT lock observation.

There were 7 native rows / 6 grouped resources; no native identity was incorrectly
merged. Original edges, transaction evidence and root 55→waiter 56 remained.
The product CLI exited 0; final JSON completeness was COMPLETE. JSON and all
13 HTML columns of all 6 resources matched. Actual final Chinese CLI triage
root-lock fields, modes, raw resource and resolved object also matched this same
JSON. No second collection was used to claim parity.

The original source summary remains FAILED because the initial checker wrongly
expected generic render_incident_summary output. The official Slow console
actually renders Chinese staged triage, and already contained the correct final
supplemental lock fields. cli_revalidation.json and the aggregate report document
the corrected offline comparison. No product fix, report rewrite or additional
PAGE load was used to overcome that checker-only failure.

### RID: actual native identity and same-capture output

Source: reports/sqlserver-lock-type-rid-20261120-193355-177901/.
Native RID: database_id 6, associated HoBT 72057594044940288, description
1:10984:0, lock_partition=null. Holder SID 55 X/GRANT and waiter SID 56 U/WAIT
were independently observed in this case's new logon identities. Product
resolution was RESOLVED: dbo.NewFactCurrencyRate, object_id 1413580074,
index_id 0 / index_type HEAP / index_name=null, partition_number 1. Heap identity
was retained rather than inventing an index name. Independent page header truth
confirmed object/index/partition for file 1/page 10984 and alloc_unit_id
72057594052018176; RID slot 0 is retained from the matching native DMV records.

There were 8 native rows / 6 resources, including distinct PAGE and RID resources
on the heap; their native resource types/descriptions were not merged. Product
root/blocking/transaction evidence remained, completeness was COMPLETE and CLI
exit 0. All 6 resource rows / 13 columns matched JSON/HTML; the actual final CLI
root-lock fields matched the same data. The source runner status is PASS.

### Retained incomplete setup attempts

- sqlserver-lock-type-page-20261120-192957-811269: existing _lock_row checks a
  DML rowcount, while this SELECT returns pyodbc.Row. The temporary coordinator
  therefore stopped before product capture. Its FixtureError and
  owners_rolled_back=false completion flag remain preserved; independent cleanup
  was empty and permission snapshots matched. The coordinator subsequently used
  common._execute and exact tuple(row)==(1,) validation; formal helpers unchanged.
- sqlserver-lock-type-rid-20261120-193224-831449: no RID WAIT observed in the
  bounded readiness window with the first HOLDLOCK fixture, so no product capture
  occurred. Both owners rolled back/closed and cleanup was empty. That attempt
  did not persist its native polling rows, so its exact alternative lock type
  is UNKNOWN, not retrospectively asserted as a proven escalation. The retry
  removed unnecessary SERIALIZABLE/HOLDLOCK semantics while retaining the
  transaction-held XLOCK/UPDLOCK, and persisted native polling. It produced the
  verified RID case above without increasing load or changing the database.

These attempts and the PAGE comparator failure are not silently rewritten as
PASS. They did not expose a formal Adapter/Collector/lock-resolution defect.

### HOBT and ALLOCATION_UNIT remain NOT_OBSERVED

Initial readonly DMV counts and the actual own-session PAGE/RID snapshots had
no resource_type HOBT or ALLOCATION_UNIT. The inspected base-table layouts did
not offer a partitioned-table case, and no escalation or allocation/deallocation
operation was introduced merely to force coverage. This does not prove those
locks impossible or unsupported; safe repeatable generation remains unverified.
Existing HoBT IDs, allocation-unit catalog rows, and page-header allocation IDs
are independent mapping truth, never substituted for the missing native lock
types. Their mapping E2E status remains false. Existing offline implementation
coverage is preserved, not promoted to real E2E.

Native semantics references: [lock DMV](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-objects/sys-dm-tran-locks-transact-sql),
[table hints](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table),
[page header inspection](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-db-page-info-transact-sql).
Page header inspection was only independent lab evidence on SQL Server 2022;
no older-version product dependency was added.

### Cleanup, unchanged permissions and current quality gates

Each successful case's two owners rolled back and closed. Independent fresh
monitor checks recorded sessions=[], transactions=[] and locks=[]. Each before/
after full permission snapshot matched discovery and section 128's restored
baseline, including both databases' effective CONNECT/VIEW DEFINITION, SID,
role tokens and grant/deny rows. No test object/data/schema or authorization
change occurred. The existing metadata-invisibility behavior is covered by
section 128; this turn did not repeat its DENY experiment or invent object names.

ISOLATED_OFFLINE_TEST: 251 passed in 6.59 s, exit 0, using the Windows Desktop
project .venv, system DB tests disabled, for test_sqlserver_cross_database_locks,
test_sqlserver_lock_resources, test_sqlserver, test_slow_report_json_html_parity,
and test_p5_blocking_report. Log .tmp/p5-lock-types-regression.log.
Ruff check dba tests scripts exited 0. Strict MyPy over dba and the established
seven acceptance entry modules exited 0 (89 files). dba validate exited 0 with
4 asset definitions / 120 SQL scripts and no database access. Final git diff
--check exited 0. Full pytest was not rerun in this source-unchanged experiment;
section 126's full evidence is historical, not relabeled as a new result.

Aggregate validation rechecked native type/database/entity/description, roles/
modes/status, exact group counts, physical mapping, JSON/HTML cells and actual
CLI text over unmodified real artifacts. Source SHA manifests and all earlier
raw reports are retained. Only the four tracking documents change; all prior
product/SQL/test/permission/Inventory/reference inputs retain their hashes.
Previous Acceptance bytes remain intact. No product source or formal fixture
was modified. No commit/push or automatic next-task execution; await human review.


## 130. SQL Server Sleeping 未提交事务根阻塞及正常回滚解除 — 2026-11-20

父任务为既有 `V091-P5-WORKBENCH-001`，继续 `IN_PROGRESS`。本节仅验收 §75 D
混合阻塞/回滚解除中的 Sleeping 根会话子场景，结果 `VERIFIED`；不新建 Task ID，
不将其推广为完整 A/B/C/D、其他资源类型、旧版本或四数据库最终验收。
§128 权限失败隔离与 §129 PAGE/RID 原始证据及未观测项全部保留。

### WINDOWS_LOCAL_REAL_E2E：宿主机、夹具与正式采集

实际宿主为 Windows 11（10.0.26200）、Windows PowerShell Desktop，进程路径
`C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe`；项目 Python 为
`D:\DBA\DBAToolKit\.venv\Scripts\python.exe`，平台 `win32`。先通过宿主门禁，
再读取唯一指定 SQL Server 测试 Inventory 和检查正常凭据解析。凭据会话 `UNLOCKED`；
正常 auto CredentialResolver 的现有 Windows Credential Manager 凭据可用。
§75 原验收入口 `-Scenario Baseline -PreflightOnly` 返回 READY，数据库版本
16.0.4305.5、目标 sqlserver2022 / 127.0.0.1:1433 / environment=test，Inventory
及所有正式诊断连接保持 master，dba_monitor 为 NON_PRIVILEGED。

复用 `DBAToolkit-LoadTest/run_sqlserver_blocking.py` 及 common 的 `_prepare`、
`_sample_row`、`_lock_row`、`_transaction`。实际既有对象为
`AdventureWorks2022.Production.ProductCategory`（提示词中的 Product Schema
不是该夹具对象）。sa 两连接更新 ProductCategoryID=1 的既有单行，均由原连接
finally ROLLBACK/close。仅在忽略的验收协调脚本中，将夹具副本 waitfor_sql 置空，
UPDATE 返回后客户端 Event.wait 最多 60 秒保持连接空闲，采集后立即释放；根连接
窗口内不发送 WAITFOR、PING 或其他 SQL。正式 LoadTest 文件与产品代码均未修改。

现有脚本 C 的断言要求根请求正在执行 WAITFOR，不能代表 Sleeping。本次不删除或
绕过 C 的断言：使用其现有 Baseline 通用采集及同次比较入口保留阻塞快照，另外严格
验证 Sleeping/事务归属；解除后使用现有 `-Scenario D -BaselineJson <阻塞快照>`。
文件名 Baseline 在本节表示采集入口，**不是无负载空闲基线验收**。

### 会话、事务、锁及诊断结论

- 根 SPID=51，login_time=2026-11-20T11:55:27.177000，sa / DBAToolkit-Blocking-holder。
  独立 DMV 在正式采集前、后均确认 status=sleeping、open_transaction_count=1、
  request_id=NULL；报告 current_sql=[]，不存在根当前请求。
- 原生根 transaction_id=153272、transaction_type=1、transaction_state=2，
  transaction_begin_time=2026-11-20T11:55:27.170000。报告事务持续 3 秒，前后独立
  DMV 为 0/5 秒；直接使用各次真实 DMV 采样，不用客户端时差代造持续时间。
  SQL Server 返回的时间不含时区，未擅自赋予时区或转换到 Windows 本地时间。
- 等待方 SPID=55，login_time=2026-11-20T11:55:27.400000，sa / DBAToolkit-Blocking-waiter。
  当前 UPDATE 请求 blocking_session_id=51，LCK_M_X，报告等待 3484ms，
  原生 wait_resource=`KEY: 5:72057594050052096 (8194443284a0)`。
  等待方自身 transaction_id=153362；会话级 open_transaction_count 与事务行数不混用。
- 根会话和事务均完整采集，唯一事务行及 login_time 精确一致，
  transaction_identity_verified=true、transaction_identity_quality=CONFIRMED、
  unfinished_transaction_confirmed=true。产生 BLOCKING、ROOT_BLOCKER、
  IDLE_TRANSACTION_BLOCKER、WAITING_SQL；根直接影响=1、下游总影响=1，没有重复计数。
- 原始锁 8 行、聚合资源 4 个。KEY 资源数据库 ID=5，独立映射确认为 AdventureWorks2022；
  HoBT=72057594050052096，Object ID=402100473，Production.ProductCategory，
  Index ID=1 / PK_ProductCategory_ProductCategoryID，分区序号=1；目录 partition_id
  由 catalog_truth.json 原样保存核对。根 X/GRANT、等待方 X/WAIT 均保留。
  原始资源、关联、对象解析及整体证据均 COMPLETE；快照仍为 BEST_EFFORT，非原子快照。
- 已有最近批处理字段取得 holder UPDATE、当前 SQL 为空，两者严格分开。
  最近批处理仅是上下文参考，不凭此证明获取锁的语句，也没有新增上一条 SQL 查询。

### 报告、输出一致性与回滚解除

独立证据目录：`reports/sqlserver-sleeping-transaction-20261120-195526-966546/`。
其中保存 summary.json、前后独立 DMV、目录真值、verified_root.json、生命周期、
owner_cleanup.json、权限前后快照、清理复核及现有 CLI 验证输出。

- 阻塞原始同次 JSON/HTML：
  `reports/slow-sqlserver-e2e-328de6ccdb994e4199c6389016aac04b/Baseline.json` / `Baseline.html`。
  原入口退出 0，COMPLETE，活动请求 1、事务行 2，VisibleSqlParity=PASS。
- 解除原始同次 JSON/HTML：
  `reports/slow-sqlserver-e2e-cb9794251ace4f948df0975b28f78636/D.json` / `D.html`。
  原入口退出 0，COMPLETE，活动请求 0、事务行 0，原根/事务/同身份测试会话不再存在。
- `Baseline_cli_verification.txt`、`D_cli_verification.txt` 为实际 PowerShell 入口的
  CLI 验证结果。该入口使用 --quiet，未把它描述成完整实时人类控制台输出。
  `same_capture_cli_offline_replay.txt` 是由同一原始 JSON 经正式控制台 Renderer
  生成的 **ISOLATED_OFFLINE_TEST** 重放，未另行数据库采集或伪称实机 stdout。
- `same_capture_validation.json`：90 项归档证据断言通过，包括根/事务身份、采样区间、
  4 行锁资源每行 13 列、HoBT/对象/索引/分区、角色模式状态、HTML Sleeping 与事务
  持续时间/确认状态、CLI 重放及解除清理。原始报告文件 SHA-256 同时留存。

根连接在采集后收到正常释放信号，约 4.66 秒客户端空闲窗口后自行回滚并关闭；等待方
UPDATE 随后返回，再自行回滚并关闭，无强制取消。首次临时协调器清理断言退出 1：
新观察连接立即复用 SPID=51，login_time=2026-11-20T11:55:32.070000，身份变为
 dba_monitor / DBAToolkit-P5-Permission-Observer。不能把这个新连接误认作残留 sa 根。
原 cleanup_native.json、intermediate_summary.json 和失败现场不改写；新增
cleanup_identity_revalidation.json 按 session_id + login_time + 账号/程序身份复核，
原会话、原 transaction_id、原事务持有锁、夹具程序会话均为 0。D 入口再次独立确认解除。
这是临时验收协调器的 SPID-only 误判，未发现产品缺陷，未重新制造负载。

AdventureWorks2022 完整权限/角色/SID 前后快照精确一致，CONNECT=1、VIEW DEFINITION=1，
监控账号非 sysadmin、db_owner 或数据库所有者。本轮无任何授权/拒绝变更，故不需要恢复
授权；没有创建对象或修改结构，只有两条夹具 UPDATE，并均正常 ROLLBACK。

### ISOLATED_OFFLINE_TEST：专项回归与质量门禁

- `.venv/Scripts/python.exe -m pytest tests/test_slow.py tests/test_sqlserver.py tests/test_sqlserver_lock_resources.py tests/test_sqlserver_cross_database_locks.py tests/test_slow_report_json_html_parity.py tests/test_p5_blocking_report.py tests/test_sqlserver_slow_snapshot.py -q --tb=short --basetemp=.tmp/sleeping-pytest-temp -o cache_dir=.tmp/sleeping-pytest-cache`
  在 Windows Desktop / 项目 .venv、DBA_TOOLKIT_SYSTEM_TESTS=0 下执行：**395 passed**，
  10.36s，退出 0、失败 0；日志 `.tmp/sleeping-pytest.log`。
- Ruff `check dba tests scripts`：退出 0。Strict MyPy `--strict --explicit-package-bases`
  检查 dba 及既定七个验收入口：89 文件通过，退出 0。完整命令与日志位置见 quality_gates.json。
- `dba validate`：4 资产定义、120 SQL 脚本通过，退出 0，不连接数据库。
- `git diff --check`：退出 0。无产品/SQL/正式夹具/验收脚本/测试源代码改动，按本轮要求
  未重复无关全量 pytest；全量结果为 NOT_EXECUTED，不挪用历史通过数。

本轮只增量更新四份追踪文档；所有原有产品、SQL、测试、权限文档、Inventory、参考包
和未跟踪成果保持原哈希，原 Acceptance 字节前缀完整保留。HOBT/ALLOCATION_UNIT
维持 NOT_OBSERVED，旧版本/其他数据库/其他 P5 缺口没有提前验收。P5 保持 IN_PROGRESS，
不提交、不推送，等待人工审阅。


## 131. D 阶段 HTML TOP 3 与快照状态文案定向修复 — 2026-11-20

范围：既有 `V091-P5-WORKBENCH-001` 的展示层修复，CODE_COMPLETE，
ISOLATED_OFFLINE_TEST 验证通过，等待人工审阅；父任务继续 IN_PROGRESS。
§130 Sleeping 根阻塞及正常回滚解除的 VERIFIED 结论、SPID 复用和清理协调器失败
原始记录全部保留。本节不重新进行数据库 E2E，也不修改既有实机验收结论。

### 现场核验与根因

只读检查原始
`reports/slow-sqlserver-e2e-cb9794251ace4f948df0975b28f78636/D.json` / `D.html`：
priority_candidates=[]，活动请求/阻塞请求为 0，根节点和事务为空；all_sessions 中
仍有一个普通空闲 SQLServerCEIP 会话。incident_summary 为 HEALTHY / INFO /
COMPLETE、primary_problem=UNKNOWN、observed_now=NOT_DETECTED；
performance_triage.status=UNKNOWN。

Presenter 的 wb-top-impact 先读候选，但在榜单为空时从 shown（包括普通会话）补位，
并能用阻塞图 influential 重新生成榜单，绕过了候选来源/排序约定。Renderer 又直接
把 SQL Server HEALTHY 映射为“健康”，只有 PostgreSQL 有历史快照范围的特殊文案。
这些问题位于展示映射，不是 Collector、Incident 或候选生成规则缺陷。

### 最小修复与既有功能保护

- `dba/reporting/presenters.py`：TOP 3 仅来自 priority_candidates 的前 3 个条目，
  保持候选顺序和身份；删除普通会话补位和图节点重建榜单。对已选中的阻塞候选，
  仍展示直接阻塞/下游影响数、根/中间角色与异常图归因未知提示，不改阻塞分析。
- `dba/reporting/html_renderer.py`：空候选显示“本次采样未发现具有业务影响的会话。”。
  仅 HEALTHY + COMPLETE + INFO/OK 显示“未发现当前活动异常”，并解释
  “仅表示本次采样未观察到明显活动异常，不代表数据库整体健康状况已经评估。”。
  不完整的 HEALTHY 输入显示证据不足，UNKNOWN、CRITICAL、WARNING 等仍沿用
  对应严重程度/样式。PostgreSQL 既有未观测到阻塞文案也要求完整证据。
- `dba/reporting/templates/slow_report.html`：加入快照范围说明占位；TOP 3 的排序说明
  改为按诊断分诊优先级。保留原事件处理、详情抽屉和各页面 ID/链接。
- `tests/test_slow_html_overview.py`：新增 33 个参数化用例，覆盖四库空/缺失候选、
  1–4 个候选及 TOP 3 边界、混入普通空闲会话、图节点不能替代空候选、精确顺序/
  影响数/详情索引、唯一 ID/有效链接、四库完整健康快照、异常/UNKNOWN、四库不完整
  证据以及模型/JSON 数据不变。
- `tests/test_p5_blocking_report.py`：原传播链测试显式使用现有 build_priority_candidates
  准备输入，与正式 CLI 先分诊再展示的约定一致；原 99/98 影响数和根/中间节点
  断言保留，没有放宽。未修改 `tests/test_html_reports.py` 的已有未提交差异。

原 Presenter 未提交增量中，104/109 个新增行逐字保留；另 5 行是本轮明确授权替换的
TOP 3 图节点重建部分，原直接/下游影响值仍由回归断言保护。Renderer 的既有 6 个
新增行全部逐字保留。最近批处理字段、锁证据、计划命令提示及其他历史增量不丢失。

### 原始快照离线重放与一致性

最终独立输出：`reports/d-html-display-fix-20261120-204846-205136/`，包含
`D.replayed.html`、`Blocked.replayed.html`、`validation.json`；不覆盖任何原报告。
前次过程重放 `reports/d-html-display-fix-20261120-204557-943289/` 亦保留。

使用原始 D.json 和 §130 的阻塞 Baseline.json，通过既有 SlowReport、IncidentSummary、
Presenter/Renderer 重建 HTML；重放过程显式禁止 socket 创建。

- D：TOP 3 为空且显示指定空状态；SQLServerCEIP 仍保留在普通会话展示；顶部为
  “未发现当前活动异常 · 提示”；原始 JSON HEALTHY、COMPLETE、UNKNOWN 等字段
  原样保留，未把性能分诊 UNKNOWN 改为健康。
- 阻塞快照：候选顺序与原始 JSON 前三项一致；Sleeping 根会话 51 正常显示，
  直接/下游影响均为 1；IDLE_TRANSACTION_BLOCKER、事务及锁证据原样保留。
- 两份输出均无重复 ID，所有内部锚点及 TOP 3→会话行→详情索引均有效。
  渲染前后 report/incident dataclass 内容相等，源 JSON 字节不变。
- 本轮修改前记录的 856 个历史报告文件 SHA-256 全部不变，包括 §128/§129/§130
  原始 JSON、HTML 和 SPID 复用失败/清理记录。重放是 ISOLATED_OFFLINE_TEST，
  不能描述成新的 WINDOWS_LOCAL_REAL_E2E。

### 实际执行的回归与质量门禁

在项目 .venv、Windows PowerShell Desktop 下，系统数据库测试明确关闭
`DBA_TOOLKIT_SYSTEM_TESTS=0`，未读取真实凭据、未连接数据库。

1. 最终定向命令：`.venv/Scripts/python.exe -m pytest tests/test_slow_html_overview.py tests/test_html_reports.py tests/test_p5_blocking_report.py tests/test_slow_report_json_html_parity.py tests/test_slow_report_interactions.py -q --tb=short --basetemp=.tmp/d-html-final-focus-temp -o cache_dir=.tmp/d-html-final-focus-cache`。
   **183 passed，2.98s，退出 0**；日志 `.tmp/d-html-final-focus.log`。
2. 全量命令：`.venv/Scripts/python.exe -m pytest -q --tb=short --basetemp=.tmp/d-html-full-temp -o cache_dir=.tmp/d-html-full-cache`。
   **2255 passed，3 skipped，118.71s，退出 0**；日志 `.tmp/d-html-full.log`。
   最后仅调整排序说明文字后再次完成上述 183 项定向测试及离线重放，无诊断逻辑改动。
3. `.venv/Scripts/ruff.exe check dba tests scripts`：通过，退出 0。
4. `.venv/Scripts/mypy.exe --strict --explicit-package-bases dba scripts/acceptance/verify_mysql_timeout.py scripts/acceptance/verify_postgresql_timeout.py scripts/acceptance/verify_oracle_timeout.py scripts/acceptance/oracle_tcp_delay_proxy.py scripts/acceptance/oracle_session_observer.py scripts/acceptance/verify_oracle_sys_timeout.py scripts/acceptance/oracle_ping_recovery_proxy.py`：89 文件通过，退出 0。
5. `.venv/Scripts/dba.exe validate`：4 资产定义 / 120 SQL 脚本通过，退出 0，无数据库访问。
6. `git diff --check`：通过，退出 0。门禁日志 `.tmp/d-html-{ruff,mypy,validate}.log`。

初次新增交互断言错误地把 data-session-detail 的行索引当作 SPID，导致 4 个新用例失败；
按实际 JavaScript 的 data-session→data-detail-index→data-session-detail 链路修正测试，
并继续逐项核对目标存在。原首次日志 `.tmp/d-html-focus.log` 保留，未删除交互检查。

本轮未修改 Adapter、Collector、采集 SQL、Registry、事务/锁/阻塞分析、Incident、
Triage 候选生成、权限、Inventory 或凭据逻辑。未提交、未推送。浏览器人工视觉/点击
验收尚未执行；本节只有源码/离线自动验证，P5 后续实机矩阵不因此完成。


## 132. 外部 Chromium 复核与真正的 SQL Server Baseline 实机尝试 — 2026-11-20

父任务：V091-P5-WORKBENCH-001，Backlog 状态维持 IN_PROGRESS，无新 Task ID。
本轮不修改 Presenter、Renderer、模板或其他产品/验收源代码，不启动任何负载，
不执行 Scenario A/B/C/D。§130 Sleeping/回滚子场景 VERIFIED 及原 SPID 复用、
清理协调器失败和后续确认记录均保持原样。

### 用户提供的外部 Chromium 独立审查（非 Windows 本地 Chrome / 非数据库 E2E）

审查对象（原文件未改）：

- `D:\DBA\DBAToolKit\reports\d-html-display-fix-20261120-204846-205136\D.replayed.html`
- `D:\DBA\DBAToolKit\reports\d-html-display-fix-20261120-204846-205136\Blocked.replayed.html`

证据来源为本轮用户提供的、对上传 HTML 的外部 Chromium 审查，桌面 1440×1000、
移动 390×844；不是本次代理亲自执行的浏览器测试，不是 Windows 宿主机 Chrome
验收，也不是新的 WINDOWS_LOCAL_REAL_E2E。

D：TOP 3 空状态、快照 HEALTHY 文案/整体健康未评估说明正确，普通 Session 51 保留，
抽屉、其他会话附录、搜索、筛选正常。Blocked：TOP 3 顺序 51、55，Session 51 可见
事务 153272，Session 55 可见 LCK_M_X，Session 56 未进入 TOP 3；导航、搜索、筛选、
详情抽屉正常。两份均未发现 JavaScript 控制台错误或页面级横向溢出。

遗留 UI 文案“严重 · 严重”仅登记为现有 P5 UI 后续项，本轮不修，不新建 Task ID，
不将其归因为 §131 TOP 3 修复引入的缺陷。原 validation.json 实际未含
browser_manual_review 字段；同目录 quality_gates.json 的该字段仍为 NOT_EXECUTED。
两份原始 JSON 均不改写，外部审查不追溯改写此前未执行的证据标签。

独立来源记录：
`D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\external_browser_review.json`。

### WINDOWS_LOCAL_REAL_E2E：宿主门禁与 Preflight

实际 Windows 11，OS=10.0.26200.0；PSEdition=Desktop，PowerShell=5.1.26100.9818，
实际进程 `C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe`，工作目录
`D:\DBA\DBAToolKit`，Python `D:\DBA\DBAToolKit\.venv\Scripts\python.exe`、win32。
先通过宿主门禁，再读取唯一选定 Inventory 和执行项目现有凭据门禁。

Inventory：`D:\DBA\DBAToolKit\config\inventory\sqlserver\test.sqlserver.yaml`；
Asset=sqlserver2022，environment=test，127.0.0.1:1433，连接库 master。
原入口重新检查现有 Credential Session、凭据可用性、dba_monitor 身份、数据库连接、
NON_PRIVILEGED 分类和 READY；正常 CredentialResolver 未绕过、未替换认证或扩大权限。
数据库实际版本 16.0.4305.5。`-Scenario Baseline -PreflightOnly` 返回 READY。

宿主/预检证据：

- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\host.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\preflight.json`

### Baseline 正式结果：FAILED，未生成 verification.json

在 READY 后，仅运行一次现有
`D:\DBA\DBAToolKit\scripts\acceptance\verify_sqlserver_slow_snapshot.ps1 -Inventory D:\DBA\DBAToolKit\config\inventory\sqlserver\test.sqlserver.yaml -Scenario Baseline`。
未使用旧快照或离线重建冒充本次采集，未制造阻塞或启动负载。

新原始报告：

- `D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-8cc3d36b972c42fca3ab7e1e9afb0975\Baseline.json`
- `D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-8cc3d36b972c42fca3ab7e1e9afb0975\Baseline.html`

JSON envelope.success=true，Python json.loads 与 Desktop PowerShell ConvertFrom-Json
均成功；5 个 Collector 全部 success=true、truncated=false、error=null，行数分别为
active_sessions=1、active_requests=0、transactions=0、connections=1、lock_resources=0。
root_blockers=0、priority_candidates=[]，整体 COMPLETE，快照 BEST_EFFORT；没有把失败
或缺失字段伪装为 0。该无负载快照不代表并发/阻塞/其他 P5 场景验收。

JSON 采集起止 2026-11-20T13:44:32.766359+00:00 → 13:44:32.847785+00:00；
正式调用在 Windows 本地 21:44:29.7120540+08:00 → 21:44:33.6562406+08:00。
JSON 的 report_path 指向同一新目录 Baseline.html，二者由同一次正式命令生成。

正式入口退出 1：嵌入 Python 比较器在状态断言处返回
`AssertionError: HTML status or severity differs`。具体源码仍要求
`display_label(summary['status']) + ' · ' + display_label(summary['severity'])`，
实际期待“健康 · 提示”；§131 的已确认 HTML 文案是“未发现当前活动异常 · 提示”。
这是验收器旧展示映射与当前展示契约不一致，不是采集错误、权限问题或原生数据库错误。
本轮不修改验收器，也不回退已确认的 HTML 设计。

完整比较器未通过，其后剩余断言 NOT_EXECUTED。新报告目录的 verification.json
**不存在且未补造**；§114 要求的完整 Baseline 验收仍未满足，结论 FAILED，不能将
JSON 解析/采集成功转换成正式 Baseline 通过。停止后续数据库操作及所有其他场景。

失败与离线定位证据：

- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\failure.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\offline_failure_analysis.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-acceptance-20261120-214357-4878\powershell_json_parse.json`

后两项是对新实机文件的 ISOLATED_OFFLINE_TEST 检查，不是修改原报告或补作完整验收。
建议下一轮单独批准最小比较器展示映射修正与健康/未知/不完整回归；保留原生状态、
严重程度以及全部原有比较断言。先完成正式 Baseline 再考虑后续场景，不自动执行。

### 工作区、证据与质量保护

只增量更新四份追踪文档，HEAD=6c93f053a1729cfa63f0cd208b9a00bedb4c4a18、
main 分支不变，暂存区为空，现有未提交/未跟踪产品成果保留。修改前记录的 865 个
历史产物（含原浏览器重放及 quality_gates.json）保持 SHA-256 一致；原 Acceptance
字节前缀完整保留。只读监控连接由现有 CLI 生命周期关闭，本轮未创建负载会话、
测试事务或对象，无需 ROLLBACK/权限恢复；不为清理额外执行 SQL。

未修改源代码，无需重复全量 pytest；本轮 pytest/Ruff/MyPy/Registry 未重跑，
均为 NOT_EXECUTED，不挪用 §131 历史结果。本轮实际执行了宿主门禁、Preflight、
一次 Baseline、Python/PowerShell 离线解析及 git diff --check（退出 0）。
无 GRANT/REVOKE/KILL/CANCEL/DDL/DML、无配置修改、无提交或推送，等待人工审阅。


## 133. Baseline 比较器最小修复、离线重放及正式实机通过 — 2026-11-20

父任务 V091-P5-WORKBENCH-001 保持 IN_PROGRESS。本节仅完成原 §114 要求的真正
无负载 SQL Server 2022 Baseline 子场景，VERIFIED；不新建 Task ID，不启动其他
Scenario A/B/C/D。§132 FAILED 原始记录、失败 JSON/HTML 和无 verification.json
的事实不改写；§130 Sleeping VERIFIED 及原始协调器失败/SPID 复用记录仍保持原样。

### 修复范围与边界

只修改验收脚本
`D:\DBA\DBAToolKit\scripts\acceptance\verify_sqlserver_slow_snapshot.ps1`
及现有测试
`D:\DBA\DBAToolKit\tests\test_sqlserver_slow_snapshot.py`。

此前比较器总是 display_label(status)，导致 COMPLETE / HEALTHY / INFO 仍期待
“健康 · 提示”。现在仅在 HEALTHY + COMPLETE + INFO/OK 三条件同时成立时，
预期状态显示“未发现当前活动异常”；其余输入仍用 display_label(status)。严重程度
始终用原 display_label(severity)，包括 OK 的既有映射，不改 JSON 原生值。
特殊情况还必须包含完整范围说明：
“仅表示本次采样未观察到明显活动异常，不代表数据库整体健康状况已经评估。”。
嵌入 Python 使用 Unicode 转义，避免 Desktop stdin 编码改变中文常量。

所有原有诊断结论、完整性、BEST_EFFORT、SQL/会话数量、顺序、并发状态统计、
SQL/复制文本及截断等比较断言保留。测试扩展复用原 compare_pair fixture；原有
测试函数及其断言不变，只增加可控 summary/展示/说明输入和 JSON 字节不变断言。
未修改 Presenter、Renderer、模板、Collector、Adapter、Incident/Triage、Registry、
SQL、Inventory、权限或凭据逻辑。当前比较器对不满足特殊条件的输入按本轮明确合同
保留通用映射；正式入口仍先拒绝不完整快照，不放宽完整性门禁。

### ISOLATED_OFFLINE_TEST：定向、语法与完整离线重放

Windows PowerShell Desktop / 项目 .venv，DBA_TOOLKIT_SYSTEM_TESTS=0。

- 六种正向边界：HEALTHY/COMPLETE/INFO、HEALTHY/COMPLETE/OK 使用新状态文案；
  HEALTHY/PARTIAL/INFO、HEALTHY/COMPLETE/WARNING、UNKNOWN/COMPLETE/INFO、
  CRITICAL/COMPLETE/CRITICAL 保留原通用状态映射。严重程度独立精确比较。
- 新增 19 项：上述六种边界、对应错误状态拒绝、两类允许严重程度下缺失/截断说明
  拒绝，以及错误严重程度拒绝。未将完整相等比较改为关键词检查。
- 命令：`.venv/Scripts/python.exe -m pytest tests/test_sqlserver_slow_snapshot.py tests/test_slow_html_overview.py tests/test_html_reports.py -q --tb=short --basetemp=.tmp/baseline-fix-focus-temp -o cache_dir=.tmp/baseline-fix-focus-cache`。
  **149 passed，3.19s，退出 0**；其中比较器共 46 个参数化用例。
  日志 `D:\DBA\DBAToolKit\.tmp\baseline-fix-focus.log`。
- System.Management.Automation.Language.Parser.ParseFile：语法错误 0，退出 0。
  Ruff `check dba tests scripts` 和 Strict MyPy（既定 dba + 七验收入口，89 文件）
  均退出 0。未重复全量 pytest/Registry：NOT_EXECUTED，不挪用历史通过结果。

对原失败目录执行现有正式 ReplayDirectory 模式、完整运行原比较器：
`D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-8cc3d36b972c42fca3ab7e1e9afb0975`。
结果 PASSED、ISOLATED_OFFLINE_TEST，全部原有断言通过，无数据库访问。
该旧目录未生成 verification.json，JSON/HTML 字节哈希保持不变。

离线结果：
`D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\offline_replay.json`。

### WINDOWS_LOCAL_REAL_E2E：重新 Preflight 与唯一一次正式 Baseline

实际宿主 Windows 11 / 10.0.26200.0，Desktop 5.1.26100.9818，进程
`C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe`，固定工作目录
`D:\DBA\DBAToolKit`，Python
`D:\DBA\DBAToolKit\.venv\Scripts\python.exe`、平台 win32。
宿主门禁先于 Inventory 和凭据访问。离线重放及定向全部通过后才重新预检。

Inventory `D:\DBA\DBAToolKit\config\inventory\sqlserver\test.sqlserver.yaml`，
Asset sqlserver2022，test / 127.0.0.1:1433 / master，dba_monitor、NON_PRIVILEGED，
实际版本 16.0.4305.5。原脚本重新通过现有 Credential Session / 正常 CredentialResolver
身份门禁，Preflight=READY。未绕过凭据检查、未换账号或调整权限。

仅运行一次原正式入口 -Scenario Baseline，新目录为
`D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-c062395d4097426a898b016250785e2e`。
退出 0，全部原比较器断言通过，实际输出：

- `D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-c062395d4097426a898b016250785e2e\Baseline.json`
- `D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-c062395d4097426a898b016250785e2e\Baseline.html`
- `D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-c062395d4097426a898b016250785e2e\verification.json`

verification.json 由原入口真实生成：Evidence=WINDOWS_LOCAL_REAL_E2E、ReplaySource=null、
Status=PASSED、Scenario=Baseline、Target=127.0.0.1:1433、Version=16.0.4305.5、
Database=master、MonitorAccount=dba_monitor、ActiveRequests=0、Running=0、Runnable=0，
CollectorCounts 为 active_requests=0、active_sessions=1、transactions=0、connections=1，
CollectionCompleteness=COMPLETE、SnapshotConsistency=BEST_EFFORT、VisibleSqlParity=PASS。
Json/Html 字段精确指向上述同目录文件，与正式命令返回对象逐字段一致。

五个采集模块（含 lock_resources）均成功、未截断、无错误；空行不是错误替代。
根阻塞、事务和候选均为 0。这只是空闲 Baseline，不是高并发/其他场景通过。
BEST_EFFORT 表示顺序非原子采样，不能误作采集不完整。

JSON 采集时间：2026-11-20T14:07:08.182302+00:00 →
14:07:08.218884+00:00；report_written_at=14:07:08.226739+00:00。
HTML 显示“采集结束 2026-11-20 22:07:08+08:00”，与 JSON 对应时区/秒精度一致。
JSON 内部采集/分诊/结束/写入顺序和本次单一命令起止区间均核对通过。
既有 verification schema 不含独立采集时间字段，未伪造字段；以相同返回对象、
精确报告路径及文件写入时间处于同一 invocation 范围内确认其归属。

其他证据完整路径：

- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\host.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\preflight.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\baseline_result.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\invocation.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\same_capture_validation.json`
- `D:\DBA\DBAToolKit\reports\sqlserver-baseline-comparator-20261120-220625-7123\quality_gates.json`

同次验证文件为对实机原产物的离线检查，明确标记 ISOLATED_OFFLINE_TEST，未替代
正式 verification.json，也未改写原产物。

### 工作区与后续边界

仅脚本/测试和必要追踪文档增量修改；其他既有产品、参考包、Inventory 和未跟踪成果
均保留原哈希。修改前的 875 个历史报告文件（包括 §132 FAILED 与旧浏览器审查标记）
全部保持哈希一致，原 Acceptance 字节前缀保持完整。git diff --check 退出 0。
main / HEAD=6c93f053a1729cfa63f0cd208b9a00bedb4c4a18 不变，暂存区为空。

§114 的完整 Baseline 门禁本次已满足，但 P5 不因此关闭。等待人工审阅后再选择既有
后续 P5 场景；本轮未自动进入 A/B/C/D、未启动负载、未使用 sa 采集、无任何数据库
配置/权限/DDL/DML/KILL/CANCEL 操作，不提交、不推送。遗留“严重 · 严重”仍为
既有 UI 待办，本轮不修。


## 134. Slow HTML 中文展示完整性修复 — 2026-11-20

范围：现有 V091-P5-WORKBENCH-001 的展示层本地化，CODE_COMPLETE，离线回归通过，
等待人工审阅；父任务保持 IN_PROGRESS。§133 正式 Baseline VERIFIED 原始记录与
JSON/HTML/verification.json 不改写，不重新连接数据库或制造负载。

### 审计范围、遗漏与处理

以原只读文件
`D:\DBA\DBAToolKit\reports\slow-sqlserver-e2e-c062395d4097426a898b016250785e2e\Baseline.html`
及既有非空 Sleeping 阻塞快照为依据，检查六页主界面、实例/时间/配置、SQL、阻塞、
会话/高级附录、锁对象、计划、资源、弹窗、按钮/搜索/空状态/错误状态、无障碍标签，
并检查共用移动响应式/打印 CSS 和实际共享文字路径。

确认并修复的遗漏：

- 主配置卡片直接显示内部键和 `value (DEFAULT)`；现有 ReportModel 原始 metadata
  键值保持不变，增加折叠的“诊断配置原始键（高级参考）”展示节。Renderer 主卡片
  仅使用该节的中文名称和格式化值，原键仅保留为高级参考，不改读取逻辑或 Schema。
- 统一 DIAGNOSTIC_CONFIGURATION_LABELS（名称 + 单位），覆盖用户要求的十项并
  补充三库空闲事务参数：
  diagnostic_sql_timeout_seconds → SQL 诊断超时时间（秒）；
  slow.threshold_seconds → 慢 SQL 判定阈值（秒）；
  limits.top_n → TOP 榜单展示数量（项）；
  concurrency.active_requests_threshold → 高并发活动请求阈值（个活动请求）；
  transactions.idle_threshold_seconds → 空闲事务判定阈值（秒）；
  transactions.sqlserver_long_transaction_seconds → SQL Server 长事务判定阈值（秒）；
  plans.sqlserver.max_xml_bytes → 执行计划 XML 最大字节数（字节）；
  plans.sqlserver.top_operators → 执行计划重点算子数量（个算子）；
  plans.sqlserver.large_scan_rows → 大规模扫描行数阈值（行）；
  plans.sqlserver.cardinality_ratio_warning → 估算行数偏差预警倍数（倍）；
  plans.sqlserver.cardinality_ratio_critical → 估算行数偏差严重倍数（倍）。
- DEFAULT → 默认值；SETTINGS_ENGINE → 旧引擎配置；SETTINGS_GLOBAL → 全局诊断配置；
  INVENTORY_DEFAULTS → 资产默认配置；INVENTORY_INSTANCE → 实例配置；CLI → 命令行显式参数。
  例如 3600 (DEFAULT) → 3600 秒（默认值）。未知配置名明确显示“未识别的诊断配置项”，
  单位/来源缺失分别显示“单位未定义”/“配置来源未知”，原键仅在折叠参考中安全转义。
- INCIDENT WORKBENCH → 数据库故障诊断工作台；环境字段 test → 测试环境，
  UNKNOWN → 未知，自定义环境名称保留；不把原生用户名/程序名等值中的 test 改写。
- Session → 会话 ID，Session / Request → 会话 ID / 请求 ID，Schema → 架构，
  Evidence limitation → 证据限制。补齐原本直接逃逸标签而未走映射的 SQL/会话表头
  及详情网格标签路径，保留内部字段名和索引/详情关联。
- 两个搜索框统一中文占位；品牌和占位均由统一映射注入模板，不散落翻译表。
  导航、弹窗、复制/关闭/搜索/筛选/空状态及辅助标签原已中文的路径保持不变。
- lock_resources 补入采集器映射“锁资源”；现有 active_sessions/active_requests/
  transactions/connections 的中文名称保留，技术采集器名仍在高级附录括号内供排障。
- 计划页内联 Session、Slow 文字改为中文；引擎提示中的“Slow 不采集”改为
  “慢 SQL 诊断不采集”；Top SQL Delta 产品说明改为“Top SQL 增量分析”。
  既有 SQL Server 独立计划分析、原生命令文本和不自动采集/执行计划的边界不变。
- 非空锁报告中发现产品解析状态 RESOLVED/UNRESOLVED/PARTIAL/NOT_APPLICABLE 仍为英文，
  仅对“解析状态”字段分别显示“已解析/未解析/部分解析/不适用”，UNKNOWN 显示未知。
  数据库原生 KEY/OBJECT/PAGE 等类型、X/U 等模式、GRANT/WAIT/CONVERT 等状态不翻译。

没有对整个 HTML、SQL、JSON、代码片段或数据库原生数据做全局字符串替换。
配置数值/来源、超时预算、安全上限、诊断规则及原生锁/对象身份全部不变。
重复严重程度“严重 · 严重”属于既有独立 UI 待办，本轮未顺带处理。

### 修改文件（完整 Windows 路径）

- `D:\DBA\DBAToolKit\dba\reporting\normalizers.py`：统一配置/术语/来源/字段特定状态映射。
- `D:\DBA\DBAToolKit\dba\reporting\presenters.py`：增加配置高级参考节及产品说明汉化，保留原 metadata/JSON。
- `D:\DBA\DBAToolKit\dba\reporting\html_renderer.py`：主元数据、表头/详情、计划/引擎提示接入统一映射。
- `D:\DBA\DBAToolKit\dba\reporting\templates\slow_report.html`：品牌/搜索文案占位替代，不改布局 CSS 或 JS。
- `D:\DBA\DBAToolKit\tests\test_slow_localization.py`：新增 44 个参数化回归用例。
- `D:\DBA\DBAToolKit\tests\test_diagnostic_config.py`：保持原始 metadata/JSON 断言，HTML 预期改为精确中文值及来源。
- `D:\DBA\DBAToolKit\tests\test_html_reports.py`：既有计划说明断言改为对应中文，原计划/安全断言保留。
- 本节和 Backlog、Progress、TODO 的必要增量交接记录。

### 独立报告与前后对照：ISOLATED_OFFLINE_TEST

最终输出（原始报告完全保留）：

- `D:\DBA\DBAToolKit\reports\slow-localization-20261120-224641-771070\Baseline.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-localization-20261120-224641-771070\Blocked.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-localization-20261120-224641-771070\validation.json`
- `D:\DBA\DBAToolKit\reports\slow-localization-20261120-224641-771070\localization_audit.json`

audit 中列出原十项实际配置的 before_value、after_label、after_value、技术术语保留清单
及剩余 ASCII 文本分类。过程版本
`D:\DBA\DBAToolKit\reports\slow-localization-20261120-224108-647113` 同样保留。

重放仅使用原 JSON，经既有 SlowReport/IncidentSummary/Presenter/Renderer，不访问凭据，
并禁止 socket 创建。两份 JSON 原始字节、report/incident 数据模型前后相等，候选身份/
顺序、影响数、SQL、事务及锁原生证据未变。ID 无重复，内部锚点与会话详情目标有效。
Baseline 原 ten 个配置名称/值全部通过中文和单位校验；未知键和 HTML 注入字符受转义。
桌面/移动/打印共用同一汉化 DOM 与原响应式/打印 CSS，没有引入第二份语言内容。
**人工浏览器视觉、移动端实际溢出测量和 PDF 渲染验收仍为 NOT_EXECUTED**，不能把结构
回归描述为新的浏览器或数据库实机验收。

### 测试与质量门禁

Windows Desktop / 项目 .venv，DBA_TOOLKIT_SYSTEM_TESTS=0，不连接真实数据库。

- 定向：`.venv/Scripts/python.exe -m pytest tests/test_slow_localization.py tests/test_html_reports.py tests/test_diagnostic_config.py tests/test_slow_html_overview.py tests/test_slow_status_concurrency.py tests/test_slow.py tests/test_sqlserver_lock_resources.py tests/test_sqlserver_cross_database_locks.py -q --tb=short --basetemp=.tmp/slow-l10n-final2-focus-temp -o cache_dir=.tmp/slow-l10n-final2-focus-cache`。
  **575 passed，7.64s，退出 0**；日志 `D:\DBA\DBAToolKit\.tmp\slow-l10n-final2-focus.log`。
- 最终全量：`.venv/Scripts/python.exe -m pytest -q --tb=short --basetemp=.tmp/slow-l10n-full-final-temp -o cache_dir=.tmp/slow-l10n-full-final-cache`。
  **2318 passed，3 skipped，119.24s，退出 0**；日志
  `D:\DBA\DBAToolKit\.tmp\slow-l10n-full-final.log`。
- Ruff `check dba tests scripts`：退出 0。
- Strict MyPy `--strict --explicit-package-bases`，dba 及既定七个验收入口：89 文件通过，退出 0。
- `dba validate`：4 资产定义 / 120 SQL 脚本（含 Registry 安全/摘要校验）通过，退出 0；无数据库访问。
- `git diff --check`：退出 0。

初轮全量发现三个真实展示回归（test_slow 的混合 WAITFOR 展示及 test_slow_status_concurrency
两个缺失状态用例）：Environment=UNKNOWN 被新映射直接返回英文。已恢复字段特定的
既有中文降级，并补充 UNKNOWN/自定义环境测试；原安全/诊断断言不删不改。初轮失败
和后续过程日志保留，以上仅最终稳定代码的结果。

### 保护与遗留

修改前记录的 887 个历史报告文件 SHA-256 全部不变，包含 §133 三份原始产物；原 Acceptance
字节前缀（含 §132 FAILED、§133 VERIFIED）完整保留。其他 Adapter/Collector/SQL/Registry、
凭据/Inventory/权限、配置 Schema、诊断规则及本轮范围外的未提交成果均保持原哈希。
main / HEAD=6c93f053a1729cfa63f0cd208b9a00bedb4c4a18 不变，暂存区为空。

必须保留的英文：数据库产品/协议名、SQL/CPU/I/O/DMV/HTML/JSON/PDF、标准计时单位 ms、
Performance Schema、原生等待/锁类型与模式状态、真实 Schema/表/索引/数据库/用户名/
主机/程序名、SQL 文本、CLI 与计划命令、必要原生字段名；不以消除所有 ASCII 为目标。
未开始真实负载或数据库复验，不提交、不推送。等待人工审阅新 HTML，P5 保持 IN_PROGRESS。


## 135. Slow Windows 桌面报告与 SQL Server 客户端 TCP 源端口 — 2026-11-21

沿用 `V091-P5-WORKBENCH-001`，以用户批准的 main / HEAD
`6c93f053a1729cfa63f0cd208b9a00bedb4c4a18` 未提交工作区为基线。
Baseline §133 与本地化 §134 的历史记录和原始产物完整保留。

### 实现

- 会话筛选按已观测的阻塞边、根节点和当前请求证据判定。直接、下游及中间等待者进入「被阻塞」。
  不完整样本保留已确认关系，缺少分类依据的会话仅在「全部会话」出现。
- 事务区域标题改为「未结束事务」。事务行、长事务阈值与 Finding 均沿用原有规则。
  顶部相同的状态和严重程度标签合并，异值保留。归档重放仍能校验历史生成的双标签。
- 已审查的 `connections` 增加 `c.client_tcp_port`、`c.parent_connection_id` 及同次连接采样的会话登录时间，
  `active_requests` 增加 `r.connection_id`。请求按连接 ID 并校对会话 ID，MARS 按父连接 ID 读取唯一物理连接。
  会话按 session_id 汇集，并在存在两次登录时间时校对身份。多条逻辑连接共享同一物理连接时合并，
  多个物理连接、缺失父连接或截断样本不能提供唯一会话源端口。JSON 保留端口、状态、物理连接 ID 与原始连接行。
- TCP NULL、非 TCP、缺失、歧义、未采集、失败、超时和权限不足均显式显示。已有只读 DMV 权限覆盖新增字段。
  版本路由覆盖项目声明的 2008 R2、2012、2014、2016、2017、2019、2022。旧版结论来自微软文档和离线路由测试。
  [2008 R2 连接 DMV](https://learn.microsoft.com/en-us/previous-versions/sql/sql-server-2008-r2/ms181509(v=sql.105))
  [2022 连接 DMV](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-connections-transact-sql?view=sql-server-ver16)
  [请求 DMV](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-requests-transact-sql?view=sql-server-ver16)

### ISOLATED_OFFLINE_TEST

- 最终定向 **580 passed**，全量 **2346 passed，3 skipped**。Windows 项目 .venv，系统数据库测试禁用。
  初轮隔离定向中 Windows PowerShell 脚本启动被拒，宿主机定向通过。初轮全量的 Portable Update
  测试失败项在较短临时路径复测两项通过，最终全量使用短临时路径通过。
- Ruff 通过，Strict MyPy 89 个源文件通过。Registry 校验并授权 120 个受审查脚本，
  `dba validate` 校验 4 个资产和 120 个脚本，均通过。`git diff --check` 通过。
- Baseline 的空闲筛选保持一致。Blocked 重放为 51 → blocking、55 → blocked、56 → idle，
  表头「严重」仅出现一次。Windows Chrome 的桌面视口为 1424 × 905，
  两份报告的五种筛选、搜索、抽屉和 TOP 3 通过。锚点与 SQL 复制内容通过离线比对。
  两份重放 JSON 与历史源 JSON 字节一致，历史源端口字段显示未采集。
- 回归覆盖 active、UNKNOWN、多个阻塞者、环形与不完整图，以及端口 NULL、非 TCP、缺连接、MARS、
  多连接歧义、精确请求归属、会话 ID 复用、失败/超时/截断和旧版路由。长事务阈值边界及状态同值/异值通过。

离线报告和证据

- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\Baseline.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\Baseline.replayed.json`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\Blocked.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\Blocked.replayed.json`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\replay_evidence.json`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\desktop_browser_evidence.json`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\quality_gates.json`

### WINDOWS_LOCAL_REAL_E2E

使用获准的 Windows 11 宿主机、Windows PowerShell Desktop 5.1.26100.9818 与
`D:\DBA\DBAToolKit\.venv\Scripts\python.exe`。连接前核验唯一资产 sqlserver2022，
test / 127.0.0.1:1433 / master，现有 Credential Session 为 UNLOCKED。
正式 CredentialResolver 解析到已授权的只读监控账号，SQL Server 版本 16.0.4305.5，
Preflight 账号结论 NON_PRIVILEGED。建立一个普通空闲探针连接，用第二条只读 Slow 连接采样一次。
采集为 COMPLETE / BEST_EFFORT，五个采集模块均成功且未截断。

按探针 PID 28528 核对空闲 Session 55 与物理 connection_id
`A7006114-AFCF-4518-9FF0-94584B782503`。DMV TCP 源端口、同会话 JSON 及 HTML 抽屉均为
**49804**，DMV 观测客户端地址为 172.17.0.1。Windows 的 Get-NetTCPConnection
在采集前后均观测同一进程的 127.0.0.1:14535 → 127.0.0.1:1433。两端观测存在差异，
缺少可靠的独立端口对应证据，TCP 源端口端到端核对记录为 **NOT_VERIFIED**。
活动请求、根阻塞、被阻塞及 MARS 的本轮实机端口核验，以及 2008 R2 至 2019 的实机核验均为 NOT_EXECUTED。
本轮未运行负载或 Scenario A/B/C/D。

实机报告和证据

- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\sqlserver2022-afc613e5\tcp_verification.json`（连接前门禁）
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\sqlserver2022-fd5b6376\Slow.html`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\sqlserver2022-fd5b6376\Slow.json`
- `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\sqlserver2022-fd5b6376\tcp_verification.json`（独立端口比较）

### 保护与交接

修改前的 901 个历史报告文件按 SHA-256 核对。原 Acceptance 字节为本文件的完整前缀，
其余本轮范围外的既有工作区文件按原始哈希核对。主分支、HEAD 和空暂存区保持原状。
保全核对记录为 `D:\DBA\DBAToolKit\reports\slow-desktop-20261121-4e677ccf\workspace_preservation.json`。
等待人工审阅桌面报告及端口证据。本轮无 Git 提交或推送。


## 136. 复制摘要状态去重与 Docker Desktop TCP 转发链调查 — 2026-11-21

沿用 `V091-P5-WORKBENCH-001`，以 main / HEAD
`6c93f053a1729cfa63f0cd208b9a00bedb4c4a18` 的现有工作区为基线。

### ISOLATED_OFFLINE_TEST — 复制摘要

- Slow 顶部与复制摘要共用同一组规范化、去重后的状态标签。顶部继续使用「 · 」，摘要使用「 / 」。
  Blocked 的 `状态：严重 / 严重` 改为 `状态：严重`。HEALTHY/INFO 为
  `未发现当前活动异常 / 提示`，WARNING/CRITICAL 为 `警告 / 严重`，
  UNKNOWN/INFO 为 `未知 / 提示`。其余摘要字段、复制事件及 JSON 原始字节保留。
- Windows Chrome 157.0.8103.79 对 Baseline、Blocked 和 WARNING、UNKNOWN 两个合成样本
  分别执行修改前后真实鼠标按下与释放，并读回浏览器 Clipboard API 的完整文本。
  八次各 12 行精确相等，按 Windows 原生 CRLF 验证。首轮读取确认了 CRLF，测试期望随之修正。
  Baseline 新 HTML 与上一轮重放一致，Blocked 新 HTML 的唯一差异为复制状态去重。
- 定向 pytest **403 passed**，Ruff 通过，Strict MyPy 89 个文件通过，`git diff --check` 通过。
  定向套件保留 TCP、NULL、非 TCP、MARS、多连接歧义和精确请求关联断言。
  本轮全量 pytest 为 NOT_EXECUTED。产品改动限于渲染器，采集 SQL 和连接关联的哈希保持一致。

离线产物

- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\Baseline.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\Baseline.replayed.json`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\Blocked.replayed.html`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\Blocked.replayed.json`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\clipboard_evidence.json`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\quality_gates.json`

### WINDOWS_LOCAL_REAL_E2E — 一次受控连接的转发链

- 复核 §135 的同次原始记录。Windows PID 28528 的源端口为 14535。SQL Server 2022
  Session 55、物理 ID `A7006114-AFCF-4518-9FF0-94584B782503` 和对应登录时间
  共同关联到 DMV `172.17.0.1:49804`，与同会话的 Slow JSON 和 HTML 抽屉一致。
  §135 原探针没有容器 TCP 套接字和反向接收端证据，原 `NOT_VERIFIED` 保留。
- 使用 Windows PowerShell Desktop 5.1.26100.9818 只读检查本机 Docker Desktop
  `desktop-linux`。Engine 29.9.2，容器 `/sqlserver2022` 使用 bridge，
  容器 IP `172.17.0.3`、网关 `172.17.0.1`。Docker 发布 1433 至容器 1433，
  Windows 监听者为 `com.docker.backend.exe`，PID 26576。
- 在唯一核验的 test 资产 `sqlserver2022`（127.0.0.1:1433 / master）上，从 Windows
  宿主机使用项目 .venv、现有 Credential Session 和正式 CredentialResolver 建立一条正常只读连接。
  Preflight 为 NON_PRIVILEGED，实测 SQL Server `16.0.4305.5`。该探针的受审查
  Lab Registry SELECT 只返回 `@@SPID` 所属请求，并以请求 connection_id 匹配物理连接。
  探针进程仅有一条到目标的 TCP 套接字，查询结果从同一 ODBC 连接返回。
- Windows 探针 PID 34404 的 `127.0.0.1:14669 → 127.0.0.1:1433` 有精确反向元组，
  由监听进程 PID 26576 接收。容器 `/proc/net/tcp` 与 `/proc/net/tcp6` 过滤结果
  独立观测到 `172.17.0.1:39400 → 172.17.0.3:1433`（inode 171136）。
  DMV 返回同一双端元组、Session 55 和匹配的 Request / Connection ID
  `562529F7-C998-4804-B63C-CBCACA15F24B`，并保留 connect_time 与登录时间。
  三个探针套接字只在该连接打开时处于 ESTABLISHED，正常断开后均消失。
- 同次活体证据的首轮判定把适配器返回的 ISO 时间文本当作 datetime，出现 TypeError。
  保留原始结果，对原始证据做离线时间解析和精确核对。全程只有一次受控探针连接。
  **新探针的两段转发链与 SQL Server 侧源端口为 VERIFIED**。Windows 应用 TCP 由 Docker
  后端接收，SQL Server 观察到容器侧的 TCP 对端。证据能够确认此处的代理转发和端口变化，
  无法指定 VM 内的转发进程或某条 NAT 规则。生产采集仍报告 SQL Server DMV 的实际对端。
  [Docker Desktop 网络文档](https://docs.docker.com/desktop/features/networking/)
  [SQL Server 连接 DMV](https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-connections-transact-sql?view=sql-server-ver16)

本轮无负载、系统网络设置变更或数据库写操作。完整 Baseline 的实机重跑以及 Scenario A/B/C/D 均为 NOT_EXECUTED。

调查产物

- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\docker_network.json`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\tcp_path_probe.raw.json`
- `D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\tcp_path_reconciliation.json`

### 保全与交接

修改前 912 个历史报告文件按 SHA-256 核对。§133、§134、§135 与以前的 Acceptance 内容
完整保留在字节前缀中。本轮范围外的未提交和未跟踪内容保持原哈希，HEAD 和空暂存区保持原状。
`D:\DBA\DBAToolKit\reports\slow-summary-20261121-7a4f09e2\workspace_preservation.json`。
等待人工审阅复制摘要及新探针证据。无提交或推送。


## 137. §136 人工审阅与 §75 C 混合场景实机门禁 — 2026-11-21

- 用户已认可 §136 的复制摘要去重与新 TCP 探针链路。§135 历史探针维持 NOT_VERIFIED。沿用 V091-P5-WORKBENCH-001。
- 复核 §67、§68、§75 C 和现有 Backlog，长业务 SQL 与正常 WAITFOR 同次实机验收仍有缺口。该场景对应脚本 Scenario B，两个 SPID 必须来自本次真实会话。
- Windows 11（10.0.26200.0），原生 Windows PowerShell Desktop 5.1.26100.9818，项目工作目录及 .venv 入口已由原脚本核验。使用单一指定 Inventory 资产 sqlserver2022。正式 PreflightOnly 在凭据会话门禁停止，状态 LOCKED，脚本未进入 test-connection。SQL Server 版本和监控账号未在本轮连接验证。
- WINDOWS_LOCAL_REAL_E2E 为 NOT_EXECUTED。两条测试请求、正式采集、JSON/HTML/CLI 同次性及清理核对均未执行。本轮无测试会话启动。等待用户在本机解锁现有 Credential Session，再以原入口核验 READY。
- ISOLATED_OFFLINE_TEST：定向 pytest 212 项通过，Ruff、Strict MyPy（89 文件）与 git diff --check 通过。全量 pytest 未重跑。无产品代码、验收脚本或生产 SQL 修改。
- 新增门禁与保全证据 D:\DBA\DBAToolKit\reports\p5-mixed-waitfor-20261121-137\checkpoint.json。历史报告、§133 至 §136 和未涉及的未提交成果均保留。无提交或推送。


## 138. §75 C 长业务 SELECT 与正常 WAITFOR 的一次实机观察 — 2026-11-21

- WINDOWS_LOCAL_REAL_E2E。原 PreflightOnly 在 Windows 11、原生 PowerShell Desktop 5.1.26100.9818 和项目 .venv 返回 READY。资产 sqlserver2022，127.0.0.1:1433 / master，SQL Server 16.0.4305.5，正式监控账号 dba_monitor。测试驱动使用独立实验室身份，从 AdventureWorks2022 执行一次原 Q4_CUSTOMER_AGG SELECT 和一次 25 秒 WAITFOR。Q4 保留 TOP (300) 和 MAXDOP 1，查询超时 30 秒，完成时未触及超时。有效慢 SQL 阈值为 10 秒。
- 只读观察发现两条请求同时出现。Q4 会话 56 / 请求 0 按本次 connection_id 关联，客户端执行及取结果约 891 ms，返回 300 行。最长 DMV 样本 657 ms，当前语句 888 字符且未截断，CPU 129 ms、逻辑读 4136、物理读 3888，均为该请求的原生累计计数。同一瞬时样本为 PAGEIOLATCH_SH，blocking_session_id=-5，保留原值，未观测到正编号上游事务阻塞者。
- WAITFOR 会话 57 / 请求 0 自然完成，约 25000 ms。观察时 command 与 wait_type 均为 WAITFOR，blocking_session_id=0，完整语句已取回；该会话的打开事务数为 0，事务 DMV 无匹配行，当前请求样本无指向该会话的阻塞边。
- 混合验收结果 NOT_OBSERVED。Q4 未超过阈值，正式 Scenario B、Findings、Incident、TOP 榜、筛选、详情和同次 JSON/HTML/CLI 一致性仍为 NOT_EXECUTED。运行仅一次，无加压、重采或 DDL/DML/KILL。未观测到可以定位的产品缺陷。
- 两条测试会话结束前复核了 SPID、登录时间、物理 connection_id、PID、应用名和零未完成事务；关闭后复查相同身份的会话、请求、连接与事务，均无遗留。原观察含请求 ID、语句和采样时间。
- 证据 D:\DBA\DBAToolKit\reports\p5-mixed-waitfor-20261121-137\resume_observation.json。§137 的 212 项离线回归独立于本次实机观察。产品及正式验收脚本未变，历史文件 SHA-256 和 Acceptance 原字节前缀保持。无提交或推送，等待人工审核。


## 139. §75 C / Scenario B 业务 SELECT 候选审阅 — 2026-11-21

- 沿用 V091-P5-WORKBENCH-001。§67、§68、§75 C、§138 和最新 Backlog 表明正式混合验收仍缺。原脚本参数为 Scenario B、WorkloadSessionId、WaitforSessionId，现有业务采样条件要求 elapsed_ms > 10000。
- ISOLATED_OFFLINE_TEST。复核现有 Q2/Q3/Q4、§123 同次历史归档以及 §138 观察。§123 的 81 请求快照中，Q2 的 8 条、Q3 的 11 条、Q4 的 62 条请求的最大 DMV elapsed_ms 分别为 253、486、1997。各组最大累计 CPU 分别为 53、69、302 ms，最大累计逻辑读分别为 1898、2476、5865 页。这些是请求样本最大值，属于高并发旧证据。§138 单次 Q4 客户端实测 891 ms，最长 DMV 样本 657 ms，原结论 NOT_OBSERVED 保留。现有 Q2 输入 TOP 2500、Q3 自连接样本 TOP 600，Q4 TOP 300 输出；三条均为 MAXDOP 1。
- 其他旧记录中的日期限定 TOP 5000 业务联接没有足以支持单条请求跨阈值的时长证据。曾接受的混合阻塞模拟器涉及夹具写入或不同场景，现有记录不足以确认可独立复用一条符合本轮限制的业务 SELECT。
- 候选方案优先复用用户已审阅、在相同实验室已有单次 15 至 20 秒记录的只读业务报表查询。备选为另行审阅日期和明细输入均有界的订单汇总，保持单条 SELECT、MAXDOP 1、30 秒驱动查询超时及一条 25 秒独立 WAITFOR。先审查输入行上限、估计读页、排序/哈希内存和溢写，再决定能否使用现有预算。备选 CPU、I/O、内存和耗时当前无法可靠定量，需确认后才拟定具体 SQL。
- WINDOWS_LOCAL_REAL_E2E 为 NOT_EXECUTED。无符合入口条件的候选；本轮未连接数据库、启动负载或运行 Preflight/正式 Scenario B。未产生新的 SQL/WAITFOR 实时结果、Findings、Incident、TOP 或同次 JSON/HTML/CLI，清理不适用。产品代码、正式验收脚本和 SQL 保留。等待人工确认，未提交或推送。
- 候选证据 D:\DBA\DBAToolKit\reports\p5-scenario-b-candidate-review-20261121-139\candidate_review.json。


## 140. §75 C 有界业务 SQL 设计审阅 — 2026-11-21

- 依用户授权采用 §139 方案 2，沿用 V091-P5-WORKBENCH-001。§138 保留 NOT_OBSERVED，§139 保留 NOT_EXECUTED。
- Q2 取 2500 明细后做四表聚合，Q3 自连接 600 明细样本，Q4 聚合后返回至多 300 行。§123 保存了请求快照，当前归档中未找到可归属三条语句的 Showplan XML。既有 Memory Grant 记录中类似有序 TOP 5000 估算读取 121317 行，表明逻辑输出上限和物理访问上限须分别核对。固定单订单键的历史估算曾出现聚集索引 Seek 和 Sort，不能归给本候选。
- WINDOWS_LOCAL_REAL_E2E 仅覆盖目录元数据。Windows PowerShell Desktop 和项目 .venv 运行原 PreflightOnly 得到 READY。通过现有 dba_monitor、CredentialResolver 与只读 SQLServerAdapter Registry 路径验证 sqlserver2022 / 16.0.4305.5，取得 9 条索引列与 16 条统计目录记录，均未截断。AdventureWorks2022 的 SalesOrderHeader 约 31465 行，聚集主键为 SalesOrderID，无前导 OrderDate 索引。SalesOrderDetail 约 121317 行，聚集主键为 SalesOrderID、SalesOrderDetailID，另有以 ProductID 开头的非聚集索引。
- 候选按半开日期区间 2013-07-01 至 2014-07-01 与订单号分片 60000 至 62499 对账。先逐订单聚合匹配明细，再按月与区域计算含明细订单数、行销售额和件数。最多 2500 个订单键及输出组；匹配明细数量和物理访问未实测。使用原生键连接和 MAXDOP 1，无强制扫描、连接键转换或强制 Hash Join。
- 精确估算计划 NOT_EXECUTED。库可写，自动统计创建和更新均开启。统计对象名称可见，但两表统计的 last_updated 和 modification_counter 未返回，无法核实新编译的统计写入边界。本轮未提交候选编译。静态分析预期聚集键范围访问可能配合 Nested Loops 或 Merge Join，也需考虑扫描和 Hash Match。两级聚合及最终排序有内存授予和 tempdb 溢写风险。缺少本候选的实际优化器估算和内存证据，当前没有安全可执行的 Scenario B 候选。
- 候选完整文本 D:\DBA\DBAToolKit\reports\p5-scenario-b-design-20261121-140\order_month_territory.sql。
- 元数据与审阅证据 D:\DBA\DBAToolKit\reports\p5-scenario-b-design-20261121-140\metadata.json 和 D:\DBA\DBAToolKit\reports\p5-scenario-b-design-20261121-140\design_review.json。
- 候选 SELECT、WAITFOR 与 Scenario B 均未执行。产品、索引、数据库配置、统计及数据未改。离线只读 SQL 检查和 git diff --check 通过。历史报告 SHA-256、原 Acceptance 字节前缀和其他现有成果保留。无提交或推送。


## 141. SQL Server 2022 独立正常 WAITFOR 实机验收 — 2026-11-21

- 用户认可 §140 的 SQL 设计审阅。月度订单汇总草案已退出 Scenario B 候选，原 SQL 保留。§138 NOT_OBSERVED、§139 NOT_EXECUTED 和 §140 原证据与状态保留。复核 §67、§68 与现有报告，未找到满足本轮条件的独立 WAITFOR 正式实机证据。
- WINDOWS_LOCAL_REAL_E2E，独立 WAITFOR 子场景 VERIFIED。Windows 11 build 26200、原生 Windows PowerShell Desktop 5.1.26100.9818 和项目 .venv。原 PreflightOnly 返回 READY，正式 CredentialResolver 使用 sqlserver2022 / 127.0.0.1:1433 / master、SQL Server 16.0.4305.5 和既有 dba_monitor。独立实验室测试驱动沿用既有 ODBC 连接路径，仅在 AdventureWorks2022 自提交执行一次 WAITFOR DELAY '00:00:25';，查询超时 30 秒。
- 当前生效慢 SQL 阈值 10 秒。只读 DMV 观察 10120 ms 后触发一次正常 dba diagnose sqlserver2022 slow，正式同次 JSON/HTML 采样 10753 ms，进程退出码 0。会话 57 / 请求 0，connection_id 9A99DAB3-174F-4DCA-BC49-BCE09E504AD1，请求开始与会话登录时间均按原生身份核对。请求为 suspended，command 和 wait_type 均为 WAITFOR，当前语句完整。CPU、逻辑读、物理读与写入均为零，来自请求的原生累计值。
- 来源为独立实验室登录 sa、主机 ZAKKY、DBAToolkit-P5-Mixed-28412、ODBC、172.17.0.1:52428。端口为 SQL Server DMV 对端值，正式报告按 connection_id 对应。blocking_session_id=0，无下游阻塞边，会话打开事务数 0，事务 DMV 无匹配行。等待自然完成实测 25000 ms。结束后复核登录时间、原连接、客户端进程和事务计数，关闭后无原身份会话、请求、连接或事务。未使用 KILL。
- 正式快照完整，当前请求为 ACTIVE_WAIT，Findings 为空，Incident 为 HEALTHY / INFO、primary_problem=UNKNOWN、observed_now=NOT_DETECTED。HTML 显示「未发现当前活动异常」，与 JSON 的请求数量、阻塞、事务、SQL 与来源一致。Windows Chrome 在临时副本触发实际会话详情抽屉及请求跳转，定位同条 WAITFOR。13 项一致性检查通过，未发现本子场景产品缺陷。
- 证据目录 D:\DBA\DBAToolKit\reports\p5-standalone-waitfor-20261121-141，其中 preflight.txt、native_observation.json、Waitfor.json、Waitfor.html、verification.json 和 workspace_preservation.json 分别保留门禁、原生观测、正式报告、核对和保护证据。正式报告原件保留。完整 §75 C / Scenario B 维持 E2E_PENDING；Backlog 中 P5 仍为 IN_PROGRESS。产品代码未改，无其他负载或全量测试，无提交或推送，等待人工验收。

- 历史会话人工认可补录：用户在本轮明确确认，上一轮已认可本节独立正常 WAITFOR 子场景。经核对原 verification.json 和 Waitfor.json，认可仅对应 sqlserver2022 的会话 57 / 请求 0、同一物理连接及 10753 ms WAITFOR 采样。独立正常 WAITFOR 保持 VERIFIED，完整 §75 C / Scenario B 保持 E2E_PENDING，P5 保持 IN_PROGRESS。本条仅补录历史认可，未重新执行实机测试或重新进行独立人工验收。

## 142. BUG-P5-MYSQL-CLI-DURATION-001 — MySQL Slow CLI 候选时长 — 2026-11-21

- 父任务与恢复任务均为 `V091-P5-WORKBENCH-001`。历史证据见 §121、`reports/p5-four-engine-slow-archive-parity-20261121.md` 与 `reports/config003-threshold-20261118-201609-387969/mysql84/slow_above_3s_and_concurrency_one.{json,html,cli.txt}`。MySQL 8.4.11 的 Connection ID 18 / THREAD_ID 59 的当前请求为 4885 ms，候选为 4.9 秒。原最终 CLI 缺时长，历史 Incident 为 DEGRADED / WARNING / LONG_RUNNING_SQL，证据 PARTIAL。四库历史归档复核及其结论保留，原件哈希复核一致。
- 根因：`render_emergency_triage` 的 MySQL 分支只输出连接、线程及 InnoDB 事务身份，旧时长格式只在另一分支。将身份和共用的 `运行秒数` 拼接到同一候选行，保留已知 0，None 或缺字段显示 N/A。未改采集、分析、阈值、结论、候选顺序、JSON/HTML 契约或超时设置；不按当前时间重算历史时长。
- `ISOLATED_OFFLINE_TEST`：最小脱敏回归在旧实现复现漏显，新版本覆盖 4.9、0、None、缺字段、多候选绑定与顺序、PARTIAL/UNKNOWN/NOT_ESTABLISHED 和输入保持，以及 SQL Server、Oracle、PostgreSQL 的既有候选行。定向 9 个文件共 358 项通过。首次使用沙箱默认临时目录时，既有文件名冲突用例的相对路径 touch 失败；改用工作区内独立 pytest basetemp 后同一组选项全部通过。未跑全量。
- `ISOLATED_OFFLINE_TEST`：同一归档内容分别由旧 Presenter 和当前 Presenter 只读渲染。MySQL 仅追加 “运行秒数：4.9”，SQL Server、Oracle、PostgreSQL 的完整摘要逐字相同。Ruff 全仓、Strict MyPy 89 个文件、示例 Inventory/Registry validate（4 个实例、120 个脚本、0 警告）、`git diff --check` 通过。
- `WINDOWS_LOCAL_REAL_E2E`：NOT_EXECUTED。MySQL 等待事件与精确语句事件身份缺口仍在，历史归档保持 PARTIAL。缺陷 CODE_COMPLETE，待人工验收；完整 Scenario B 保持 E2E_PENDING，P5 保持 IN_PROGRESS。

- 人工认可补录：用户确认 `BUG-P5-MYSQL-CLI-DURATION-001` 的 CLI 修复，认可范围为 `ISOLATED_OFFLINE_TEST / VERIFIED`，依据本节定向回归与归档离线重放。历史 MySQL 8.4.11 归档仍为 PARTIAL，等待事件与精确语句事件身份缺口保留。新的数据库实机 E2E 保持 NOT_EXECUTED。恢复父任务 `V091-P5-WORKBENCH-001`，状态仍为 IN_PROGRESS。

## 143. BUG-P5-SQLSERVER-HTML-SQL-TEXT-REASON-001 — SQL Server Slow HTML 当前语句不可用原因 — 2026-11-21

- 父任务与恢复任务均为 `V091-P5-WORKBENCH-001`。SQL Registry 的 `active_requests.sql` 已分别返回来源文本不可用、原生起止偏移不可用或无效以及采样偏移位置没有文本的原因字符串。旧 Presenter 先匹配子串 “offset”，将有效偏移位置无文本及某些未知原因误显示为偏移无效。现仅在 SQL Server 当前请求卡对三个既有字符串做精确映射，其他原因保留中性降级。
- `ISOLATED_OFFLINE_TEST`：新增 5 个双请求参数场景，覆盖有效偏移处无文本、DMV 文本不可用、-1/-1 无效偏移、含 offsets 的未知原因和未知代码。修复前 3 项按预期失败，修复后全部通过。核对两条请求的身份、原始 JSON 原因、正文和复制属性，当前语句缺失时无批次或相邻请求文本回填。既有截断和四库呈现回归纳入定向测试。定向 pytest 550 通过、1 未选入。
- `ISOLATED_OFFLINE_TEST`：归档 JSON 在内存中分别使用修复前和修复后 Presenter 渲染。SQL Server §123 与 §121 的 Oracle、PostgreSQL、MySQL 正常样本，修复前后 HTML 逐字相同。§123 的 81 张 SQL 卡按会话与请求核对归档 JSON、HTML 正文和复制属性。Ruff、Strict MyPy（89 个文件）、示例 Inventory/Registry（4 实例、120 脚本、0 警告）、`git diff --check` 通过。
- PowerShell Desktop 原回放入口在脚本运行前被 AuthorizationManager 拒绝，记为 `NOT_EXECUTED`。未绕过执行策略，Python 比较和回放结果独立记录。历史报告、采集 SQL、JSON 契约、诊断结论及其他工作区修改保留。
- `WINDOWS_LOCAL_REAL_E2E`：`NOT_EXECUTED`。普通原生偏移的既有实机认可范围不变，UTF-16 / 32 KiB 仍待实机，完整 Scenario B 保持 E2E_PENDING。缺陷 CODE_COMPLETE，等待人工验收。P5 保持 IN_PROGRESS。

- 人工认可补录：用户认可本节 HTML 文案修复，验收限定为 `ISOLATED_OFFLINE_TEST / VERIFIED`。本条认可未扩大为新实机 E2E，恢复 P5 父任务。

## 144. V091-P5-WORKBENCH-001 — SQL Server UTF-16 与 32 KiB 文本边界实机验收 — 2026-11-21

- `WINDOWS_LOCAL_REAL_E2E`。经 Windows 宿主机 CIM 核实原生 PowerShell Desktop 5.1.26100.9818、Windows build 26200、项目目录与项目 .venv。官方 `-PreflightOnly` 对唯一已启用 environment=test 的 sqlserver2022（127.0.0.1:1433 / master）返回 READY，实际构建 16.0.4305.5，Credential Session UNLOCKED，现有监控账号 NON_PRIVILEGED，原生观察前查到 VIEW SERVER PERFORMANCE STATE。受控负载账号沿用原实验室独立连接；单会话串行，无业务表、DDL/DML、授权变更、实例调整或 KILL。每次 WAITFOR 12 秒，负载 ODBC 查询超时 20 秒。
- 五组正式采样均有可追溯的同次 JSON、HTML 和实际 CLI stdout。按 Session ID、Request ID、Connection ID、start_time、SQL handle 与原生偏移绑定。实际提交原文及 SHA-256 与 sys.dm_exec_sql_text 的原始 UTF-16LE 字节逐组相符，独立 DATALENGTH 一致。下表字节数来自实机产物。

| 场景 | 起始偏移 | 结束偏移 | 原生批次字节 | 原生当前语句字节 | Toolkit 当前语句字节 | 截断 | 结果 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 非零起始与批次末尾 | 32 | -1 | 80 | 48 | 48 | 否 | PASS |
| 前后独立 SELECT，含中文与补充字符 | 32 | 102 | 132 | 72 | 72 | 否 | PASS |
| 恰好 32 KiB | 0 | -1 | 32768 | 32768 | 32768 | 否 | PASS |
| 超出 2 字节 | 0 | -1 | 32770 | 32770 | 32768 | 是 | PASS |
| 代理对跨界 | 0 | -1 | 32808 | 32808 | 32766 | 是 | PASS |

- 多语句样本的原生范围包含终止分号及 CRLF，不包含前后两个 SELECT。按原始 HTML 字节读取，正文与复制属性逐字匹配该同次 JSON。代理对跨越 32768 边界时输出停在 32766，无半个代理对或替换字符。五份 CLI 与各自正式命令和 HTML 路径对应，进程均退出 0，CLI 按摘要契约核对资产/版本。凭据别名保持脱敏。未发现产品缺陷。
- 初步试跑使用字符串日期参数，观察和清理查询遭遇 SQLSTATE 22007 / 241。后续只读复核确认精确会话身份已消失。另有样本因观察器隐式 datetime 精度比较错过窗口，独立复现：两条漏采身份的隐式比较不同、显式转换到 SQL Server datetime 后相同。修正验收脚本参数后只补采未取得报告的样本。恰好边界的初次清理看到一条会话、请求/连接/事务均零；负载进程退出后按原绑定身份复核四项均零。多语句初步判断未接受原生尾部 CRLF；原报告保留，独立按实际原生范围复核通过。五组正式报告各采一次，其余试跑没有正式报告。所有十个负载身份最终确认无会话、请求、连接或事务残留，未使用强制清理。
- 可追溯汇总：`reports/p5-sqlserver-utf16-boundary-20261121-88c16903/acceptance-review.json` 与 `byte-comparison.csv`。每组目录保存提交 SQL、原生批次 UTF-16LE、DATALENGTH 和偏移、CLI stdout、正式报告与清理；汇总含逐文件 SHA-256。原运行目录为 `reports/p5-sqlserver-utf16-boundary-20261121-d4b6506a`、`reports/p5-sqlserver-utf16-boundary-20261121-e0f15f50`、`reports/p5-sqlserver-utf16-boundary-20261121-6ec43a94`、`reports/p5-sqlserver-utf16-boundary-20261121-88c16903`。初始状态与补充复核分别留档，原件未改写。
- 本轮未改产品代码，未重复旧高并发和普通文本验收。建议人工关闭本构建的 SQL 文本边界子场景。完整 §75 C / Scenario B 仍 E2E_PENDING，P5 仍 IN_PROGRESS；等待人工验收。

## 145. V091-P5-WORKBENCH-001 — SQL Server 有界文本采集方法纠正与实机复验 — 2026-11-21

- §144 的独立观察器曾把完整超长 DMV 批次作为辅助取证返回并落盘。该方法超出用户现行约束，不再作为后续验收模板。保留历史原件。§144 中普通偏移和前后独立语句等未依赖超限返回的证据范围保留。三个长文本边界采用本节有界复验作为验收依据。
- 执行前审查原有 SQL Server Registry 查询。Slow 和其阻塞证据共用 active_requests，分别以 SQL Server 查询投影的 SUBSTRING 限制批次和当前语句至 32768 字节，跨界高位代理码元时退至 32766。Active SQL 查询的最终投影保持 LEFT(..., 2000)。没有修改 Registry SQL、采集字段、客户端产品代码或上限。
- `WINDOWS_LOCAL_REAL_E2E`：Windows PowerShell Desktop 与项目 .venv，唯一 sqlserver2022 测试资产 PreflightOnly READY，实际构建 16.0.4305.5，确认现有 VIEW SERVER PERFORMANCE STATE。负载用独立账号串行运行三个 12 秒 WAITFOR，驱动超时 20 秒。独立 DMV 观察只返回身份、偏移、DATALENGTH 等标量。本地生成的完整夹具仅作负载输入，保存 UTF-16LE 长度和 SHA-256。新证据没有完整超长查询返回或原始批次文件。
- 32768 → 32768（未截断）、32770 → 32768（已截断）、32808 → 32766（代理对跨界，已截断）三组均 PASS。三组原生起止偏移为 0/-1。原有 Registry 的批次和语句返回字段实测均与有界夹具前缀相同，长度上限在生成报告前已成立。分别核对了两个字段的截断标记、有效 UTF-16、同次 JSON/HTML 正文与复制属性、CLI stdout 和凭据别名脱敏。Active SQL 对同一请求身份的返回文本按 Python Unicode 码点计数为 1999、1999、2000，均带截断标记，和查询中的既定 2000 字符上限相符。
- 本轮每次真实 active_requests 采到 1 个活动会话。多个活动会话同帧验证保持 `INCONCLUSIVE`，未增加并发。静态核对确认生产 SQL 的限长按请求行生效。三行夹具用 SQLite 移植同一批次/语句字节表达式，16、32766、16 字节，仅长行截断；这是 `ISOLATED_OFFLINE_TEST`。现有 SQL Server 文本偏移及代理对定向 13 项通过。
- 三组测试连接自然退出，原身份复查会话、请求、连接及事务残留均为零。无业务表读写、数据库配置或权限修改，也无 KILL。证据 `reports/p5-sqlserver-bounded-text-20261121-e26dc9ae/summary.json` 与 `verification.json`，各场景目录有 DMV 标量、Registry 返回长度和摘要、同次三件套及清理。P5 保持 IN_PROGRESS，完整 Scenario B 保持 E2E_PENDING。

## 146. V091-P5-SQL-TEXT-LIMIT-001 — 四库全局 SQL 文本限长 — 2026-11-22

- 新增可选 Settings `diagnostics.max_sql_text_chars`，仅接受整数 1..16384。缺省沿用各来源原行为。Inventory 与四库引擎配置段均拒绝该字段。已配置时记录 `SETTINGS_GLOBAL`；Registry 授权后按驱动的既有参数通道绑定，按字段取更严格的源上限。
- 静态审计确认正式 Registry 的 SQL 文本投影在数据库侧已限长。SQL Server Slow/Blocking 的当前语句及批次各自为 32768 字节，最近批处理和 Plan SQL 文本原有 16384 字符，Active SQL 原有 2000 字符。配置启用时 SQL Server 按保守的 UTF-16 字节预算裁切，边界高位代理码元回退，不拼接当前语句与批次。
- PostgreSQL 的活动、长查询和事务路径原有 16384 字符。MySQL 的活动、会话和事务查询（含 legacy、basic、no-waits 路径）同为 16384；最近语句历史保留原 SQL 1001 字符和脱敏 1000 字符契约，配置可进一步收紧两处。Oracle 的当前、长查询和上一条语句使用 `V$SQL.SQL_TEXT`，上限仍为 1000，并在配置启用时按完整 Unicode 码点截取。
- 未发现正式 Registry 先无界返回全文再由 Python 截断的路径。§144 旧验收观察器与正式产品路径范围不同，其限制见 §145。保持原有 SQL 身份、未知值和截断指示。未改计划 XML、诊断超时、权限和行数上限。
- `ISOLATED_OFFLINE_TEST` 定向 pytest 952 项通过（`.tmp/tf-dd98ae8d.log`）。覆盖四库配置及绑定、旧版本与降级查询、SQL Server 原生偏移表达式的 SQLite 离线移植、中文和代理对、NULL/空值和截断、MySQL 截断后的脱敏与请求身份，以及 JSON/HTML/CLI 输出回归。SQLite 与 Fake Driver 证据仅用于离线验证。
- `ISOLATED_OFFLINE_TEST` 全仓离线复跑 2396 项通过、23 项失败、2 项跳过、2 项排除（`.tmp/st-378b4e8b.log`）。失败全部发生在 Windows 凭据库测试，测试临时目录 DACL 有两个额外条目且未受保护，现有保护拒绝该路径。凭据实现与测试无改动。排除实机 system 用例与历史上被 AuthorizationManager 阻止的 PowerShell 回放入口。该原生入口为 `NOT_EXECUTED`。
- Ruff、Strict MyPy（89 个源文件）、示例 Inventory / Registry（4 资产、120 SQL）和 `git diff --check` 均通过。
- 新功能的真实四库 E2E 为 `NOT_EXECUTED`。本轮未连接数据库、制造负载或重跑 SQL Server UTF-16 实机测试。§145 的实机结论保持原有范围。完整 Scenario B 保持 E2E_PENDING，P5 保持 IN_PROGRESS，等待人工验收。

## 147. V091-P5-SQL-TEXT-LIMIT-001 — 最终离线门禁和 Windows ACL 复验 — 2026-11-22

- 保留 §146 及原全仓日志 `.tmp/st-378b4e8b.log`。逐项核对原 23 项失败，`test_encrypted_credentials.py` 3 项、`test_legacy_readonly.py` 2 项、`test_sqlite_credentials.py` 18 项。20 项堆栈停在 `dba/sqlite_credentials.py:112` 的 DACL 主体检查，2 项 CLI 返回 `CredentialStoreUnsafe`，1 项迁移测试在进入预期回读失败路径前就收到同一错误。工作区普通隔离探针也复现，DACL 未受保护且存在额外主体。相关凭据代码、CLI 和测试与 HEAD 一致。
- 安全前置按原测试执行。目录和数据库文件须由当前用户或 SYSTEM 拥有，DACL 受保护且只允许这两个主体完全控制。SQLite 回滚日志另行校验所有者和 DACL。用新的工作区临时目录与获准的 Windows 执行方式复验原 23 个 pytest 节点，**23 passed**（`.tmp/acl-review-4b66bcfd.log`）。原有凭据实现、ACL 断言和执行策略未改。原失败归因于执行环境的临时目录 ACL，本次对照未发现全局限长代码回归。
- `ISOLATED_OFFLINE_TEST` 全仓离线门禁恢复。新隔离目录全仓 pytest **2420 passed、2 skipped、1 deselected、0 failed**，退出 0（`.tmp/acl-full-3610f37a.log`）。排除真实数据库 system 用例，包含之前排除的 Windows PowerShell 离线归档回放。
- 复用 §146 的 952 项定向证据，另复跑现有关键用例 **417 passed**（`.tmp/acl-limit-23554782.log`）。核对了四库缺省行为、小值与 16384 的数据库侧上限、SQL Server 32768 字节与 Active SQL 2000 字符、Oracle 1000 字符、MySQL 最近语句原 1001/1000 边界及脱敏、Unicode 代理对、截断与未知值、配置作用域和 Registry 授权后安全绑定。Ruff、Strict MyPy（89 个源文件）、示例 Inventory / Registry（4 资产、120 SQL）、`git diff --check` 通过。
- 功能达到离线人工验收条件，建议人工确认后将子任务在离线范围标为 VERIFIED。Backlog 状态未变。新配置的四库实机证据为 `NOT_EXECUTED`，待在授权实验室核对原生驱动绑定、实际返回长度及同次报告。§145 既有实机证据的范围不变。P5 仍为 IN_PROGRESS，完整 Scenario B 仍为 E2E_PENDING。
- **人工认可补录（2026-11-22）** 用户明确认可 `V091-P5-SQL-TEXT-LIMIT-001` 的离线验收。依据为 §§146–147 与全仓离线回归 **2420 passed、0 failed、2 skipped、1 deselected**。原 23 项 Windows 凭据库 ACL 失败已在符合既有安全契约的隔离测试目录全部复验通过，原失败记录及日志保留。Backlog 记为 `VERIFIED`，范围仅限 `ISOLATED_OFFLINE_TEST`。四库新参数真实数据库 E2E 为 `NOT_EXECUTED`，P5 父任务继续 `IN_PROGRESS`，完整 Scenario B 继续 `E2E_PENDING`。

## 148. V091-P5-SQL-TEXT-LIMIT-001 — SQL Server 2022 全局 SQL 文本限长实机验收 — 2026-11-22

- `WINDOWS_LOCAL_REAL_E2E`。Windows 10.0.26200、原生 PowerShell Desktop 5.1.26100.9818 和项目 `.venv`。正式 `-PreflightOnly` 确认唯一已启用 `environment=test` 资产 `sqlserver2022`（127.0.0.1:1433、master），实测构建 16.0.4305.5。现有 CredentialResolver 对应 dba_monitor，账号通过 NON_PRIVILEGED 检查，采样前核实 VIEW SERVER PERFORMANCE STATE。`main` / `6c93f053a1729cfa63f0cd208b9a00bedb4c4a18`，开始时 56 modified、22 untracked、暂存为空。未改产品代码。
- 独立实验室账号使用隔离 Settings，四次串行，每次仅一个负载会话，12 秒 WAITFOR，负载驱动查询超时 20 秒。仅用常量 SELECT、WAITFOR 和惰性注释。独立 DMV 观察仅取请求身份、偏移、SQL handle 和 DATALENGTH 等标量，使用本地生成输入的 UTF-16LE 长度及 SHA-256 对照。未查询或保存完整超长原生 SQL。

| 场景 | 全局字符上限 | 原生批次 / 当前语句字节 | Slow 批次 字符 / 字节 | Slow 当前语句 字符 / 字节 | Active SQL 字符 / 字节 | 最近批处理 字符 / 字节 | Plan 当前请求 批次 / 当前语句 | 结果 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| A | 缺省 | 32868 / 32868 | 16383 / 32768 | 16383 / 32768 | 1999 / 4000 | 16383 / 32768 | 未执行 | PASS |
| B | 64 | 5198 / 5170 | 64 / 128 | 63 / 126 | 63 / 126 | 64 / 128 | 64 字符 / 128 字节；63 字符 / 126 字节 | PASS |
| C | 16384 | 32868 / 32868 | 16383 / 32768 | 16383 / 32768 | 1999 / 4000 | 16383 / 32768 | 未执行 | PASS |
| D | 1 | 96 / 68 | 1 / 2 | 1 / 2 | 1 / 2 | 1 / 2 | 未执行 | PASS |

- `active_requests`、`active_sql`、`connections` 和 B 场景 `plan_request` 的实际参数及 Registry/执行文本摘要见场景 `result.json`。A 保持原有参数，B/C/D 分别绑定 128 / 32768 / 2 的字节预算，包括 Slow 的代理对回退长度 126 / 32766 / 0。B 当前语句实际回退至 126 字节。A/C 原生起止偏移为 0/-1，B/D 为 28/-1，当前语句与批次按物理请求身份逐层匹配。四组 Slow、Active SQL 和最近批处理的截断标记均正确。最近批处理在同一负载连接自然完成后用原生 SQL handle 与 DATALENGTH 独立绑定，再按 Connection ID 对照正式 Slow 中的对应字段。
- 四套正式 JSON、HTML 正文与复制属性匹配，同次 CLI 的资产、版本、采集时间和最终分诊一致，凭据别名已脱敏。四组 Incident 均为 HEALTHY / COMPLETE，分诊仍为 UNKNOWN / NOT_ESTABLISHED。单会话夹具未出现业务阻塞，批次文本通过 Slow/Blocking 共用的 `active_requests` 投影验证，真实阻塞双方关联、多活动会话同帧和 `plan_cached` 未执行。未发现产品缺陷。
- 四组负载均自然结束，原连接事务计数为 0，关闭后按原会话/连接身份复查会话、请求、连接、事务均为 0。无强制终止、业务表读写、权限或实例配置改动。
- 证据 `reports/p5-sqlserver-global-text-limit-20261122-9c013203/preflight.txt`、`summary.json`、`verification.json` 及分场景原件。按 `sha256.json` 复核 23 份原始文件哈希。符合 SQL Server 2022 本节所列单会话来源的实机验收条件，等待人工认可。§§146–147 离线 VERIFIED 范围保留，Oracle、PostgreSQL、MySQL 的新参数实机验证为 NOT_EXECUTED。完整 Scenario B 保持 E2E_PENDING，P5 父任务保持 IN_PROGRESS。
- **人工认可补录（2026-11-22）** 用户认可 §148 的 SQL Server 2022 单负载会话实机范围，记为 VERIFIED。覆盖 A–D 的 Slow 当前请求及共用批次文本投影、Active SQL、最近批处理，以及 B 场景的 plan_request。真实阻塞双方关联、多活动会话同帧和 plan_cached 保留 NOT_EXECUTED。§145 旧范围的多活动会话 INCONCLUSIVE 保留。

## 149. V091-P5-SQL-TEXT-LIMIT-001 — PostgreSQL 16.15 全局 SQL 文本限长预检中止 — 2026-11-22

- Windows build 10.0.26200、PowerShell Desktop 5.1.26100.9818、项目 `.venv` 和唯一已启用的指定 `pg16` test 资产（127.0.0.1:5432、postgres）已核实。正式 CredentialResolver 成功解析既有凭据。分支 `main`，HEAD `6c93f053a1729cfa63f0cd208b9a00bedb4c4a18`，开始时 56 modified、22 untracked、暂存为空。
- 正式 `test-connection pg16 --json` 退出 1。`postgresql/preflight.sql` 在 Execute 前的客户端剩余预算门禁报 `ServerTimeoutBudgetUnavailable`，有效预算 5 秒，已设置的本会话 statement_timeout 为 4500 ms。审计记录该脚本耗时约 343 ms，SQLSTATE 为空，`cancellation_status=NOT_APPLICABLE`，`connection_status=DISCARDED`。预检 SELECT 未发出，当前构建与最低权限未实测确认。未重试，未改权限、实例参数、凭据或产品代码。此证据不涉及全局 SQL 文本绑定。
- `NOT_EXECUTED`：A 未配置、B=64、C=16384、D=1 全部未运行。`SHOW track_activity_query_size`、`SHOW track_activities`、测试会话的 `pg_stat_activity` 可见性、`active_sessions`、`long_running`、`transactions`、`disk_transactions` 与正式 JSON/HTML/CLI 均未取证。没有启动负载会话或负载事务，数据库侧清理观察未执行。
- 脱敏预检证据和 SHA-256 见 `reports/p5-postgresql-global-text-limit-20261122-e834cde5/preflight-blocked.json`、`sha256.json`。保持离线子任务 VERIFIED、SQL Server §148 经人工认可范围 VERIFIED、PostgreSQL/MySQL/Oracle 新参数实机 NOT_EXECUTED、完整 Scenario B E2E_PENDING、P5 IN_PROGRESS。

## 150. V091-P5-SQL-TEXT-LIMIT-001 — PostgreSQL 预检超时预算排查 — 2026-11-22

- 核对 §149 原始审计及本地配置。正式 CLI 在进入适配器前通过 CredentialResolver 解析凭据，适配器先授权 Registry 脚本并使用独立 `connect_timeout=5` 建连，启动只读自动提交会话和 5000 ms `statement_timeout`。预检脚本和 `server_info` 各为 5 秒，其他 REQUIRED 脚本为 10 秒，全局 30 秒、资产查询上限 15 秒。Registry 决定的 5 秒 SQL 预算在连接返回后由 `SqlDeadline.start()` 启动，截止为单调起点 +5 秒。
- `_run` 初读剩余 5000 ms，扣设置预留 250 ms 与响应余量 250 ms，故通过受控 `set_config` 将会话值设为 4500 ms。SET 和创建游标返回后，若向下取整的剩余毫秒 `<= 4500 + 250`，在向驱动发出预检 SELECT 前返回 `ServerTimeoutBudgetUnavailable`。绝对期限贯穿设置、Execute、Fetch，失败关闭游标并丢弃连接。先前 250 ms 的设置预留没有重复扣减，第二次比较保留的是同一份响应余量。
- §149 审计实测预检脚本窗约 343 ms（含授权、会话设置、游标和失败收尾），适配器 connect 整体约 703 ms，CLI 整体约 959 ms。差额约 360 ms 包含预检窗外的适配器工作，不能视为纯建连耗时。独立 TCP/认证、初始化、SET 往返和门禁瞬间的精确数值未记录。由门禁及脚本窗推得拒绝时大致剩余 4657–4750 ms（按毫秒取整），要求取整后至少 4751 ms。无 SQLSTATE，取消不适用，审计确认连接已丢弃。
- `ISOLATED_OFFLINE_TEST`：现有 PostgreSQL、超时和 SQL 限长定向 pytest **177 passed**（`.tmp/pg-preflight-budget-2fa544f1.log`）。新增独立离线证据脚本复用 Fake Driver 和模拟单调时钟。模拟 4750 ms 建连后仍得到全新 5000 ms SQL 预算，125 ms 设置后成功；250 ms 和 343.75 ms 设置后均拒绝发出预检 SELECT；超过绝对期限和连接异常均释放适配器资源，每个情形只调用一次 connect。见 `reports/p5-pg16-preflight-budget-20261122-0a1d5484/model.py`、`model.json`。
- 判定为正常预算保护。未发现预算重复扣减、单位错误或继承旧 Deadline 的回归。实际 SET 延迟和主机调度的占比尚无数据。后续如需补证，可在单次正式预检记录单调时钟的驱动连接、SET 往返、游标准备和校验点剩余毫秒，仅记录数值，保留现有上限和门禁。
- 本轮无产品代码、脚本 Registry、权限或超时配置改动。实机预检复验未执行，无测试负载。PostgreSQL A/B/C/D、MySQL、Oracle 为 NOT_EXECUTED。PostgreSQL 仍需新授权运行的正式预检 READY，再核实 16.15、track_activity_query_size、track_activities 和独立负载可见性。全局配置离线 VERIFIED、SQL Server §148 限定实机 VERIFIED、Scenario B E2E_PENDING、P5 IN_PROGRESS 保留。
- **人工认可补录（2026-11-22）** 用户认可 §150 的 PostgreSQL 预检预算机制分析。未发现代码缺陷，PostgreSQL A/B/C/D 仍为 NOT_EXECUTED。

## 151. V091-P5-SQL-TEXT-LIMIT-001 — MySQL 8.4.11 全局 SQL 文本限长实机验收 — 2026-11-22

- `WINDOWS_LOCAL_REAL_E2E`。Windows 10.0.26200、PowerShell Desktop 5.1.26100.9818、项目 `.venv`。正式 `test-connection` 与 `check` 通过，唯一 test 资产 `mysql84`（127.0.0.1:3306、mysql），实际 MySQL 8.4.11、PyMySQL 1.1.3、CredentialResolver 既有 NON_PRIVILEGED 监控账号。Performance Schema 开启，当前/短历史语句及 global/thread instrumentation 为 YES，`events_waits_current` 和 `events_statements_history_long` 为 NO；正式选择 `active_requests_no_waits`。预检验证实际参数化 Registry 查询与线程可见性。未改变消费者或权限。
- 每次独立负载账号在 sakila 单一主键等值查询执行 8 秒 SLEEP，四组串行。输入含中文、补充字符与惰性填充，独立低权限观察连接仅返回 PID、THREAD_ID、EVENT_ID、事务 ID、CHAR_LENGTH、OCTET_LENGTH 和有界前缀 SHA-256。原生当前、会话与历史均 1017 字符 / 1024 UTF-8 字节，事务 A/B/C 原生 1017 字符 / 1021 字节。原生 Performance Schema 文本缓冲为 1024 字节。未重新读取或保存超长全文作为取证。

| 场景 | 当前请求及会话 字符 / 字节 | 事务及 disk_transactions 字符 / 字节 | 历史 SQL 字符 / 字节 | 脱敏历史 | 结果 |
| --- | --- | --- | --- | --- | --- |
| A 缺省 | 1017 / 1024 | 1017 / 1021 | 1001 / 1008 | AVAILABLE，110 字符，截断 | PASS，限原生可见文本 |
| B 64 | 64 / 71 | 64 / 68 | 64 / 71 | REDACTION_UNCERTAIN，正文为空，截断 | PASS |
| C 16384 | 1017 / 1024 | 1017 / 1021 | 1001 / 1008 | AVAILABLE，110 字符，截断 | INCONCLUSIVE，原生无法达到 16384，绑定及历史子项 PASS |
| D 1 | 1 / 1 | 原生观察未捕获 | 1 / 1 | AVAILABLE，1 字符，截断 | 已取证来源 PASS，事务 INCONCLUSIVE |

- 配置 64 和 1 的适用查询实测绑定值与长度标记一致。C 的常规模块绑定 16384，历史保持 1001/1000 两个阈值。A/C 当前、会话和事务未触发 Toolkit 截断标记，取证显示来源已在原生侧限长。B/D 当前、会话、历史截断为真，B 两类事务亦为真。历史只在请求自然结束后按原 THREAD_ID 和 EVENT_ID 查已完成历史，独立使用产品脱敏函数验证，未将历史正文写入证据。正式 Slow 本轮未产生需要历史的阻塞/空闲事务候选，最近历史的三件套同次展示未执行。
- 四组正式 Slow JSON/HTML 正文和复制属性匹配，CLI 的版本、采集时间及最终分诊一致。A/B/C 的事务 JSON 与 Registry 按事务 ID/连接/线程核对。D 的 JSON 有事务行，独立观察窗无对应原生长度，保留 INCONCLUSIVE。缺失等待数据仍为 NULL / UNAVAILABLE，完整性 PARTIAL，Incident DEGRADED，根因 NOT_ESTABLISHED。其他 5.7、basic 和完整等待分支未执行。
- 首轮验收夹具误将原生带 `...` 的当前 SQL 视为精确前缀，并复用了上一条 Registry 查询的观察连接截止时间。原始记录保留在 `reports/p5-mysql84-global-text-limit-20261122-eb7829fd/summary.json`。离线哈希确认原生当前 SQL 的省略号，修正验收夹具后使用独立有界观察连接，先确认首轮身份无连接或事务残留，再运行正式四组。所有负载自然完成并关闭，逐场连接/事务为 0。未发现产品缺陷或修改产品代码。
- 证据 `reports/p5-mysql84-global-text-limit-20261122-04fa97e8/preflight.json`、`summary.json`、`verification.json` 与四组正式同次报告。25 份原件 SHA-256 已复核。MySQL 仅申请人工认可实际通过的投影和红线范围内的降级行为。离线与 SQL Server §148 限定范围保持 VERIFIED，PostgreSQL/Oracle 为 NOT_EXECUTED，完整 Scenario B 为 E2E_PENDING，P5 为 IN_PROGRESS。
- **人工认可补录（2026-11-22）** 用户认可 §151 的 MySQL 8.4.11 实机证据。缺省及 64 的已取证范围为 VERIFIED。16384 参数绑定通过，常规投影硬上限保持 INCONCLUSIVE。配置 1 的当前请求、会话和历史已通过，事务文本保持 INCONCLUSIVE。最近历史独立取证及未演练分支的原范围不变。P5 保持 IN_PROGRESS。

## 152. V091-P5-SQL-TEXT-LIMIT-001 — Oracle Free 全局 SQL 文本限长预检中止 — 2026-11-24

- 2026-11-22 已有 `READY` 证据。指定 `oraclefree` test 资产在获准 Windows PowerShell Desktop 5.1 和项目 `.venv` 上通过正式连接及检查。版本横幅为 Oracle AI Database 26ai Free `23.26.3.0.0`，实例 FREE（INST_ID 1）、PDB FREEPDB1（CON_ID 3），AL32UTF8，python-oracledb Thin 3.4.2，正式 CredentialResolver 使用 NON_PRIVILEGED 监控账号。`V$SESSION`、`V$SQL` 可读取，`V$TRANSACTION` 查询成功且当时无行。`active_requests`、`long_running` 的 64 字符配置预检绑定探针通过；没有实验室负载文本与边界取证。原件 `reports/p5-oracle-global-text-limit-20261122-cbd30018/preflight.json`。
- 2026-11-24 恢复前重新核实获准 Windows 10.0.26200 / PowerShell Desktop 5.1.26100.9818 及唯一指定资产 `oraclefree`、127.0.0.1:1521、freepdb1、test。正式 `test-connection` 退出 1，驱动在连接阶段记录 `ConnectionFailed / DPY-6005 / WinError 10061`（目标拒绝连接），适配器约 2.297 秒。未重新取得 READY，不能确认当前监听器或实例状态的具体原因。按预检门禁停止，未重试、改权限、改配置或运行负载。
- `NOT_EXECUTED`：A 缺省、B=64、C=16384、D=1 的负载文本限长，当前请求、长运行请求、上一条根阻塞者 SQL、截断/Unicode 边界及同次 JSON/HTML/CLI。未启动负载会话、请求或事务，数据库侧负载清理观测未执行。未查询 SQL_FULLTEXT，未创建阻塞或持久对象。
- 新证据 `reports/p5-oracle-global-text-limit-20261124-8d0e90dc/preflight-blocked.json`、`sha256.json`；既有 READY 记录保留。离线子任务 VERIFIED、SQL Server §148 限定实机 VERIFIED、MySQL §151 限定人工认可不变。PostgreSQL 四组仍为 NOT_EXECUTED，完整 Scenario B 保持 E2E_PENDING，P5 保持 IN_PROGRESS。

## 153. V091-P5-SQL-TEXT-LIMIT-001 — Oracle Free 实验室连接恢复确认 — 2026-11-24

- 在获准 Windows 10.0.26200、原生 PowerShell Desktop 5.1.26100.9818 和项目 `.venv` 中核实唯一已启用 test 资产 `oraclefree`，实际目标 127.0.0.1:1521/freepdb1，与 11 月 22 日 READY 时的 Inventory 目标一致。
- §152 的 WinError 10061 发生于 11 月 24 日 21:09:20（UTC+08:00）。同一容器 `oraclefree`（03ebf39ca3c2）记录的上一轮结束时间为 11 月 22 日 23:27:14，当前启动时间为 11 月 24 日 21:09:35。在拒绝发生时容器尚未启动，随后已有启动事件。现有证据未确认停机或启动的操作者，未发现 Toolkit 产品缺陷。
- 21:17 检查 Docker Desktop `desktop-linux` 引擎 29.9.2 正常，容器 Running/healthy，当前 inspect 记录 ExitCode 0、RestartCount 0、OOMKilled false、重启策略 no。发布的 1521/tcp 与 Inventory 一致。Windows 有 1521 Listener，对实际目标 Test-NetConnection 成功。容器 `lsnrctl services` 显示 `freepdb1` 挂在实例 `FREE`，一个 READY handler。本轮仅执行只读检查，未启动、重启或重建容器，也未改实例参数、监听配置、权限或凭据。
- `WINDOWS_LOCAL_REAL_E2E` 仅限正式连接预检。21:18 仅运行一次 Toolkit `test-connection oraclefree --json`，退出 0，判定 READY，Thin，NON_PRIVILEGED，连接、会话身份及最小权限检查通过。CLI 报告版本 `23.0.0.0.0`，本轮未重新读取完整发行版本。未执行 Oracle 负载 A/B/C/D，四组仍为 NOT_EXECUTED。P5 保持 IN_PROGRESS，完整 Scenario B 保持 E2E_PENDING。
- 脱敏证据 `reports/p5-oracle-connection-recovery-20261124-d0dbe5da/verification.json` 和 `sha256.txt`，历史 §§148–152 保留。
- **人工认可补录（2026-11-24）** 用户认可 §153 的实验室连接拒绝归因与连接恢复证据。该认可仅覆盖环境和正式连接预检。

## 154. V091-P5-SQL-TEXT-LIMIT-001 — Oracle Free 全局 SQL 文本限长实机采样 — 2026-11-24

- `ISOLATED_OFFLINE_TEST`。在新证据目录修正验收草稿循环导入，原件保留。四组输入、Registry 授权和绑定、只读有界观察器、输出目录、超时、自然退出及凭据脱敏自检通过。未改产品代码。
- `WINDOWS_LOCAL_REAL_E2E`。重新执行正式 `test-connection` 与 `check`，当前 READY。唯一 test 资产 `oraclefree`（127.0.0.1:1521/freepdb1），Oracle AI Database 26ai Free `23.26.3.0.0`，实例 FREE / 1，PDB FREEPDB1 / CON_ID 3，AL32UTF8，原生 Windows PowerShell Desktop 5.1.26100.9818、项目 `.venv`、python-oracledb 3.4.2 Thin 和既有 NON_PRIVILEGED 监控账号。`V$SESSION`、`V$SQL`、`V$TRANSACTION` 可读。独立既有负载账号每次单请求，串行运行 12 秒 DBMS_LOCK.SLEEP 夹具，负载调用上限 20 秒。四份隔离 Settings 共用 3 秒慢 SQL 阈值，分别只改变待验限长参数。

| 场景 | Oracle 实际命名绑定（选择／文本上限） | 原生可见 字符／字节 | 两个 Registry 投影 字符／字节 | 当前请求截断标记 | 结果 |
| --- | --- | --- | --- | --- | --- |
| A 缺省 | 无 | 993 / 1000 | 993 / 1000 | false | PASS，沿用原生可见文本 |
| B 64 | 64 / 64 | 993 / 1000 | 64 / 71 | true | PASS，末位为完整补充字符 |
| C 16384 | 16384 / 1000 | 1000 / 1000 | 1000 / 1000 | true | 绑定及实际投影 PASS，原生 >1000 边界 INCONCLUSIVE |
| D 1 | 1 / 1 | 993 / 1000 | 1 / 1 | true | PASS |

- 独立观察器返回原生 SQL 文本长度、身份和最多 1000 字符的前缀，归档仅存前缀长度及摘要，未读取 SQL_FULLTEXT。真实驱动使用 Registry 的命名参数，`active_requests` 和 `long_running` 按 SID、SERIAL#、INST_ID、SQL_ID 和 CHILD_NUMBER 匹配，独立观察另记录 CON_ID 与 SQL_EXEC_ID，按已核实 PDB 关联。A 的 `false` 是现有 Toolkit 字符截断标记，原生缓冲已限至 1000 字节；C 在 1000 字符触发原有保守标记。独立 `long_running` Registry 投影没有截断字段，正式报告中从当前请求派生的长运行行保留对应标记。
- 四组同次 JSON 的当前和长运行行、HTML 正文及复制属性一致。CLI 资产、版本、采集时间和最终分诊与 JSON 一致，HTML 分诊也一致，凭据别名已脱敏。无阻塞夹具，根阻塞者 `previous_sql` 保持 NOT_EXECUTED。四组请求自然结束，按原身份确认会话、请求、事务均为零。未改权限、配置或产品代码，未发现产品缺陷。
- 证据 `reports/p5-oracle-global-text-resumed-20261124-f1d576e1/offline-review.json`、`preflight.json`、`verification.json` 和逐场原件，26 份原始文件 SHA-256 已复核。等待人工认可 Oracle 本节实际采样范围。离线 VERIFIED、SQL Server §148 限定 VERIFIED、MySQL §151 限定人工认可及其缺口保留。PostgreSQL A/B/C/D 保持 NOT_EXECUTED，完整 Scenario B 为 E2E_PENDING，P5 为 IN_PROGRESS。
- **人工认可补录（2026-11-24）** 用户认可 §154 的 Oracle 当前请求和长运行请求已观察范围。原生超过 1000 字符的独立硬边界保留 INCONCLUSIVE，根阻塞者上一条 SQL 保留 NOT_EXECUTED。

## 155. V091-P5-SQL-TEXT-LIMIT-001 — PostgreSQL 限长验收单次预检复验中止 — 2026-11-24

- 在获准 Windows 10.0.26200、原生 PowerShell Desktop 5.1.26100.9818 和项目 `.venv` 核实唯一启用 test 资产 `pg16`，实际目标 127.0.0.1:5432/postgres。Docker Desktop `desktop-linux` 29.9.2 正常，容器 `pg16`（78c9824b048b，postgres:16）正在运行，发布 5432/tcp 与 Inventory 一致，Windows 有该端口监听，实测 TCP 可达。
- 21:40:22 从同一宿主机仅执行一次正式 `test-connection pg16`，退出 1。现有审计定位至 `postgresql/preflight.sql` Execute 前的剩余预算门禁，`ServerTimeoutBudgetUnavailable`。Registry SQL 的 5 秒预算内已设置 4500 ms 会话 `statement_timeout`，按照 §150，门禁检查向下取整的剩余预算不超过 4750 ms，预检 SELECT 未发出。SQLSTATE 为空，取消不适用，连接记录为 DISCARDED。
- 预检脚本审计窗口约 281 ms，适配器 connect 整体约 656 ms，CLI 外部单调计时约 1203 ms。现有日志未分段记录纯建连、会话初始化、SET 往返、游标准备或门禁处的精确时间，未为此改动产品或继续排查。原连接超时、预算及保护均沿用，无重试。
- `NOT_EXECUTED`：A/B/C/D、当前版本与正式监控权限核实、track_activity_query_size、track_activities、负载可见性、各 Registry 投影、同次三件套及数据库侧负载清理观察。没有启动负载会话或事务。证据 `reports/p5-pg16-global-text-resumed-20261124-9fe0bc2a/verification.json` 和 `sha256.json`。
- 保留离线 VERIFIED、SQL Server §148、MySQL §151、Oracle §154 的限定人工认可及其缺口。完整 Scenario B 为 E2E_PENDING，P5 为 IN_PROGRESS。

## 156. BUG-P5-PG-PREFLIGHT-BUDGET-001 — PostgreSQL 常规诊断预算与 Slow 实机抽样 — 2026-11-24

- §149、§155 的失败发生在 PostgreSQL 适配器共用的执行前门禁。Slow、Blocking、Disk-Growth、Replication、Top SQL 等 Registry 查询共用该路径。普通预检和常规查询在 `pg16` 归入连接级 5 秒有效 SQL 上限，建连另有 5 秒。旧实现以约 4500 ms 的服务端上限和 250 ms 响应余量校验剩余时间，同时首条查询先进行一次会话超时设置，因此游标准备或设置往返可用尽约 250 ms 预留。§150 的算术、单位与期限核对仍成立。缺陷归类为产品可用性设计问题。
- PostgreSQL 的连接启动参数预置原本查询会使用的 4500 ms。现有值满足当前查询预算及执行前门禁时复用。其余情况在绑定和游标准备后取单调时钟的实际剩余预算，保留 250 ms 设置余量和 250 ms 响应余量并至多执行一次受控设置，然后再次校验。经比较，统一加大固定预留会降低正常查询的服务端执行时间，重复设置会增加往返。连接、Registry 和全局配置上限、共用的 Execute/Fetch 期限和异常连接丢弃均保留。服务端超时仍依赖 PostgreSQL 原生机制，未添加重试、协议级取消、权限或其他引擎适配器变更。
- `ISOLATED_OFFLINE_TEST`。两项模拟时钟回归在修复前均以 `ServerTimeoutBudgetUnavailable` 失败，修复后分别验证常见路径省去一次设置、游标准备耗时 375 ms 时按实际剩余时间设置 4125 ms。既有测试覆盖预算不足拒发、响应余量、服务端和客户端超时、资源释放。定向 228 passed，审计及 PostgreSQL 追加定向 63 passed（有交集）；Windows 全仓离线 2422 passed、0 failed、2 skipped、1 deselected。Ruff、Strict MyPy（89 个源文件）、Registry（4 个示例资产、120 个脚本）、`git diff --check` 通过。历史 Slow 样本离线验证了本轮夹具对同次证据的比较逻辑。
- `WINDOWS_LOCAL_REAL_E2E`。原生 Windows 10.0.26200、PowerShell Desktop 5.1.26100.9818、项目 `.venv`，唯一 test 资产 `pg16`（127.0.0.1:5432/postgres），PostgreSQL 16.15（160015）、psycopg 3.3.6、既有 NON_PRIVILEGED 监控账号。一次正式 `test-connection` READY，退出 0，CLI 约 1187 ms，预检 SQL 审计窗约 531 ms。发送前审计记录 SQL 预算 5000 ms、剩余 5000 ms（时钟记录精度）、服务端上限 4500 ms、本次无额外设置。后续一次正式 Slow 退出 0，CLI 约 700 ms。其预检、版本检测及四个 Registry 模块均通过，均沿用 4500 ms、无额外设置。
- 独立实验室账号在 `pagila` 单会话执行 12 秒有界 `pg_sleep` 夹具；仅在隔离 Settings 中使用现有 3 秒 Slow 阈值。原生观察器以 PID 155、`backend_start`、`query_start`、`xact_start` 和有界 SQL 摘要关联同一请求。正式采集的活动会话、事务、阻塞和长运行模块全部成功，观察到 `Timeout / PgSleep`。报告 Incident 为 DEGRADED / LONG_RUNNING_SQL，完整性 COMPLETE；最终 CLI、JSON 与 HTML 的分诊一致，根因 NOT_ESTABLISHED。HTML 正文及复制属性匹配 JSON 当前语句，凭据别名已脱敏。负载自然返回，原身份的会话、请求与事务残留均为 0。
- 证据 `reports/p5-pg-readiness-20261124-1dfb2e92/` 内的 `verification.json`、`preflight-budget.json`、`slow-budget.json`、`native.json`、Slow 三件套及 `sha256.json`。8 份归档的 SHA-256 已复核。等待人工认可 PostgreSQL 代表性常规诊断证据。未执行高延迟故障注入、旧版本、独立 Blocking/Disk-Growth/Replication 或 PostgreSQL 全局限长 A/B/C/D。全局参数离线 VERIFIED，SQL Server §148、MySQL §151、Oracle §154 已认可的范围不变。完整 Scenario B 保持 E2E_PENDING，P5 保持 IN_PROGRESS。

- **人工认可补录（2026-11-24）** 用户认可本节缺陷修复。全仓离线 2422 passed、0 failed、2 skipped、1 deselected。PostgreSQL 16.15 正式预检 READY，一份代表性非空 Slow 通过。总预算、服务端超时、响应余量及资源释放契约保留。高延迟、旧版本及独立其他模块未实机验证。§149、§150、§155 各自历史事实保留。

## 157. V091-P5-WORKBENCH-001 — Phase 5 最终人工验收与正式关闭 — 2026-11-24

用户接受[最终交付清单及延期矩阵](../acceptance/p5-final-delivery-20261124.md)，批准关闭 Phase 5。六页 HTML 工作台交付总览、活跃会话、阻塞分析、当前 SQL、执行计划文字指引及资源与引擎诊断。三层分别提供结论、关联证据、有界技术明细。只读、最小权限、凭据脱敏、有界采集及人工处置安全条件继续适用。内嵌计划和运行统计沿用后续规划。

认可 SQL Server 2022 已取证的阻塞链、事务、影响会话、锁对象和报告一致性，含 §145 有界 UTF-16 与 32 KiB 单会话实机证据。认可 §§146–147 全局限长离线验收及 §§148、151、154 各自来源的限定实机范围。MySQL 8.4.11 旧 Slow 原件仍为 PARTIAL，Oracle 26ai Free 当前与长运行请求按 §154 认可。PostgreSQL 16.15 §156 正式预检 READY、一份非空 Slow 与安全释放已认可。四库归档均按原运行、版本与工作区归属。复用 §156 全仓离线 2422 passed、0 failed、2 skipped、1 deselected。本轮仅核对项目记录，未重新运行测试。

用户批准保留完整 Scenario B（E2E_PENDING）、HOBT 与 ALLOCATION_UNIT（NOT_OBSERVED）、SQL Server CONNECT 拒绝与原生目录错误实机缺口、PostgreSQL 限长 A/B/C/D（NOT_EXECUTED）、MySQL 与 Oracle 原生极限及未取证来源、SQL Server 多活动会话同帧限长（INCONCLUSIVE）、真实阻塞双方与新参数组合、plan_cached 未测分支、旧版本及历史同批解除与清理缺证。子项沿用各自原始状态。恢复条件见最终清单和 [TODO 追踪入口](../TODO.md)。本次授权止于父项关闭。

## 158. Phase 5 关闭后的本地源码基线与受控证据归档

正式交付与延期以 §157 和[仓库内最终矩阵](../acceptance/p5-final-delivery-20261124.md)为准。本次提交 A 为 `9121384da251a05ff116b4a4c6afbe14c1b5e8af`，包含审计清单中的 63 个文件。此 SHA 标识本轮源码交付，历史实机证据沿用其原采集工作区。

本轮 Windows 全仓离线回归（ISOLATED_OFFLINE_TEST）实际 2422 passed、0 failed、2 skipped、1 deselected。Ruff、Strict MyPy（89 源文件）、Registry（4 示例资产、120 脚本）、提交 A 的索引 Secret Scanner 与 diff --check 通过。测试前记录 466 个源码、测试、脚本、SQL 及关联文件工作区 SHA-256，暂存前复核。未执行实机测试。

本地受控归档逻辑路径为 `V0.9.1/P5/manifest.json`，SHA-256 为 `b120a59f0b0c3bc03424219d666a91dbeb05daee6203ebe18561631720060731`。367 个证据文件、9,466,706 字节，逐文件复核原件和副本。清单内含本次离线日志、候选文件摘要以及选定的历史原件。只有源文件明确提供时才记录采集时间，文件修改时间另列。访问限当前用户、SYSTEM 和本地管理员。归档与工作区位于同一卷。

归档位置、字段及迁移后的校验方法统一见[验收证据归档指南](../EVIDENCE_ARCHIVE.md)。

## 159. PORTABLE-UPDATE-001 / OFFLINE-RUNTIME-001 — Windows x64 P5 RC3 本地候选 — 2026-11-25

§§44–45 的打包、驱动与升级机制及 §§59–60 的历史发布按各自构建保留。此次使用 622cc199468f957fec8da9f12c3aaf251fbe101c 加工作区内三处修订（升级批处理、驱动 ZIP 写入器、独立中文手册）。build-context.json 保存输入修订与依赖锁哈希。Windows 10.0.26200、PowerShell 7.6.9、构建 Python 3.12.14，目标为哈希固定的 CPython 3.13.17 x64，使用本地 wheelhouse 离线构建。产物位于 dist/release-0.9.1-p5-rc3；实际名称、大小、SHA-256、驱动版本和已知限制见[独立发布说明](../RELEASE_NOTES_0.9.1_P5_RC3.md)。正式三项 SHA256SUMS 和包内完整性验证通过。

开发机上解压 Full 后从带中文和空格的路径启动，四库 driver check 为 READY，空 Inventory 校验 120 个 SQL 脚本。限制 PATH 为 System32 的独立 smoke 通过。SQL Server 使用本机系统 ODBC，Oracle 默认 Thin。基于 §45 可核验的原始 0.9.0 r4 Full，以独立安装目录运行真实 0.9.0 → 0.9.1 升级。旧版入口采用正式 PowerShell 引导脚本。升级后 Registry 正常，手动回退至 0.9.0。合成数据及自定义 MySQL 驱动状态等七个文件哈希在升级和回退后完全一致。对启动失败后自动回滚、损坏包、进程占用及用户数据保护采用现有 Windows 故障夹具验证。未访问真实凭据或数据库。未做整机注册表差异采集。

构建及升级过程中发现两项发行缺陷。历史 r4 MySQL 驱动 ZIP 含 285 个缓存成员；本轮驱动 ZIP 写入时排除字节码缓存。旧批处理为带尾反斜线的根目录加引号，Windows PowerShell 5.1 接收到非法路径；RC2 的默认参数也在该入口解析失败。RC3 显式传入以点结尾的目录，实际触达空 updates 目录安全拒绝门禁。RC1/RC2 与历史发行资产保留原件。

RC3 Full/Update 外层检查 5513/1375 个成员，递归 ZIP 条目访问 8747/4644 次。检查禁入路径、空配置、用户数据目录、包内文本密钥及 Token 特征、第一方代码和文档凭据规则、手册一致性；无未解释命中。cryptography SSH 序列化代码中的格式标识与锁定 wheel 对应文件逐字节一致。二进制按构建输入及包摘要验证。13 个排除的历史文件未入包。ISOLATED_OFFLINE_TEST：升级与驱动定向 41 passed，全仓 2422 passed、0 failed、2 skipped、1 deselected。Ruff、strict MyPy（89 文件）、索引 Secret Scanner 与 diff --check 通过。

受控清单为 V0.9.1/Release/PORTABLE-UPDATE-001/20261125-rc3/manifest.json，SHA-256 为 4e1a1a796678738af65f8664984254deee2ede75e3d2a90091d5757dc1595b72；21 份、41,525 字节已核验。按[归档指南](../EVIDENCE_ARCHIVE.md)定位。无系统 Python、物理断网与该独立主机的正式跨版本验收为 NOT_EXECUTED。两个发布任务保留 E2E_PENDING，P5 已关闭。未发布远程资产。

## 160. PORTABLE-UPDATE-001 / OFFLINE-RUNTIME-001 — RC4 诊断证据修正及候选构建 — 2026-11-26

用户授权行内修正并保留 Phase 5 的限定关闭决定。BUG-RC4-MYSQL-WAIT-FALSE-ZERO-001 按等待来源与语句关联判断数值，分别覆盖真实非零、完整观察下的零、部分观察、权限拒绝、截断、失败和 consumer 关闭。SQL Registry 保留原有等待事件，另用原生 nesting type 和 ID 标明直接语句关联。无法确认 instrument 覆盖时保留未知。BUG-RC4-PG-WORKBENCH-SOURCES-001 对活动/I/O 使用 active_sessions，事务信号结合 transactions 和有效事务身份，阻塞沿用 blocking。PROBE 不增加权限或数据库设置。SQL Server 的请求级资源列与截断处理保留。

**§78 追加勘误。** MySQL 现代 performance_schema.threads.PROCESSLIST_HOST 不包含客户端 TCP 源端口。旧版 INFORMATION_SCHEMA.PROCESSLIST.HOST 按来源保留原值。RC4 显示已校验的 host_ip，不从孤立主机名、空值或无端口的 IPv6 推测端口。MySQL 8.0.28 和 8.4.11 有 CPU_TIME，核对两版均在语句结束路径写入；当前未结束语句不接此计数。Oracle 查询仍使用既有 V$SESSION，新增 PORT 和 PROCESS，另展示 MODULE、ACTION、OSUSER。Oracle 11gR2、12.1、12.2 和现代文档均定义这两个列，12.2 SE2 不需要付费诊断来源。新列的实机验证为 NOT_EXECUTED。Oracle STATE 控制当前等待，LAST_CALL_ET 仅为活动调用估计。子游标累计放详情。

**ISOLATED_OFFLINE_TEST。** Windows 主机离线全量 2436 passed、2 skipped、1 deselected。Ruff、Strict MyPy（82 个 dba 文件）、Registry（120 脚本）、索引 Secret Scanner 与 git diff --check 通过。以 §§148、151、154、156 原始 JSON 重放四份 HTML，原件和采集时间保留。MySQL §151 的 I/O 显示未知并说明 consumer 关闭；PG §156 显示适用范围内真实 0，Oracle 回放以历史 WAITING 采样展示，其他状态及新字段用合成回归核对。

Build ID p5-rc4-20261126 于 2026-11-26 从 622cc199468f957fec8da9f12c3aaf251fbe101c 加工作区修订构建，Full 和 Update 各 335 个产品/Registry 源文件逐文件核对。发布物在 dist/release-0.9.1-p5-rc4-final，摘要见[发布说明](../RELEASE_NOTES_0.9.1_P5_RC4.md)。ZIP 外层成员 5513/1375，递归条目 8747/4644，安全扫描无命中。已通过全新解压、双入口、驱动、内置依赖、可信 0.9.0 r4 至 RC4 更新、手工回退与七个合成数据标记核对。第一次隔离构建可列举驱动元数据目录但读不到分发元数据，采用既有 Windows 主机方式在新目录重建成功。历史故障目录缺少可归因信息。可信 0.9.0 r4 全新解压能从 app/vendor 导入 PyYAML 6.0.3 并通过启动。

受控清单 V0.9.1/Release/PORTABLE-UPDATE-001/20261126-rc4/manifest.json，SHA-256 为 aca84bdaf2474aae99aef81b01d811674431df28419fedf29d7cdec6ce2175c6。25 份、477153 字节逐文件校验，受保护 ACL，同盘副本。回放清单记录实际时点及各输入、输出 SHA-256。独立无系统 Python、物理断网及该环境真实升级仍 NOT_EXECUTED。

## 161. BUG-RC5-MYSQL-STREAM-DISCARD-001 / PORTABLE-UPDATE-001 — RC5 清理与报告配对 — 2026-11-26

现场原件 reports/mysql84_slow_20261126_190840.html（SHA-256 097a445775489dbbd8998d86c9415f4d151b2275ffbd85ab00ae43ecf113582c）与同秒审计记录表明 blocking 达到 2,000 行并截断，其他采集完成。报告标记部分完整。同次 JSON、CLI 退出码和服务端会话清理不可追溯。离线以实际 PyMySQL 1.1.3 对象复现结果在 socket 关闭后仍活动。RC5 使用发行版元数据和实际类型、对象归属检查，先隔离被放弃的已验证活动结果，再丢弃连接。正常 EOF 走公开关闭。不受支持的 streaming 路径在提交 SQL 前拒绝。未增加 Fetch、超时预算、权限、KILL 或第三方改动。

Slow 由同次对象生成 HTML 与 UTF-8 原子 JSON，显式 JSON 路径优先。保留结构化 stdout 和 quiet；JSON 失败返回非零且不重采集，保留已完成 HTML。其他诊断的显式输出模式沿用原路径。四库合成离线示例验证 HTML 与 JSON 的实例、采集起点、摘要与凭据别名脱敏。

ISOLATED_OFFLINE_TEST：Windows 全仓 2447 passed、2 skipped、1 deselected，比 §160 增加 11 项真实驱动对象注入测试。四库定向 336 passed。Ruff、Strict MyPy、Registry 120 项、Secret Scanner 与 diff --check 通过。Full / Update 的 335 个产品、Registry 文件逐项与构建工作区匹配，内置 PyMySQL 1.1.3 对应连接和游标文件与测试安装字节一致。递归包内容安全扫描无命中。构建基于 HEAD 622cc199468f957fec8da9f12c3aaf251fbe101c 加未提交修订，Build ID p5-rc5-20261126。产物和摘要见[发布说明](../RELEASE_NOTES_0.9.1_P5_RC5.md)。RC4 两个 ZIP 摘要与 §160 一致。

开发机全新启动、包内依赖与四库驱动通过。可信 0.9.0 r4 到 RC5 的跨版本升级和回退通过。独立使用 RC4 Full 到 RC5 的同版本候选升级并回退通过，标记与驱动状态相符。真实数据库 E2E、无系统 Python、物理断网以及该主机正式跨版本门禁为 NOT_EXECUTED。P5 沿用 §157 已关闭范围。

受控清单 V0.9.1/Release/PORTABLE-UPDATE-001/20261126-rc5/manifest.json，SHA-256 为 88a5bdbcc8d9511c1b15ea7e166dff1776e32d95631893833fef255063be1c28。共 38 份、485381 字节，复制前后逐文件校验及受控 ACL 通过。归档为同盘副本。

## 162. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-02 — MySQL 阻塞整改 — 2026-11-26

从 §161 的 RC5 工作区增量实施，HEAD 622cc199468f957fec8da9f12c3aaf251fbe101c。P0-01 原始四库样本见 RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261126-p0-01。MySQL 8.x 以 ENGINE 与 ENGINE_LOCK_ID 关联双方锁，保留各锁对象、索引、分区、类型、模式和状态，省略 LOCK_DATA。MySQL 5.7 使用 REQUESTING_TRX_ID/BLOCKING_TRX_ID 和 legacy 资源列，独立 route 未改。事务校验连接、线程、事务号及可见起点。直接父节点及会话数去重，逐锁证据独立保留。截断时标候选根，抑制终止参考。历史为已完成的连接级事件上下文，事务归属未证实。

**ISOLATED_OFFLINE_TEST。** 全仓 2454 passed、2 skipped、1 deselected、0 failed，比 RC5 增 7。两项既有跳过不变，排除真实 system 用例。31 项专项复核包含 RC5 PyMySQL 1.1.3 析构回归。Ruff、Strict MyPy、Registry 120 项和 git diff --check 通过。离线覆盖多父、多锁去重、2000 行截断、对象不可得、权限失败、连接复用、历史身份和版本投影。

**WINDOWS_LOCAL_REAL_E2E。** 正式预检通过后仅使用已核验 mysql84 / MySQL 8.4.11 Docker 实例。独立实验室工作连接通过两个短时 SELECT FOR UPDATE 锁定同一 Sakila 样例行，Toolkit 使用既有非高权限监控账号。未修改数据库参数、对象、权限或 consumer。第二次同次 JSON/HTML 样本开始于 2026-11-26T15:29:42.129805+00:00，323 为 Sleep 根，324 等待。根事务年龄 2 秒，InnoDB 等待 2151 ms，资源 sakila.language / PRIMARY / RECORD，等待模式 X,REC_NOT_GAP，双方锁状态 WAITING/GRANTED。Performance Schema waits consumer 关闭，报告整体 PARTIAL，InnoDB 阻塞证据仍可用。历史 consumer 取得 4 条会话事件并核对连接、线程、事件身份，未归因成持锁 SQL。原始 JSON 重渲染 HTML 验证上述核心字段、时长和历史限定，两次都确认测试线程、事务、锁为零。MySQL 5.7 实机 NOT_EXECUTED。

P0-02 受控清单 V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261126-p0-02/manifest.json，SHA-256 2217d9e1fcb91777434f8242c4f06ee5b04ccee106aa6cb896b0135fdcbd73c0，20 文件共 528769 字节，受保护 ACL，复制前后逐文件验证。source-context.json 包含产品修改及验收夹具摘要。原始 RC5 Full/Update 摘要与 §161 一致。

最终展示复核补录：关系视图中的截断根节点也统一标为候选根。修改后 147 项定向及全仓 2454 passed、2 skipped、1 deselected 再通过。以现有 8.4.11 原始 JSON 在最终工作区重新渲染，核验核心锁、时长、历史归属限定及凭据别名脱敏。采集和分析源文件在实机之后未变动。补充清单 V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261126-p0-02-final/manifest.json，SHA-256 cfc898337ca39919c11ba30026f3bed04ba879c3513ba847f743dd5bf290e338，3 份共 106751 字节。原同次实机 JSON/HTML 保留。

## 163. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-03 — PostgreSQL 阻塞整改 — 2026-11-27

基于 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 及现有工作区增量。原生边保留返回序号、重复、PID 0、采样时间与双方身份。统计按唯一 PID 计算。按观察到的 PID 绑定有界 `pg_locks` 查询。持锁阻塞需要同一原生资源和已授予冲突锁，队列阻挡需要同资源冲突请求和可佐证的等待次序。身份、时间、权限或采集不完整的情况保留未知。事务年龄按 PID、backend_start、xact_start 和可取得的数据库身份关联，ClientRead 独立于锁等待展示。

PG13 查询不引用原生 waitstart，锁等待时长保持未知，缺少队列时间依据时保留未知关系。PG14–18 使用 waitstart，NULL 保留未知。跨数据库关系显示原生 OID，目录解析仅限当前数据库。顺序快照会受锁状态变化影响，采集截断时根标记为候选，人工处置仅供复核。查询与报告未修改 MySQL 或 Oracle 专有采集实现。

**ISOLATED_OFFLINE_TEST**。16 项新增，167 项定向通过，包含 RC5 PyMySQL 1.1.3 清理与 P0-02 回归。全仓 2470 passed、0 failed、2 skipped、1 deselected。跳过项为 Windows 无 POSIX 权限位和当前令牌不能创建符号链接，取消选中为 system 实机用例。Ruff、Strict MyPy、122 条 Registry、Secret Scanner（含 P0-03 未跟踪文件补扫）及 git diff --check 通过。历史 RC5 JSON SHA-256 `6379d5c244b41fcd1c83f4c8b4a379cb1e0ff604e738f50112b50f04a259f962` 的导出邻接图保留 3082 条边，根 556 重算直接 1、间接 78、总 79。原件未归档原生序号及重复，新增离线夹具另行验证。模拟 JSON、HTML、CLI 的硬锁、原生资源、时间和 ClientRead 已核对。

**WINDOWS_LOCAL_REAL_E2E，仅预检**。PowerShell Desktop 和项目虚拟环境通过 Docker 及目标门禁，`pg16` 正式预检为 READY，16.15，监控账号 NON_PRIVILEGED。2026-11-27T11:36:05.918271Z，独立实验室负载配置在权限核验时识别为特权角色，门禁终止。两组负载未建立锁和测试事务，实机 `transactionid`、`relation`、ClientRead、同次报告及独立清理观察均为 NOT_EXECUTED。PG13、实机软阻塞、预备事务和并行重复 PID 仍未验证。恢复需已授权的非特权 `pagila` 负载角色，具备目标夹具所需权限，无需调整监控权限或数据库设置。

受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/P0-03/manifest.json`（[验收证据归档指南](../EVIDENCE_ARCHIVE.md)），SHA-256 `830627e64ffeb5da7db6bf128a2333bbaad73154d3e43855cd75fc7030147d6a`。18 份共 185699 字节，受限 ACL，逐文件校验通过。清单包括采集版本范围、脱敏预检、停止记录、离线三件套、Registry SQL 和代码文件摘要。同盘归档。RC5 Full/Update 原始 ZIP 摘要分别为 `2480cf3d5ca10a06d1eadaf34713b6caf49a806f85721c7369ad2d5bc2936540`、`42ef3e6e08f9aea52ed4b8ef3643433a36ba2f177de27d0ef5b8c49a32758f2a`，与历史一致。

**客户端来源补充验收，ISOLATED_OFFLINE_TEST。** 复用 PostgreSQL 16.15 历史同次报告 `reports/pg16_slow_20261127_195527.json` 和 `reports/pg16_slow_20261127_195527.html`（采集开始 2026-11-27T11:55:25.447275Z）。原 JSON 的会话和事务行有源端口，根、根 Finding、人工身份及 HTML 根详情漏传。修复使用已采集字段补全根和已核验会话身份；中间阻塞者及等待者在会话详情和有身份依据的候选项中显示来源。JSON 保留原值，HTML 和 CLI 按 IPv4 或带方括号的 IPv6 显示数据库观测对端，区分主机名未解析和无 TCP 端口。以原生边的 PID、backend_start 和已有数据库身份校验归属，保留事务身份及 recheck_required。未变动 Registry、权限或数据库配置。

新增七个用例，174 项定向通过；全仓 2477 passed、0 failed、2 skipped、1 deselected，跳过与排除原因同上。Ruff、Strict MyPy、Registry 122 条、Secret Scanner（含修改、新测试及回放补扫）、git diff --check 通过。离线回放从 3082 条原生边核对 80 个会话身份和最终五条候选；根身份在 JSON、Finding、人工处置、HTML 和 CLI 中一致，原始 JSON、HTML 的 SHA-256 已复核。受控补充清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/P0-03/20261127-client-source-824a3a54/manifest.json`，SHA-256 `7cf3ffa44ea524ebaaef45ef9aaae78580e805a254bd0a5231f14db381540966`，9 份共 13056502 字节，ACL 与逐文件校验通过。本次未连接数据库，历史样本回放属于离线证据，修复后 PG16.15 受控锁场景、同次报告与独立清理继续 NOT_EXECUTED。

**审查整改，ISOLATED_OFFLINE_TEST。** PostgreSQL 阻塞及事务要求 PID、backend_start、datid 完整一致，事务再核对 xact_start。候选按已核验后端身份合并。完整原生关系及顺序保存在 JSON，阻塞页以单一主节点、多父引用和折叠附录浏览；根默认展开，每个父节点默认显示前三个直接子节点。Incident、HTML、CLI 的最长锁等待只使用身份和时间经过校验的原生记录，并按等待者与锁标识去重。阻塞图、可选锁与事务分别标注完整性。缺少 hostname 时按可见范围省略。锁对象在当前数据库或共享目录中解析，跨库优先说明数据库身份与原生 OID。单次目录读无法确定对象消失还是不可见。既有权限与采集预算保留。PG13 为兼容分支，无 waitstart；PG19 没有已验证路由。

新增 22 个专项用例，213 项定向通过。最终全仓 2499 passed、0 failed、2 skipped、1 deselected，跳过及实机用例排除理由同前。首轮全仓发现一个旧分诊夹具缺少 datid，补充真实合约字段后，第二轮出现便携版升级测试的 Windows 进程状态不可核验，保持该测试断言并在同等隔离条件下整仓复验通过。Ruff、Strict MyPy、Registry 122 条、Secret Scanner（含 16 个候选输入及三件套补扫）与 git diff --check 通过。使用此前 16.15 的同次 JSON 离线重绘，根 PID 208 的直接、间接、总影响仍为 1/78/79，原生边 3082 条、主节点 80 个、有效等待 79 个，最长锁等待 8415 ms 在三件套一致。前述 RC5 样本根 PID 556 是独立基准。

**WINDOWS_LOCAL_REAL_E2E，仅预检。** 2026-11-27T15:09:37.364430Z，已核验 Windows PowerShell Desktop、项目虚拟环境、单一 `pg16` test 资产。正式预检通过，PostgreSQL 16.15（160015），监控账号 NON_PRIVILEGED。独立负载配置仍被判定为特权角色，门禁在发出测试锁前停止。本轮 transactionid、relation、多父、waitstart、ClientRead、客户端来源、锁对象解析及同次报告和独立清理证明为 NOT_EXECUTED。恢复需可用的已授权非特权实验室负载身份。

受控补充清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/P0-03/20261127-review-dag/manifest.json`，SHA-256 `2a7333ced477cce2d270b136ed4109990d17fac80405a9db450bb103a7f9e4be`。14 份共 20532641 字节，含候选源码摘要、离线与宿主机范围、历次异常测试日志、回放和脱敏预检。ACL 和逐文件哈希通过，同盘副本。

**最终验收前置核查，WINDOWS_LOCAL_REAL_E2E 只读角色检查。** 2026-11-27T15:54:49.432151Z，在原生 Windows PowerShell Desktop、项目虚拟环境和既有非特权 `dba_monitor` 下核验同一 `pg16`（160015）。`pg_roles` 未发现 `dba_rc6_load`，现有负载配置指向另一角色。该角色的直接属性 `rolsuper`、`rolcreaterole`、`rolcreatedb`、`rolreplication` 均为真，任一即可触发 Python 门禁；另有 `rolbypassrls`，但不属于当前四项门禁。其 `rolinherit` 为真，`pg_auth_members` 未观察到直接或传递成员边，门禁原因可归于直接属性。

现有验证器将行锁、表锁、多父及 OID 校验硬编码到 `pagila.public.actor`，表级 `ACCESS EXCLUSIVE` 需要表级授权，超出本轮专用 Schema 范围。停止于前置核查。管理员审批建议使用专用 Schema 和预置单行测试表，以独立普通登录获得目标库 `CONNECT`、专用 Schema `USAGE`、单张表 `SELECT` 和表级 `UPDATE`，并验证角色成员关系和有效权限。夹具改为专用对象后再运行。原监控身份、安全门禁及授权未变动。本轮未启动锁场景，原生场景证据、同次 JSON/HTML、对象清理及独立清理证明均为 NOT_EXECUTED。

受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/P0-03/20261127-role-audit-4d6b/manifest.json`，SHA-256 `cf628750c88d27e81821a63990f47f418085952ad1731fcc422d17f9b14b6248`。5 份共 23811 字节，ACL 与逐文件 SHA-256 核验通过，同盘副本。

**2026-11-28 最终实机验收，WINDOWS_LOCAL_REAL_E2E。** 用户批准使用两个既有身份及原 Pagila 夹具。本轮只改验收入口与验证器。由原生 Windows PowerShell Desktop 和项目 `.venv` 执行，正式预检为 READY，版本为 PostgreSQL 16.15（160015）。分别核验 `current_user`、当前数据库、版本、连接目标和服务器启动身份。Toolkit 的既有凭据存储只提供只读非特权 `dba_monitor`，其连接数据库为 `postgres`。已授权的既有超级用户只在 `pagila` 建立有界锁负载，使用用户确认的原本地实验室配置，通过静态读取器在建连回调中使用独立密码。未创建角色、修改权限或数据库配置。

最终同次采集于 2026-11-27T16:24:32.135254Z 至 16:24:35.485977Z（北京时间 11 月 28 日 00:24）。在 `pagila.public.actor` 上，transactionid 的持有者 924、等待者 925，`ExclusiveLock → ShareLock`，1420 ms；relation 的持有者 927、等待者 928，`AccessExclusiveLock → AccessShareLock`，1435 ms；多父的持有者 930、931 和等待者 932，两个 `AccessShareLock → AccessExclusiveLock` 关系，1465 ms。每个根的直接、间接、总影响均为 1/0/1，整个多父场景只有一个受阻会话。独立监控证据与同次 JSON、HTML、CLI 核对 PID、backend_start、事务起点、IP、端口、数据库、用户和 APP，验证 ClientRead、锁身份、模式、授予状态、waitstart 和持续时间。relation 的表身份通过夹具 OID、原生锁 OID 和数据库身份核对，产品报告显示跨库 OID 保留的预期状态。

独立 `dba_monitor` 逐场景核对测试连接、活动请求、未结束事务、锁残留和前后预备事务均为 0，回滚错误为 0。首轮 transactionid 已通过；relation 的原生观测 JSON 将 OID 表示为字符串，触发验证器严格比较失败，两组都确认清理。保留首轮失败记录，将观测投影转换为整数后全量复验，三组均通过。未覆盖新的 PG13/19 场景或同库目录解析。

本轮定向 199 项通过，含 RC6 PG/MySQL 及 PyMySQL 非缓冲清理。全仓 2499 passed、0 failed、2 skipped、1 deselected。Ruff、Strict MyPy、Registry 122 条、Secret Scanner（含实机文件和入口补扫）和 git diff --check 均通过。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/P0-03/20261128-final-live-9b85/manifest.json`，SHA-256 `eb583baba8277916ec7f3a097061a51b920092ff7f96ae639de9126a710b3d1f`。49 份、1350109 字节，包含两轮原始证据、清理、工作区摘要和门禁日志，ACL 和逐文件 SHA-256 通过。同盘副本。


## 164. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-04 — Oracle 阻塞诊断离线审计 — 2026-11-28

**ISOLATED_OFFLINE_TEST。** [审计与整改方案](../design/rc6-p0-04-oracle-blocking-audit-20261128.md) 记录 Registry 到 JSON、HTML、CLI 和人工处置的数据链路。Oracle 基本阻塞关系有历史证据，原生锁明细、锁与事务关联、等待时长和多次采样身份存在缺口。11gR2 SQL 路由与 Thin 驱动实际可连接版本分别评估。12.2 SE2 设计保持普通动态性能视图，不引入付费诊断包。

2026-11-28 11:49（UTC+08:00）归档审计证据。当前审计基准为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 加既有工作区改动，源码与测试摘要见清单。§154 的 21 份限定 Oracle 26ai Free 文件和 P0-01 的两份 RC5 Oracle 报告逐文件大小和哈希相符。RC5 JSON 原生边 99 条，根 SID 177 的直接、间接和总影响为 99/0/99，原生锁明细未取得。§154 认可范围及缺口沿用原记录。

定向测试在沙箱默认临时目录首轮 254 passed、1 failed，失败位于报告文件创建。用工作区内隔离目录复验，255 passed。Registry 校验 122 个脚本通过。未改动产品代码。Oracle 新阻塞验收、11gR2 和 12.2 SE2 实机均为 NOT_EXECUTED。等待人工审阅实施方案。

受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-04-audit-d2d06510/manifest.json`，SHA-256 `820f29db4d3c71f0ea8d74b44529ffd4270c3ab0a45a3fcf6fd20819a0b4c428`。3 份共 19587 字节，ACL、逐文件大小和 SHA-256 均已校验。同盘副本。

## 165. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-04 — Oracle 阻塞诊断实施与限定实机验收 — 2026-11-28

[四库阻塞诊断交付范围](../PROJECT_RULES.md#四库阻塞诊断交付范围) 为权威规范。§164 保留原审计与更详细方案。实施使用独立的 V$SESSION 基础边，另用可选 V$LOCK 核验同一实例、容器、会话与等待身份。TX/TM 仅解析可可靠归属的表，保留原生资源和解析状态。当前等待时长来自 WAITING 会话，保留微秒原值。根会话当前与上一条 SQL 使用已核验会话与子游标身份，既有限长与脱敏保留。已关联事务使用 START_DATE 与身份核验后的年龄。

**WINDOWS_LOCAL_REAL_E2E，Oracle Free 26ai 23.26.3.0.0，FREE/1，FREEPDB1/3。** 原生 Windows PowerShell Desktop、项目虚拟环境、单一 oraclefree test 资产预检 READY。正式 CredentialResolver 及 Toolkit 均使用既有非特权 dba_monitor。Docker 内现有 SYS 仅对预置独立夹具持锁，未创建账号、授权、修改业务数据或终止会话。

- TX 正式采集始于 2026-11-28T04:31:58.392211+00:00。根 SID 218/SERIAL# 49882，两个等待者 SID 205/39，直接/间接/总影响 2/0/2。原生 TX 资源 589857/1966，持有/请求 6/6。等待 544.675/548.974 ms。根当前为客户端等待，验证已关联未结束事务年龄及根上一条 SQL。监控目录无法确认表名，保留对象 ID 79485 和原生锁资源。
- TM 首轮有等待边与 312.130 ms，原生观察未取得请求锁行，可选查询没有配对。独立清理通过。保留首轮验证未通过及部分证据。TM 单场复核正式采集始于 2026-11-28T04:33:28.238233+00:00。根 218/54778，等待者 51/65474，影响 1/0/1，原生 TM 79485/0，持有 6、请求 2，等待 274.244 ms。只读独立观测核对双方模式及资源。保留可见锁与目录表名缺失的区别。
- 两组通过样本均验证同次 JSON、HTML、CLI。两轮逐场独立核验连接、事务和锁残留均为零。负载等待者按预设等待上限返回，持有者自然 ROLLBACK 并退出。最终 HTML 对本地会话原生 PORT=0 省略源端口字段，用两份通过实机 JSON 重绘并核对，原始报告保持原样。
- 12.2 SE2、11gR2、RAC 和跨容器实机 NOT_EXECUTED。11gR2 保留基础 Registry 路由。监控账号未取到表名情况下的降级已实机覆盖，解析成功路径有离线夹具证据。发布范围仅限本节列明场景。

**ISOLATED_OFFLINE_TEST / Windows 宿主机离线。** Oracle、RC6 MySQL、PostgreSQL、PyMySQL 清理及报告相关定向 323 passed。全仓 2504 passed、0 failed、2 skipped、1 deselected。跳过分别为 Windows 下无 POSIX 权限位和测试进程无法创建符号链接，system 实机测试显式排除。沙箱首轮 2480 passed、24 failed，凭据 ACL 和 PowerShell 授权受隔离影响。宿主机并发复验一次出现 MySQL CLI 日志错误，串行复验通过。Ruff、Strict MyPy（83 源文件）、Registry（122 脚本）、Secret Scanner（Git 索引和 54 份工作区/证据补扫）与 git diff --check 通过。

受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-04-delivery-6f98/manifest.json`，SHA-256 `edeb253bc1e296794a5abe2eff9ec3b619e4374fd2ece7e9ef6b27f2051b762d`。50 份共 733460 字节，ACL、逐文件大小与 SHA-256 通过。同盘副本。清单记录本次最终工作区源码与测试哈希，实机原件按各次实际采集时间记录。P0-05、P0-06、P0-07 待单独指示。


## 166. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05 — 四库共享阻塞关系模型离线验收 — 2026-11-28

**ISOLATED_OFFLINE_TEST。** [模型设计](../design/rc6-p0-05-shared-blocking-model.md) 定义采样、实例和原生会话身份，BLOCKER → BLOCKED 关系，分离关系与原生资源记录，按唯一可达会话计算直接、间接和总影响。模型保留完整、部分、失败、未知四类采集状态。迭代算法区分实际环和受环影响的下游。候选根与原生未解析上游保留不确定性。

四库 Slow 由既有 Registry、Adapter、Collector 供给，增加 `details.shared_blocking_graph` 并保留原生和旧 JSON 字段。PostgreSQL 保留多父、并行重复和 PID 0，MySQL 保留同一关系的不同锁资源，Oracle 保留跨实例键和全部直接父节点，SQL Server 保留请求身份和特殊负数阻塞者。已确认的生命周期冲突隔离，同时保留原生观测。既有 HTML 和 Incident 影响力使用共享计数。

四库脱敏/合成 JSON 与实际 HTML 渲染计数一致。历史脱敏 PostgreSQL PID 556 夹具在共享模型中保留 3082 条原生边，直接/间接/总影响 1/78/79，缺少会话细节时仍是候选根。SQL Server 原固定拓扑维持根下游 99 和中间阻塞者下游 98。新增 19 项用例。中间复验发现分诊中复用 PID 的独立候选排序及既有 SQL Server TOP 角色列回归，保留原有断言并修复。

最终定向 389 passed。Windows 宿主机全仓离线 2523 passed、0 failed、2 skipped、1 deselected。跳过为 Windows 上无 POSIX 权限位及测试进程无法创建符号链接，按门禁显式排除 system 实机测试。Ruff、Strict MyPy（84 个源文件）、Registry（122 个脚本）、索引 Secret Scanner、工作区与合成报告补扫及 git diff --check 通过。新实机 E2E 为 NOT_EXECUTED，未替代 §§162–165 的既有证据。未修改采集 SQL、权限或布局。

受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-05-offline-6f98/manifest.json`，SHA-256 `e5d957d9a0e0515bfd9bfa866cd00f8a7b14b70031657f8eca3b5cf979c19f8b`。22 份共 478822 字节，ACL 和逐文件大小及 SHA-256 已核验。同盘副本。清单记录最终工作区和验收用例摘要。等待人工审阅，未开始 P0-06、P0-07。


## 167. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX — 独立审查缺陷离线整改 — 2026-11-28

对照 [共享阻塞模型设计](../design/rc6-p0-05-shared-blocking-model.md) 和 §166 独立审查。原审查受控清单位于 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-05-independent-review-9b71/manifest.json`，保留其 FAIL 结论。下列结果等待新一轮独立复审。

- **P0-1 PostgreSQL 身份优先级。** `dba/postgresql_blocking.py`、`dba/postgresql_slow.py` 和 `dba/blocking.py` 先比较两边可见的身份字段，再检查必需字段是否齐全。PID 8 的 datid 缺失且 backend_start 冲突标记 IDENTITY_CONFLICT。相反的缺失/冲突组合也得到同样结果。原生边保留，不借用新会话的 SQL、事务或来源。
- **P0-2 共享拓扑。** 四库 Slow 分析器及 `dba/incident.py`、`dba/presentation.py`、`dba/reporting/presenters.py` 读取共享拓扑和影响量。JSON 兼容字段从共享结果投影。对同一 PostgreSQL 冲突反例，JSON、HTML、CLI 和 Incident 均没有可信根或影响数。无共享图字段的历史报告保留旧回放路径。
- **P0-3 MySQL 原生身份。** `dba/mysql_slow.py` 比较阻塞边与活动会话的 THREAD_ID、可见事务号及独立验证的事务证据。连接号相同、线程号缺失且事务 401 与 999 冲突时，禁止绑定。事务一致但线程证据不足时标记 IDENTITY_INCOMPLETE。5.7 legacy 和 8.x 的原生投影不变。多条资源记录保留来源，未核验记录不计入可信关系。Sleep 事务及 consumer 降级回归通过。
- **P1-1 人工处置资格。** `dba/slow.py`、其他三库分析器及 `dba/incident.py` 用共享图检查核心完整性和根身份，再应用引擎自身的会话和事务条件。58 阻塞 56 而 56 身份缺失时保留候选及只读复核，抑制终止参考。核心已核验且只有可选锁查询失败时，基础结果独立可用。
- **P1-2 资产溯源。** `dba/blocking.py` 及四库 Slow 入口核对 `CollectorResult.database_id`。同编号但不同资产的核心样本隔离并记为 CollectorAssetMismatch。外来可选锁证据单独隔离，不改变独立可用的同资产核心图。

**ISOLATED_OFFLINE_TEST。** `tests/test_rc6_shared_blocking_fix.py` 首批 17 项在修复前 9 failed、8 passed，交付时共 22 项。覆盖身份冲突优先、四渠道一致、两代 MySQL、缺失/截断/可选权限失败的处置门禁、核心及可选资产隔离和历史回放。定向 499 passed。全仓 2545 passed、0 failed、2 skipped、1 deselected，较 §166 增加 22 项。Windows 无 POSIX 权限位和当前进程不能创建符号链接各跳过 1 项。按离线门禁排除 system 实机项。Ruff、Strict MyPy（84 个源文件）、Registry（122 个脚本）、索引 Secret Scanner 和工作区补扫、git diff --check 通过。

**P2 延后。** 现有 SQL Server 兼容图和共享图各做一次影响计算。合成链 1,000 / 2,500 / 5,000 条边，三次重复的旧图中位数为 0.048 / 0.293 / 1.195 秒，共享图中位数为 0.065 / 0.372 / 1.570 秒。两段中位数之和约 0.113 / 0.665 / 2.765 秒。这是离线计算成本，缺少真实诊断总耗时或生产瓶颈证据。保留 Backlog 跟踪。

**真实数据库 E2E 为 NOT_EXECUTED。** §§162–165 的 MySQL 8.4.11、PostgreSQL 16.15、Oracle Free 26ai 等历史范围及 SQL Server 既有证据不变。MySQL 5.7 本轮仅离线。未修改 Registry SQL、权限、采集预算或发布物，未启动 P0-06。

2026-11-28T19:57:46+08:00 归档。代码基准为 main HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 加工作区文件，清单记录 449 份源码、SQL、测试及项目测试配置文件的摘要。受控清单位于 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-05-fix-42b7/manifest.json`，SHA-256 `30631be583fbd4a0f32126cff49515e39f055cc1179a5360846d68dd674a4188`。12 份共 23059 字节，ACL、逐文件大小及 SHA-256 校验通过。同盘留存。


## 168. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX2 — 共享阻塞消费者与归因完整性整改 — 2026-11-28

基线为 §167 和二轮独立审查 FAIL。二轮审查归档为 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-05-fix-review-d761/manifest.json`。本轮工作区 HEAD 为 main `622cc199468f957fec8da9f12c3aaf251fbe101c` 加清单中的源码与测试。11 份历史已存在的源码/测试文件改动和 1 份新增测试与上一轮 449 项工作区摘要核对。§167 和原独立审查证据保持原样。

- **P0-A PostgreSQL。** `dba/reporting/presenters.py` 的新报告活跃会话阻塞者和角色来自共享关系。8→9 生命周期冲突时，PID 9 主表无确定阻塞者，角色为未知；原生记录仍可在 HTML 附录及 CLI 找到并标为 IDENTITY_CONFLICT。PID 0 预备事务和无共享图字段的历史 HTML 回放单独通过回归。
- **P0-B SQL Server。** `dba/blocking.py`、`dba/slow.py` 核对请求起点与会话登录时间，明确冲突或无法核验时阻止来源回填。用共享关系引用的原生请求身份及两端生命周期投影已归因请求。SID 56 原请求开始 12:00:00、当前会话登录 12:00:03 时，原生阻塞者 58 保留，JSON 受阻请求为 0 且无 BLOCKING Finding，Incident 保留 WAITING_SQL，HTML 和 CLI 无确定阻塞者。旧请求的 HTML 来源卡、CLI 和 JSON 没有借用新会话用户、主机、程序或地址。额外覆盖缺少请求起点、同一 SID 多请求避免串位。涉及输出 `dba/incident.py`、`dba/presentation.py`、`dba/reporting/presenters.py`。
- **P1-C 完整性。** 采集器全成功但等待者身份缺失时，`blocking_graph_complete=false`，共享图和 Incident 的 `blocking_evidence_completeness=PARTIAL`。Incident 保留全局采集完整度语义，确认为 0、候选为 1，候选影响仅覆盖已观察子图。人工命令继续抑制。正向链 58→56→57 的直接、间接、总影响在 JSON、HTML、CLI、Incident 一致为 1/1/2。

**ISOLATED_OFFLINE_TEST。** 新增 `tests/test_rc6_shared_blocking_fix2.py` 的 6 项。既有正向夹具补齐 Registry 已有的会话登录及请求开始时间，原断言保留。最终扩展定向 645 passed；全仓 2551 passed、0 failed、2 skipped、1 deselected，较 §167 增 6 项。Windows 无 POSIX 权限位及当前令牌无法创建符号链接各跳过 1 项，system 实机显式排除。首轮全仓 6 failed，5 项为缺少新门禁所需生命周期字段的旧夹具，另 1 项为凭据库并发保存子进程在首次运行非零退出，最终全仓通过，首轮日志保留。Ruff、Strict MyPy（84 源文件）、Registry（122 脚本）、索引 Secret Scanner、12 文件工作区补扫和 git diff --check 通过。

四库真实 E2E **NOT_EXECUTED**。保留 MySQL 8.4.11、PostgreSQL 16.15、Oracle Free 26ai 等历史实机证据的原范围。保持 SQL 和权限契约。SQL Server 顺序 DMV 仍有快照间变化限制，P2 双路径计算继续跟踪。等待第三轮独立审查，P0-06 暂停。

2026-11-28T22:06:47+08:00 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261128-p0-05-fix2-c814/manifest.json`，SHA-256 `f517dd096ee4c22bf3e45c80b6fadfcd168987df7604b64db5cdfcae981dc006`。17 份共 29945 字节，目录及文件 ACL、逐件大小和 SHA-256 通过。清单包含 450 项代码、SQL、测试及配置摘要。同盘留存。


## 169. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX3 — 第三轮审查缺陷整改 — 2026-11-29

以主分支 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 和 §168 的工作区清单为基线。第三轮审查反例沿用原探测源码、JSON 与最终渲染证据。前三轮审查及 §168 历史记录保留。以下为 [共享阻塞模型](../design/rc6-p0-05-shared-blocking-model.md) 的本轮整改。

- **P0-1 SQL Server。** `dba/slow.py`、`dba/blocking.py` 在回填前核对请求、精确连接和会话的 SID 与登录生命周期。反向复用样本的旧用户名、旧 IP 和新端口不再拼接。冲突原生记录保留，排除可信归因。缺连接登录时间时不回填，时间和原生身份相符时仍通过。
- **P0-2 MySQL。** `dba/mysql_slow.py` 核对 PROCESSLIST_ID 和 THREAD_ID。根优先使用已核验会话 SQL，只有唯一匹配的请求可补齐活动根。Sleep 根当前 SQL 为空，历史 SQL 单列。错线程或缺线程留在原生请求证据中并标待核验，报告消费者及分诊不会把它归给当前根或等待者。
- **P0-3 Oracle。** `dba/oracle_slow.py` 独立核对基础边原生双方 SERIAL#、LOGON_TIME。任一缺失时原生边为 IDENTITY_INCOMPLETE，已观察子图为 PARTIAL，根为 ROOT_CANDIDATE。普通确认阻塞计数和人工终止参考均不由该边获得。按原 Registry 路由收集，可选锁记录无法补证原生身份。版本和许可契约保留。
- **P1-1 SQL Server。** 共享图中的候选在兼容 JSON、HTML 阻塞树、CLI 及 Incident 保持候选语义。无已核验父边时等待者角色未核验。关联字段与观察范围分别显示。
- **P1-2 PostgreSQL。** PID 0 从普通受阻会话和普通 BLOCKING Finding 中排除。JSON、HTML、CLI 和 Incident 使用共享 blocking_counts 的四项结果。原生观察、预备事务提示和其他未核验观察按条计数，已确认普通受阻会话按身份去重。纯 PID 0、混合与多条重复分别验证。

**CODE_COMPLETE** 为 Backlog 状态。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据范围。新增 `tests/test_rc6_shared_blocking_fix3.py` 的 15 个用例，原 13 个首批用例在修复前 11 failed、2 passed，另新增 Oracle 双字段缺失和 MySQL 活动根正向补齐。原实现的反例以归档探测重放，JSON、HTML、CLI、Incident 归因检查通过。扩展定向 660 passed，比 §168 增 15 项。最终全仓共 2569 项，2566 passed、0 failed、2 skipped、1 deselected，比 §168 增 15 项。Windows 缺 POSIX 权限位与当前令牌无法创建符号链接各跳过 1 项，system 实机显式排除。中间全仓遇到既有凭据库并发保存子进程非零退出，原失败日志保留；测试未记录子进程异常类别。最终全仓、原用例单独复验及同合规 pytest 临时目录下 3 组合成复核均通过。独立探测第一次使用的目录在 ACL 初始化阶段被拒绝，沿用通过的 pytest 临时目录完成复核。未修改凭据实现、安全断言或既有权限。

Ruff、Strict MyPy（84 源文件）、Registry（122 SQL 脚本）、索引 Secret Scanner、14 份改动源码与测试的工作区补扫及 git diff --check 通过。13 份既有源码与测试文件增量变更、1 个新增测试。正式文档同步 Acceptance、Backlog、Progress、项目现有 `docs/TODO.md` 和共享图设计。

**LIVE_VERIFIED 无新增项目。** 四库真实 E2E **NOT_EXECUTED**，历史 MySQL、PostgreSQL、Oracle 及 SQL Server 限定实机证据保持原范围。保留顺序采样的时序限制和 P2 开销观察。P0-06 暂停，等待第四轮独立审查。

2026-11-29T00:55:40+08:00 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-05-fix3-b216/manifest.json`，SHA-256 `d1ef103e05192729fb2d05ad8de57deff661685f2541ebddff4e5cc6c7371458`。40 份共 975991 字节。核验目录及副本 ACL、逐件大小与 SHA-256。记录 451 份工作区源码、SQL、测试及配置摘要，归档包含本轮改动源码、测试及第三轮审查探测原件。同盘留存。


## 170. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX4 — 第四轮审查缺陷整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 和第四轮独立审查 FAIL。审查报告保留在 `reports/rc6-p0-05-fix3-independent-review.md`。本轮没有覆盖既有工作区，没有提交，没有启动 P0-06。以下为 [共享阻塞模型](../design/rc6-p0-05-shared-blocking-model.md) 的本轮整改。

- **P0-1 SQL Server。** 请求带有 connection_id 时，必须有唯一连接记录，且请求起点、连接登录时间和会话登录时间属于同一代，才回填来源和端口。记录缺失为 IDENTITY_INCOMPLETE，不再退回旧 SID。登录时间缺失不拼接旧 IP 和新端口。原生边保留，图为 PARTIAL，根为 ROOT_CANDIDATE，Incident 不给出 KILL。同一代精确连接仍可关联。
- **P0-2 MySQL。** 当前 SQL 只接受已核验会话，或同时匹配 PROCESSLIST_ID 与 THREAD_ID 的活动请求。错线程和缺线程文本进入未归属观察，不进入当前执行 SQL。Sleep 根状态保持 Sleep；匹配线程的请求文本标为历史 SQL。JSON、HTML、CLI 对当前 SQL 与历史 SQL 使用同一归属。
- **P0-3 Oracle。** 原生边缺少 SERIAL# 或 LOGON_TIME 时，不把同 SID 会话或事务样本写进根身份、当前 SQL 或已确认事务。样本留在会话列表和独立观察。CLI 对缺失字段显示缺失。身份齐全的 `KILL SESSION '227,37872'` 仍然生成。12.2 SE2 与 26ai 路由未改。
- **P1-1 SQL Server HTML。** 横幅、会话身份表和受害表跟随共享图。候选根显示候选，部分图等待者显示待核验，影响口径写明已观察子图。
- **P1-2 PostgreSQL HTML。** PID 0 的分类是预备事务阻塞提示，不计入普通直接阻塞者个数。普通多父关系仍显示实际父节点数。无共享图的历史回放仍显示普通阻塞者。
- **测试数量。** §169 的 2569 是 2523+22+6+15 再加 2 skipped 和 1 deselected 的累加。FIX3 全仓日志没有 nodeid。第四轮对当时工作区的新鲜收集是 2558，少 11 个 passed。`tests/` 没有被配置漏收的 FIX 文件；差额不能还原成 11 个具体用例名。FIX4 新增 16 个收集项后，新鲜收集为 2574。
- **CP950。** `test_nested_pytest_failure_output_does_not_echo_driver_secret` 的子进程固定使用 UTF-8 输出，父进程按 UTF-8 解码，不用 `errors="replace"`，不增加 skip。秘密不回显断言保留。CP950 父环境和 `PYTHONUTF8=1` 均通过。
- **凭据并发。** 未修改凭据实现。FIX3 日志中的子进程退出码 1 仍是原始证据。本轮又串行复跑 3 次，退出码均为 0，不能宣称该并发失败已经解决。

**CODE_COMPLETE** 为 Backlog 状态。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

全仓 `pytest -m "not system"`：2571 passed、0 failed、2 skipped、1 deselected，合计 2574。Ruff、Strict MyPy（84 源文件）、Registry（122 脚本）、索引 Secret Scanner、git diff --check 通过。

本交付不是第五轮独立审查通过。P0-06 继续暂停。

## 171. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX5 — 第五轮审查缺陷整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第五轮独立审查结论为 FAIL，报告在 `reports/rc6-p0-05-fix4-independent-review.md`。本轮只修 Oracle 候选根身份投影和 MySQL 历史 SQL 展示，没有提交，没有启动 P0-06。以下为 [共享阻塞模型](../design/rc6-p0-05-shared-blocking-model.md) 的 FIX5 约定。

- **P0 Oracle。** `dba/incident.py` 第 750–754 行在 `oracle_unbound_blocker_keys` 中停止按 INST_ID+SID 回读会话样本。第 885–892 行的完整身份要求根对象自身具备 SERIAL# 和 LOGON_TIME。`dba/reporting/presenters.py` 第 2089–2092 行的 `pick()`、第 620–637 行的阻塞关系状态，以及第 2571–2574 行的根卡片，对未绑定候选根显示未采集，不继承其他会话的用户、主机、程序、状态或 SERIAL#。原生边保留为 IDENTITY_INCOMPLETE，共享图保持 PARTIAL，根保持 ROOT_CANDIDATE。Incident 恢复动作为空。同 SID 样本只留在标明“未用于补齐原生阻塞身份”的独立观察中。身份齐全时仍生成 `ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE`。
- **P1 MySQL。** `dba/reporting/presenters.py` 第 2224–2231 行把已核验的 `last_sql` 显示在根卡片，标题为历史 SQL，不是当前执行语句。`dba/presentation.py` 第 1058–1061 行在 Sleep 且没有历史 SQL 时写明未采集。错线程 SQL 不进入根卡片。活动会话的 `current_sql` 留在当前 SQL。
- **既有断言。** 全仓首次运行失败 `tests/test_rc6_shared_blocking_fix3.py::test_mysql_sleep_root_does_not_borrow_current_sql[101]`，类型为 AssertionError。原因是线程 101 的已核验历史 SQL 现在出现在根卡片。该断言已改为：匹配线程必须带“历史 SQL / 不是当前执行语句”标题；线程 999 和缺少 THREAD_ID 的文本仍不得出现在根卡片。首次日志保留，没有用它覆盖失败记录。
- **Secret Scanner。** `scripts/check_repository_secrets.py` 在 Git index 之外，增加未跟踪的源码、测试和配置后缀扫描。未跟踪夹具中的测试口令改为已有占位符 `<TEST_ONLY>`。

**CODE_COMPLETE** 为 Backlog 状态，等待第六轮独立审查。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

全仓首次：2577 passed、1 failed、2 skipped、1 deselected，合计 2581。修正上述断言后重跑：2578 passed、0 failed、2 skipped、1 deselected，合计 2581。四库与共享阻塞专项 409 passed。FIX5 文件 6 个测试通过。Ruff、Strict MyPy（84 源文件）、Registry（4 个资产、122 个脚本）、扩展后的 Secret Scanner、`git diff --check` 通过。UTF-8 与 CP950（`utf8_mode=0`，首选编码 `cp950`）下的嵌套 pytest 均通过。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-05-fix5/manifest.json`，SHA-256 `ddb0426572f784605ed471f3866995123d72ebf628899fdda1c899ffb1a37238`。同盘留存。

## 172. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX6 — 第六轮审查缺陷整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第六轮独立审查结论为 FAIL，报告在 `reports/rc6-p0-05-fix5-independent-review.md`。本轮只修 Oracle 事务归属和 MySQL 历史 SQL 来源，没有提交，没有启动 P0-06。以下为 [共享阻塞模型](../design/rc6-p0-05-shared-blocking-model.md) 的 FIX6 约定。

- **P0 Oracle。** `dba/oracle_slow.py` 的 `_verified_oracle_transactions` 只发布 INST_ID、SID、SERIAL#、LOGON_TIME 完整且唯一匹配的事务。未绑定候选根不进入该结果。`dba/reporting/presenters.py` 的 `transaction_text()` 不再按 SID 取第一条事务；没有核验结果时显示“事务归属未核验”，不展示 XID、年龄或开始时间。全局事务表对未核验记录标记“已观察，关联身份未核验”。完整身份仍生成 `ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE`。
- **P1 MySQL。** `bind_mysql_recent_history` 按 PROCESSLIST_ID 和 THREAD_ID 选择最大 EVENT_ID，写入根对象的 `last_sql`、来源、线程、事件和身份状态。HTML、CLI、JSON 和 Incident 读取这份结果。活动会话的 `current_sql` 不被历史记录覆盖。其他线程和缺失 THREAD_ID 不能补齐历史 SQL。
- **首次失败。** 全仓第一次运行 2592 passed、1 failed、2 skipped、1 deselected，合计 2596。失败项是 `tests/test_rc6_mysql_blocking.py::test_history_is_context_and_identity_mismatch_does_not_copy_sql`，类型为 AssertionError。页面不再包含“语句历史 consumer 未启用”，因为展示层停止自行读取 `recent_statements`。随后由分析层写入该原因，并在渲染前调用绑定。首次日志保留为 `pytest-full.log`。重跑为 2593 passed、0 failed、2 skipped、1 deselected，合计 2596。
- **专项。** FIX6 文件 15 个测试。此前专项运行里有两个断言失败：同 SID 多会话时没有根对象，以及根卡片标题改为新的历史 SQL 文案。修正断言后通过，没有放宽身份门禁。

**CODE_COMPLETE** 为 Backlog 状态，等待第七轮独立审查。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

Ruff、Strict MyPy（84 源文件）、Registry（4 个资产、122 个脚本）、Secret Scanner（Git index 与未跟踪源码、测试、配置）和 `git diff --check` 通过。UTF-8 与 CP950（`utf8_mode=0`，首选编码 `cp950`）下的嵌套 pytest 均通过。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-05-fix6/manifest.json`，SHA-256 `0a794c5403fe8736e9d27a119580f7eb01a7dfdeea7483d8ebb5ff83dc2660cc`。同盘留存。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-05-fix4/manifest.json`，SHA-256 `79b4eafc6d16405595e6c60843ed112be5f615f1ef7307dba75f98d12585ef96`。同盘留存。

## 173. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-05-FIX7 — 第七轮审查缺陷整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第七轮独立审查结论为 FAIL，报告在 `reports/rc6-p0-05-fix6-independent-review.md`。本轮只修 MySQL 历史 SQL 的生产调用链和重复 EVENT_ID。没有修改 Oracle 产品逻辑，没有提交，没有连接真实数据库，没有启动 P0-06。以下为 [共享阻塞模型](../design/rc6-p0-05-shared-blocking-model.md) 的 FIX7 约定。

- **生产调用链。** Slow CLI 在采集 `recent_statements` 之后调用 `build_slow_phase_report`，再调用 `publish_mysql_recent_history`，然后才生成优先级、Incident、JSON、HTML 和 CLI。阶段报告函数在结果里带有该 CollectorResult 时同样发布。`diagnose_slow` 使用同一个辅助函数。消费者读取根对象上的同一份 `last_sql`。
- **身份与歧义。** 必须同时匹配 PROCESSLIST_ID 和 THREAD_ID，并取最大 EVENT_ID。该事件编号对应多条不同 SQL 时标记 `AMBIGUOUS_EVENT_ID`，`last_sql` 为空，不按 SQL 文本或列表顺序任选。发布副本不保留这两段 SQL 文本。历史 SQL 标明为上一条记录，不是当前执行语句，也不是已证实的持锁语句。`current_sql` 保持当前语句。
- **首次失败。** 全仓第一次运行 2605 passed、1 failed、2 skipped、1 deselected，合计 2609。失败项是 `tests/test_sqlite_credentials.py::test_product_concurrent_saves`，AssertionError `assert 1 == 0`：一个并发子进程退出码不是 0。该失败与历史 SQL 改动无关。单项重跑通过。首次日志保留为 `pytest-full.log`。重跑为 2606 passed、0 failed、2 skipped、1 deselected，合计 2609。
- **专项。** MySQL 历史 SQL、Slow 阶段报告、四库共享阻塞以及 Oracle、PostgreSQL、SQL Server 专项合计 483 passed。FIX7 文件通过实际的 `build_slow_phase_report` 入口验证，不把直接调用绑定函数当作生产链路通过。

**CODE_COMPLETE** 为 Backlog 状态，等待第八轮独立审查。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

Ruff、Strict MyPy（84 源文件）、Registry（4 个资产、122 个脚本）、Secret Scanner（Git index 566；未跟踪 43，其中源码、测试和配置 30）和 `git diff --check` 通过。UTF-8（`utf8_mode=1`，首选编码 `utf-8`）与 CP950（`utf8_mode=0`，首选编码 `cp950`）只各运行了 `test_nested_pytest_failure_output_does_not_echo_driver_secret`，各 1 passed。这不是全仓双编码回归。全仓只在当前进程默认编码下运行了首次和重跑。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-05-fix7/manifest.json`，SHA-256 `7cdd6e54fd70c000736af00f9231372a0b57742326133974df12600cb23af995`。同盘留存。

## 174. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — HTML 诊断工作台 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第八轮独立审查结论为 PASS，报告在 `reports/rc6-p0-05-fix7-independent-review.md`。本轮只改 HTML 展示，没有改共享阻塞模型、四库阻塞 SQL、身份核验或历史 SQL 绑定。没有提交，没有连接真实数据库，没有自动执行 KILL。P0-07 未启动。

- **阻塞树。** `dba/reporting/workbench.py` 读取已有共享图。每个会话只出现一次。多父关系写在“其他阻塞者”。直接、间接和总影响使用共享模型的数字，折叠子节点不改变这些数字。根节点默认展开。每个父节点先显示 3 个子节点，其余折叠为“……还有 N 个会话”。图不完整时角色是“根阻塞候选”。
- **页面。** 没有证据的“未采集”“未知”“N/A”不再画进根卡片。最长锁等待没有已确认值时不显示。锁资源板只展示已采集对象；没有表名时保留原生资源。完整会话表和下游明细收进折叠区。人工处置仍使用现有门禁，不新增终止语句。
- **首次失败。** 全仓第一次运行 2614 passed、2 failed、2 skipped、1 deselected，合计 2619。失败项是 PostgreSQL 树摘要仍查找旧的 `影响会话数 …</summary>`，以及 SQL Server 阻塞区仍查找“直接阻塞者”。这两处是展示文案变化，共享图数字没有改。首次日志保留为 `pytest-full-first.log`。重跑为 2616 passed、0 failed、2 skipped、1 deselected，合计 2619。

**CODE_COMPLETE** 为 Backlog 状态，等待人工审阅。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

Ruff、Strict MyPy（85 源文件）、Registry（4 个资产、122 个脚本）、Secret Scanner（Git index 566；未跟踪 45，其中源码、测试和配置 32）和 `git diff --check` 通过。本轮没有另跑 UTF-8 与 CP950 全仓。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-06/manifest.json`，SHA-256 `ba3d6d54a73592f0439e9cba3409b6b31b092c715ac5e35ed197b3d5208767d5`。同盘留存。

## 175. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06-FIX1 — HTML 展示整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第九轮独立审查结论为 FAIL，报告在 `reports/rc6-p0-06-independent-review.md`。失败原因是 P0-2：根卡片已经隐藏占位值，诊断概览、当前 SQL、会话抽屉、资源信号和其他卡片仍显示“未采集”“未知”。审查同时记录四项 P1。本轮只改 HTML 展示和必要测试。没有改 `dba/blocking.py` 的共享图算法、四库阻塞 SQL、身份核验、人工处置门禁或 MySQL 历史 SQL 绑定。没有连接数据库，没有执行 KILL，没有提交。P0-07 未启动。

- **P0-2。** 慢报告展示层用 `_evidence_value()` 判断字段值是不是精确占位。精确的空值、“未采集”“未知”“N/A”“待开发”不生成字段行；整张卡片没有有效字段时不生成卡片。带原因的句子继续显示，例如“未采集（原因：……）”“本次未采集锁 DMV。”“语句历史 consumer 未启用”“事务归属未核验”。JSON 原始证据不改。四库预览在 `id="session-appendix"` 之前，`>未采集<`、`>未知</strong>`、`>未知</dd>` 和 `>N/A<` 都是 0。
- **P1-1。** PostgreSQL 锁资源板只使用已经关联的 `waiting_lock`。没有锁对象的阻塞边不生成空行。没有任何锁证据时不显示锁资源板。阻塞树仍保留原生阻塞关系。预览由整改前的 3 行锁表变为不显示锁板。
- **P1-2。** SQL Server 已核验请求的 `wait_resource` 进入锁资源板。只接受 `LCK_` 等待或 `KEY:`、`PAGE:`、`OBJECT:` 等锁资源前缀。表名只来自已解析的锁对象，不从资源字符串猜测。请求开始早于登录时间的 SID 复用被 `sqlserver_request_identity` 排除。`PAGEIOLATCH` 不进入锁板。SQL Server 预览的锁板现在包含 `KEY: 5:72057594043105280 (abc)`。
- **P1-3。** 根角色只从 `shared_root_role()` 读取。完整图且根身份不是冲突时显示“根阻塞”。`PARTIAL`、`ROOT_CANDIDATE`、截断和 `IDENTITY_CONFLICT` 显示“根阻塞候选”。诊断结论、阻塞树、根卡片和会话列表使用同一函数。四库完整预览里“根阻塞候选会话”为 0。终止命令是否生成仍由原有门禁决定。
- **P1-4。** 根身份卡片不再重复影响数量。阻塞树保留谁阻塞谁以及直接、间接、总影响。锁资源板保留对象、持有模式和请求模式。会话卡片保留用户、主机、事务和 SQL。锁解析卡片仍保留“本次未采集锁 DMV。”以及已经解析的对象路径和模式说明，因为这些句子不在锁资源板的列里。下游明细仍在折叠区。
- **首次失败。** 全仓第一次运行 9 failed、2611 passed、2 skipped、1 deselected，合计 2623。日志保留为 `pytest-full.log`。失败来自占位过滤把“语句历史 consumer 未启用”和“本次未采集锁 DMV。”一起藏掉，以及端口状态测试仍要求精确的“未知”“未采集”。随后一次运行 1 failed、2619 passed、2 skipped、1 deselected，日志保留为 `pytest-full-final.log`：采集失败时的活动请求 KPI 被整卡隐藏，页面仍有“活动请求采集失败”。最终运行 2620 passed、0 failed、2 skipped、1 deselected，合计 2623，日志为 `pytest-full-accepted.log`。中间一次 2620 passed 保留为 `pytest-full-rerun.log`，它早于最后的计划状态和 KPI 调整，不作为最终结果。

**CODE_COMPLETE** 为 Backlog 状态，等待第十轮独立审查。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。

Ruff、Strict MyPy（85 源文件）、Registry（4 个资产、122 个脚本）、Secret Scanner（Git index 566；未跟踪 45，其中源码、测试和配置 32；findings 0）和 `git diff --check` 通过。本轮没有另跑 UTF-8 与 CP950 全仓。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-06-fix1/manifest.json`，SHA-256 `1654388d832457b482d7f312291cf6b5415d16bfeb4930b2fb9f4438fe000452`。同盘留存。

## 176. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06-FIX2 — 第十轮审查缺陷整改 — 2026-11-29

基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c`。第十轮独立审查结论为 FAIL，报告在 `reports/rc6-p0-06-fix1-independent-review.md`。本轮只改 HTML 展示和必要测试。没有改共享阻塞图算法、四库阻塞 SQL、身份核验、MySQL 历史 SQL 绑定或 Oracle 终止参考门禁。没有连接数据库，没有执行 KILL，没有提交。P0-07 未启动。

- **版本。** 没有有效版本证据时，实例芯片只保留数据库类型，不再写「版本未知」；实例信息里的版本字段也不生成。已采集的版本仍按原样显示。JSON 里的 `version` 不改。
- **请求标题。** 有请求编号时仍是「会话 N / 请求 M」。没有请求编号时省略请求部分，不再写「请求 未知」。不生成编号，也不借用其他会话的编号。
- **KEY。** 锁资源板继续展示原生 KEY。同一字符串不再出现在「锁对象与影响范围」卡片和诊断概览证据芯片。解析卡片仍保留「本次未采集锁 DMV。」等独立结论。等待者自己的等待资源列和附录等待分析仍保留这条资源。没有锁板时，卡片仍可显示原生资源。
- **长 SQL。** 超过 8 行或 480 个字符的 SQL 默认限制在约 8.5rem，可展开和收起。复制按钮的 `data-copy` 是完整文本。1920 和 1366 都没有页面横向溢出。
- **剪贴板。** **NOT_VERIFIED**。点击复制后，浏览器拒绝读取剪贴板；临时输入框粘贴后仍为空，页面提示「复制失败，请手动选中复制。」
- **首次失败。** 全仓第一次运行 1 failed、2627 passed、2 skipped、1 deselected，合计 2631。失败项是短 SQL 抽屉被多包了一层 `<code>`，`UPDATE fixture_rows` 从 1 次变成 2 次。日志保留为 `pytest-full.log`。修正后重跑 2628 passed、0 failed、2 skipped、1 deselected，合计 2631，日志为 `pytest-full-rerun.log`。

**CODE_COMPLETE** 为 Backlog 状态，等待第十一轮独立审查。不得登记 VERIFIED。**OFFLINE_VERIFIED / ISOLATED_OFFLINE_TEST** 为本轮证据。**LIVE_VERIFIED 无新增。** 四库真实 E2E **NOT_EXECUTED**。剪贴板写入未验证。

Ruff、Strict MyPy（85 源文件）、Registry（4 个资产、122 个脚本）和 `git diff --check` 通过。Secret Scanner：Git index 566 与未跟踪 46 个文件中的 33 个源码、测试和配置，findings 0；另对 54 个已修改 tracked 源码、测试和配置的工作区副本扫描，findings 0。本轮没有另跑 UTF-8 与 CP950 全仓。

2026-11-29 归档。受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261129-p0-06-fix2/manifest.json`，SHA-256 `43a3c3ec3ce8a923980884c49e559db7992fd6f8b16bc550245dbf9819047062`。同盘留存。

## 177. PORTABLE-UPDATE-001 — RC6 便携版 C 类 PowerShell 7 定向验收 — 2026-12-01

**ISOLATED_OFFLINE_TEST，PowerShell 7 范围 PASS（5 passed，0 failed）。** 基线为 `622cc199468f957fec8da9f12c3aaf251fbe101c` 加当时的工作区改动。测试记录的前后 Git 状态摘要一致，111 个已修改或未跟踪文件的 SHA-256 未变。2026-12-01（Asia/Shanghai）的验收使用 PowerShell 7.6.9、真实便携 Python 3.12.14 和临时便携测试包。TEMP/TMP 只在 pytest 及其子进程中使用 Windows 用户临时目录 `C:\Users\xieji\AppData\Local\Temp`。

- 正常升级 PASS（3 项）：0.9.0 → 0.10.0、0.9.0 → 0.11.0、0.10.0 → 0.11.0 均达到目标版本。纳入校验的用户文件 SHA-256 一致。PostgreSQL 自定义驱动选择保留，MySQL 默认驱动更新并保留旧版本引用。
- 启动失败自动回滚 PASS（1 项）：注入失败后升级命令按预期返回非零，恢复原程序及 0.9.0，用户文件 SHA-256 一致。
- 手动回滚 PASS（1 项）：成功升级后从备份恢复原程序及 0.9.0，纳入校验的用户文件和自定义驱动状态、包哈希一致。
- 三阶段 pytest 退出码均为 0。最长实测路径 171 个 UTF-16 单元，运行时相关最长 153，分别低于 240 和 220 的预算。单用例临时目录采样峰值依阶段为 17,392,735、17,393,087、17,396,958 字节。5 个成功用例均按既有规则清理，失败现场保留本次未触发。

原件仍在 `C:\Users\xieji\AppData\Local\Temp\rc6-ps7-raswv7ep\`。登记时逐一读取、核对字节数和 SHA-256，并将三个 pytest 日志的用例与 JSON 对照。受控归档为 **NOT_EXECUTED**。

- `upgrade.log`，1205 字节，SHA-256 `806cea8027a134f3330a26b2088d2177c8990040313b902b04265caaf131458a`
- `auto.log`，620 字节，SHA-256 `03b5576d1ce11544688384924f53537621fb03e1a43be3e50e4921c433111dc4`
- `manual.log`，604 字节，SHA-256 `2042fe3df2c87c608258fd7b8ebd4d4fdc8d6e6752c88d93cff6b72cb7e5ebb9`
- `result.json`，6172 字节，SHA-256 `c97d3cf27fff7390dddeb0ece3acc8ac7da61c899c4f89083b6a8b7f9cc25ad6`

本节仅解决已验证 TEMP 条件下的 PS7 C 类路径阻断。Windows PowerShell 5.1 的 `AuthorizationManager / UnauthorizedAccess` 仍待环境管理方核实，本次为 **NOT_EXECUTED**。正式发布包的独立无系统 Python、物理断网及正式跨版本验收，仍按 Backlog 跟踪。全仓 pytest 和四库真实 E2E 本次均为 **NOT_EXECUTED**。


## 178. PORTABLE-UPDATE-001 — RC6 便携版 Windows PowerShell 5.1 x64 定向验收 — 2026-12-02

**ISOLATED_OFFLINE_TEST，Windows PowerShell 5.1 x64 四项定向测试 VERIFIED。** 在普通、非管理员 Windows Terminal 会话中使用 Windows PowerShell 5.1.26100.9818 x64（`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`）和项目 `.venv` 的 Python 3.12.14 x64。JUnit 采集开始时间为 `2026-12-02T00:08:25.728995+08:00`。原件回读确认 4 passed、0 failed、0 skipped、0 errors，JUnit 用时 5.806 秒，操作者提供的终端汇总为 5.83 秒。

- `test_direct_update_transition_preserves_user_files_and_custom_driver`（`0.9.0 → 0.11.0`）：经 PS5.1 `-File` 启动更新引导，达到目标版本。核对用户文件 SHA-256、PostgreSQL 自定义驱动选择，以及 MySQL 默认驱动更新和旧版本引用。
- `test_invalid_update_fails_before_program_or_user_files_change`（`payload_hash`）：Update ZIP 内同大小载荷的 SHA-256 不匹配时拒绝更新，旧应用入口和受检用户文件保持一致。
- `test_startup_failure_restores_program_and_keeps_user_files`：程序替换后触发启动失败，更新命令按预期返回非零，自动恢复原应用入口字节及 `0.9.0`，并核对备份和用户文件 SHA-256。
- `test_manual_rollback_restores_program_only`：夹具先升级至 `0.10.0`，再经 PS5.1 `-File` 执行回滚，退出码为 0，版本恢复至 `0.9.0`，受检用户文件及纳入校验的自定义驱动记录和包哈希一致。

测试基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 加当时工作区改动。测试前后 HEAD、暂存区（0 项）及 Git 状态一致，原有 65 个已修改文件、46 个未跟踪文件的 SHA-256 为 **111/111 一致**。状态摘要为 `332032b4a48538eee6cd2a3eb887c8165e96c8561d41ef9099fd18ad13268411`。该一致性结论针对测试运行前后的工作区。

- 原件路径为 `C:\Users\xieji\AppData\Local\Temp\rc6-ps51-0dee7x72\result.xml`，原件保留在 TEMP。
- 归档副本相对证据根的路径为 `V0.9.1/Release/PORTABLE-UPDATE-001/20261202-rc6-ps51-0dee7x72/files/rc6-ps51-0dee7x72/result.xml`。源与副本均为 1,040 字节，SHA-256 均为 `2d25bd68b81d42ba70895c7a9cf697fd379d8aabe46568f1649de497262f9574`。
- 受控清单为 `V0.9.1/Release/PORTABLE-UPDATE-001/20261202-rc6-ps51-0dee7x72/manifest.json`，SHA-256 为 `7274bd938675a5b6a9db30be8e3eb7c87352cc51a2cf3006c885943739880cdd`。批次 ACL 关闭继承，仅允许所有者、SYSTEM 和本地管理员访问，副本从批次继承相同的访问边界。定位方式见[验收证据归档指南](../EVIDENCE_ARCHIVE.md)。

本节仅覆盖该本机隔离测试夹具的 PS5.1 x64 结果。Codex 隔离会话的策略读取限制及具体来源仍未解除或完全归因。正式发布包在独立、无系统 Python、物理断网的 Windows 主机上的跨版本更新、回滚和离线运行验收仍为 **NOT_EXECUTED**。正式任务状态见 Backlog。

## 179. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06-FIX2 — Stage 2 两项 P2 定向验收 — 2026-12-03

用户批准将 **P2-1** 和 **P2-2** 分别登记为 **VERIFIED**。证据类型为 `ISOLATED_OFFLINE_TEST`，代码基线为 HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 加各批次清单记录的未提交工作区。第十一轮独立审查 FAIL 及随后发现的 CLI 多请求展示缺口仍按当时的证据留存。本节只登记两项定点整改的验收结果。

- **P2-1 — VERIFIED。** 独立复审通过 MySQL / PostgreSQL 计划参考的 SQL 完整性门禁。只有源端与 Toolkit 两项状态均明确为 `NOT_TRUNCATED`，并且具备可用 SQL 文本，才允许继续生成计划参考。源端已截断、达到上限、Toolkit 裁剪、状态未知或旧报告缺少证据时均跳过，JSON、HTML、CLI 使用相同的跳过原因。回归覆盖语法有效的截断前缀及安全放行路径。旧报告回放覆盖 Oracle TX、Oracle TM、MySQL 阻塞、PostgreSQL 历史报告和 SQL Server 阻塞报告，保持 SQL Server 批处理与当前语句的区别。受控 JUnit 记录 377 passed、0 failed、0 skipped、0 errors，采集起点为 `2026-12-03T21:17:16.019103+08:00`。
- **P2-2 — VERIFIED。** PostgreSQL 从 sessions 投影到 active_waits 时保留原始 SQL 及 `sql_text_evidence`，包括来源、编码、源端限制和采样字节数。CLI 对每条主动等待按自身记录展示完整性状态及计划参考跳过原因。定向回归覆盖五条普通请求加一条主动等待、多个主动等待逐 PID 展示、旧报告缺字段以及普通请求前五条的顺序。普通、非管理员、非 AppContainer 的 Windows PowerShell 5.1.26100.9818 x64 与项目 Python 3.12.14 x64 运行了原定的 `25 + 4 + 49 + 45 = 123` 个节点。预期、收集和 JUnit 节点按顺序 123/123 一致。终端与 JUnit 记录均为 123 passed、0 failed、0 skipped、0 errors，退出码为 0。采集时段为 `2026-12-03T22:09:22.598943+08:00` 至 `2026-12-03T22:09:25.004964+08:00`，测试前后的 113 个工作区路径及其 SHA-256 一致。

归档路径均相对受控证据根。登记时核对两个清单与其中 76 份、13 份证据副本的大小和 SHA-256。

- P2-1 受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261203-p0-06-fix2-stage2-p2-e26f0044/manifest.json`，SHA-256 `bbdab518ef744482b21e10e1409b28749a525b48d760522f0d57d072503940f2`。批次内 `files/reports/rc6-p006-stage2-p2-e26f0044/` 下的 `pytest-final.xml` SHA-256 为 `147b4ca5ff3ffccd09a06048a2f3defa596c376f8413f953b114e56b8850a38c`，`confirmed-outputs/historical-replay/replay-result.json` SHA-256 为 `6fe3dd8b01859b380c9429acb0fb93fb4a9fb86930a5a64478f979721fc6035d`。
- P2-2 受控清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261203-p0-06-fix2-p2-2-junit-1urjn5b5/manifest.json`，SHA-256 `55cffdae4bbe802045fa58e399400ec8e3f48e6068f22194d775e8d785dc9af5`。批次内 `files/windows-user-temp/rc6-p2j-1urjn5b5/` 保存 `pytest-result.xml`（19,800 字节，SHA-256 `dd47ee3efa8f6b3471ffdbd35bd3f0600b520655eecad31f796d9b8e7feb0ebd`）、完整终端日志、三份节点清单、执行环境和验证摘要。JUnit 原件仍为 `C:\Users\xieji\AppData\Local\Temp\rc6-p2j-1urjn5b5\pytest-result.xml`。

Stage 2 保持 **PARTIAL**，P0-06 保持 **CODE_COMPLETE**，P0-07 为 **NOT_STARTED**。Oracle TM 为 **BLOCKED / ROOT_CAUSE_UNKNOWN**，Oracle 多层链为 **BLOCKED**，等待第二条获准夹具记录。SQL Server 新长当前语句为 **NOT_EXECUTED**。浏览器与剪贴板为 **BLOCKED / NOT_EXECUTED**。PostgreSQL `pg_sleep` 分类问题单独待审。正式状态见 [Backlog](DBA_TOOLKIT_V0.9.1_BACKLOG.md#rc6-阻塞诊断)。本次登记未重跑测试或连接数据库。


## 180. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — 四库 Workbench 静态复审与发布收口核查 — 2026-12-05

- **四库静态复审 PASS。** 根据 2026-12-05 用户确认，冻结 Workbench 功能、布局和展示范围。证据为 `reports/rc6-workbench-final-20261205-bdb2fda9.zip`，SHA-256 `6cd803505cc5abea5dc388b875add4042d54c9f24153a99c1faeacc789c900ee`。包内清单 SHA-256 `a8341bc27c0d4d9aade28d4f1c835be38cc438f75d5abaa64d716e49fb27817b`，生成时间 `2026-12-05T13:10:44+08:00`，HEAD `622cc199468f957fec8da9f12c3aaf251fbe101c` 加清单列出的工作区源文件摘要。四库合成 HTML／JSON 及 295 项定向通过、3 项排除均为离线证据。批次为本地原件。
- **实际浏览器验收待执行。** 历史受管浏览器拒绝访问本地 HTML，证据 `reports/rc6-p0-06-fix2-review11-20261130/browser-attempt.txt`。本轮未重复启动受阻测试。键盘、筛选、抽屉和实际剪贴板仍待在获准浏览器中验证。
- **此前 3 个排除节点补验通过（ISOLATED_OFFLINE_TEST）。** `test_cli_diagnose[False]`、`test_cli_diagnose[True]`、`test_report_filename_timestamp_and_collision` 在 Windows 较短的用户临时目录中一次性运行，3 passed。长临时路径下碰撞测试在准备夹具的 `Path.touch` 处失败，失败 JUnit 保留。通过 JUnit 位于 `reports/rc6-release-candidate-audit-20261205/cli-final.xml`，SHA-256 `48e88b860a9093ce1cac63a4a900d0b431029dd182a8a9491e6cd4d1e038106b`。本轮全量门禁未运行。历史扩展离线集 23 个 SQLite ACL、1 个 PowerShell 策略阻断仍须在合适宿主机验证，Portable Update 另见 §§177–178。
- **Stage 2 证据复核。** 延用 §179 两项 P2 及已通过的四库历史实机子项。PostgreSQL `pg_sleep` 使用 2026-12-04 实机批次 `reports/rc6-pg-sleep-live-20261204-191553/summary.json`，3 个边界用例与清理均通过。Oracle TM 的资源证据断言失败，归因仍未知，Oracle 多层链缺获准夹具。SQL Server 2026-12-04 现有探查只在 JSON 的来源 `last_sql` 中找到首尾标记，未取得长当前语句的跨输出一致性证明。三渠道尚未核对的字段优先复用已存同次采样。
- **默认报告核查。** 当前七种 `diagnose` 场景共用一次采样和 HTML 输出路径。仅 Slow 默认保存同名无 BOM UTF-8 JSON。其他六种需使用 `--json-report`，详情和构建门禁见 `reports/rc6-release-candidate-audit-20261205/release-audit.md`。本轮未执行数据库测试、切换任务状态或构建正式发布包。正式状态见 [Backlog](DBA_TOOLKIT_V0.9.1_BACKLOG.md#rc6-阻塞诊断)。


## 181. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — 默认双报告和构建准入 — 2026-12-05

- 七种 diagnose 场景默认输出同一次诊断的 HTML 与无 BOM UTF-8 JSON。复用同一报告对象，保持 --json-report 和 --json 语义、已有脱敏、原始失败信息和非零退出。Workbench 与采集 SQL 冻结。
- ISOLATED_OFFLINE_TEST。双报告定向共 **88 passed**。一次完整离线回归 **2638 passed、65 failed、2 skipped、5 deselected**，包含 Portable Update（14 passed、17 failed）。未执行实机系统用例和全局 SQL 文本截断专项。48 项环境阻断分为 23 项 ACL、8 项 PowerShell AuthorizationManager、17 项临时路径。17 项非环境断言在上一轮封存源码上 17/17 复现，保留为候选门禁失败。Ruff、严格 MyPy 和 SQL Registry 校验通过。
- Oracle TM 复核原件确认产品采到一条边，锁采集成功但零行。历史原生观测只看到持有方，等待方锁请求证据缺失，根因未知。未执行新的数据库验收。
- 本地证据目录 reports/rc6-release-admission-20261205/。门禁节点清单 gate-results.json 的 SHA-256 为 b60ee0198ebd3a6eee6029bc7ed771f83bfc57c57362481896814fcdb83d0201。candidate-manifest.json 索引完整候选源码、测试、SQL、部署脚本、CPython 嵌入包和锁定依赖。构建准入失败，Full／Update 和独立离线验收未执行。Stage 2 与 P0-07 状态见 [Backlog](DBA_TOOLKIT_V0.9.1_BACKLOG.md#rc6-阻塞诊断)。


## 182. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — 发布级离线门禁复验 — 2026-12-05

- ISOLATED_OFFLINE_TEST。原 65 个失败节点均补验通过。两项产品修复限于已有会话抽屉证据，恢复 SQL Server 最近批处理来源与非锁因果限制、MySQL 原生只读复核。15 项过时断言按已批准的报告及安全语义修正。短绝对临时路径通过 17 项，普通 Windows 宿主使用原系统策略复验 SQLite ACL 23 项和 PowerShell 8 项均通过。
- 一次发布级离线回归 **2703 passed、0 failed、2 skipped、5 deselected**。Portable Update 31 项全部通过，其中 17 项已计入原失败节点。跳过项为 Linux 权限和 Windows 符号链接环境分支。取消选择及全局 SQL 文本截断专项按范围排除。Ruff、严格 MyPy 和 122 条 SQL Registry 校验通过。
- 逐节点归因、日志、JUnit 和候选源码清单位于 reports/rc6-release-gate-recheck-20261205/。attribution.json 的 SHA-256 为 9490784e834c04a8f4ca52c826b239993e8c14603baab77b8f313ce6807426be。候选制品、哈希及后续独立断网验收按该目录的交付记录定位。
- 本次只登记离线发布门禁结果。浏览器、Stage 2 未完成项和独立断网宿主验收仍保留其实际状态。P0-07 未启动。


## 183. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — 四库定向整改后最终交付候选 — 2026-12-06

- 用户确认四库真实报告定向整改独立静态审核通过。候选 `rc6-fd79e5b4740b` 沿用 `rc6-fb368e2db5bd` 的受控基线，纳入 13 个已审核差异文件。其余范围为候选快照内的手册与测试断言更新。完整来源及构建输入记录在 `reports/rc6-release-final-20261206/candidate-manifest.json`，候选源码 ZIP SHA-256 为 `9ddb657671a794686cc8e3156841c2dcfc2d2e6ea03fb19961be9d14d8f0ea06`。
- `ISOLATED_OFFLINE_TEST`。Windows 发布级完整回归执行一次，2702 通过、3 失败、2 跳过、5 取消选择。两项旧展示断言和一项候选暂存目录缺少 .venv 路径经修正后，原三个失败节点全部通过。Portable Update 31 项均计入全量通过结果。Ruff、严格 MyPy、122 条 SQL Registry 校验通过。
- Windows x64 Full／Update、中文手册、SHA256SUMS 和验收工具包均绑定新 Build ID。345 个对应产品文件与冻结源码逐字节一致，Update 的 1382 个清单条目通过验证。交付验证记录 SHA-256 `aa52c7c5a486c284e42aed47616a209bb91c065a7fe8d5de0e36dfecde38a1d4`。本机工具包自检覆盖嵌入式运行时、四库驱动、合成配对报告、0.9.0 更新、用户数据保留和回滚。自检结果摘要 SHA-256 `fcc4c876dc1488bcd9b84bdeff45ceb3ea860702230d3c78ffb83ba199106c13`。
- 独立 Windows 断网运行、独立升级回滚、浏览器交互和原 MySQL 并发阻塞定点复验待人工完成。Oracle TM、Oracle 多层链及 SQL Server 新长当前语句继续按既有实机覆盖限制登记。正式任务状态以 Backlog 为准。


## 184. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — 两库并发阻塞定点复验 — 2026-12-06

- 原手工批次摘要 `db856f34da3b8a63451c6f3091a8a8900be455a87e0cb742591ddc1d14cfcb54`。两库分离前检与诊断 SQL 的有效预算。PostgreSQL 独立报告原生锁等待，阻塞采集失败时总数未知。公共报告文案精简。阻塞采集 SQL 摘要与冻结候选逐字节一致。
- `WINDOWS_LOCAL_REAL_E2E`。本机获准 MySQL 8.4.11 和 PostgreSQL 16.15 原并发场景各执行一次，诊断前分别独立确认 99 个锁等待会话。MySQL 阻塞采集由原 FetchTimeout 5012 ms 变为 215 ms 返回 2000 行，达到既有行数上限，PARTIAL，CLI 退出码 1。PostgreSQL 由原 ExecuteTimeout 5008 ms 变为 140 ms 返回 4852 条原生关系及 99 个确认受阻会话，COMPLETE，退出码 0。两库实际期限 10 秒，服务端计时器 9500 ms，两套夹具均回滚并关闭。历史数据库端取消状态未确认，本次未触发超时。
- `ISOLATED_OFFLINE_TEST`。15 项定向回归、Ruff 和 MyPy 通过。复审 HTML 从同次实机 JSON 重放，JSON 与 CLI 保留原始字节。PostgreSQL 的单条阻塞审计从同次合并日志按资产提取，未重复执行。制品和对照在 `reports/rc6-real-report-targeted-20261205/final-budget-live-20261206/`。复审 ZIP 摘要为 `9e49f7650eb7cb65c0337a5a996c6b92cb38ec80daeed2fd8c583fd821c45517`。
- 本节为整改待审证据。旧候选、发布包和已登记实机覆盖状态继续保留。未重新构建或发布。任务状态以 Backlog 为准。


## 185. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — RC6 最终构建收口 — 2026-12-06

- `ISOLATED_OFFLINE_TEST`。使用 §184 归档 JSON 重放。MySQL 的 99 个已核验锁等待会话、2,000 条唯一已确认关系与未知的完整阻塞范围分别展示。会话 124 排在事务已核验候选首位。2,000 行上限登记为已知采集限制。PostgreSQL 会话 655 的事务时长为 1 秒，实际阈值为 60 秒，长事务规则未触发。
- 首轮离线回归 2659 通过、15 失败、2 跳过、40 取消选择。修复前一轮引入的原生阻塞观察回退、归档暂存路径与旧报告断言，15 个原节点全部定向通过。最终完整回归 2673 通过、1 失败、2 跳过、40 取消选择。该失败为旧的历史 SQL 安全文案断言，更正后单节点通过。Portable Update 31 项、Ruff、严格 MyPy 与 122 条 SQL Registry 校验通过。完整日志和 JUnit 均保留。
- 候选 `rc6-ab1cf3017128` 的 Full、Update、SHA256SUMS、中文手册、源码快照和验收工具包位于 `reports/rc6-release-final-closeout-20261206/`。制品核验记录摘要为 `0c82adbe511377de8db2c3ec8ff324a3de4e3d5daa0bcfdec90346da85f260f0`。本机通过候选的解压运行、0.9.0 升级、用户数据保留及回滚，自检摘要为 `5190e874076b7ca9b1cbea4756eea398bce6722d72ec8d92010cfe13e846a1bc`。
- 本轮未新增实机测试。独立断网主机和浏览器对新包的检查仍待执行。历史候选、制品和证据保留，未启动 P0-07，未发布 GitHub Release。


## 186. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — V0.9.1 正式发布 — 2026-12-06

- 用户批准使用唯一冻结候选 `rc6-ab1cf3017128` 正式发布。GitHub [Release](https://github.com/XieZaki/dbatoolkit/releases/tag/v0.9.1-final) 于 `2026-12-06T18:17:23+08:00` 发布为 Latest。新 Tag `v0.9.1-final` 指向提交 `a66b194ba6db2690af3f0f91f451f27491c05978`。历史 `v0.9.1` Tag 和 Release 保留。
- 交付一致性核验于 `2026-12-06T18:24:48+08:00` 完成。从 GitHub 下载的 603 个源码文件与冻结快照逐字节一致，Tag 提交另外包含中文发布说明。分别从公开下载地址重新下载 Full、Update、SHA256SUMS 和中文手册。四个文件的 SHA-256 均与原交付清单及 GitHub 值一致，文件内 SHA256SUMS 校验通过。Full、Update 及更新包载荷内的版本清单均确认版本 0.9.1、x64、Build ID `rc6-ab1cf3017128`。
- 受控归档清单位于 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261206-v0.9.1-final-a66b194/manifest.json`，SHA-256 `ed976b5750cfb73e2612fa840d3b5292d63f03a1a7eb037e6b02b97418982645`，共 19 项。包含冻结源码清单、归档、四项远端下载、GitHub Release 与 Tag 元数据及核验结果。原证据见 §185。本轮只执行发布与交付一致性核验，未修改产品源码、重新构建或追加测试。
- 独立 Windows 物理断网及浏览器交互均为 `NOT_EXECUTED`。历史受管浏览器曾阻断本地 HTML。Oracle TM 的历史定向证据为 `BLOCKED / ROOT_CAUSE_UNKNOWN`，Oracle 多层阻塞链证据不足，SQL Server 新长当前语句完整验收为 `NOT_EXECUTED`。Oracle TX 与 SQL Server 多层链保留既有手工结果。MySQL 2,000 行阻塞采集限制按 §§184–185 和发布说明登记。任务状态见 Backlog。


## 187. RC6-BLOCKING-DIAGNOSTICS-001 / RC6-P0-06 — V0.9.1 最终公开交付补齐 — 2026-12-06

- [正式交付](https://github.com/XieZaki/dbatoolkit/releases/tag/v0.9.1-delivery) 于 `2026-12-06T18:30:10+08:00` 设为 GitHub Latest。新 Tag `v0.9.1-delivery` 与 §186 使用同一冻结源码提交 `a66b194ba6db2690af3f0f91f451f27491c05978`、Build ID `rc6-ab1cf3017128`。原 `v0.9.1`、[`v0.9.1-final`](https://github.com/XieZaki/dbatoolkit/releases/tag/v0.9.1-final) 的 Tag、Release 及附件均保留。
- 六项远端资产的 SHA-256 和大小与冻结制品一致。新交付的 SHA256SUMS、中文手册及两项 ZIP 旁车文件已从公开地址下载复核。两个 ZIP 的 GitHub SHA-256 与冻结制品及 §186 公开下载记录一致。源码树核对通过。仓库敏感信息扫描通过，基线外的本地材料、真实 Inventory、运行报告与日志均未纳入提交。
- 补充证据清单 `V0.9.1/RC6/RC6-BLOCKING-DIAGNOSTICS-001/20261206-v0.9.1-delivery-471091379/manifest.json`，SHA-256 `b71aea5e5c2bf964e5af909078ae7a8badc6e5ff6cb9d8858dba13f55521dac5`，共 14 项。发布说明和仓库文档补充了交付下载与校验入口。产品源码、安装包和嵌入手册沿用冻结版本。
- 独立 Windows 断网验收和浏览器交互仍为 `NOT_EXECUTED`。MySQL 2,000 行上限，以及 Oracle TM、Oracle 多层阻塞链和 SQL Server 新长当前语句的实机覆盖限制延续 §186。本轮未追加测试。任务状态见 Backlog。


## 188. V091-DISK-GROWTH-MYSQL-001 — MySQL 当前磁盘与日志诊断离线验收 — 2026-12-06

- `ISOLATED_OFFLINE_TEST`。以 `rc6-ab1cf3017128` 为产品基线、文档主线 `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`，本轮产品差异 SHA-256 `35581d95018d5ede20906274f2cacfa111c1591c18c4fcbab1c7906ccf66554b`。四库审核见 [对照文档](../audits/disk-growth-baseline-20261206.md)。
- `tests/test_mysql_disk_growth.py` 与 `tests/test_disk_growth.py` 共 85 个测试通过。覆盖 MySQL 5.7／8.0.21／8.0.22／8.4 路由、源不可用与成功空结果、Binlog 整数和截断、通道状态、事务分析及真实 CLI 入口对合成报告的配对。Ruff、严格 MyPy（9 个源码文件）、Registry 校验（122 条 SQL）及 Git 差异检查通过。
- `reports/mysql-disk-growth-20261206/final/` 保留同次合成采样的 HTML、JSON、CLI 和 JUnit。样本为 MySQL 8.4.11 合成数据。受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-MYSQL-001/20261206-offline-first/manifest.json`，SHA-256 `2ac995502517ed5a8177d9c7046962d88b089e13c05ac99bb88d17c8bbcb2f14`，共 10 项。登记时间 `2026-12-06T20:21:21+08:00`。
- `WINDOWS_LOCAL_REAL_E2E` 本轮 `NOT_EXECUTED`。历史实机缺口、独立断网及浏览器验收延续既有证据。Windows 宿主定向复核需先确认授权的单一测试 Inventory、实际主机进程和安全凭据会话，再通过该项目的 `.venv` 运行只读 `diagnose <已核验的测试资产ID> disk-growth`。任务状态见 Backlog。


## 189. V091-DISK-GROWTH-MYSQL-001 — 第二轮定向整改 — 2026-12-06

- `ISOLATED_OFFLINE_TEST`。原独立检出和 `rc6-ab1cf3017128` 均保留。第二轮增量补丁 SHA-256 `9670c64e26fc0fcbab7ea4ee428b6143d9b0a6d7c68f564adeeb2bfaafb98e60`。25 项定向测试通过，Ruff、严格 MyPy 和 122 条 Registry 校验通过。
- 同次 MySQL 8.4.11 合成报告核对停止、连接中和历史错误。Binlog 达 1,000 行采集上限，完整总量未知，已观测下界及排行保留。首次样本在流式采集截断后因连接已被关闭而提前退出。修复后重新连接并通过前检，后续独立采集继续，已采结果不重跑。
- 同次 HTML、JSON、CLI 校验复制内容等于 JSON 采样 SQL，HTML 内嵌脚本通过语法检查。浏览器剪贴板及本轮实机验收为 `NOT_EXECUTED`。本轮保留已通过的第一轮、历史 RC6 验收证据。
- 证据目录 `reports/mysql-disk-growth-20261206/round2/`。受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-MYSQL-001/20261206-offline-round2/manifest.json`，SHA-256 `7acc2ed2450880c19133ce637e31190f2f008be4701298310a044ee52be49889`，共 14 项。登记时间 `2026-12-06T23:39:28+08:00`。任务状态见 Backlog。


## 190. V091-DISK-GROWTH-MYSQL-001 — 独立复审收尾 — 2026-12-07

- 用户确认 §189 第二轮独立源码及报告复审主体通过，授权本轮收尾后直接推进 PostgreSQL。MySQL 维持 `CODE_COMPLETE`。
- `ISOLATED_OFFLINE_TEST`。SHOW 复制状态成功返回零行，而 Performance Schema 观察到接收线程时，整体证据与可见性降为 PARTIAL。无当前异常时健康状态为 UNKNOWN。1 项定向回归通过。
- 同批执行 4 项既有 Slow 复制相关回归并通过，包含 Node VM 的复制交互与回退，以及采样文本完整性和 HTML 转义。共 5 项通过。MySQL 统一秒数、过期天数和复制线程中文状态，简化复制反馈并保留 DATA_FREE 口径说明。
- MySQL 实机及浏览器验收仍为 `NOT_EXECUTED`。证据清单 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-MYSQL-001/20261207-closeout/manifest.json`，SHA-256 `a4e7cc6868c1fc556056966ed1bb5c6236af5fbc9c66edf3e87747e2ec236f70`，共 4 项。任务状态见 Backlog。

## 191. V091-DISK-GROWTH-POSTGRESQL-001 — PostgreSQL 当前空间与 WAL 定向验收 — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。52 项定向测试通过，31 项取消选择。Ruff、严格 MyPy 和 125 条 Registry 校验通过。包含 PostgreSQL 13／14／16／17／18 路由、文件大小零值／截断／权限拒绝、归档时间比较、复制槽失效、主备 LSN 口径以及三渠道一致性。
- PostgreSQL 16.4 合成同次 HTML、JSON、CLI 位于 `reports/postgresql-disk-growth-20261207/`。示例 pg_wal 普通文件合计 50,331,648 B，累计生成 150,994,944 B。物理与逻辑槽 LSN 距离分别保留。默认表空间当前临时文件与当前库累计临时文件写入独立呈现。
- `pg_ls_waldir()` 和 `pg_ls_tmpdir()` 沿用既有 `pg_monitor` 权限。SQL 各返回至多 1,000 个大小条目，整体文件枚举由数据库执行，受现有语句超时约束。实际文件系统分配、剩余容量和跨时间速率未测量。
- 本轮实机、浏览器及权限变更均未执行。清单 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-POSTGRESQL-001/20261207-synthetic/manifest.json`，SHA-256 `d57952fb51fa8ba1395d2bb866653c790423c4dc596b6448f8012635a804236c`，共 12 项。正式发布基线、版本和历史证据保留。任务状态见 Backlog。


## 192. V091-DISK-GROWTH-POSTGRESQL-001 — 集中审核整改 — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。25 项受影响回归通过。最终合成样本按事务查询执行时间取时，再执行 2 项生成与复制补验，均通过。Ruff、严格 MyPy 和 125 条 Registry 校验通过。
- PostgreSQL 不以当前容量、槽距离或长事务推断磁盘压力。保留具体原生观察项。HTML 与 CLI 共用格式、配置来源和事务采样 SQL；JSON 保持原始数值和既有重复字段，已对照 slots、archive 和配置。采集明细默认折叠。复制端空结果仅表明当次无对应进程。
- 合成样本数据库名一致，事务年龄等于采样时间减开始时间；事务采样时间落在本次采集区间。复制载荷等于采集后 SQL，脚本语法通过。实机、浏览器剪贴板仍为 NOT_EXECUTED。最终源码差异 SHA-256 `7256426e4d0681ca919675cd59d749cac4c68c44ab6f003fac78e67c2e826c40`。
- 主回归和 Inventory 泛化提示复现归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-POSTGRESQL-001/20261207-review-fixes/manifest.json`，SHA-256 `a050301a88edebefccfe3d6212a4e0816a1f7212b3de533c2cfbbd189dd1230c`。最终样本和补验归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-POSTGRESQL-001/20261207-review-final-timestamp/manifest.json`，SHA-256 `823292a7030a01dabe6cf877b70bd721495af9cc1ab5100dbd967e8780300db7`。Inventory 问题登记为 `V091-INVENTORY-CLI-ERROR-001`，本轮不改实现。任务状态见 Backlog。

## 193. V091-DISK-GROWTH-ORACLE-001 — Oracle 当前空间与日志 — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。30 项 Oracle 与受影响的 Registry 路由定向测试通过，58 项未选。Ruff、11 个文件严格 MyPy、131 条正式 SQL Registry 校验及源码差异反向核对通过。Registry 校验为静态验证，样本使用 Fake Driver。
- Oracle 19c 合成样本采集时间 `2026-12-07T10:49:09.682809+00:00`。同次 CLI、HTML、JSON 对照容器、连接实例、事务标识、时长、配置来源和 SQL 复制载荷。权限不足、执行超时、执行失败、部分证据与后续独立采集均有离线测试覆盖。
- 正式基线 `rc6-ab1cf3017128`，独立检出 HEAD `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`。本轮源码差异 SHA-256 `33de23db82e46b405b7e0679ca051ad94cbf504625e9800a3fb46ecf1c6ca1bc`。证据原件在 `reports/oracle-disk-growth-20261207/`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-ORACLE-001/20261207-synthetic/manifest.json`，清单 SHA-256 `24655600d3bbcc7dc82776233fce2a91b6d1f3a722543037db2222ca8a696770`，共 8 项。无新增权限。Oracle 实机及浏览器为 `NOT_EXECUTED`。用户确认 PostgreSQL 源码与三端报告通过，其实机及浏览器仍待执行。任务状态见 Backlog。

## 194. V091-DISK-GROWTH-ORACLE-001 — Oracle 定向收尾 — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。36 项 Oracle 及受影响路由定向测试通过，58 项未选。包含合成三端、TEMP 权限降级、归档历史去重逻辑、FRA 与备库延迟缺失、超过展示上限的归档目标异常。归档 SQL 的分组语义用 SQLite 夹具验证，未连接 Oracle。
- 同次合成 HTML、JSON 与 CLI 采集时间 `2026-12-07T11:52:43.042825+00:00`。独立检出 HEAD `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`，正式基线 `rc6-ab1cf3017128`。该阶段增量补丁 SHA-256 `1e61cd61910df20f36df3f2a11474bc78cbd7fc007b819875a2d0a270b5e32dd`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-ORACLE-001/20261207-closeout/manifest.json`，清单 SHA-256 `940852a59f5b0318bf0de15777073d0a140939163a27e4b9395debf3abad726f`，共 5 项。无新增数据库授权。浏览器和实机验收均为 `NOT_EXECUTED`。任务状态见 Backlog。

## 195. V091-DISK-GROWTH-SQLSERVER-001 — SQL Server 当前空间、日志与 TempDB — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。25 项 SQL Server、受影响的共享代码及 Oracle 报告呈现定向测试通过，102 项未选。包含 2008 R2、2012、2016 SP2 前、2022 合成路由、2016 SP2 构建边界、VLF 部分证据、日志空结果、权限与超时隔离。Ruff、12 个文件严格 MyPy、136 条正式 SQL Registry 和差异校验通过。
- 同次合成 HTML、JSON 与 CLI 采集时间 `2026-12-07T11:59:31.994559+00:00`。独立检出 HEAD `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`，正式基线 `rc6-ab1cf3017128`。该阶段增量补丁 SHA-256 `5ee95a53adb2d2b9711e7de97bf3b8f7b763fd390e14f53c129cc2389c38c0de`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-SQLSERVER-001/20261207-synthetic/manifest.json`，清单 SHA-256 `2ee7f9d2c0003629c6762911bb48fb1a80cb51861a91867f56e0e7994c1a52c7`，共 7 项。无新增数据库授权。浏览器和实机验收均为 `NOT_EXECUTED`。任务状态见 Backlog。

## 196. V091-DISK-GROWTH-COMMON-001 — 四库最终集中整改 — 2026-12-07

- `ISOLATED_OFFLINE_TEST`。77 项受影响定向测试通过，86 项未选。报告大小边界另有 1 项定向测试通过。Ruff、15 个文件严格 MyPy、137 条 SQL Registry 静态校验、四份样本复制脚本语法和增量补丁反向核对通过。
- 四库合成样本每库运行一次，HTML、JSON、CLI 来自同一诊断对象。采样时间为 mysql `2026-12-07T12:20:10.703910+00:00`、postgresql `2026-12-07T12:20:11.404532+00:00`、oracle `2026-12-07T12:20:12.140417+00:00`、sqlserver `2026-12-07T12:20:12.877933+00:00`。核对了原生字段、关键指标、状态降级、SQL 证据、容量和时间单位。SQL Server 2008 R2、双排行和 Oracle 采集的原生视图兼容性仍以实机复验为准。
- 独立检出 HEAD `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`，正式发布基线 `rc6-ab1cf3017128`。增量补丁 SHA-256 `e937b4c1d7860b2ee27bdc116c4d63f80a0abad24cdcce81b316d222ad64009b`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-COMMON-001/20261207-final-synthetic/manifest.json`，清单 SHA-256 `cc44a9e7ae98c08a7385fd81066327e35ef87d6bdafe868414939933c2e18d57`，共 18 项。实机、浏览器及集中完整回归为 `NOT_EXECUTED`。任务状态见 Backlog。

## 197. V091-DISK-GROWTH-COMMON-001 — 最终收尾与功能冻结 — 2026-12-08

- `ISOLATED_OFFLINE_TEST`。18 项定向通过，Ruff、9 个文件严格 MyPy 和 Git 差异检查通过。MySQL 用例验证原生大小写、零值、缺失时 `PARTIAL`。
- 四库重放使用 §196 原 JSON 并逐份核对源 SHA-256。MySQL 归档中的两条 Binlog 行覆盖全部文件，重放只在内存重算该项完整性。输出四份 HTML 与四份默认 CLI，默认 CLI 为 16–21 行。留存异常、采集限制和 SQL 复制入口。浏览器未执行。
- 冻结清单 `reports/disk-growth-freeze-20261208/source-manifest.json`，范围为 139 个 Disk-Growth 相关文件，SHA-256 `d082fd84071fafebe32f1b83107ffbcecc991a2eb544cab30d3ed1f6e64d4cd1`。正式发布基线 `rc6-ab1cf3017128`，独立检出 HEAD `8ad94b7fd616edbd5b4e587ed3a249c7336165c4`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-GROWTH-COMMON-001/20261208-freeze-replay/manifest.json`，清单 SHA-256 `264927ee8a9b4a91ff62d60780b33c8596423e9029166f02c48600bd5a0a2a38`，共 11 项。集中完整离线回归、四库实机及浏览器均为 `NOT_EXECUTED`。验收顺序见 Backlog。

## 198. V091-P0-ORACLE-VERSION-001 — Oracle 12c P0 与四库候选 — 2026-12-08

- 输入为用户报告的内网正式 Full 故障。Oracle `version_detect.sql` 末尾分号触发 ORA-00933，缺少 12c 子版本时触发未捕获的 ProfileResolutionError。原始实机报告未在本轮取得，事件归因由源码、官方驱动约束及离线重现交叉核对。
- `ISOLATED_OFFLINE_TEST`。45 条 Oracle Registry SQL 与 137 条全库 Registry 校验通过，Oracle 12.1、12.2 和 MySQL 8.0 的路由、原生错误、失败 HTML/JSON 与无 traceback 行为有离线覆盖。首次定向 82 项通过，Ruff、严格 MyPy 和 Git 差异检查通过。
- 初始候选 `dg-p0-7acfc7e3a9ff` 执行一次整库离线回归，2,818 通过、15 失败、2 跳过、36 取消选择，退出码 1。排除 system 和 pg_sleep 专项，独立 SQL 文本截断测试文件另行排除。
- 15 个失败分为 1 项版本报错文案兼容、13 项与冻结展示、参数范围或证据口径不符的测试断言与夹具、1 项离线归档测试的 Python 路径依赖。修复后 15 项均定点通过，初始整库记录保持失败。离线归档脚本调整只用于验收路径。
- 最终候选 `dg-p0-0c47d9911882` 覆盖产品、Registry、配置、测试及依赖锁定文件共 595 项，候选清单 SHA-256 `69f5f1422457089394ec1e215c38621f5685dda996da9586c2ee7ac89300b730`。正式发布基线 `rc6-ab1cf3017128` 和历史证据保留。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-dg-p0-0c47d9911882/manifest.json`，清单 SHA-256 `0ffcb1f186b5cf1ae847b5f885bdbf16585c62c8c8c6f90366bed0adb074a017`，共 14 项。当前 Codex 受管进程的 Windows CIM 访问被拒，且未核验获准的四库资产身份及凭据。本轮未连接数据库。最终候选的整库验收、四库实机、浏览器及实机报告评审均为 `NOT_EXECUTED`。证据目录含 Windows 宿主采集脚本及验收说明。

## 199. V091-P0-ORACLE-VERSION-001 — 最终候选集中验收 — 2026-12-08

- `ISOLATED_OFFLINE_TEST`。最终候选 `dg-p0-0c47d9911882` 独立完成 1 次完整离线回归，2,833 通过、0 失败、0 错误、2 跳过、36 取消选择，退出码 0。JUnit 起始时间为 2026-12-08 20:51:12 +08:00，运行耗时 148.91 秒。运行前后 595 个候选文件全部匹配冻结清单。§198 的初始失败和定点复验保留原结果。
- 跳过的两项分别是 Windows 无 POSIX 权限位的 Linux 凭据权限检查，以及当前 Windows 进程令牌无法创建符号链接的 Inventory 检查。35 项历史 `pg_sleep` 用例由关键字排除，1 项真实 CLI 系统用例由 system 标记排除。独立 SQL 文本截断测试文件在收集前排除。
- 15 项前序失败和 9 个变更文件已逐项复核。产品变更局限于版本核验错误契约，其余为断言、夹具或归档回放入口修正。四库冻结功能、只读校验、权限及凭据保护范围保持原样。
- 四库实机报告、Oracle 12c 内网独立复验及浏览器检查为 `NOT_EXECUTED`。当前会话未满足获准 Windows 宿主及资产身份核验条件，未连接数据库。发布审批待实机与浏览器证据。
- 原件位于 `reports/dg-p0-final-acceptance-20261208/`。受控归档 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-final-acceptance/manifest.json`，10 项副本大小和 SHA-256 均核对通过。归档清单 SHA-256 `fe0ab13042cabec4ad52a2560582f95841f7f3b8e73940a066dd0fdc8a9a063e`。

## 200. V091-P0-ORACLE-VERSION-001 — Disk-Growth HTML 公共展示复审 — 2026-12-08

- 以 Slow Workbench 视觉规范复审。四库使用统一的目录、字体、表格密度、语义颜色和键盘入口，复用现有 SQL 展开与复制机制。采集 SQL、诊断规则和权限保持原样。公共展示规则登记在 `docs/PROJECT_RULES.md`。
- `ISOLATED_OFFLINE_TEST`。10 项定向通过，Ruff 通过，四库原归档 JSON 哈希复核后重放 HTML。四库复制入口分别为 1、1、1、2 个，仅核对结构。§199 的 2,833 项结果属于原冻结候选。
- 展示候选 `dg-html-138c27841976` 从 `dg-p0-0c47d9911882` 派生。596 项候选清单 SHA-256 `5376b2e9365df1f5109d60c36987b4fa1190df573692c4cc798649d7a5de98c0`。候选入口已通过本地 `--help` 核对。获准宿主四库、浏览器及 Oracle 12c 内网独立复验均为 `NOT_EXECUTED`。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-dg-html-138c27841976/manifest.json`，14 项副本大小及 SHA-256 已核对。归档清单 SHA-256 `b4cda0822f2db953c175aac5c53c885308a31f4902537dcde0ab0d66084d98da`。

## 201. V091-P0-ORACLE-VERSION-001 — 四库实机证据及展示收尾 — 2026-12-08

- `WINDOWS_LOCAL_REAL_E2E`。用户确认对 `dg-html-138c27841976` 的独立网页版审核为 8.7/10，无 P0。实机四库诊断均成功，MySQL、PostgreSQL 和 SQL Server 完整，Oracle 部分完整。Oracle 的 6 项失败均记录 ORA-00942。原件 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-231725395-docker-dg-html-138c27841976/capture-review.zip`，SHA-256 `462aeb507334c7b86e5af07eb44124b299035b8d3dc706b033f9c8a1cd45d3df`。
- 展示收尾修正 Oracle 采集限制及双口径表空间使用率、PostgreSQL 事务总览及自动检查点软限制标签、百分比精度、MySQL 排行与零值折叠，以及 CLI 标题和必要的原生状态释义。归档 MySQL 7 个全空对象与官方 Sakila 视图清单吻合，筛除依据为对排行可用的存储证据，原生记录保留。
- `ISOLATED_OFFLINE_TEST`。12 项直接受影响的定向测试及 Ruff 通过。原 ZIP 的 22 项摘要及 42 项采集 SQL 摘要复核通过，四库从同批真实 JSON 重放 HTML 和 CLI。2,833 项历史回归未重跑。本轮未连接数据库。
- 构建审批候选 `dg-closeout-918f5bd64158`，冻结清单 596 项，SHA-256 `dcda495635170e899af2b85ac93fa545d2d1a3f03fbfcd302b1f3fb5ddb73f2a`。与父候选相差 8 个展示相关源码文件和 2 个定向测试文件。采集 SQL、诊断规则、权限、公共 HTML 布局与 Slow Workbench 保持原样。
- 最终重放和 JUnit 保存于 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-display-closeout-replay/dg-closeout-918f5bd64158/`。逐文件 `SHA256SUMS` 的 SHA-256 为 `ae436e70ddaff5c763dd2c26e79ba7c31e8724ce3da14e8ebf493a71f7d9fbfb`。Oracle 12c 内网独立复验及实际浏览器交互仍为 `NOT_EXECUTED`。

## 202. V091-P0-ORACLE-VERSION-001 — 构建和制品验收 — 2026-12-08

- 以 596 项冻结清单构建 Windows x64 Full 与 Update，Build ID `dg-closeout-918f5bd64158`，候选清单 SHA-256 `dcda495635170e899af2b85ac93fa545d2d1a3f03fbfcd302b1f3fb5ddb73f2a`。补充记录随包文档、历史一致的便携入口、CPython Embeddable 输入和 19 个锁定 wheel。沙箱暂存遇到 wheel METADATA ACL 拒绝，改用获准 Windows 进程离线构建成功。
- Full 89,525,758 字节，SHA-256 `a684234950f9ccc9238ff34f36580630531a3f50a970cead0f2cf4a0a2db3057`。Update 40,347,343 字节，SHA-256 `7dc499730c149c59551033c8ce708f37980d8692628a15d437f478dc458385d4`。421 项 Full 源码与文档映射和 1,425 项 Update 程序文件一致性已核验。中文快启与两包内文档逐字节一致。
- `ISOLATED_OFFLINE_TEST` 制品核验通过。CPython 3.13.17 x64，四库离线驱动加载与 137 条 Registry 校验通过，运行进程 PATH 无系统 Python。上一正式 0.9.1 与本地历史 0.9.0 r4 的升级和回退均通过，合成 Inventory、设置、加密凭据库、报告、日志及自定义驱动标记摘要保持不变。
- `dba --version` 显示 `dba-toolkit 0.9.1`。构建标识在包清单，报告继续保留数据库版本及 Profile。独立 Windows 断网、Oracle 12c 内网复验与浏览器交互仍为 `NOT_EXECUTED`。本轮未重新执行数据库测试或历史完整回归。制品与发布方案位于 `reports/dg-build-20261208/`，待最终审批。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-P0-ORACLE-VERSION-001/20261208-dg-closeout-918f5bd64158-build/manifest.json`，清单 SHA-256 `1442264ac4fe9f72161d516cebc52f360dbd1c45ad911b21d24cc3f38ed03308`，26 项制品和记录均已逐项核对。

## 203. V091-DISK-RECLAIM-P1-001 — 空间回收分析 P1 — 2026-12-09

- 用户暂停 Disk-Growth 发布。原候选 `dg-closeout-918f5bd64158` 的 596 项构建源副本和现有 Full／Update 及校验文件复核无变化。新增 P1 延用 V2 原型的信息层级及现有 HTML 框架。
- Oracle 核验当前容器及文件身份，按文件区分 HWM、内部空闲、连续尾部和保守估算。SQL Server 仅采集当前目标数据库，按文件键分页，内部空闲仅用于理论上限。MySQL 从原生目录独立计算 DATA_FREE 前十，区分表分区和共享表空间。PostgreSQL 在目录范围估算表堆膨胀，统计不足时保持未知。
- `ISOLATED_OFFLINE_TEST`。32 项定向通过，Ruff、8 个 Python 文件严格 MyPy、144 条 SQL Registry 校验通过。Oracle 相邻空闲区、MySQL 分区及共享去重、PostgreSQL fillfactor 和统计失效分别有 SQLite 目录模拟。SQL Server 有分页、后页失败保留及 2008 R2 模拟路径。
- 四库同次合成 HTML、JSON、CLI 与 JUnit 已归档。审核 ZIP SHA-256 `053b5777a6fb714ff50fd66c8f683505aec6e0ba3d10296307d8488b8ed7bcca`。18 项受控归档见 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-synthetic-review/manifest.json`，清单 SHA-256 `0ba3ee400e1e15579fab118937ef1cfe1d76993c96fcc43ddff29aca86eda279`。
- P1 真库、实际浏览器交互及网页版独立审核均为 `NOT_EXECUTED`。没有重跑历史专项，也没有新增授权、构建或发布。Oracle 12c 内网复验继续独立登记。

## 204. V091-DISK-RECLAIM-P1-001 — 第二轮定向整改 — 2026-12-09

- `ISOLATED_OFFLINE_TEST`。32 项定向通过，MySQL 目录兼容修正后 18 项回收用例通过，两个批次有重合。144 条 Registry 校验通过。四库同次合成三端及两份 JUnit 随包。
- `WINDOWS_LOCAL_REAL_E2E`。获准 Windows Docker 四库各执行一次，来自 `dg-reclaim-review-7f40026c01ed`。22 项文件及 46 项采集 SQL 摘要复核通过。SQL Server 两条文件引用和已用页换算通过。PostgreSQL 堆采集 391 毫秒，返回零条候选。Oracle Free 普通文件四条，回收采集返回 ORA-00942，保留原生失败。
- MySQL 8.4.11 原报告回收排行返回 1054，根因是 `PARTITIONS.ENGINE` 不存在。使用 `TABLES.ENGINE` 修复，宿主单条 Registry 验证耗时 3.516 秒，有效排行 10 条、待核验样本 11 条。保留初次完整报告和单条复验记录。
- 提交审核候选 `dg-reclaim-review-99e2bb39e2b0`，613 项冻结清单 SHA-256 `2f2adbd9dce27b4aaa07d04add154fac1dc7a25dd5d2be4a51cbc134bb9921f7`。审核包含 33 个新增或修改源码。受控归档为 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-191148422-docker-dg-reclaim-review-7f40026c01ed/disk-reclaim-p1-web-review.zip`，SHA-256 `5cbb72cdc805c35358bde678f50006c0b4d74cf43c49a7a35a93ad3d1e0fb0bf`。
- 实际浏览器交互、Oracle 12c 内网和网页版独立审核为 `NOT_EXECUTED`。原候选与制品继续保留。

## 205. V091-DISK-RECLAIM-P1-001 — 最终定向收口 — 2026-12-09

- 候选 `dg-reclaim-final-66fb38198527`。613 项冻结清单 SHA-256 `02080d36ec2f95525ec165447109698e08f0b3bbb58525ccc2425b557a4c106f`。相对 §204 提审候选变更 13 个文件，真实源码随审核包。
- `ISOLATED_OFFLINE_TEST`。11 项通过，17 项因定向选择未运行。144 条 Registry 校验、Ruff 定向检查、7 个文件严格 MyPy 和 Git diff 检查通过。Oracle 覆盖数量、完整身份、部分小计及 ORA-00942 细分通过；SQL Server 数据文件内部空闲合计及日志容量重复展示已核对。
- `WINDOWS_LOCAL_REAL_E2E`。最终候选 MySQL 与 PostgreSQL 各一次完整诊断。MySQL 8.4.11 独立排行 2235 毫秒，前十及 11 条待核验样本，另有 1 条共享记录。PostgreSQL 16.15 目标 `pagila`，目录查询 187 毫秒，21 张候选表均缺少有效估算证据，实机正例未通过证据门槛。两库三端同次采样，12 项文件及 23 项 Registry 摘要通过。
- 本机 Chrome 158 实际检查 MySQL、PostgreSQL 实机 HTML 和 Oracle、SQL Server 合成 HTML。1440／414 像素下导航、明细展开及无页面横向溢出通过。Oracle 和 SQL Server 合成报告剪贴板点击与粘贴读回通过。两份实机报告无采样 SQL 复制按钮。
- Oracle Free 现有实机权限制约为 `SYS.DBA_EXTENTS` / ORA-00942。未重采 Oracle 或 SQL Server；Oracle Free 回收正例及 Oracle 12c 内网复验独立待执行。本轮未发放权限。
- 受控证据 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-195717307-dg-reclaim-final-66fb38198527/manifest.json`，清单 SHA-256 `79c3fb6a49ce713142e0fe41cbc596185968f62940966ffd737480fd93856cff`。网页审核包 `disk-reclaim-p1-final-web-review.zip`，SHA-256 `79474b1fdb7a16814b726f0fcd21188a9a20d71c7f44a1a2ff3eda99526e65f4`。保留旧候选、制品及历史证据。完整离线发布门禁与构建审批待网页复审。

## 206. V091-DISK-RECLAIM-P1-001 — 冻结和完整离线发布门禁 — 2026-12-09

- 用户确认网页版独立源码与报告复审通过，冻结 `dg-reclaim-final-66fb38198527` 的四库 Disk-Growth 功能、HTML 布局、CLI 和 JSON 契约。613 项清单 SHA-256 `02080d36ec2f95525ec165447109698e08f0b3bbb58525ccc2425b557a4c106f`，回归前后均匹配。
- `ISOLATED_OFFLINE_TEST`。在普通 Windows 宿主完成一次完整离线回归，2,860 通过、0 失败、0 错误、2 跳过、36 取消选择，退出码 0，Pytest 耗时 136.05 秒。其中 Portable Update 31 项全部通过。宿主使用原 PowerShell 策略及 Windows ACL。JUnit 起始时间为 2026-12-09T21:17:20.167600+08:00。
- 两项跳过分别是 Linux 凭据权限位和 Windows 当前进程令牌不能创建符号链接。36 项取消选择包含 35 项已验收的 pg_sleep 专项和 1 项实机 CLI 系统用例。独立全局 SQL 截断文件在收集前排除，沿用历史证据。本批未连接数据库。
- Ruff、严格 MyPy（100 个源码文件）、144 项 SQL Registry 校验、候选 613 项敏感信息扫描和 Git diff --check 均通过，退出码均为 0。真实运行日志、JUnit、取消选择节点及静态检查退出码单独保留。
- 源码 ZIP 共 625 项，其中 613 项冻结源和 12 项独立哈希登记的随包文档。源码 ZIP SHA-256 `125091f9de3d8134bb113a61b679e7fdb498b922cbf2a3f65405bdead0857efe`。五份 Windows 依赖锁和 20 项运行时输入已核对，包括 CPython 3.13.17 x64 嵌入版及 19 个 wheel。Runtime 输入 ZIP SHA-256 `d836187d8da58a27b967b67e9101909e8941f43261a4378fd24310e5ac876f96`。
- 现存覆盖限制。Oracle Free 的 SYS.DBA_EXTENTS 可见性及回收正例受限。Oracle 12c 内网独立复验待执行。PostgreSQL 已采样，实机有效估算正例未验证。MySQL 11 条表空间身份待核验。浏览器按 §205 的两组真实与两组合成样本范围登记。本轮未增加授权或开展新实机测试。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-211720-dg-reclaim-final-66fb38198527-offline-gate/manifest.json`，清单 SHA-256 `08aafcf6c01ee90c7bea6d927db92d68fd3cafab863f948b841209cf6a691836`。构建、升级回滚、保全及独立断网验收方案为门禁 ZIP 内 `BUILD-APPROVAL.md`。等待构建审批；本轮未构建、推送或发布。

## 207. V091-DISK-RECLAIM-P1-001 — Windows x64 构建及制品验收 — 2026-12-09

- 用户批准构建，候选 `dg-reclaim-final-66fb38198527`，产品版本 0.9.1。封存源码 613 项、12 项随包文档、5 份锁文件、CPython 3.13.17 x64 嵌入版及 19 个 wheel 验证后离线构建，pip 使用本地 wheel、锁定哈希及 `--no-index`。PowerShell 5.1 原生参数转发首次预检失败，改用已安装的 PowerShell 7 正常运行。封存清单漏列的便携入口从原正式 Full 提取，与既有登记及工作区逐字节核对。只在暂存区更新中文手册，登记覆盖哈希及补充入口，冻结源保持一致。
- Full 89,546,182 字节，SHA-256 `012e1162915f22c48ecf8065f372728164c3335feed61a106499c56942aba8fc`。Update 40,368,561 字节，SHA-256 `af634e25d507ae7937ff80a5737a189de9ba667c3a48bfd1bd7950732d207c83`。Full 437 项源码相关载荷和 33 项原始嵌入式运行时文件通过比对。Update 1,441 项程序载荷逐字节匹配同批 Full。SHA256SUMS、旁车和工件版本清单已生成。中文手册双包与独立文档一致，覆盖空间回收指标、Oracle 12c 兼容修复及限制。
- 本机制品验收通过，证据类型为 `ISOLATED_OFFLINE_TEST`。中文路径启动、无系统 Python 的进程 PATH、版本与帮助、四库驱动离线加载、144 条 Registry 校验均通过。以包内真实 CLI 入口及合成驱动验证单次采集默认输出同名 HTML 和 UTF-8 JSON。验收脚本首次因 UTF-8 编码识别未能建立中文解压路径，修正脚本 BOM 后通过。
- 已发布 0.9.1（`rc6-ab1cf3017128`）及历史 0.9.0 r4 独立副本的升级、回滚全部通过。验证配置、加密合成 SQLite 凭据、报告、日志和自定义驱动文件字节及 ACL 保全，并于更新前、更新后和回滚后成功解密。未访问生产凭据或真实 Windows Credential Manager 条目。独立 Windows 物理断网、Oracle Free 回收正例、Oracle 12c 内网及 PostgreSQL 实机有效膨胀正例仍待核验；保留 MySQL 11 条表空间身份待核验样本。
- 审核 ZIP 130,066,170 字节，核验 47 项文件，SHA-256 `283d30e4c1112715367da5762ab53becebe74ada756f723c118fb239b6b8c28b`。受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-dg-reclaim-final-66fb38198527-build/manifest.json`，清单 SHA-256 `f81ad037d1b05cdc96726babb4734a67f47a518bb48cf12f058cc28d10687283`。原件见 `reports/disk-reclaim-build-20261209/`。未重跑 2,860 项离线回归及历史实机专项，旧候选和制品保留。等待最终发布审批。

## 208. V091-DISK-RECLAIM-P1-001 — GitHub 正式发布

- [GitHub Latest Release](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-dg-reclaim-final-66fb38198527)，Tag `dbatoolkit-0.9.1-dg-reclaim-final-66fb38198527`，源码提交 `da9ed000ea3465847bb19c84b618cfa482d94f1c`，Build ID `dg-reclaim-final-66fb38198527`。沿用 §206–207 的封存输入及制品。本轮重新核对 613 项源码、12 项随包文档、额外取回的便携入口、5 份锁及 20 项运行时输入，完成提交树字节查验及敏感信息扫描。发布用中文变更说明与提交中的说明逐字节一致。产品、HTML 和原构建制品保持冻结。
- 七项远端资产重新下载，大小和 SHA-256 逐项匹配。
- `DBAToolkit-0.9.1-Release-Notes-zh.md`，2,675 字节，SHA-256 `505977faecc888d806908665eb9b4b5c1145c7b38b3582db1a5743cb94d079bf`。
- `DBAToolkit-0.9.1-SHA256SUMS.txt`，310 字节，SHA-256 `8c92fa13ddd4edf74965f0d49a14c58777bc0635d55e3fd24e67b52f08d067ab`。
- `DBAToolkit-0.9.1-User-Guide.md`，6,727 字节，SHA-256 `d8c57e1eb01703d78e838c25b28a802e9bfa471e25ae5919b4eb49a8b399b07f`。
- `DBAToolkit-0.9.1-Windows-x64-Full.zip`，89,546,182 字节，SHA-256 `012e1162915f22c48ecf8065f372728164c3335feed61a106499c56942aba8fc`。
- `DBAToolkit-0.9.1-Windows-x64-Full.zip.sha256`，105 字节，SHA-256 `349b40ac24a3c2edcc5ddb791eeb33fa142f071a42e19b64ed7d55b37206ee1c`。
- `DBAToolkit-0.9.1-Windows-x64-Update.zip`，40,368,561 字节，SHA-256 `af634e25d507ae7937ff80a5737a189de9ba667c3a48bfd1bd7950732d207c83`。
- `DBAToolkit-0.9.1-Windows-x64-Update.zip.sha256`，107 字节，SHA-256 `03823c9dec2c66149212908a2c68070feaffa33a3346506befb4bd5fce794505`。
- Oracle Free SYS.DBA_EXTENTS 可见性及回收正例仍受限。Oracle 12c 内网、PostgreSQL 有效膨胀估算实机正例及独立 Windows 物理断网验收保留实际状态。MySQL 保留 11 条表空间身份待核验样本。历史验收不重跑。
- 两次 main 推送均附跳过 CI 的提交标记，以保留已审核制品。发布证据保存于受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P1-001/20261209-dg-reclaim-final-66fb38198527-release/manifest.json`。

## 209. V091-DISK-RECLAIM-P2-001 — SQL Server 日志尾部第一阶段 — 2026-12-10

- 开发基线 GitHub main `5becb20147c13893028cee5839a4676caead266c`，正式发行候选 `dg-reclaim-final-66fb38198527` 保持冻结。提审候选 `sqlserver-vlf-p2-37131497e65f`，531 项证据清单 SHA-256 `01a3d8a73739a0cd7184b0f8106b3bc15a818276255aee71df8b3390d86d81e9`。
- 复用已注册的 VLF 槽位、目标库文件和日志基线。用一次有界 `sys.dm_db_log_info` 替换重复数据库级 VLF 汇总。按文件键及整数偏移分组，采集截断、布局冲突、容量差异及无活动锚点均有不同证据状态。采集上限 4,096 行，SQL 多取一行用于识别截断。保留原生 VLF 行。
- `ISOLATED_OFFLINE_TEST`，39 项定向通过，Ruff、6 个源文件严格 MyPy、144 条 Registry 和 Git 差异检查通过。同次合成 HTML、JSON、CLI 保存于审核包。
- `WINDOWS_LOCAL_REAL_E2E`，仅在 Windows Docker `sqlserver2022/master` 执行一次只读采样，SQL Server 16.0.4305.5。VLF 执行约 16 毫秒，8 行，无截断，已核对 7 项采集文件和 9 项 Registry SQL 摘要。初采候选 `sqlserver-vlf-p2-e29c7c19394f` 的报告保留空 GUID 降级。
- 提审候选在原始证据上重放，SQL 与采集路径完全相同，无第二次连接。系统文件两端 GUID 均为空，按数据库 ID、文件 ID、逻辑名、类型、状态及容量核对。观察到 2 个活动、6 个非活动 VLF，最后活动位置 1,310,720 字节，连续尾部 2 个 VLF，尾部估算 524,288 字节。实际可归还量未验证，多日志文件与旧版本路由由离线证据覆盖。
- 受控采集与审核材料位于 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261210-183908774-sqlserver-vlf-p2-e29c7c19394f/`。未执行浏览器人工验收、历史或全量回归、授权、数据库处置、构建与发布。
- 受控归档清单 SHA-256 `9150edfd700952555df31eb916fe65b8af609839982f9916ac3fc62ad3ce1f74`。集中审核 ZIP SHA-256 `d0eac9d015a4cac020c1b16d4d3396030d7a653e3e21e7d6bac316a9268ce0dd`。

## 210. V091-DISK-RECLAIM-P2-001 — VLF 复审定向整改 — 2026-12-10

- 上轮独立审核通过核心计算、原始实机证据、文件身份、版本路由和定向回归。按用户授权处理三端容量一致性、原生状态、物理分布和权限说明。提审候选 `sqlserver-vlf-p2-9d00fa52639c`，531 项清单 SHA-256 `2c9d11e1bec4f36ba735d8d063b3c3ab3c580bc983ea779575532322ff655e49`。
- 正常夹具使用 40% 数据库级日志已用量。原 90% 已用量保留为异常，已观测 1 GiB 尾部超过数据库级剩余约 204.8 MiB，保留两侧原值并标记容量证据冲突。原生状态冲突或未知仅限制相应文件。按相邻状态合并物理分布，HTML 上限 4 个文件、每条 128 个区段。
- `ISOLATED_OFFLINE_TEST`。43 项定向通过，Ruff、严格 MyPy（5 个源码文件）、144 条 Registry 校验通过。使用 §209 真实归档重放 `master`，8 条 VLF、2 条活动、6 条非活动、2 条连续尾部、512 KiB 估算均一致。本轮未重新连接数据库。
- 正常样本、冲突样本及真实归档重放各自提供 HTML、JSON、CLI。未运行全量回归、执行空间处置、增加授权、构建、推送或发布。Oracle P2-2 保持原状态。等待网页版复审。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261210-followup-review-sqlserver-vlf-p2-9d00fa52639c/manifest.json`，清单 SHA-256 `5b12acd9f0bc98c8215f4427763ef15a9aa5b65a8d5fd6e44fdec9a9a8d82159`。

## 211. V091-DISK-RECLAIM-P2-001 — Oracle 数据文件尾部段 — 2026-12-10

- SQL Server 第一阶段独立复审通过，冻结 `sqlserver-vlf-p2-9d00fa52639c`。Oracle 提审候选 `oracle-tail-p2-5d5c3789f20e` 在独立检出中开发，536 项源码清单 SHA-256 `fe8fcf8ef9ad19776c6d79f6868b4365ddda7853199009577663a5e949300c66`。
- `ISOLATED_OFFLINE_TEST`。18 项定向通过，17 项取消选择。Ruff、5 个源码文件严格 MyPy、146 项 Registry 校验通过。合成三端样本覆盖 Oracle 分区段和 P1 高水位一致性。另含 11gR2 路由的离线查询语义、范围冲突、截断、权限错误、超时和执行失败的定向证据。
- `WINDOWS_LOCAL_REAL_E2E`。在获准 Windows Docker `oraclefree/freepdb1` 仅执行一次只读 Disk-Growth，退出码 0，14 项采集，整体 PARTIAL。同次 HTML、JSON、CLI 保留 4 个普通文件记录。P1 的 `SYS.DBA_EXTENTS` 返回 ORA-00942，尾部段采集因依赖失败未发起，结果保持未知。
- `NOT_EXECUTED`。已有授权无法覆盖尾部段实机正例。Oracle 12c 内网及浏览器人工验收继续独立登记。全程无权限变更、空间处置、构建或发布。
- 受控原件与审核包位于 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261210-212114205-oracle-tail-p2-5d5c3789f20e/`。首次启动器清单哈希核验失败发生在连接前，另外保留 `20261210-212022768-oracle-tail-p2-5d5c3789f20e/` 的未执行记录。

## 212. V091-DISK-RECLAIM-P2-001 — Oracle 冻结前定向整改 — 2026-12-10

- `oracle-tail-p2-5d5c3789f20e` 核心实现及报告已通过网页版独立审核。整改提审候选 `oracle-tail-p2-641341d104d8`，536 项清单 SHA-256 `3b1dea18d2fa8788b53574f111d158bf46eb23b92903bda7bdd676e52fcfa97f`。候选较上一轮有 6 项源码及测试摘要变更，SQL 和 Registry 未变。
- `ISOLATED_OFFLINE_TEST`。5 项定向通过，8 项取消选择。Ruff 和 3 个源码文件严格 MyPy 通过。归档重放包含合成正例、4 GiB 对 4.25 GiB 高水位冲突、1/4 覆盖和 Oracle Free 历史降级四组 HTML／JSON／CLI。
- 冲突文件当前连续尾部和可收缩量未知，P1 原采样估算保留。覆盖统计按普通文件目录：已核验 1/4、未核验 3，目录总数无法确认时显示未知。Oracle Free 归档重放保留 P1 的 `ORA-00942`，P2 显示因依赖未执行。
- `NOT_EXECUTED`。本轮未连接 Oracle。尾部段实机正例、Oracle 12c 内网、浏览器验收继续独立登记。完整回归、构建、发布及 PostgreSQL P2-3 未执行。
- 受控审核目录为 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261210-oracle-tail-p2-followup/`。交付清单和 ZIP 旁车记录本轮文件摘要，§211 原件继续保留。

## 213. V091-DISK-RECLAIM-P2-001 — PostgreSQL 表堆精细检测 — 2026-12-10

- Oracle `oracle-tail-p2-641341d104d8` 已通过独立复审并冻结。第三阶段提审候选 `pg-heap-p2-c80d97ce601f`，544 项源码清单 SHA-256 `38e17be722a295e431a5597ed9dbbe8c58737eea2aa147fc68a381849df8ed02`。GitHub main 基线及两库历史证据保持原样。
- `ISOLATED_OFFLINE_TEST`。15 项定向通过，Ruff、6 个源码文件严格 MyPy、149 条 Registry 检查和 Git 差异检查通过。合成三端证据覆盖默认未启用、原生指标、扩展或权限缺失、对象身份与容量冲突、超时及预算。
- `WINDOWS_LOCAL_REAL_E2E`，仅前置检查。获准的 Windows Docker `pg16/postgres` 经原监控账号及候选入口执行扩展能力探针，成功、0 行、无截断。该库未查到 `pgstattuple`。未执行精细检测实机正例，未安装扩展、未授权、未运行空间处置或重试采集。
- `NOT_EXECUTED`。浏览器人工验收待执行。Oracle 实机正例、Oracle 12c 内网验收及已登记覆盖限制不变。未运行历史专项或全量回归，未构建、推送或发布。
- 交付目录为 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261210-pg-heap-p2-c80d97ce601f/`。ZIP 含实际变更源码、三端合成报告、JUnit、前置检查原件和 SHA256SUMS。

## 214. V091-DISK-RECLAIM-P2-001 — 统一候选和发布门禁 — 2026-12-11

- 三阶段独立复审通过。冻结 SQL Server `sqlserver-vlf-p2-9d00fa52639c`、Oracle `oracle-tail-p2-641341d104d8`、PostgreSQL `pg-heap-p2-c80d97ce601f`。正式发布基线 `dg-reclaim-final-66fb38198527` 保留。统一候选 `p2-final-345ea10c7a3a`，690 项源文件清单 SHA-256 `9331fe1547f276fca1e4911c2a8b4e2bd2c0fcd57cc86e0f43887e76155f8fbd`，门禁前后文件一致。源码 ZIP SHA-256 `6e70926d47eda4e46a2a34e5ef6e1135ed02a3bf48c2a62e166f612328b82f2e`。
- `ISOLATED_OFFLINE_TEST`。普通 Windows 宿主执行一次完整离线回归，2,902 通过、8 失败、2 跳过、36 取消选择，退出码 1。Portable Update 31 项全部通过。Windows 跳过 POSIX 权限位和当前令牌无法创建符号链接；取消选择 35 项已验收 pg_sleep 和 1 项实机系统用例，独立 SQL 截断文件在收集前排除。
- Oracle 两组失败。1 项 dispatch 夹具未提供 P1 回收文件行，但旧断言要求执行依赖该行的 P2 SQL；7 项旧断言按固定列下标读取文件名与估算，未同步新增的文件 ID。已审核的产品契约和测试源码均保持原样，本次门禁结论为阻断。
- Ruff、严格 MyPy（102 个源码文件）、149 项 Registry 及版本路由、690 项源码敏感信息扫描和 Git 差异检查全部通过。同一次 JUnit 中 Workbench 37、Top SQL 266、HTML/JSON 契约 36 项通过，均为完整回归子集。
- 四库历史实机 JSON 离线重放通过。MySQL 十项排行、11 个未核验对象、一个共享记录；PostgreSQL 无有效目录估算正例且精细检测默认关闭；Oracle 四个文件、ORA-00942 及 P2 依赖未执行；SQL Server 8 条 VLF，其中 2 条活动、6 条非活动、2 条连续尾部，估算 512 KiB。
- 本机 Chrome 158 用本地文件打开四份归档重放及 PostgreSQL 合成正例，1440／414 像素导航与折叠通过，无页面横向溢出。四份实机归档缺少可复制 SQL。合成正例复制及粘贴读回一致。真实浏览器自动化证据仅覆盖这五份报告。
- 构建输入已核对 5 份锁、嵌入式 Python、19 个 wheel、便携入口及 12 份随包文档。Oracle 尾部段实机正例、Oracle 12c 内网、PostgreSQL 原生精细检测实机正例和独立 Windows 物理断网验收仍待执行。本轮无实机专项、构建、推送、Tag 或 Release。
- 受控审核目录为 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261211-p2-final-345ea10c7a3a/`。源码快照内保存执行门禁时的治理文档，收口后的治理文档另列于审核 ZIP。

## 215. V091-DISK-RECLAIM-P2-001 — Oracle 测试整改及完整离线复验 — 2026-12-11

- 用户确认上一封存候选 `p2-final-345ea10c7a3a` 的 690 项 SHA-256 独立核验通过。新候选 `p2-final-217d11b186f7`，690 项源清单 SHA-256 `12bb73702a3f3f2166a778c124d1a6579b8c0b3a255a63ea129faf751fdbaa35`，源码 ZIP SHA-256 `97c722e949c9b3ed661e20ad2b744a28c5a4f35bae64853ba0cb4e60ab96fa5d`。变更仅含两份测试源码及治理文档，门禁前后封存输入一致。
- `ISOLATED_OFFLINE_TEST`。原 8 项和新增的 P1 空结果及采集失败依赖场景定向通过，共 10 项。保留 Oracle 已核验文件身份、覆盖完整性、估算数量及容量断言，P2 依赖逻辑原样保留。
- 新候选在普通 Windows 宿主进行一次完整离线回归，2,912 通过、0 失败、0 错误、2 跳过、36 取消选择，退出码 0。JUnit 起始时间为 2026-12-11T22:37:25.268699+08:00。Portable Update 31 项、Workbench 37 项、Top SQL 266 项、HTML/JSON 契约 36 项均为同一次执行的子集。
- 两项跳过为 POSIX 权限位和 Windows 当前令牌不支持创建符号链接。取消选择含 35 项已验收 pg_sleep 及 1 项实机系统用例，独立 SQL 截断文件于收集前排除。Ruff、严格 MyPy（102 个源码文件）、149 项 Registry 路由校验、690 项敏感信息扫描及 Git 差异检查通过。
- 四库历史重放和浏览器结果沿用 §214。Oracle 尾部段正例、Oracle 12c 内网、PostgreSQL 原生精细检测正例、独立 Windows 物理断网验收继续待执行。本轮未连接数据库，无授权、空间处置、构建、推送或发布。
- 新受控审核目录为 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261211-p2-final-217d11b186f7/`。保留上一候选的失败证据和各阶段冻结候选。新候选等待统一审核及 Full／Update 构建审批。

## 216. V091-DISK-RECLAIM-P2-001 — Windows x64 离线构建及制品校验 — 2026-12-12

- 独立审核通过，用户批准构建。Build ID `p2-final-217d11b186f7`，产品版本 0.9.1。核验 §215 的 690 项封存源码、12 份随附文档、便携入口、5 份依赖锁及运行时归档内的嵌入式 CPython 3.13.17 x64 和 19 个 wheel，逐项 SHA-256 匹配。
- `ISOLATED_OFFLINE_TEST`。Windows 11 x64、PowerShell 7.7.0 执行冻结的 `deployment/build_release.ps1`，2026-12-12T11:47:44+08:00 开始，退出码 0。pip 仅从已校验的本地 wheelhouse 安装。构建自检四库驱动及 149 项 Registry 就绪。发布脚本内置 Full、Update 和 SHA256SUMS 校验通过。
- Full 89,564,628 字节，SHA-256 `bc5f91853869f6d410abf925b1128ade117d8709eff079af9917d88b729754ce`。Update 40,387,605 字节，SHA-256 `8cdf3ed6fbe871e23a51e8ba5533acef294bbb0e65c0c4312986d03fca7e23d1`。额外核对 Full 449 项源码相关载荷及 33 项原始嵌入式运行时文件，Update 的 1,453 项程序文件与同批 Full 逐字节一致。Update 载荷不含用户目录。
- 受控归档 `V0.9.1/DISK-GROWTH/V091-DISK-RECLAIM-P2-001/20261212-p2-final-217d11b186f7-build/manifest.json`，SHA-256 `636566f877cda0544ce9aa24e745ea4cf20ed1f96331c8ff65442b43338259f4`。独立 Windows 物理断网验收为 `NOT_EXECUTED`，其他已登记实机限制保留。本轮未推送、创建 Tag 或发布 Release。

## 217. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — Slow Workbench 生产反馈整改 — 2026-12-12

- `ISOLATED_OFFLINE_TEST`。用户选择 `622cc199468f957fec8da9f12c3aaf251fbe101c` 加改前未提交内容作为专项基线。本轮源码补丁由改前文件逐一对照生成，源文件清单记录改前与改后 SHA-256。Disk-Growth P2 候选、RC6 冻结版本及历史证据沿用既有记录。
- 生产 HTML 显示采集开始为 `2026-12-11T09:12:51+08:00`，报告时间为 `2026-12-11T09:12:53+08:00`。原件 SHA-256 为 `465e9ecb17f18eed5a4225dfd23985216e5a0cd8a72ebb4a3d1489639332a14b`。离线投影复算得到 56 个活动 SQL 会话、100 条已展示会话、51 个受阻会话、51 条唯一边、50 条 TX 锁记录、1 个根及 5 条未结束事务。根 `1:75:32490` 直阻 31、间阻 20、总影响 51。中间节点 `1:1032:40642` 直阻 20。
- 代码整改涵盖会话容量及作用域、Oracle 原生等待状态、精确会话身份、事务关联、四库阻塞树与事务排序、当前 SQL 时长排序及合并后的活跃会话列表和抽屉。采用四库合成样本检查新增字段与显示逻辑。
- 本地 Edge 159 直接打开合成离线 HTML。9 项检查通过，验证桌面 1440 px、窄屏 390 px、折叠、排序、搜索、过滤、分页、详情、键盘焦点回归和剪贴板实际读回，截图 6 张。
- 专项与 Oracle 回归 172 项通过。Profile、超时及错误映射 54 项通过。扩大回归 520 通过、27 失败，27 个失败用例均在改前工作区复现。第一次 Oracle 超时模拟受默认临时目录路径影响，换用可写的较短临时目录后通过。Ruff、严格 MyPy 和 Registry 124 项校验通过。
- 证据目录 `reports/slow-workbench-production-20261211/`。清单 `evidence-manifest.json` 的 SHA-256 为 `94acae7f2b55e2e52d8ff99f7da4fd528fe32354bca49d0f74e032cf992b2905`。审核 ZIP 收录差异、字段对照、脱敏聚合、合成四库样本、截图、JUnit 与 SHA-256 文件。受限生产投影及原件留本机，未纳入 ZIP。
- `NOT_EXECUTED`。未连接生产或真实测试库。配对生产 JSON 未找到，原报告的实际 NULL、事务地址、会话资源与容量未得到新证据。生产 Oracle TM、实例／PDB 限额可见性及新可选视图在现用账号下的访问仍待验证。该轮提交时独立复审待进行。

- 历史说明。旧工作区 §188 与短 ID `V091-SLOW-PROD-FEEDBACK-001` 仅用于定位旧包。当前 §188 仍为 MySQL 验收。原审核包 SHA-256 为 `d7ee73ad18f4053303d80f485497f9e775c911429fd779977400ec60eee89c2a`。用户反馈该轮独立复审未通过，整改复提见 §218。

## 218. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — Slow Workbench 生产反馈复审整改 — 2026-12-12

- `ISOLATED_OFFLINE_TEST`。沿用 §217 的 Git 基线及未提交改动。候选 `slow-wb-r2-9413697289a5` 的 465 项源码和测试输入清单 `source/SHA256SUMS` 摘要为 `9413697289a5de65ecbca9fdf022ce8ee9fe28aa822bcc061b40d2f06db03c58`。已回放两次差异，42 个路径各阶段与清单一致，补齐 9 个缺失的版本链。生产原件不随包分发。
- 定向测试始于 2026-12-12T18:40:14.846453+08:00，61 项通过。Profile、超时与错误映射另有 54 项通过。扩大回归两侧均执行 482 项，改前 457 通过、25 失败，改后 458 通过、24 失败，两次退出码均为 1，各取消选择 65 项，无跳过、无新增失败。24 个节点仍失败，详见 `verification/compare.json`。Ruff、严格 MyPy、125 项 Registry 校验通过。
- 四库合成采样始于 2026-12-12T18:40:33.235698+08:00。实际 CLI 入口与默认双报告配对核验通过。离线 Chrome 158 共 44 项通过，含 SQL 实际复制读回和 390 px 交互。Oracle、SQL Server 的 PDF 各覆盖 HTML 预算内 100 条会话，标识和顺序一致。500 节点树片段 Python 分配峰值从 133,110,026 降至 1,804,543 字节。
- 归档批次 `V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/20261212-slow-wb-r2-9413697289a5/`。清单 `manifest.json`，证据 `files/reports/slow-wb-r2-9413697289a5-review.zip`。外层文件的校验回执独立登记。
- `NOT_EXECUTED`。真实数据库复验和授权均未执行。§217 记录的生产 JSON、NULL、地址、容量和资源可见性缺口仍保留。等待独立复审。P2 沿用 §§209–216。
- 归档核验回执。批次清单 `manifest.json` 的 SHA-256 为 `5a3e8889764722b99766feb94e24728f03f35d2132afedc59ce516793ef4bc9e`。审核 ZIP 共 8,089,100 字节，SHA-256 为 `6ac6bd4f3a90cdc24ace11fb279aa0bf992b42411693a7c0df11660a6ee0353b`。内层逐件清单 `SHA256SUMS.txt` 的 SHA-256 为 `9ff6cedbb0260bf48f306129fa0eceeba6f53df88cbcca4670691a870fa29daa`。解压后复核 664 个文件通过。仓库外受控副本 4 项大小、摘要及权限一致，仍为同卷留存。

## 219. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 24 节点集成复验 — 2026-12-12

- 用户确认 §218 定向复审通过。隔离副本以 p2-final-217d11b186f7 的 690 项封存源码为对照，集成候选 slow-wb-int-4b9a0a2f74aa，701 项摘要见 integration/review/source/SHA256SUMS。
- ISOLATED_OFFLINE_TEST。R2 原 ID 有 5 个参数差异，原样执行退出 4。映射后两侧 24 项通过。扩大回归基线 476 通过，集成 482 通过，均取消选择 65 项，无失败、无跳过，退出 0。最终扩大回归开始于 2026-12-12T19:32:58.093302+08:00。Ruff、严格 MyPy 和 152 项 Registry 通过。
- 本次仅在专项隔离目录留存。integration/slow-wb-int-4b9a0a2f74aa-review.zip 的 SHA-256 为 b982122a437a875db48d3512d7d50e9452856e38f10b086142b2f6bc47f5d01b。integration/review/SHA256SUMS.txt 的 SHA-256 为 bc61cefeb6af7d81fb4c56cc4e1d5c8949808dff9cd871031d2573c13be168ed。选择映射和裁决见 selection.json 与 decisions.md。
- NOT_EXECUTED。未验证真实数据库，不推断生产缺失字段。等待独立复审，不改变 P2。

## 220. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 完整离线门禁 — 2026-12-12

- ISOLATED_OFFLINE_TEST。slow-wb-int-4b9a0a2f74aa 在 Windows 上于 2026-12-12T22:17:22.082566+08:00 开始一次完整离线门禁。跑前跑后均与 701 项冻结清单一致，清单 SHA-256 为 4b9a0a2f74aa9d3f686657e6623c0d961909027ba14680e8b3649d756870e167。
- 门禁未通过，退出 1。2953 通过、17 失败、2 跳过，Portable Update 31 项均通过。取消选择 system 1 项和 pg_sleep 35 项。tests/test_sql_text_limit.py 在收集前忽略。未修复、未复跑，真实库 NOT_EXECUTED。
- 归档 V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/20261212-slow-wb-int-4b9a0a2f74aa-gate/manifest.json，SHA-256 为 54e1e347c1acac809ac88fdf979006069aa58651f448baa7949b445dacaaaa7d。批次内 files/integration/slow-wb-int-4b9a0a2f74aa-gate.zip 含原始 JUnit、日志、命令及节点记录，SHA-256 为 238aa00f09cfe315ae38f166c19e9354e2f508c46787bc7469ed64911ae842a7。等待审核。

## 221. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 17 节点整改与完整门禁 — 2026-12-13

- §220 原候选门禁 BLOCKED，原包与清单不变。专项隔离副本 integration/r3 新候选 slow-wb-int-4c75fabe480b，701 项跑前跑后哈希一致，清单 SHA-256 为 4c75fabe480b3011d1c45df216cd12fb70da379a6507d6758e285b80b49e4e56。未找到外部补丁原件，按交接重建锁表投影，更新 9 个测试文件。
- ISOLATED_OFFLINE_TEST。定向首次 16 通过、1 失败，补齐多父交叉引用断言后 17 通过。完整门禁于 2026-12-13T12:10:34.144980+08:00 开始，仅一次。2961 通过、9 失败、2 跳过、36 取消选择，收集前忽略 tests/test_sql_text_limit.py，退出 1。原 17 项全部通过。Portable Update 22 通过，首次安装模板改名 WinError 5 后另 8 项触发路径存在检查，具体拒绝原因未确认。真实库 NOT_EXECUTED。
- 受控批次 V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/20261213-slow-wb-int-4c75fabe480b-gate/manifest.json 摘要 e2483218ecc5652a4c1d724476de8bfa9b6c3c052672831505062570b9474ffd，files/slow-wb-int-4c75fabe480b-gate.zip 摘要 af96ac86383acad37800178b99ea663b7929650bcfb3e4f386bd3fdc0dc3350f。未复跑完整门禁，等待独立审核。

## 222. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — Portable Update 排查与冻结候选完整复验 — 2026-12-13

- §220、§221 历史失败记录保留。slow-wb-int-4c75fabe480b，701 项清单 SHA-256 为 4c75fabe480b3011d1c45df216cd12fb70da379a6507d6758e285b80b49e4e56。四次跑前跑后均匹配。未修改候选、权限、原始模板、发布包或 P2。
- 原首例失败在测试模板目录改名，未进入实际更新，8 项因目录残留中止。现场 31 个文件仍匹配只读排查摘要。未取得事发时句柄证据。原 WinError 5 未能复现，根因 UNKNOWN。
- ISOLATED_OFFLINE_TEST。Windows 非管理员用户，Python 3.12.14，Windows PowerShell 5.1 和 pwsh 7.7。从 2026-12-13T13:11:02.653440+08:00 起按顺序使用 4 个独立 basetemp，首例 1/1、原 9 项 9/9、便携更新 31/31。辅助脚本首次导入与标准库重名，未开始测试，启动失败日志保留。
- 满足情况 A，2026-12-13T13:11:59.580955+08:00 起执行一次完整离线门禁。2970 通过、0 失败、0 错误、2 跳过、36 取消选择，退出 0。原 17 项、Portable Update 31 项均通过。排除与跳过范围未变。严格 MyPy 102 文件、Registry 152 项、Ruff、701 项源码敏感信息扫描及隔离索引 Git 差异检查通过。
- 本批保存在专项隔离目录 integration/pu13，SHA256SUMS.txt 摘要 95cac79b5aef5dfc8b46a22d5e1c2bf4ffd7447f4074ad6d530b6188f7f160a3。integration/slow-wb-int-4c75fabe480b-portable-review.zip 摘要 37fcf05303556d3b51de5e43833441639942f9fc6fa0d5fe6a37683acfd8e2fe。因禁止改 ACL 且外部父目录继承范围过宽，未建立仓库外副本。真实库 NOT_EXECUTED。等待独立审核。

## 223. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — Windows x64 统一候选构建 — 2026-12-13

- §222 已通过网页版独立审核，用户解除离线门禁阻断并批准候选构建。旧 §220–222、P2 及历史制品保留。Build ID slow-wb-int-4c75fabe480b。2026-12-13T14:15:25+08:00 开始，Windows 11 x64、pwsh 7.7.0、项目 .venv，deployment/build_release.ps1 离线执行，退出 0。
- 原件与独立目录跑前跑后 701 项一致，清单 4c75fabe480b3011d1c45df216cd12fb70da379a6507d6758e285b80b49e4e56。12 份随包文档、便携入口、5 份锁、19 个 wheel、CPython 3.13.17 x64 已核验。
- Full 89,577,071 字节 SHA-256 2ce98c2dd8e2f8376192fda7770f47e452203a1b74a93a0b3986bc8d3f2b3c11。Update 40,400,425 字节 SHA-256 c092397f3934c6094ed3460e5bb09c6bc69e5adeb3d6320c2f537532e5556353。1,459 项 payload 逐字节相同。
- ISOLATED_OFFLINE_TEST。发布校验器、中文路径 CLI、帮助、空 Inventory、152 项 Registry 和四库驱动通过。SQL Server 使用宿主 ODBC 17。外层冒烟参数绑定及附加探针编码问题与后续结果见审核包 README。未在正式安装升级回滚，真实库和独立物理断网验收 NOT_EXECUTED。
- 受控根相对路径 V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/ 下 20261213-slow-wb-int-4c75fabe480b-offline-01/manifest.json，98 项，SHA-256 3f021f51ae235f377ad7caed569a556ae14ee7263def3925b449350bd42d3f96，files/pu13 为 §222 原始副本。20261213-slow-wb-int-4c75fabe480b-build-01/manifest.json，55 项，SHA-256 ac9ef8b3307dd91f9ad61bbdb54c4d799bf5842dba88998bb74998e7cfd1eee5，files/build13/artifacts 为制品。两个批次仅对新目录设置 ACL，逐文件复核大小与摘要通过，同卷留存。
- files/slow-wb-int-4c75fabe480b-build-review.zip，SHA-256 7d34c24ef23b94b44de4e0f612787f79d0eabe6d859a8791c8383e9e38c7614b。等待网页版独立制品审核。未正式发布。


## 224. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 发行文档修订和同版本升级 — 2026-12-13

- §223 的程序载荷通过独立审核，发行文档未通过。2026-12-13T14:44:15.6950687+08:00 开始新构建。父 slow-wb-int-4c75fabe480b 的 701 项仅使用说明.md 改变，子 slow-wb-int-b3079ec24faf 构建前后清单 SHA-256 b3079ec24fafc139db3ca38e6eca83b6b56536178da271c326529c1ef8bf303c。
- ISOLATED_OFFLINE_TEST。Full 89,576,730 字节 c2e1db59eec037c4df67995c02efbecd20fd65c159071329ba15861d37764a37，Update 40,400,050 字节 1dc62861decec37df172bbc21ee5b05067ab55a7f07c247ed695ecc5c5d8134f。三份手册相同，4 段命令解析、发布校验器、中文路径、四库驱动、1,459 项共同载荷通过。父子差异及 Oracle 文档 GUID 初筛误报见 parent-child.csv、checked.log 和 README。
- 历史正式下载 Full dg-reclaim-final-66fb38198527 的 GitHub 资产摘要 012e1162915f22c48ecf8065f372728164c3335feed61a106499c56942aba8fc 核验一致。隔离副本 0.9.1 升级到本批 0.9.1、手工回滚退出码均为 0。Registry 144 → 152 → 144，1,058 项合成用户文件及驱动文件不变，1,556 项原程序恢复。真实数据库、独立物理断网 NOT_EXECUTED。未正式发布。
- 受控根 V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/20261213-slow-wb-int-b3079ec24faf-doc-build-01/manifest.json，107 项，SHA-256 c2af583e99acf4ba17b75c86ce145621ac652661be7e6b16a1898d363da5eeec。files/doc13/artifacts 为制品，files/doc13/upgrade 为升级证据，files/doc13/build-archive-receipts.json 补交 §223 回执。逐文件大小和哈希核验通过，同卷副本。files/slow-wb-int-b3079ec24faf-doc-build-review.zip SHA-256 e167e9aa21df84d27b24168345eb04a937dc89dabcc51a741cf2131408850b2a。

## 225. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 统一候选独立技术审核与发布准备 — 2026-12-13

- 用户确认网页版独立技术审核通过。冻结 slow-wb-int-b3079ec24faf，清单 b3079ec24fafc139db3ca38e6eca83b6b56536178da271c326529c1ef8bf303c。正式发布仓库以 5becb20147c13893028cee5839a4676caead266c 为归并起点，治理收尾前 701 项逐字节匹配。之后仅同步 PROJECT_MEMORY、PROJECT_PLAN、TODO、Roadmap、Backlog、Progress 和本台账。另补历史四库审核链接目标与本批独立发行说明。原冻结清单不变。
- ISOLATED_OFFLINE_TEST。沿用 §222 的 2970 通过、2 跳过、36 取消选择及 Portable Update 31/31。§223 程序审核通过，§224 仅快速入门变动，发行文档和新 Full、Update、同版本升级、手工回滚及用户数据与自选驱动保护均通过独立复审。不重跑、不重建。本轮复核 §224 外层 manifest.json，摘要 c2af583e99acf4ba17b75c86ce145621ac652661be7e6b16a1898d363da5eeec，107 项原件与副本大小、SHA-256 一致。
- 真实数据库和独立 Windows 物理断网 NOT_EXECUTED。Oracle 生产同次 JSON 缺失，12c 内网及尾部段正例、PostgreSQL 部分膨胀估算与原生检测正例仍缺实机证据。历史 Portable Update WinError 5 根因 UNKNOWN。保留 §220、§221 及此前实机限制。未批准远端写入或正式发布。

## 226. V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001 — 正式发布与 Git 收尾 — 2026-12-13

- 用户批准发布与后续归并。[GitHub Release](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-slow-wb-int-b3079ec24faf)，标签 `dbatoolkit-0.9.1-slow-wb-int-b3079ec24faf`，源码 `d884a50a0fe24a4ddb5b59ab2a6af1892b97d058`，Build ID `slow-wb-int-b3079ec24faf`。main 从 `5becb20147c13893028cee5839a4676caead266c` 快进。发布后 2026-12-13T22:30:28.600778+08:00 核验 Latest、正式 Tag、四个历史发行及全部原标签。七项原始发行资产按名称、大小和 SHA-256 验证，重新下载后与已审文件一致，Full 和 Update 清单均为 0.9.1。
- DBAToolkit-0.9.1-Release-Notes-zh.md，5039 字节，SHA-256 `159e7ce153f1963087670867c6ca5c1ae973a7095e4ff6dcd63b87997586168b`。
- DBAToolkit-0.9.1-SHA256SUMS.txt，310 字节，SHA-256 `fd09226a57cdbb06b6c533c63512c7096f3cde42f5ff2fa5923afdeb45b36585`。
- DBAToolkit-0.9.1-User-Guide.md，6165 字节，SHA-256 `ed3229381002c4ba0b3feafea464519baa8054743e2c0e5731995e503c9a4b4c`。
- DBAToolkit-0.9.1-Windows-x64-Full.zip，89576730 字节，SHA-256 `c2e1db59eec037c4df67995c02efbecd20fd65c159071329ba15861d37764a37`。
- DBAToolkit-0.9.1-Windows-x64-Full.zip.sha256，105 字节，SHA-256 `f86a7973e878fafe333e151732b2dfc20cfdd8da4e5fb7d1d5cb9be91c3c1fcc`。
- DBAToolkit-0.9.1-Windows-x64-Update.zip，40400050 字节，SHA-256 `1dc62861decec37df172bbc21ee5b05067ab55a7f07c247ed695ecc5c5d8134f`。
- DBAToolkit-0.9.1-Windows-x64-Update.zip.sha256，107 字节，SHA-256 `4187fd0aef5c0843c5f5b7bf47677fc1275ce465eb28ff5db218631b282e154b`。

- ISOLATED_OFFLINE_TEST。外层 143 项按路径和内容核对。三份合成工具已单独提交至 `codex/offline-samples-b3079ec24faf`，提交 `db5b8c9f473e517b99bf832848269d46e2c3cb0e`，生成 14 个离线文件。旧 MySQL 验收说明的五表权限、验证和撤销口径按现行观察脚本补入权限文档，未授权、未连接数据库。未重跑历史专项。
- 受控归档 `V0.9.1/SLOW-WORKBENCH/V091-SLOW-WORKBENCH-PRODUCTION-FEEDBACK-001/20261213-slow-wb-int-b3079ec24faf-publication-01/manifest.json`，清单 SHA-256 `e664b06a4eb021c46e89e4bf11c2ef34eb6b9c265b79618dd59a5a254569f175`，68 项逐文件核验。`files/reports/pub-b307-20261213/` 保存远端与工作区核对证据。临时目录中 14 个历史验收目录拒绝访问，未更改权限。保留 §220–225 和同卷备份限制。
- 本批真实数据库与独立 Windows 物理断网 NOT_EXECUTED。Oracle 生产同次 JSON 缺失，12c 和尾部段、PostgreSQL 部分膨胀估算及精细检测正例仍待补证。历史 Portable Update WinError 5 根因 UNKNOWN。

## 227. V091-PERMISSION-COVERAGE-001 — 四库权限静态核查与提示修正 — 2026-12-14

- `ISOLATED_OFFLINE_TEST`。最终定向核验 2026-12-14T00:06:43.579642+08:00 开始。正式 Tag 对应 d884a50a0fe24a4ddb5b59ab2a6af1892b97d058，文档基线 c6eaa119bdf38c51df9a392dcbc1a67200facbe6。§226 的 Full 原件 SHA-256 匹配。上述两个提交、当前分支与 Full 的 152 对 SQL/YAML 逐字节一致，Oracle 52、MySQL 35、PostgreSQL 33、SQL Server 32。
- 主文档保留 §§119、120、124 的历史口径及 MySQL 验收观察五表说明。Oracle 现行阻塞查询不依赖历史锁对象。锁名不可见保留 ID，未点名的 ORA-00942 不指向具体权限。未修改查询、路由或授权模型。
- 首轮 55 项后补充数字错误码 942 的适配器提示及验证。最终 run02 独立 59 项通过，失败、错误、跳过均为 0。Registry 152 项、8 组路由校验、44 个 SQL Profile 映射、Ruff、严格 MyPy 和 Git 差异检查通过。仿真驱动及静态模板核对不证明真实账号权限。
- 受控归档 `V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261214-70167fb9d9b7-01/manifest.json`，清单 SHA-256 `116d779735c78d015e7edebb416ba336a8156731280f32e28a7c3303a5eb4e96`，32 项逐文件核验，同卷留存。相对证据目录 `files/reports/perm13/`，见 `run02/target.xml`、`run02/commands.json`、各检查日志、`scope.json` 和 `scope.patch`。八文件补丁 SHA-256 `70167fb9d9b73b3582432b096fa28306774176e36599a31f5e51d0e0e99cf5ed`。首次外部副本重放受系统 CRLF 转换影响，按仓库 core.autocrlf=false 复核后逐字节一致，见 `line-endings.json`。
- 实机连接、有效权限、授权、回撤及数据覆盖均为 `NOT_EXECUTED`。未执行历史全量门禁，未构建或发布，不改变 §226 发行记录。

## 228. V091-PERMISSION-COVERAGE-001 — 只读角色与授权范围复核 — 2026-12-14

- ISOLATED_OFFLINE_TEST。基线 c6eaa119bdf38c51df9a392dcbc1a67200facbe6 加 §227 变更。原审核 ZIP 的 SHA-256 为 d89184ec2b8e298eb6e598b2ca7ca01845fd7a5c523bd928e635b7ae9197d719，11 项改前原件一致。本次仅调整指南、矩阵、对应测试和治理记录。
- PostgreSQL 按有效继承复用统计或监控角色，SQL Server 2022 分开核验性能状态与资源库。Oracle 不绕过角色预检。MySQL 18 个脚本共用 12 张监控表，单库 SELECT 与按表读取二选一，验收观察五表边界不变。
- 合成授权文本 SELECT, LOCK TABLES 未触发 MySQL 分类器写入或高危标记。指南明确排除，是否收紧预检另审。本次未修改产品逻辑。真实账号有效权限、实机连接、授权与回撤均为 NOT_EXECUTED。
- 2026-12-14T18:50:05.538919+08:00 最终定向执行 50 项通过，失败、错误和跳过均为 0。Ruff、严格 MyPy、152 项 Registry、44 个 SQL Profile 和 8 组路由核验通过。三文件增量补丁 SHA-256 eea62ef9859f08178dca625b4d6b8422f8728040fdaab67b4cb9a1c2e16bba6e，重放字节一致。
- 受控归档 `V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261214-eea62ef9859f-01/manifest.json`，清单 SHA-256 `9112a67e91f9c36ec7d546c9a9402392d4b7fa09a37a89651d4fc002389bf679`。26 项副本逐文件核对，同卷留存。证据见 `files/reports/perm14/` 的 final/target.xml、final/commands.json、lock-scope.json、scope.patch 和 scope.json。保留 §227 原件。

## 229. V091-PERMISSION-COVERAGE-001 — 四库监控账号预检整改 — 2026-12-14

- ISOLATED_OFFLINE_TEST。c6eaa119bdf38c51df9a392dcbc1a67200facbe6 加 §228 原件，上一轮 ZIP SHA-256 为 69da01405bececbe5ba97dc8e6a1f3217270ef28363354dd1a46212f95a21878，11 项工作区文件均匹配。9 文件增量补丁 SHA-256 为 ad84e3acc0ad7b9678a5b44f3119737ef5fdd19e2cafff9551642cfc45df8082，重放后逐字节相同。
- 合成授权文本 SELECT, LOCK TABLES 从无风险标记变为 PRIVILEGED。覆盖 MySQL 5.7、8.0、8.4 预检夹具，确认列级写权限拒绝和 Performance Schema 只读路径。SQL Server 合成 EFFECTIVE UPDATE、BACKUP LOG 和继承的架构 CONTROL、EXECUTE 均由放行变为拒绝，监控读取路径保留。
- Oracle 检查已有对象、转授和角色拒绝路径，PostgreSQL 检查五项账号属性与两项只读设置。未新增查询。列授权、对象类型、角色继承、未知插件和间接执行能力等未覆盖范围见权限指南。真实连接、授权、撤销和有效权限实测为 NOT_EXECUTED。
- 2026-12-14T19:22:42.376779+08:00 启动定向验证，144 项通过，失败、错误、跳过均为 0。Ruff 7 文件、严格 MyPy 2 个产品文件、152 个 Registry 脚本、44 个 SQL Profile、8 组路由与 Git 差异检查通过。没有构建或发布。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261214-ad84e3acc0ad-01/manifest.json，SHA-256 为 69d95ade95d7f2d7a0f541b23033901f7f7e16fa198e761a7d47d8d03d90c35c。28 项副本已逐项核验，同卷留存。证据在 files/reports/perm15/ 的 run01/target.xml、run01/commands.json、comparison.json、scope.patch、scope.json 及 review.md。保留 §§227–228 原件。

## 230. V091-PERMISSION-COVERAGE-001 — 整表只读授权和四库账号预检 — 2026-12-14

- ISOLATED_OFFLINE_TEST。c6eaa119bdf38c51df9a392dcbc1a67200facbe6 加 §229 原件。上轮 ZIP 的 SHA-256 为 13ff09f2f974cbb40169a44b4f547feab9f54dd32d660ef8b1f2a7ae166d8607，17 项原文件均匹配。最终 17 文件增量补丁 SHA-256 为 701e158ba207ba3208851c64caf89ce9b39ffd8abc896da95c10fee86eb7be05，重放后逐字节相同。
- 指南只提供完整表或视图的读取授权。MySQL 局部读取不作为整表覆盖证据，未知权限停止预检。已获准补充 PostgreSQL、Oracle 和 SQL Server 各一条已有预检 SQL，沿用原超时、行数及只读校验。涵盖成员和 ACL 风险、转授及序列访问、固定角色。工具不建任何对象，不以试写验权。
- PUBLIC 公共临时表权限作为 public_temp 单列，未视为 public 模式持久建对象权限，不单独阻断。严格禁止临时写入的环境必须另审公共权限。其他库、间接特权、目录开销及原生版本兼容性未实测。真实连接、授权、撤销为 NOT_EXECUTED。
- 2026-12-14T19:38:40.290821+08:00 首轮定向 169 项通过。补充预检 SQL 后 2026-12-14T19:45:19.979778+08:00 最终定向 189 项通过，失败、错误、跳过均为 0，不累计。Ruff 12 文件、严格 MyPy 5 份产品文件、152 项 Registry、44 个 SQL Profile、8 组路由和 Git 差异检查通过。未构建、未发布。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261214-701e158ba207-01/manifest.json，SHA-256 为 c49c638e44c2344e5ecb8540556f55d0e1d66a69813cbf017a33bd725a7cff16。43 项副本逐一核验，同卷留存。证据见 files/reports/perm16/ 内的 final/target.xml、final/commands.json、scope.patch、scope.json、review.md，保留首轮 run01、phase1 及 §§227–229 原件。

## 231. V091-PERMISSION-COVERAGE-001 — 四库只读权限独立复审整改 — 2026-12-15

- ISOLATED_OFFLINE_TEST。§230 网页版独立复审暂未通过。本轮基于 c6eaa119bdf38c51df9a392dcbc1a67200facbe6 加 §230 审核包 f22d09331d64de1ad8b74194ac3fd35f3b9b88aed8a5557a2a1bb634ab5e06e2，原 23 份文件逐字节匹配。治理登记前 28 文件 scope.patch SHA-256 为 8356ed9b911af1d159ad6b93e1f40a621c306cde609ef2643718cfc3672795da，已隔离重放并逐项核验。
- PostgreSQL 14 不访问参数 ACL，15–18 核查直授、成员和公共参数权限。保留普通监控角色与 PUBLIC TEMP 例外，拒绝超范围角色、显式 TEMP 和持久建对象权限。MySQL 两条异常授权均为 UNKNOWN。Oracle ORA-00942 按模式、引号和完整对象核对。指南原 8 个混合块已拆分，扫描 58 份 Markdown 未发现混合执行块。SQL Server 本轮未改实现。
- 2026-12-14T20:07:16+08:00 首轮 345 项通过，Ruff I001 导入顺序未通过。修正后补充无范围输入与版本提示覆盖。2026-12-15T20:57:04.298323+08:00 最终独立定向 348 项通过，0 失败、错误或跳过，不累加。Ruff 16 文件、严格 MyPy 6 个产品文件、矩阵、8 组 Profile 校验、敏感信息及 Git 差异检查通过。增加参数预检后 Registry 152 → 153，移除 13 的三条绑定后活动绑定 127 → 124，去重 Profile 44 → 43。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-8356ed9b911a-01/manifest.json，SHA-256 为 a6ff503f62d1dfc3079089ded2faf00471ab8fc04eac658ca484e7f3e6258ab4。58 份原件与副本已核验，同卷留存。证据见 files/reports/perm17/ 的 run01、final/target.xml、final/commands.json、scope.json、scope.patch、comparison.json、review.md、postgresql.md、performance.md。保留 §§227–230 及正式制品。
- 权限目录开销仅做静态分析。真实数据库、实际性能、授权、撤销、试写均为 NOT_EXECUTED。未构建、未发布。等待网页版独立复审。

## 232. V091-PERMISSION-COVERAGE-001 — 四库预检首轮实机验收 — 2026-12-15

- WINDOWS_LOCAL_REAL_E2E，PARTIAL。2026-12-15T21:15:59.646128+08:00 至 21:16:36.057280+08:00，Windows PowerShell 5.1 和项目 Python 3.12.14。本地获准 Docker 四个独立测试资产各一次 test-connection。§231 全部 39 项改动与提交 fc3679c956da9477c744d7dd22668f5db165a9fd 一致，153 对脚本摘要匹配。首次定位 Inventory 发现目录优先，在连接前停止并核对单资产文件。没有重复连接。
- 表中耗时来自适配器日志，单位为毫秒。connect 已含脚本，不与脚本耗时相加。分类只表示当次准入判断。

|测试目标|准入与 CLI 退出码|脚本数|脚本耗时之和|connect|覆盖边界|
|---|---|---:|---:|---:|---|
|MySQL 8.4.11|通过，0|3/3|109|250|等待消费者未确认启用，不能据此断定权限不足|
|PostgreSQL 16|拒绝，1|1/2|750|1093|RELATION_RISK，未发起参数 ACL 检查|
|Oracle Free|通过，0|5/5|876|1375|实例版本字段 23.0.0.0.0，未独立核验完整版本族或 12c|
|SQL Server 2022|拒绝，1|2/3|297|485|有效 DELETE 权限，未发起 server_info，未执行删除|

- 11 条已执行查询与计划前缀、哈希、行数限制及生效预算一致。未超时或截断，最高单条占比 15%。两次拒绝的成功路径匹配标记为 false，保留原始记录并按实际执行前缀复核。核对脚本初版未处理 Oracle 无独立 query_timeout 的情况，修正离线核对后只重算留存数据。单次采样不证明大目录、并发或生产开销。
- PostgreSQL 须核查实际关系所有权、非 SELECT 或可转授 ACL，包括[上游 pg_settings 默认公共授权](https://github.com/postgres/postgres/blob/REL_16_STABLE/src/backend/catalog/system_views.sql#L569-L577)。未确认现场拒绝对象。SQL Server 须核实有效权限的对象、授权范围和来源。未取得独立权限快照，未补连、试写、授权、撤销或放宽准入。整对象覆盖、功能完整性及服务端资源影响未验。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-fc3679c956da-01/manifest.json，SHA-256 为 75507c37aa5637e2811ec2fc0814d3e354d9d12031a30f7829c673897a960e73。22 份同卷副本逐项核验。原件索引 files/reports/perm232/ 下的 result.md、summary.json、time.csv、环境记录、分库事件及离线核对脚本。保留 §§227–231。正式版本未变。

## 233. V091-PERMISSION-COVERAGE-001 — PostgreSQL 与 SQL Server 拒绝归因 — 2026-12-15

- WINDOWS_LOCAL_REAL_E2E，两个目标仍拒绝准入。2026-12-15T21:37:33.366925+08:00 至 21:37:34.276457+08:00，基线 0e54c0f03b885d2ed8c9394391ff37356a2147df。核对 §232 的 22 份副本及两份指定 Inventory 摘要。Windows PowerShell 5.1、项目 Python 3.12.14，两个原 Docker 测试目标各连接一次。原预检命中风险后，在同一连接补查一次只读目录，原结果交回准入检查。单条补查上限 5 秒、101 行、256 KiB。均未超时或截断，两条连接均已释放。
- PostgreSQL 16.15，postgres 库只读会话。preflight 16 ms，补查 421 ms。RELATION_RISK 唯一命中 pg_catalog.pg_settings 对 PUBLIC 的不可转授 UPDATE，完整 ACL 与 pg_init_privs 一致，观察到 pg_settings_n、pg_settings_u 规则。[原生语义](https://www.postgresql.org/docs/16/view-pg-settings.html)为受参数权限约束的会话级 SET，不能据此推断业务表可写。参数 ACL 尚未检查，保留拒绝结果。
- SQL Server 2022 16.0.4305.5，master 库。monitor_permissions 94 ms、2632 行，补查 94 ms、3 行。数据库用户 guest 拥有 [guest] 架构，DELETE、INSERT、UPDATE 的有效权限均经 HAS_PERMS_BY_NAME 确认。首报 DELETE。两项角色 db_owner、db_datawriter 均未命中，当前目录未见对应直接或角色授权，未证明全库或业务表可写。登录与专用数据库用户的 SID 映射待核对。
- 查询顺序执行，未锁定目录快照。仅核查可见元数据，无试写、授权、撤销或产品改动。未复跑另外两库。本次定位不替代完整准入验收。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-0e54c0f03b88-01/manifest.json，SHA-256 为 1cc3d0692845db25b4aa8fb0d71bd2c54fbace3496e7d5a51f7aa2623cc42780。12 份副本与原件逐项核对大小和摘要。files/reports/perm233/ 下保留 result.md、分库记录、环境记录、补查 SQL 及脚本。保留 §§227–232。

## 234. V091-PERMISSION-COVERAGE-001 — SQL Server 内置 guest 空架构例外 — 2026-12-15

- 用户批准 master 的内置 guest 共享身份在自有空架构上的默认有效权限，含 CREATE SEQUENCE，必须明确警示。仅限确认身份、架构、所有权、目录为空、角色核验明确及数据库有效 CONNECT 的场景。保留对 CREATE TABLE、其他写入、管理及转授权的拦截。未变更数据库权限。共享身份可创建持久序列，当前空架构不保证未来安全。
- ISOLATED_OFFLINE_TEST。初版 SQL 字面量触发 Registry 拒绝，另遇临时路径 WinError 3，72 通过、129 失败。仓库内 basetemp 被拒，退出码 4。复用原有数据库级有效权限结果，独立短路径初版 202 通过。批准序列例外后，21:55:08 +08:00 起最终定向 142 通过，0 失败、错误或跳过，67 未选，含 23 个 guest 节点。153 项 Registry、Ruff、严格 MyPy、Git 差异检查通过。各轮结果单列。
- WINDOWS_LOCAL_REAL_E2E。Windows PowerShell 5.1、项目 Python 3.12.14、本机 SQL Server 2022 Docker 16.0.4305.5。21:53:18 +08:00 初版命中架构级 CREATE SEQUENCE 拒绝。21:55:57.778973 至 21:55:58.013220 +08:00 经批准后使用 CLI test-connection --json 复验通过，退出码 0，3 项 SQL 无超时或截断。monitor_permissions 2632 行、109 ms。stderr 警示一次，JSON 保留 7 项例外和持久序列警示。仅验证该测试资产准入，未授权、试写或操作业务对象，未验其他版本或生产库。PostgreSQL 仍按 §233 拒绝。
- 代码基线 0e54c0f03b885d2ed8c9394391ff37356a2147df，最终六文件补丁 SHA-256 为 5e5916e2f458e2afa27fe1d485911b8adc9059ef5b62df652fcdf1ff7e6ef2c4。受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-5e5916e2f458-01/manifest.json，SHA-256 为 59f8940d95b4a3801d444d9e495f1c9f2f4caec40f6f4c68b97d19342d55af08。41 份副本核验一致。files/reports/perm234/ 保留初次拒绝、失败记录及 result.md，approved/ 下为最终补丁、命令、JUnit 和实机结果。保留 §§227–233。

## 235. V091-PERMISSION-COVERAGE-001 — PostgreSQL 系统视图默认授权与参数预检 — 2026-12-15

- 仅匹配 pg_catalog.pg_settings 所有者对 PUBLIC 的初始不可转授 UPDATE，核对视图 OID、initdb 关系级初始授权及两条原生更新规则的名称、事件、启用状态和替代标志。未校验规则体。授权名称作为固定参数绑定，不执行更新。保留其他关系、所有权、角色、列级写入、转授及 15–18 参数 ACL 检查。
- ISOLATED_OFFLINE_TEST。初轮 122 通过、1 失败，新测试的 SQL 文本断言遗漏外层括号。改用合成输入对实际授权判断条件做 9 组内存对照。22:04:08 +08:00 起最终定向 132 通过、0 失败、0 错误、0 跳过、188 未选，退出码 0。153 个 Registry 脚本、Ruff、严格 MyPy 和敏感信息扫描通过。默认 Git 空白检查仅报告 CRLF 行尾，保留既有行尾，使用 cr-at-eol 检查通过。
- WINDOWS_LOCAL_REAL_E2E。22:04:57.483169 至 22:04:57.808046 +08:00，Windows PowerShell 5.1、项目 Python 3.12.14、获准本机 PostgreSQL 16.15 Docker 监控资产。一次 CLI test-connection --json 通过，退出码 0。preflight 94 ms、1 行，preflight_parameters 15 ms、0 行，均未超时或截断。PUBLIC TEMP 存在，未命中 pg_read_all_data。无授权、撤权或试写。MySQL、Oracle 沿用 §232，SQL Server 沿用 §234。四项为分批准入验证，不代表生产或所有版本、目录规模和采集模块通过。
- 基线 0e54c0f03b885d2ed8c9394391ff37356a2147df，12 文件补丁 SHA-256 为 2356e6413006d6942ff1a3a3be79f454850866340a33412cd64a24b1ef030a96。受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-2356e6413006-01/manifest.json，SHA-256 为 65b3db99f82ff12b77b353565f3ba515392a62d7053e4464234cc3f0c44f0b61。29 份副本逐一核验一致。files/reports/perm235/ 下 run01 保留初轮失败，final 保留输入清单、补丁、命令、JUnit、脚本摘要和实机结果。保留 §§227–234。

## 236. V091-PERMISSION-COVERAGE-001 — 四库只读权限预检正式发行 — 2026-12-16

- 用户批准正式发布。[0.9.1 permissions-dbd318cded65](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-permissions-dbd318cded65)，发布时刻 2026-12-16T10:36:17Z。标签 dbatoolkit-0.9.1-permissions-dbd318cded65 指向 3955af3e13d76b55b7c864980d2c313fd22f7101。产品构建输入 dbd318cded6509ea8ba3a87ae69576a78d1d480d，708 项 Git 文件、嵌入式 Python 3.13.17 和 19 个 wheel 哈希见 inputs.json。标签提交与输入仅差开发依赖、Registry 原始换行保留规则、PostgreSQL 16 离线验收脚本和测试。程序、Registry、构建及随包文件一致。
- ISOLATED_OFFLINE_TEST。首次 Windows CI 缺少 PyMySQL。补齐开发依赖后 9 项失败，Windows 检出换行改变摘要，超时验收夹具遗漏 preflight_parameters。两项修复后短路径定向 70 项通过。保留首次失败和临时路径超长证据，仓库内临时路径被拒。[标签所指提交的 Windows 构建](https://github.com/XieZaki/dbatoolkit/actions/runs/49565819175) 3296 passed, 9 skipped，Ruff、严格 MyPy 和构建校验通过。GitHub 按 main 触发，保留原 v0.9.1。发行使用本地验证的独立 Build ID，未使用工作流自动发布。
- 本机离线制品校验通过。Full 5,592 文件、Update 1,464 文件，共同载荷 1,461 文件一致。中文路径、四驱动和 153 项 Registry 通过。首次冒烟器相对路径有误，改用绝对路径通过。上一正式 Full 全新副本升级后，初次校验误将默认驱动指针视为用户文件。逐一确认四项指针更新且旧版备份有效，9 项配置和数据等文件未变，手工回滚恢复原 5,594 个文件。仅合成用户数据，未操作现有安装。
- GitHub Latest 和七项下载的文件名、大小、SHA-256 及包内 Build ID 核对一致。Full 9d6f584610448a0e184b5a76eed6e2f2befae0ef610117085a7054cd5c2c3f5d，Update 22128fda261b4d2e1c927806424fe969540de2471b28c9d61d57f4daef9d7436。历史五次发行资产和六个标签引用保持不变。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261215-dbd318cded65-01/manifest.json，SHA-256 436a1e46c21fce4c135056f51c7a8c3fddc938075c8f1772208d16451b1bff36。54 项逐文件核验，批次始于 2026-12-15T22:27:31.660324+08:00。files/reports/perm236/ 保存输入、失败与通过证据、升级回滚及下载回执，files/dist/perm236-src/out/ 保存发行原件副本。同盘归档。真实数据库与独立物理断网本轮 NOT_EXECUTED。四库测试资产分批预检见 §§232–235。保留其他版本、生产、跨库、大目录开销及 §226 历史限制。

## 237. V091-PERMISSION-COVERAGE-001 — 发布后开发基线核对与保全 — 2026-12-16

- ISOLATED_OFFLINE_TEST，仅文件、提交及历史证据核对。基线清单生成于 2026-12-16T18:51:57.000601+08:00。GitHub main 为 6df437bc2a6f2764f0f2ccec1f5db182209aedbb，包含 §236 发布后的文档提交。独立副本在文档整理前的 710 个文件与该提交逐字节一致。原标签 3955af3 对应 709 个文件，新增路径为中文发行说明。既有发布和产品代码不变。
- 外层 HEAD 622cc199468f957fec8da9f12c3aaf251fbe101c 是上述提交的祖先。暂存区为空，87 个已跟踪修改、46 条未跟踪记录合计 133 项。展开 MySQL Timeout Review V2 目录后共 143 个文件，路径和摘要与 §226 留存矩阵逐一匹配。
- 78 个同路径、6 个异路径文件逐字节一致。52 个同路径差异和旧验收包中的 2 个脚本或测试由新版接续。五表观察权限补丁的有效内容已进入权限指南。两份相同旧说明、烟雾记录、旧 ZIP 仅留档。归并没有发现需要回填的独立产品增量。三份合成生成器保留在远端 codex/offline-samples-b3079ec24faf（db5b8c9），不并入发行分支。
- 台账依据 §§157、180–186、196–218、224–236 区分历史阻断与后续交付。MYSQL-DRIVER-PROVENANCE-001 沿用 2026-11-02 OFFLINE-RUNTIME-001 已核实的 PyMySQL 1.1.3 wheel 和 2.2.8 兼容标识。本次没有安装驱动、重测或变更版本策略。
- 受控清单 V0.9.1/PERMISSIONS/V091-PERMISSION-COVERAGE-001/20261216-main-6df437bc-01/manifest.json，SHA-256 4c44f7771bbb1652040d095509729e78c27af17fdfddb58c25f8c51abe1c6d9b。同盘归档 143 项原件及 7 份核查资料，均已核对大小和摘要。清单内 files/reports/baseline-20261216/ 的 status-133.csv 对应 Git 条目，matrix-143.csv 记录逐文件去向及原始摘要。文件核查时间不代替原始实机采样时间。
- 本轮数据库、浏览器、回归、构建和物理断网验收均为 NOT_EXECUTED。保留权限专项独立复审和已有实机覆盖限制。

## 238. SQL-TIMEOUT-ISOLATION-006 — 四库模块隔离与重连失败留证 — 2026-12-17

- 基线 `02c2abf9f3bb438a54ae0f1996ab09c0364221ad`。本地增量 `iso006-d0832484698f` 涉及 12 个产品文件、1 个新增测试文件。变更文件摘要 `d0832484698fe8c65491db909014bae305603d4cb679374f700fcd96786fefca`。按路径排序的 SHA-256 清单见 candidate.json。source.patch 在隔离副本按仓库换行设置应用，13 项字节一致。
- ISOLATED_OFFLINE_TEST。最终定向运行 2026-12-17T19:07:00.930752+08:00 至 19:07:11.265289+08:00。66 passed，失败、错误、跳过均为 0，退出码 0。新增 27 项，相关既有 39 项。覆盖四库分阶段恢复、原 SQL 不重试、依赖失败、重连失败停采及错误保留、SQL Server 旧版日志与跨库锁元数据。注入驱动的 CLI 验证新连接预检顺序、HTML 与 JSON 及首错和重连错误。原有必需项失败仍不完整，可选项受限保留有效结论。
- 最终 Ruff 通过，严格 MyPy 检查 12 个产品文件通过。保留首次仓库内 basetemp 被拒绝、类型检查失败以及中间批次；不累加各轮通过数。原始命令和退出码在同名 JSON。历史运行 `reports/sql-isolation-006-20261216/`，最终记录 `reports/sql-isolation-006-20261217/isolation-final.xml` 及同名日志、命令回执。
- 受控清单 `V0.9.1/SQL-TIMEOUT/SQL-TIMEOUT-ISOLATION-006/20261217-d0832484698f-01/manifest.json`，SHA-256 `a378bd7f5b1f5db183e20e6718527e514cbe28c1049665e88fd1bd67652526e2`。44 份文件已核验大小与 SHA-256，原件保留。同盘受限副本不替代异盘备份。
- 本轮真实数据库、数据库端停止确认、浏览器、全量回归及构建均为 NOT_EXECUTED。保留 §§86–112、184 的版本及观测限制。未更改授权、取消方式、超时预算或 SQL。等待独立复审。

## 239. SQL-TIMEOUT-REPORT-007 — 四库超时证据一致性 — 2026-12-17

- 用户确认 §238 网页版独立审核通过，冻结 `iso006-d0832484698f`。保留原补丁和归档，复核 13 项源码及测试和 5 份治理文件均与原件一致。本次基于同一 HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad 叠加父项。增量 `report007-ffaa19d09fbc` 涉及 10 个产品文件和 1 个新增测试文件，清单摘要 ffaa19d09fbc4422617fc75f17b33454953f7bc0acd8230736e0a9293c94d9e6。source.patch 在隔离副本应用后 11 项逐字节一致。
- ISOLATED_OFFLINE_TEST。四库 Slow 注入 Execute 超时，前后样本各自通过一次 CLI 生成对应 HTML 和 UTF-8 JSON。旧 HTML 缺取消机制和原因，HTML 和 CLI 未单列脚本预算。新输出核对版本、模块、脚本、全局与脚本及生效上限、阶段、实际耗时、脱敏错误、取消和连接状态。客户端超时不能证明服务端停止。样本预期非零退出，详见 before/、after/、review-checks.json。
- 2026-12-17T20:02:00.993680+08:00 至 20:02:09.186924+08:00 定向 pytest 33 passed，失败、错误和跳过均为 0，退出码 0。新增 22 项，直接相关既有 11 项。另覆盖 Fetch、多项失败、第五项限制、驱动与服务端返回差异、普通错误携带预算、版本检测失败、机器输出。Ruff 及 10 个产品文件的严格 MyPy 通过。首次双超时夹具缺少 connections 空结果及静态检查中间记录均保留，不累加轮次。
- 原件 `reports/sql-report-007-20261217/`，最终 JUnit 为 report-final.xml。命令、时间与退出码见同名 JSON。受控清单 `V0.9.1/SQL-TIMEOUT/SQL-TIMEOUT-REPORT-007/20261217-ffaa19d09fbc-01/manifest.json`，SHA-256 `5f3fb3566c9ac9eb93fae135adf0ab83a072e265d6fdeaad376dfebfb9cd4ce8`。120 份文件按字节数和 SHA-256 核验，同盘受限副本不替代异盘备份。
- 真实数据库、数据库端实际停止观测、浏览器、完整回归和构建均为 NOT_EXECUTED。009 及历史覆盖限制不变。等待网页版独立复审。

## 240. SQL-TIMEOUT-TESTS-008 — 四库跨模块离线覆盖 — 2026-12-17

- 用户确认 §239 网页版独立审核通过，冻结 `report007-ffaa19d09fbc`。HEAD 为 `02c2abf9f3bb438a54ae0f1996ab09c0364221ad`，叠加 §§238–239 本地增量。复核两批 44 和 120 份原件、受控副本及清单。父项 712 项文件在治理登记前核验无差异。新增 `tests/test_sql_timeout_recovery.py`，候选 `tests008-dae46e441c2d`，增量清单 SHA-256 `dae46e441c2da6035662542ce4e5412e74a2fd2a9074b57eeaa2d868a905f4b7`。产品及原有测试不变。
- ISOLATED_OFFLINE_TEST。首次 11 通过、1 失败。SQL Server 拒绝夹具只传入 42000，缺少原生码 229。补齐模拟输入并增加原生码及预检顺序断言。保留 initial.xml、首次源码和差异。最终 2026-12-17T20:22:57.409735+08:00 至 20:23:02.398498+08:00 单独运行新增文件，12 passed，0 failed，0 errors，0 skipped，退出码 0。Ruff、Git 差异检查及增量补丁隔离还原通过。
- 四库各 3 项。执行超时后关闭失败仍保留超时首错，连接 UNKNOWN，后续经新连接预检继续。两次 Fetch 累计越界后不再取数，重连预检拒绝后停采并保留两次错误。注入原生断链，核对不重放原 SQL 和独立模块恢复。使用既有 CLI、HTML、JSON 与安全审计路径。关闭失败不等于数据库返回取消失败。
- 原件 `reports/sql-tests-008-20261217/` 下的 coverage.md 对照设计 T-01～T-14，recovery.xml、recovery.log、recovery.json 记录最终执行。受控清单 `V0.9.1/SQL-TIMEOUT/SQL-TIMEOUT-TESTS-008/20261217-dae46e441c2d-01/manifest.json`，SHA-256 `16a3000531aa28805f8cbaa49a70ed4c7aacfe12a902a34227b05ccfc06e90db`。19 份离线证据逐项核对字节数及 SHA-256，同盘受限副本不替代异盘备份。
- 本轮 T-13 全量回归、真实数据库、数据库端停止观测、浏览器及构建均为 NOT_EXECUTED。保留 SQL-TIMEOUT-MYSQL-005 和 SQL-TIMEOUT-CANCEL-VERIFY-009 既有边界。等待网页版独立复审。

## 241. SQL-TIMEOUT-CANCEL-VERIFY-009 — SQL Server 独立观测入口 — 2026-12-17

- 用户确认 §240 网页版独立复审通过，冻结 tests008-dae46e441c2d，并批准四库补验方案。基于 HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad 叠加 §§238–240，713 项父文件匹配。候选 cancel009-sqlserver-36aea7d49a7b 新增 3 对测试 SQL 和元数据、观测器及专项测试。增量清单 SHA-256 为 36aea7d49a7bf3544136234cf6770b9836adf70e12589804cecdd3374bd293b8。产品源码、产品 Registry、既有测试未变。
- ISOLATED_OFFLINE_TEST。2026-12-17T21:40:18.940+08:00 至 21:40:24.177+08:00，targeted.xml 单轮 40 passed、0 failed、0 errors、0 skipped，退出码 0。覆盖独立身份绑定、观测就绪、指纹及请求变化、活动残留、稳定空闲、跨界采样、不可见与权限失败、时间窗口、模拟 Execute 与首行后 Fetch 超时。HYT00 仅作驱动回执。稳定空闲不能证明取消原因。两行对照不能保证超时。
- 首次仓库内临时目录被拒，未执行用例。cases.xml 为 23 通过、1 个浮点精度失败和 11 个临时路径错误。recheck.xml 为 32 通过、3 个同刻度时序失败。缩短临时路径、采用精确容差并改用高分辨率单调计时，保留相等时刻拒绝。最终 Ruff、独立测试 Registry、观测器严格 MyPy 通过。两个新增文件联合严格检查限定到显式目标，初跑旧 tests/test_sqlserver.py 的 11 项诊断保留。原始日志、命令及退出码见同名文件。
- 原件 reports/sql-cancel-009-sqlserver-20261217/。受控清单 V0.9.1/SQL-TIMEOUT/SQL-TIMEOUT-CANCEL-VERIFY-009/20261217-36aea7d49a7b-01/manifest.json，SHA-256 为 bef9af3d5136e56ff20d3e78f49e5d2b7c8adce5401e7b52f26fcd834f1ab5f1。45 份原件与同盘受限副本逐项核对大小及 SHA-256。
- 本轮四库实机、服务端停止取证、真实网络 Fetch、历史专项、完整回归及构建均为 NOT_EXECUTED。受控慢语句仍需单独审查，未改变 §112 及其他引擎的历史结论。等待网页版独立审核。

## 242. SQL-TIMEOUT-CANCEL-VERIFY-009 — SQL Server 实验室 ODBC Execute 固定短等待 — 2026-12-17

- 用户确认 §241 独立审核通过，冻结 cancel009-sqlserver-36aea7d49a7b，批准 E2 实验室夹具及定向离线测试。基线 HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad 叠加 §§238–241 增量，721 项父文件在治理登记前核验一致。候选 cancel009-waitfor-840bd427a511，新增验收工具、测试专用只读身份查询及元数据、定向测试共 4 个文件。增量清单 SHA-256 为 840bd427a5112113bcdefbf9dbbbf4e9f9647192086600522596e1fb53ee984f。source.patch 隔离应用后 4 项一致。产品、正式 Registry、只读规则及 §241 的源码与用例未修改。
- ISOLATED_OFFLINE_TEST。固定 4 秒 WAITFOR DELAY 只用于独立实验室目标的 ODBC Execute 对照，查询超时 2 秒。单独校验只读观察端和测试端的身份、会话、连接、数据库及无活动事务。观察就绪后单次执行，驱动报错和清理分别记录。覆盖主体相同、观测失败、时间不足、严格上限、错误阶段、报错后目标仍活动、随后空闲或消失、清理失败等合成场景。HYT00 仅作驱动回执。
- 首轮 31 通过，严格 MyPy 指出测试夹具上下文管理器推断为父类。修正测试类型引用并补充边界。最终 2026-12-17T21:57:02.396+08:00 至 21:57:12.725+08:00，targeted.xml 单轮 36 passed，0 failed、0 errors、0 skipped，退出码 0。Ruff、验收工具独立严格 MyPy、限定显式目标的两文件严格 MyPy 及测试夹具校验通过。首轮与最终命令、日志、退出码分别留存，未累加轮次。
- 原件 reports/sql-cancel-009-waitfor-20261217/。受控清单 V0.9.1/SQL-TIMEOUT/SQL-TIMEOUT-CANCEL-VERIFY-009/20261217-840bd427a511-01/manifest.json，SHA-256 为 440830eb4e5ee88d5f6414bc3778dd29e768cf4b34dc2f639bd3ad6fe4b6d7a4。35 对原件与受限副本逐项核对大小及 SHA-256，仍为同盘留存。
- 四库真实数据库、实际 ODBC 驱动行为、Attention 和服务端停止取证、真实网络 Fetch、完整回归及构建均为 NOT_EXECUTED。真实网络 Fetch 暂缓，未以 E2 替代产品 T-03、T-05。等待网页版独立审核。


## 243. V091-PG-SSL-SYNCREP-001 — PostgreSQL SSL 与同步复制确认等待 — 2026-12-18

- ISOLATED_OFFLINE_TEST。2026-12-18T18:57:37.577268+08:00 保存 main 02c2abf9f3bb438a54ae0f1996ab09c0364221ad 上的现有工作区 39 份文件。原件 reports/pg-sync-20261218/，baseline.json 与 scope.patch 分别包含基线摘要与本节归档登记前的专项增量。§236 发行及 §242 候选保持独立。
- 合成重放 before/ssl → final/ssl 复现并纠正 DEFAULT / UNKNOWN / SQL_EXECUTION_ERROR，现为 verify-full / SSL_UNSUPPORTED / CONNECTION_FAILED，实际协商未确认。before/sync → final/sync 从原始等待事件增加一次有界复制查询及锁影响。六种模式、来源、权限受限、超时、部分数据及多层链见 tests/test_pg_sync_ssl.py。历史四库合成 JSON 回放见 replay-final.log。100 会话合成渲染 0、1、100 等待的三轮中位数分别为 445.4、437.7、474.0 毫秒，Python 分配峰值最大 6,902,482 字节。无服务器性能推断。
- 首轮隔离回归 3352 通过、120 失败、2 跳过、1 排除。修正 SSL 元数据附加阶段后 Windows 主机离线 pytest -m "not system" 3468 通过、11 失败、2 跳过、1 排除，含 Portable Update 31 通过。Oracle 4 和 PostgreSQL 6 个超时 HTML 一致性用例、既有 .venv 临时目录检查 1 项在原基线复验同样失败，见 windows.xml、previous.xml、gate-comparison.json。跳过 Windows 无 POSIX 权限位及不可创建符号链接分支。排除真实 CLI system。最终概览去重与中文来源调整后定向 286 通过，未再整套复跑。Ruff、严格 MyPy 103 文件、Registry 154 脚本、敏感扫描通过。全工作区默认 git diff --check 有 CR 行尾告警，对照 cr-at-eol 返回 0。完整门禁未通过。
- 2026-12-18T19:11:31.3751453+08:00 归档至 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-02c2abf-01/manifest.json。SHA-256 为 F0A93736A68A0EBE20A9085C9AAC37E8842275798A327A6B947F82E3CF5548E0。115 对原件与受限同盘副本逐项核对大小与 SHA-256。
- NOT_EXECUTED。无本轮唯一指定的测试资产，未连接真实数据库或验证实际 TLS、监控字段、主从故障及恢复。浏览器交互、候选冻结、构建和发布未执行。verify-local.ps1 仅作本机单资产只读入口，已检查语法。

## 244. V091-PG-SSL-SYNCREP-001 — §243 后续门禁 A、B 审批与冻结 — 2026-12-18

用户批准 A、B 最小整改。冻结标识 `gate-d5e5e9f7153d` 取自 changes.patch 摘要，仅涵盖下表三个文件。基线为 main `02c2abf9f3bb438a54ae0f1996ab09c0364221ad` 加 before.json 中已有工作区差异。未冻结产品发行候选，未改变 Backlog 状态。§243 保留当时的失败记录。

| 冻结文件 | SHA-256 |
|---|---|
| scripts/acceptance/verify_postgresql_timeout.py | e1cda9ac963acf02b43b4c56db5c444865d9a8c1394ad055fff7ba8b3a67348d |
| tests/test_postgresql_timeout_acceptance.py | 51bda4d23594a2c22ff476f0d102197519108490c08d498dda36332011be117a |
| tests/test_repository_safety.py | 43990fc4a4832e333083d4cd5cbd6fac48ae5a708306db7d8824af2f6287c1a4 |

- ISOLATED_OFFLINE_TEST。A 按唯一采集记录核对 HTML 字段、脱敏消息及取消语义，B 使用唯一临时路径，未删除旧目录。Windows 主机 Python 3.12.14。定向 2026-12-18T19:24:50.5605189+08:00 至 19:25:10.9129047+08:00，183 通过。完整离线 2026-12-18T19:25:14.2657237+08:00 至 19:27:53.5554221+08:00，3500 通过、0 失败、0 错误、2 跳过、1 排除，退出码 0。原 3481 项均保留，新增 21 项。原 11 项两轮均通过。跳过 POSIX 权限位和 Windows 符号链接令牌限制，排除真实库 system。轮次不累加。
- Portable Update 31、PG 专项 40、阻塞树及预算 9 项包含在完整回归中。20 份既有超时报告复核通过，四库历史合成 JSON 回放 HTML 字节一致。Ruff、项目严格 MyPy 103 文件、Registry 154 脚本、敏感扫描及本次差异检查通过。全工作区默认 diff --check 的 CR 行尾告警与基线相同。额外测试文件严格 MyPy 仍有 4 项既有夹具类型错误。详见 review.md、prior-11.json、full.xml、targeted.xml、node-comparison.json、types-before.log 和 types-with-test-path.log。
- 原件 reports/pg-gate-audit-20261218/。2026-12-18T19:28:34.1106717+08:00 受控归档 `V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-gate-d5e5e9f7153d-01/manifest.json`，SHA-256 `A3F77E3D26A9FF33A2F752EFCAE1DB4CC94A9A9F5CC2D021E533A2E572225C41`。changes.patch SHA-256 `d5e5e9f7153d4e37da4cb1f32543f6cd7ec0463b626d16bc3c34893f7919be5b`。2026-12-18T19:34:51+08:00 冻结复核确认 53 对原件与受控副本大小及摘要均匹配，补录前 729 个文件与 after.json 一致，三文件实际差异与补丁逐字节相同。仍为同卷留存。本轮未重跑上述测试。
- NOT_EXECUTED。实库、Docker 操作、真实权限与故障恢复、浏览器交互、正式构建及发布均未执行。[实库专项验收方案](../acceptance/postgresql-ssl-syncrep-v091.md) 仅提交审核，不能作为验收通过证据。

## 245. V091-PG-SSL-SYNCREP-001 PostgreSQL 16.11 隔离验收脚本离线核验（2026-12-18）

- 用户批准 [§244 所附方案](../acceptance/postgresql-ssl-syncrep-v091.md) 的四项设计。本轮仅交付[脚本与审核说明](../../tests/integration/pg16_lab/README.md)。HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad，补录前 730 个原文件摘要未变。新增 8 文件清单 snapshot.json SHA-256 为 7efc3b2bbfa8bb11cdb6637a489be41f28c31617cee1189aaa0902975649dce8。§244 三文件及产品目录 430 项核对通过。
- ISOLATED_OFFLINE_TEST。15 个计划、27 个 SSL 子例，Windows PowerShell plan 输出 live=false。Windows 本机 .venv Python 3.12.14。定向 2026-12-18T21:11:25.2181598+08:00 至 21:11:34.6755663+08:00，77 通过。完整离线 2026-12-18T21:09:15.7197116+08:00 至 21:12:16.9418087+08:00，3537 通过、0 失败、2 跳过、1 排除。保留 §244 全部 3502 个节点，新增 37 项。跳过 POSIX 权限位和 Windows 符号链接，排除真实库 system。Ruff、产品与新增脚本测试严格 MyPy、Registry 154 条、敏感扫描通过。全局 diff --check 既有 CR 告警未变。
- **产品缺口保留**。chain、none、quorum、two 模拟场景有 SyncRep JSON 与 HTML，Slow 控制台缺少摘要。trial2 四项失败及原件留存。trial3 和最终定向验证确认门禁会拒绝缺失摘要的结果。产品未修改，不能据此判三端一致性通过。
- 原件 reports/pg1611-lab-offline-20261218/，见 review.md、channel-review.json、trial2-offline/、targeted.log、full.xml 和 node-comparison.json。2026-12-18T21:13:04.1061213+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-pg1611-lab-01/manifest.json，70 份副本核对大小和 SHA-256，清单 SHA-256 为 81373DEEB8DA01D6E616BACE4A5240FA1F50C0806D88AC1A706A710AB8F0B59C。
- NOT_EXECUTED。未调用 Docker，未连接数据库，真实 TLS、权限、复制、注入、恢复清理、浏览器交互、正式构建及发布均未执行。

## 246. V091-PG-SSL-SYNCREP-001 Slow 控制台 SyncRep 摘要最小整改（2026-12-18）

- 用户批准 §245 脚本与离线验证。HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad。本轮将 dba/cli.py 中误放于 Disk-Growth 的 4 行摘要移至 Slow 补充采集后，调整状态措辞。新增 tests/test_pg_slow_sync_console.py。未改采集、报告导出、实验脚本及既有门禁。工作区增量 changes.patch SHA-256 为 ec31cac4130713b23dc0b2103a80e19ca1bde1363404b4daacfce3e952a72b01。
- ISOLATED_OFFLINE_TEST。修复前 7 项缺少摘要、6 项反例通过。修复后 7 个命中场景各输出一次，未命中、quiet、两种 JSON 模式无多余摘要，13 组 JSON 专项数据前后一致，HTML 判据通过。Windows .venv Python 3.12.14，定向 90 通过。最终完整离线 2026-12-18T21:16:21.6545550+08:00 至 21:19:27.4473893+08:00，3550 通过、0 失败、2 跳过、1 排除。保留 §245 全部 3539 节点。跳过 POSIX 权限位及 Windows 符号链接，排除 system。Ruff、严格 MyPy 产品 103 文件及脚本测试 7 文件、Registry 154 条、敏感扫描、增量及 CR 行尾兼容检查通过。默认 diff --check 退出 2，与原告警逐字节一致。
- 原件 reports/pg-slow-cli-20261218/，见 review.md、channels.json、channels/pre 和 post、full-final.xml、strict-tests.json、scope.json。2026-12-18T21:19:45.3241830+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-cli-ec31cac41307-01/manifest.json，138 份副本逐一核对大小及 SHA-256。清单 SHA-256 为 87DD1388C8BE76327C983EBA0EC40FBCB3960429479C347B44AB61CE6BE2B068。
- §245 实库前置冻结校验返回 source_drift，§244 的 430 项中仅 dba/cli.py 摘要变化。review-freeze.json 仅供审核，未更新旧基线。NOT_EXECUTED。Docker、真实数据库、浏览器、构建及发布均未执行。

## 247. V091-PG-SSL-SYNCREP-001 PostgreSQL 16.11 实库验收脚本冻结基线复核（2026-12-18）

- 用户批准 §246 整改及新冻结摘要 83942a4df3b71f4837a56b4590707ac93d99adb5431a2dc081536915dd09bbd0。核对 §§244–246 的 261 对原件与受控副本。两版冻结集合均为 430 个相同路径，429 项不变，只有 dba/cli.py 摘要不同，实际差异与 §246 批准补丁产品部分逐字节一致。当前 430 项全部匹配 §246。
- HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad。仅更新 tests/integration/verify_pg1611.py 冻结校验和对应 README，新增 tests/test_pg1611_freeze.py，未改产品源码。增量 changes.patch SHA-256 为 a15f0bc53b0185545312ee04b2c2e48b04e68f6a08837e3eb5928a2bdc99f251。
- ISOLATED_OFFLINE_TEST。旧脚本返回 source_drift，新脚本真实文件核验通过。独立模拟旧 CLI 回退与 430 次逐文件单比特变更均被拒绝。Windows .venv Python 3.12.14。定向 110 通过。完整离线 2026-12-18T21:29:40.9153116+08:00 至 21:32:34.4825232+08:00，3570 通过、0 失败、2 跳过、1 排除，原 3552 节点全部保留。跳过 POSIX 权限位和 Windows 符号链接，排除 system。Ruff、严格 MyPy 产品 103 文件及脚本测试 8 文件、Registry 154 条、敏感扫描、增量与 CR 行尾兼容检查通过。默认 diff --check 退出 2，与历史告警逐字节一致。
- 原件 reports/pg-freeze-20261218/，见 review.md、freeze-audit.json、approved-cli.diff、replay.json、nodes.json 和 full.xml。2026-12-18T21:32:46.8675611+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-freeze-a15f0bc53b01-01/manifest.json，41 份副本逐一核对大小和 SHA-256。清单 SHA-256 为 724D43936A16D42E8E4031AFB87E7A248968DE27F391F141AF3A6EDC117A53B1。
- NOT_EXECUTED。未调用 Docker、未连接数据库，真实故障注入和恢复清理、构建及发布均未执行。

## 248. V091-PG-SSL-SYNCREP-001 PostgreSQL 16.11 真实验收前置检查（2026-12-18）

- 用户批准 §247。HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad，§247 受控清单及 41 对文件复核通过，430 项冻结摘要 83942a4df3b71f4837a56b4590707ac93d99adb5431a2dc081536915dd09bbd0 匹配。补录前 740 个工作区文件摘要不变。
- 2026-12-18T21:35:04 至 21:37:09（UTC+8，主机未确认校时）Windows 宿主机只读采样。Windows PowerShell 5.1 和项目 .venv 冻结复测通过。Docker Desktop 本机 Linux amd64 引擎可用，已有 4 个运行容器。56431–56434 未见监听或排除。官方 16.11-bookworm 索引与平台清单原始字节哈希匹配公开元数据，本机缺目标镜像。reports 继承额外修改权限。校时、独占条件、存储预算与恢复值守待核，暂缓执行。
- ISOLATED_OFFLINE_TEST。15 个单资产计划，27 个 SSL 子例。NOT_EXECUTED。未拉取镜像、未启动或操作容器、未连接数据库、未创建实验账号、未注入故障或清理，未提交、构建或发布。
- 原件 reports/pg-preflight-20261218/，见 checklist.md、host.json、docker.json、clock.json、resources.json、hub.json、manifest-check.json、plans.json。2026-12-18T21:40:24.7048525+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-preflight-2efe0d64cb54-01/manifest.json，10 份副本核验大小及 SHA-256，清单 SHA-256 为 53553299B6F65A439309C344DF90E2C8FFB272AAB6E56300AF859BC7D007AABF。

## 249. V091-PG-SSL-SYNCREP-001 PostgreSQL 16.11 前置环境整改及值守方案（2026-12-18）

- 用户批准 §248。HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad。复核 §248 清单和 10 对文件。ISOLATED_OFFLINE_TEST 冻结 430 项通过。补录前 740 个工作区文件摘要未变。
- 2026-12-18T21:42:45 至 21:44:18（UTC+8，未确认外部校时）Windows 主机实测。按批准的官方索引 sha256:a2420e9555e2224583fe84d0bb3f0b967e69354ae3a0be55a9c14e251388c4eb 拉取 linux/amd64 镜像，脚本精确引用解析成功。本机平台 sha256:8d5f8486c9be456cedd25c7acff28cb9ed8f3f23bf9c865a5f899d6ea8efadf0，版本注解 16.11-bookworm，PG_VERSION=16.11-1.pgdg12+1。未运行数据库二进制。
- 拉取后 Docker 数据文件系统可用 918.70 GiB，宿主 E 盘可用 763.71 GiB。前后均为 4 个运行容器，运行集合和 reports ACL 摘要未变。独占及外部校时条件未满足。受限执行根与第二恢复人方案仅送审。NOT_EXECUTED。未启动测试容器、连接数据库、注入故障或执行回收，未提交、构建或发布。
- 原件 reports/pg-prep-20261218/，见 review.md、pre.json、storage.json、clock.json、pull.json、verify.json、platform.json 和 verified.json。2026-12-18T21:45:47.9789558+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-prep-deae50fd7856-01/manifest.json，9 份原件及副本核验大小和 SHA-256。清单 SHA-256 为 438E7FABF9EBD967229DF1D2E72755FBD0C16726999322D14570810FB3D198EF。

## 250. V091-PG-SSL-SYNCREP-001 受限执行根与权限探针（2026-12-18）

- 用户批准 §249 方案。HEAD 02c2abf9f3bb438a54ae0f1996ab09c0364221ad。复核 §249 清单和 9 对副本。Windows 21:48–21:54（UTC+8，外部校时未确认）。补录前原工作区 740 个文件摘要不变。
- ISOLATED_OFFLINE_TEST。送审根 C:/ProgramData/DBAToolKit-PG1611-20261218-84b9f76c。2016 文件逐项核对，430 项冻结摘要 83942a4df3b71f4837a56b4590707ac93d99adb5431a2dc081536915dd09bbd0。受限 .venv 本地导入、plan、HTML/JSON 探针通过。首根 5e63d17a 因 JSON 临时文件重命名权限不足保留失败原件，不用于执行。最终根仅给新建报告子文件的创建者文件删除权限，按单批次管理。
- 2157 个对象 ACL 分类、13 个代表路径实际句柄检查和 7 个对象 Windows Authz 计算，详见 verify-b.json、authz.json。原 reports、仓库及执行根父目录 ACL 摘要未变。当前创建者无改权能力，但令牌未提升，管理员所有权接管未完成。第二恢复人未具名，未作真实账号接管验证。Docker 仍有 4 个运行容器，可信校时未通过。NOT_EXECUTED。未启动测试容器、连接数据库、故障演练、提交、构建或发布。
- 原件 reports/pg-isolation-20261218/，见 review.md、files-b.json、verification.json、recheck.json。2026-12-18T21:55:07.9899449+08:00 同卷受限归档 V0.9.1/SLOW-WORKBENCH/V091-PG-SSL-SYNCREP-001/20261218-isolation-31260a37deb4-01/manifest.json，16 对证据大小与 SHA-256 核验通过。清单 SHA-256 为 7DF0879724BDFCF81810DE5490CDEDBFEECB277AE5AE9BE0EBC625F21C344206。

## 251. V0.9.1 Oracle O 系列与 local-oracle-7b68bbc0ae17 发行补登记（2026-12-24）

- 任务 V091-ORACLE-SLOW-PDB-001。本节依据既有原件补录，登记时未重跑测试。发行提交 5888ca3ae16173a3ffe7dea5329e7bb4883f9e56，父提交 02c2abf9f3bb438a54ae0f1996ab09c0364221ad，2026-12-24 快进合入 main。
- ISOLATED_OFFLINE_TEST。O 系列各批完整离线回归均为 0 失败、2 跳过、1 项 system 排除。各批为递进基线，数量不累加。

| 批次 | 范围 | 通过 | 原件 | evidence-sha256.json 的 SHA-256 |
|---|---|---|---|---|
| 2026-12-22 | Oracle Slow 核心诊断、SQL 候选解析 | 3797 | reports/oracle-slow-core-192006-01/ | 24f24cf22991d2474debb8571d3db717a49ded8283489f5cae145716ad3013b3 |
| 2026-12-23 | O01、O02、O03、O05、O06 | 3829 | reports/oracle-pdb-192701-01/ | 90f1e5b43f74fb37c698a7a2aa4f8344501e34c5afe3614fe02f4a6075ed531d |
| 2026-12-23 | O01、O05 参数预检与补采说明 | 3848 | reports/oracle-pdb-210638-01/ | e24f09efd5d36154edbaf0da35057c61091d5f4df218ebd55d271f45c6c3deb9 |
| 2026-12-23 | O07、O08、O09 | 3858 | reports/oracle-pdb-231259-01/ | bd0ece7600a1391edf0e5bcc02435069fe4a6528c6d2e503df337c5824ef0c24 |

- 用户运行上一构建 local-oracle-2c7e4faab526 产生报告 oraclefree_slow_20261223_231259。JSON 记录用户会话 101、PDB 上限 322、99 条锁等待时长 5491.382 至 5768.341 毫秒，原生总会话数仍不可见。99 条锁的字典名称均为空，均有候选 SH.DBA_TOOLKIT_BLOCKING_FIXTURE。未核对该次运行的主机前置条件，不登记为 WINDOWS_LOCAL_REAL_E2E 通过。该构建不含 O07–O09。
- 同次发行包含未单独登记的两组整改，所属任务状态不变。超时整改三批（SQL-TIMEOUT-001）见 reports/timeout-all-091-1221-01/review.md，3650 通过。权限预检两批（V091-PERMISSION-COVERAGE-001）见 reports/permission-review-20261222-01/review.md 与 reports/permission-batch-2-20261222-01/review.md，末次 3770 通过，首轮 1 项竞态失败的触发原因未确认。
- 构建见 reports/build-091-1223-04/review.md。两个归档离线校验通过，155 条 SQL、0 实例。2026-12-23T23:37:56+08:00 公开 [发行](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-oracle-7b68bbc0ae17)，设为 Latest，历史发行保留。四项资产重新下载核验一致。

| 资产 | 字节 | SHA-256 |
|---|---|---|
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89643867 | eecc3260c9b7468dec2f09eb92cdd0603929ba1c105808dcd66d231d458fd216 |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40467404 | eea17ec9bad8c9598755d710266e91a50dab351a6c309eca0cc70929bda7dd14 |
| DBAToolkit-0.9.1-User-Guide.md | 6182 | a9f9107dd65306a0b6a0f323156592ead831e9cc7e21a53e6df32fc7eeba1655 |
| DBAToolkit-0.9.1-SHA256SUMS.txt | 310 | e088e99b8e9037d007facc5903e6877a88fa5dc25af17fa03cae5f185eb48af1 |

- V091-PG-SSL-SYNCREP-001 台账更正。§243 门禁缺口已由 §§244–247 补齐。§250 之后的所有权移交中断及单文件恢复方案见 reports/pg-owner-a-20261220/review.md、reports/pg-owner-single-20261220/review.md 和 reports/pg-owner-restore-plan-20261220/review.md，恢复未见执行记录。
- NOT_EXECUTED。已发布构建的实库验证、实际目录升级、独立物理断网。上述 O 系列及发行原件仅在工作区 reports/，尚未复制到受控归档。

## 252. V091-ORACLE-LOCK-OBJECT-001 Oracle 锁对象解析展示（2026-12-24）

- 用户批准 O04 开发。基线 main da168b0ea5d7815e94ccfdc679579b3de8770923。修改 dba/presentation.py、dba/reporting 下 normalizers.py、presenters.py、workbench.py，以及 tests/test_oracle_slow_core.py 和 docs/DATABASE_PERMISSIONS.md。采集 SQL、候选解析、JSON 字段和数据库权限未变。
- ISOLATED_OFFLINE_TEST。HTML 与控制台按字典已解析、等待 SQL 候选（未核验）、对象不可见或未匹配、无可靠对象 ID 分别计数。回放 oraclefree_slow_20261223_231259，99 条均为候选未核验，字典名称保持为空，等待时长不变。人工改造的混合样本为字典 2、候选 96、未匹配 1。
- Windows .venv，2026-12-24T21:25:40+08:00 至 21:29:22+08:00，完整离线回归 3848 通过、0 失败、2 跳过、1 项 system 排除。较 §251 末批新增 1 项，缺少 11 项便携包更新的 PowerShell 7 参数用例，原因是本次终端没有 pwsh，对应 Windows PowerShell 5.1 用例通过。Ruff、严格 MyPy 103 文件、Registry 155 条、敏感扫描通过。
- 原件 reports/oracle-o04-20261224-01/，见 review.md、changes.diff、replay.log、full.xml。evidence-sha256.json 的 SHA-256 为 a8403f0c811fe04346ced11a4ad8bdbeabaa0c5d0c35d2b570c3f10059bd3331。尚未复制到受控归档。
- NOT_EXECUTED。实库采集、对象 ID 字典核对、浏览器检查、构建及发布。候选名称仍未经字典证实。

## 253. V091-ORACLE-LOCK-OBJECT-001 现场报告审核与本地构建（2026-12-24）

- 用户从源码运行生成 oraclefree_slow_20261224_221117 与 221026，构建编号为空。锁、阻塞关系、等待时长与会话统计的 HTML、JSON 一致。未核对主机前置条件，不登记为 WINDOWS_LOCAL_REAL_E2E 通过。
- 经用户批准，以测试配置中的 SYS 只读核对字典，未接入工具。对象 79485 为 SH.DBA_TOOLKIT_BLOCKING_FIXTURE，TABLE，VALID，与候选一致。查询为内联执行，未留存原始输出。监控账号仍不可见该对象。
- 审核发现根阻塞行重复标注候选，且“已核验”紧随表名，易误读。已修改 dba/reporting/html_renderer.py 并补回归断言。
- ISOLATED_OFFLINE_TEST。2026-12-24T22:16:34+08:00 至 22:20:17+08:00，完整离线回归 3848 通过、0 失败、2 跳过、1 项 system 排除。§252 缺少的 11 项 PowerShell 7 用例在构建批次补跑通过。回放 221117 通过，地址占位说明见 review.md。
- 代码提交 a932bdfc0c3f9340cadcc05e2c64eed4e9c9775e。本地构建 local-oracle-26cdbf304f89，归档校验与便携运行检查通过，155 条 SQL、0 实例。
- 原件 reports/oracle-o04-20261224-02/ 与 reports/build-091-1224-01/，evidence-sha256.json 的 SHA-256 依次为 6bfd5dcef49e428afcf233dafb72c70cb09e82d720493ae38d1bcb147a2742f6、e9aaa36641d251420c525b3abeca01cc641278757fa4eccf0c41605322684845。尚未复制到受控归档。

| 资产 | 字节 | SHA-256 |
|---|---|---|
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89644405 | 60bc7bd24b1f062e1f014aa9f21135f698cc9bd983370a59bc50075314af5b48 |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40467998 | ca70e97a183344d6ca528ae8a915ea7b53fe61668e9b0b3c6cd7cf4af8aaaf86 |
| DBAToolkit-0.9.1-User-Guide.md | 6182 | a9f9107dd65306a0b6a0f323156592ead831e9cc7e21a53e6df32fc7eeba1655 |
| DBAToolkit-0.9.1-SHA256SUMS.txt | 310 | 6905492567d5c486a279dbac0d71dde0cf7df2dab551b984f51ee98d9d70d824 |

- NOT_EXECUTED。新构建实库验证、浏览器检查、实际目录升级、推送及发布。

## 254. HTML 报告文案整理与 V0.9.1 新发行（local-oracle-a40ba25d0a6b，2026-12-24）

- 用户要求发布前排查 HTML 报告中的生硬/翻译腔文案，修复后推送 main 并发布 GitHub Release。修改 `dba/reporting/` 下 `html_renderer.py`、`normalizers.py`、`presenters.py` 及对应测试，提交 `f987c8b57386a3f9f7bcd170b76fe30a4b0dab51`。未改采集 SQL、JSON 契约或数据库权限。
- ISOLATED_OFFLINE_TEST。2026-12-24T22:56:18+08:00 至 23:00:09+08:00，Windows `.venv`（含 PowerShell 7）完整离线回归 3859 通过、0 失败、2 跳过、1 项 system 排除（包含全部 11 项 PowerShell 7 便携更新用例）。Ruff、严格 MyPy 103 文件、Registry 155 条、敏感扫描、差异检查通过。
- 构建 `local-oracle-a40ba25d0a6b`，两个归档离线校验及解压便携启动检查通过（155 条 SQL、0 实例）。已推送 `main`，并公开 [发行](https://github.com/XieZaki/dbatoolkit/releases/tag/dbatoolkit-0.9.1-oracle-a40ba25d0a6b)（Latest，发布时间 2026-12-24T15:05:22Z，历史发行保留）。四项资产重新下载核验大小与 SHA-256 与本地一致。
- 原件 `reports/html-copy-20261224-01/` 与 `reports/build-091-1224-02/`，`evidence-sha256.json` 的 SHA-256 依次为 `9148bf622e0c4957ddab9a7eda999f45841adb7271809b6897f2b7d110114b26`、`b4c3b6295dcd9d616455c8dcb2dab8949051a53d086d3f35c4bd990a2a62e033`。尚未复制到受控归档。

| 资产 | 字节 | SHA-256 |
|---|---|---|
| DBAToolkit-0.9.1-Windows-x64-Full.zip | 89644962 | 0b9db5e686ad22275e82266f285cacc8701e3705f55ad2595852271e4f2f31c8 |
| DBAToolkit-0.9.1-Windows-x64-Update.zip | 40468519 | 5522ae4b8ca5f1703e173c2bb19a7c5755736622e3e3718ac7a2e811cdd196ad |
| DBAToolkit-0.9.1-User-Guide.md | 6182 | a9f9107dd65306a0b6a0f323156592ead831e9cc7e21a53e6df32fc7eeba1655 |
| DBAToolkit-0.9.1-SHA256SUMS.txt | 310 | 7bca96524a79b0610afe1b9fe5d2e6e1763aea2073be97dbbba00b9e0e5e3d09 |

- NOT_EXECUTED。已发布构建的真实数据库现场验证、浏览器实看、实际目录升级、独立物理断网。
