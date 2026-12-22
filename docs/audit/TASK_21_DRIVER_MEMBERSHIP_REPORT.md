# TASK 21 – Driver Membership: Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration`

A CUSTOMER applies to drive for the company. Only an ADMIN decides. There is one company and one role per account; no multi-company model was added.

## 1. Flow

```
CUSTOMER  ── POST /driver-applications ──▶  PENDING ──(customer cancels)──▶ CANCELLED
                                             │
                     ADMIN approve ◀─────────┼─────────▶ ADMIN reject (reason ≥ 5 chars)
                           │                                   │
     one transaction:      ▼                                   ▼
     role CUSTOMER → DRIVER, driver profile INACTIVE,      REJECTED, role unchanged,
     reviewed_by / reviewed_at / driver_id, audit rows      reason visible to the applicant
                           │
                           ▼
     ADMIN/STAFF set the driver profile ACTIVE in "Đội ngũ tài xế" when ready
```

## 2. Rules and where they are enforced

| Rule | Enforced by | Status |
| --- | --- | --- |
| Only CUSTOMER submits; account taken from the token, never from the body | `require_roles("CUSTOMER")`; `extra="forbid"` refuses `user_id`, `status`, `role`, reviewer fields | Implemented, Tested |
| Name and phone copied from the account; phone required | `services/driver_application.py` | Implemented, Tested |
| Licence must be valid after today; experience 0–60; class and number required; note ≤ 2000 | schema + database check | Implemented, Tested |
| One `PENDING` application per user | service check + partial unique index `uq_driver_applications_one_pending_per_user` | Implemented, Tested (incl. 3 concurrent submissions → 1 created) |
| Licence number already owned by another driver → `409` | service check at submit and at approval | Implemented, Tested (submit) |
| Applicant sees only own applications; another user's id → `404` (no existence leak) | service | Implemented, Tested |
| Only ADMIN lists, reads, approves, rejects; STAFF `403` | `require_roles("ADMIN")` on the admin router; route + nav hidden in UI | Implemented, Tested (API and browser) |
| A decided application cannot be decided again → `409` | row lock + status check | Implemented, Tested (incl. 3 concurrent approvals → 1 driver) |
| Approval refused if the applicant is inactive, no longer CUSTOMER, licence expired, or licence taken | service | Implemented; inactive and no-longer-CUSTOMER Tested; expired/taken at approval Not tested |
| ADMIN cannot approve their own application | An ADMIN cannot submit (CUSTOMER only); an application whose account became non-CUSTOMER is refused | Implemented, Tested |
| Approval is all-or-nothing | single commit; failure rolls back role, profile and status | Implemented, Tested (forced failure → role CUSTOMER, no driver, still PENDING; retry succeeds) |
| New driver profile starts `INACTIVE` | owner decision | Implemented, Tested |
| A former driver re-applying reuses the kept profile (history stays linked) | service | Implemented, Not tested |
| A CUSTOMER moved to another role by ADMIN gets a pending application cancelled | `services/user.py` | Implemented, Tested |
| Booking history of the applicant is kept after approval | Customer profile is not removed | Implemented, Tested |
| The approved account's new role applies at once | role re-read from the database each request; the applicant page refreshes the session | Implemented, Tested (API and browser) |

## 3. Audit entries written

| Event | Action(s) |
| --- | --- |
| Submit | `driver_application.submit` |
| Cancel by applicant | `driver_application.cancel` |
| Approve | `user.role_change` (reason "Driver application approved"), `driver.create` or `driver.update`, `driver_application.approve` |
| Reject | `driver_application.reject` (with reason) |
| Cancel by role change | `driver_application.cancel` (actor = ADMIN) |

All are written in the same transaction as the change (D-16 mechanism). Tested: the approve and reject actions are present after the call.

## 4. Data model

`driver_applications`: `id`, `user_id` → users, `full_name`, `phone`, `license_number` (50), `license_class` (10), `license_expiry`, `experience_years` (0–60 check), `note`, `status` (check: PENDING/APPROVED/REJECTED/CANCELLED), `decision_reason`, `reviewed_by` → users (SET NULL), `reviewed_at`, `driver_id` → drivers, `created_at`, `updated_at`. Migration `c5e7a9d1f3b4` (test database only so far).

## 5. Screens

| Route | Role | Content |
| --- | --- | --- |
| `/driver-application` | CUSTOMER | Form; shows the account's name/phone; blocked with a link when an application is pending |
| `/my-driver-application` | CUSTOMER, DRIVER | Own applications with status, decision time and reason/note; cancel with confirmation |
| `/admin/driver-applications` | ADMIN | Status filter (default PENDING), search, approve dialog (optional note, explains effects), reject dialog (reason required) |

## 6. Not implemented / open

| Item | State |
| --- | --- |
| Licence document upload or third-party verification | Not approved – not implemented (T21-O6) |
| Manual trip assignment of an `INACTIVE` driver | `OPEN` (T21-O1, part of D-08). AI availability already excludes non-ACTIVE drivers; manual `POST /trips` only checks that the account is DRIVER |
| Notifying the applicant (e-mail/SMS) of the decision | Not implemented; the applicant sees the status on `/my-driver-application` |
| Expiry of old pending applications | Not implemented; no rule given |
