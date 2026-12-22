# AI SMART BUS – Post UI Redesign: Technical Cleanup Report

Date: 2026-12-22. Branch: `feature/frontend-integration`. Starting point: `fc0e1ee` (local = remote, verified before work).
Scope: remove unused mock files, sync the D-16 AuditLog indexes into the model, and record pending business decisions. No new UI, no API contract change, no business rule decided.

## 1. Git safety check (before work)
- Branch: `feature/frontend-integration`. `HEAD` = `origin/feature/frontend-integration` = `fc0e1ee`.
- Working tree: no tracked changes.
- Untracked items belong to other sessions and were left alone: `.agent/`, `.agents/`, `docs/audit/task16-screenshots/*`.
- No reset, clean, stash, amend or force push. Files were staged by explicit path.

## 2. Unused mock data cleanup

### Files deleted
| File | Content | Why it was removed |
|---|---|---|
| `frontend/src/pages/admin/RoutesPage.tsx` | Route CRUD and price estimator kept in local state, seeded from `mockRoutes`; fuel price hardcoded | Fabricated prices; not routed; no API behind it |
| `frontend/src/pages/admin/ReportsPage.tsx` | Hardcoded revenue, profit and utilisation for invented plates; "Export Excel" button with no handler | Fabricated figures and a fake button; not routed |
| `frontend/src/lib/mock-data.ts` | `mockRoutes` and the `Route` type | Used only by `RoutesPage.tsx` |

Nothing replaced them. `/admin/routes` and `/admin/reports` keep serving `DeferredPage` ("chưa sẵn sàng"), exactly as before.

### Reference search (whole repository, `node_modules` and `dist` excluded)
| Check | Result |
|---|---|
| Direct imports of `mock-data`, `RoutesPage`, `ReportsPage` in `.ts/.tsx/.js/.mjs` | Only `RoutesPage.tsx` → `@/lib/mock-data` (deleted together) |
| Indirect use (re-exports, barrel files, `import.meta.glob`) | None |
| Router and lazy loading (`src/routes/index.tsx`) | `routes` and `reports` lazy-load `DeferredPage`; no `lazy(() => import(...RoutesPage/ReportsPage))` |
| Other mentions in `src` | Comments only: `lib/status-labels.ts` (history note), `types/index.ts` ("legacy mock data"), `DriverLayout.tsx` ("phone mock-up") |
| Tests | Frontend has no test runner (`package.json` scripts: dev, build, preview). Backend tests do not reference these files |
| Documentation | Historical audit and plan documents (TASK 15–21, inventory, integration contract) mention them as prototypes or dead code. They were left unchanged as history. `docs/ui` reports were updated to record the deletion |

### Verification after deletion
- `tsc --noEmit`: PASS.
- `npm run build`: PASS; main chunk 344.44 kB, unchanged.
- Browser suite `live`: 84/84 PASS (6 expected failed requests: 503 AI disabled, 403, 401).
- 14 admin pages re-captured at 375/1024/1440: 0 console errors. `/admin/routes` shows DeferredPage.

## 3. D-16 AuditLog index model sync

### Indexes in migration `b9e3f1a7c5d2_add_audit_logs_table.py`
| Name | Columns (order) | Unique | Partial / other |
|---|---|---|---|
| `ix_audit_logs_occurred_at` | `occurred_at` | No | No; btree |
| `ix_audit_logs_target` | `target_type`, `target_id` | No | No; btree |
| `ix_audit_logs_actor_user_id` | `actor_user_id` | No | No; btree |
| `ix_audit_logs_action` | `action` | No | No; btree |

### Change
`backend/app/models/audit_log.py`: added `Index` import and a `__table_args__` with exactly these four `Index(...)` declarations (same names, columns, order; no `unique`, no `postgresql_where`).
- No other index was added.
- The migration was not edited and no new migration was created; the model was the only thing out of line.

### Real schema (`pg_indexes`, read-only query)
The dev DB `ai_smart_bus` and the test DB `ai_smart_bus_test` have the same set:
- `audit_logs_pkey` btree (id)
- `ix_audit_logs_action` btree (action)
- `ix_audit_logs_actor_user_id` btree (actor_user_id)
- `ix_audit_logs_occurred_at` btree (occurred_at)
- `ix_audit_logs_target` btree (target_type, target_id)

### Alembic
| Database | `alembic current` | `alembic check` before | `alembic check` after |
|---|---|---|---|
| dev `ai_smart_bus` | `c5e7a9d1f3b4 (head)` | FAILED: 4 × `remove_index` (the indexes above) | **No new upgrade operations detected** |
| test `ai_smart_bus_test` | `c5e7a9d1f3b4 (head)` | — | **No new upgrade operations detected** |

**Database migration status:** D-16 is applied on both databases; it was applied to dev on 2026-12-22 with owner approval and a verified backup. No migration was run in this task, and production was not touched.

## 4. Business Decision Matrix
`docs/BUSINESS_DECISION_MATRIX.md`:
- **New §13:** items P-01 to P-08, all `PENDING BUSINESS APPROVAL`, with the owner's recommendations recorded as principles, not as rules:
  - revenue calculation
  - ticket pricing formula
  - support phone and Zalo
  - guest booking lookup
  - payment gateway
  - cancellation policy
  - refund policy
  - driver access to pickup and route information
- **New label:** `PENDING BUSINESS APPROVAL` added to the status taxonomy.
- **T21-O7 updated:** the dev migration is done (it was a stale "pending" entry).

## 5. Tests
All backend tests ran against `ai_smart_bus_test` with `AI_PROVIDER=disabled`, so no paid AI call was possible.

| Test | Result |
|---|---|
| Frontend `tsc --noEmit` | PASS |
| Frontend `npm run build` | PASS |
| `alembic check` (dev, test) | PASS (no drift) |
| `tests/api/test_audit_logs.py` + `tests/api/test_incidents.py` | 24 passed |
| Full backend suite | **422 passed, 2 skipped, 3 failed** |
| The 3 failures, re-run alone with `AI_PROVIDER=gemini` (each test sets `AI_API_KEY=None`, so no call can be made) | 3 passed |
| Browser regression `live` | 84/84 PASS |

**Why the 3 tests fail under `AI_PROVIDER=disabled`:**
- The tests: `test_parse_booking_without_api_key_returns_503`, `test_ai_auth_is_checked_before_provider_configuration`, `test_customer_ai_errors_hide_provider_and_configuration_details`.
- They expect the "missing `AI_API_KEY`" message, which only appears when the provider is `gemini`. With `disabled`, the backend returns "provider not supported" instead.
- This is a test-environment dependency, not a regression. The full suite was not run with `gemini`, because `.env` holds a real key.

**Test-data cleanup:** the first full run also failed `test_list_incidents_filters_and_pagination` (3 ≠ 1). That test counts every VEHICLE incident in the table, and the count included the 2 incidents and 1 maintenance record created during the UI QA on the test DB. Those 3 rows (identified by their QA descriptions) were deleted from `ai_smart_bus_test` only, and the test then passed.

## 6. Commit and push
Commit containing this report and the changes below; pushed to `origin/feature/frontend-integration`, local `HEAD` = remote `HEAD` (hash in the final message of the session).
- Deleted: the 3 frontend files in §2.
- Changed: `backend/app/models/audit_log.py`, `docs/BUSINESS_DECISION_MATRIX.md`, `docs/ui/FULL_UI_ACCEPTANCE_REPORT.md`, `docs/ui/FULL_UI_IMPLEMENTATION_REPORT.md`.
- Added: this report.

## 7. Remaining issues
1. **Three AI tests depend on `AI_PROVIDER`.** They fail when the suite runs with `disabled`. A future test-only change could pin the provider inside these tests with `monkeypatch`; that was not done here because it is outside this task's scope.
2. **`test_list_incidents_filters_and_pagination` assumes an empty incidents table.** Manual QA data in the test DB breaks it. The same applies to other count-based tests; keep manual QA data out of the test DB or clean it afterwards.
3. **All §13 decisions (P-01 to P-08) and the older OPEN items (D-06, D-08, D-10, D-11 and others) are still waiting for the owner.**
