# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React 18 + TypeScript (Vite) · Tailwind CSS + shadcn/ui · React Router v6 · Recharts (charts) · Motion (animations) · Lucide React (icons). Backend: Python FastAPI + PostgreSQL (separate repo, not in scope for frontend MVP). Frontend communicates with a typed mock-service layer during development.

## Users

**Primary — Fleet Owner / Admin (Chủ xe kiêm điều hành):** A small business owner managing 1–3 charter buses (29, 35, 45 seats). Works at a desk or on mobile. Juggles incoming booking requests via phone, Zalo, and the web simultaneously. Needs fast schedule visibility, conflict prevention, and quick AI-assisted intake for verbal or message-based orders.

**Secondary — Dispatch Staff (Nhân viên điều hành):** Assigned by Admin to quote bookings, assign vehicles and drivers, and communicate with customers. Similar desktop workflows to Admin with restricted financial access.

**Tertiary — Driver (Tài xế):** Views upcoming trips, confirms departure, and updates status from a mobile phone. Minimal UI, thumb-friendly, PWA-ready.

**Quaternary — Customer (Khách hàng):** Any individual or corporate group wanting to charter a bus. May be tech-illiterate; must be able to submit a request on mobile without an account. Expects hotline/Zalo as a fallback.

## Product Purpose

AI Smart Bus is an AI-powered bus booking and fleet management platform that lets a small Vietnamese charter-bus operator run their entire business from a single web interface. It solves five core pain points: (1) accepting customer bookings 24/7 without a call center; (2) preventing double-booking conflicts across 1–3 vehicles; (3) letting the owner enter bookings by pasting a Zalo message or describing the trip verbally to an AI assistant; (4) automatically calculating trip pricing, fuel cost, and profit margin; (5) reminding drivers and alerting the owner before every trip, maintenance deadline, or expiring document.

Success = owner can fully dispatch a week's worth of trips, track all receivables, and answer "which bus is free tomorrow?" without opening a spreadsheet.

## Positioning

The only bus management tool that accepts bookings through AI-parsed natural-language messages (text, voice, photo of paper booking) and enforces hard conflict guards — so a small owner-operator can manage their fleet with the same discipline as a large transport company, without a dedicated IT team.

## Operating Context

- Fleet size: 1–3 vehicles (29, 35, 45 seats); expandable to more in future.
- Primary geography: Thái Nguyên and northern/central Vietnam. Destination routes include Hà Nội, Hạ Long, Ba Vì, and long-distance provincial tours.
- Bookings arrive via: website form, Zalo messages, phone calls, paper booking slips (photos).
- Payments: cash and bank transfer (no payment gateway in MVP). Deposit + final payment model.
- Currency: Vietnamese Đồng (VND), no decimals, display as X.XXX.000 ₫.
- Language: Vietnamese primary, interface and copy 100% in Vietnamese.
- Notification channels: in-app, email (future), Zalo API (future).
- Working hours: trips may depart as early as 04:00 and arrive as late as 23:00.

## Capabilities and Constraints

**Confirmed capabilities (MVP):**
- Vehicle CRUD: manage license plate, seat capacity (29/35/45), brand, year, fuel consumption, odometer, registration expiry, insurance expiry, status (Available / Reserved / In Trip / Maintenance / Inactive).
- Driver CRUD: profile, license class (D/E), license expiry, status, trip history, ratings.
- Booking lifecycle: PENDING → QUOTED → CONFIRMED → ASSIGNED → IN_TRIP → COMPLETED / CANCELLED.
- Hard scheduling conflicts: system blocks vehicle assignment when time windows overlap (including ≥60 min turnaround buffer).
- Trip management: vehicle + driver assignment, actual timestamps, distance, status updates.
- Financial tracking: quoted price, confirmed price, collected payments (deposit + final), trip expenses (fuel, tolls, driver pay, accommodation, parking, maintenance allocation), profit per trip.
- AI Assistant: natural-language intake (text/Zalo paste), entity extraction, draft booking preview card, explicit human approval required before any booking is created. Operational Q&A (fleet availability, revenue queries).
- Customer CRM: contact directory, booking history, loyalty tiers, outstanding debt.
- Reports: revenue vs cost vs profit charts, vehicle utilization, receivables ledger.
- User and role management: ADMIN, STAFF, DRIVER, CUSTOMER roles with RBAC.
- Public portal: booking request form (no account required), booking lookup by phone + code.
- Driver portal (PWA-style): view upcoming trips, update trip status, report incidents.

**Constraints:**
- AI must not autonomously confirm bookings, modify confirmed schedules, cancel bookings, or record payments.
- AI draft cards must be visually distinct (violet accent) and require explicit human "Phê duyệt" action.
- No real GPS tracking in MVP (no live location sharing).
- No payment gateway integration in MVP (cash/bank transfer only, manual recording).
- No OCR or voice intake in MVP Phase 1 (text paste only for AI intake).
- Frontend MVP communicates with a mock data layer; real API integration is a separate milestone.

**Undecided / Open:**
- Brand name beyond "AI Smart Bus" — assumed as product name for now.
- Specific hotline number and Zalo OA link — placeholder used.
- Exact pricing table rules — mock price estimator uses distance-based formula.

## Brand Commitments

- Product name: **AI Smart Bus** (also written "AI SMART BUS" in the UI logo).
- Tagline (assumed): *Hệ điều hành vận tải thông minh*
- Visual world: Premium dark-canvas Enterprise SaaS, Linear-inspired. Near-black canvas (#0B0F17), lavender-blue primary (#3B82F6 dark / #1E40AF light), violet for AI surfaces (#7C3AED). See DESIGN.md for full token spec.
- Voice: Professional, concise, reassuring. Vietnamese throughout. No slang. Numbers formatted as Vietnamese currency (1.500.000 ₫).
- Bus icon (Bus from Lucide) is the brand mark in the admin logo tile.

## Evidence on Hand

- Business analysis document (docs/BUSINESS_ANALYSIS.md): full module specs, DB schema, API design, UI references, budget guidance.
- Frontend roadmap (docs/FRONTEND_ROADMAP.md): 12-module breakdown, route map, phased delivery.
- Design system spec (docs/DESIGN_SYSTEM.md): color tokens, typography, component specs.
- DESIGN.md: Linear-inspired visual world specification (dark canvas, lavender-blue accent).
- Existing scaffold: React 18 + Vite + Tailwind + shadcn/ui frontend, routes, layout shells, placeholder pages, and domain components already committed to `feature/frontend-dashboard`.
- No real product screenshots, customer testimonials, or revenue data available — must not be fabricated.

## Product Principles

1. **Human is always in the loop.** AI suggests; the operator decides. Every AI output has a mandatory approval step before system state changes.
2. **Conflict safety is non-negotiable.** Scheduling conflicts are blocked by the UI, not just warned. A dispatcher cannot accidentally double-book a vehicle.
3. **Speed for the operator, clarity for the customer.** The admin UI prioritizes dense information and fast action. The customer portal prioritizes trust, simplicity, and accessibility.
4. **Mobile readiness without compromising desktop.** The admin dashboard is desktop-first (1280px+). The customer booking form and driver portal are mobile-first (375px+).
5. **Financial transparency.** Quoted price, confirmed price, and collected amount are always three distinct, visible fields. No single number collapses this distinction.

## Accessibility & Inclusion

- WCAG 2.1 AA minimum on all interactive elements and status badges.
- Minimum 48px touch targets on the driver portal and customer portal.
- Customer portal must be legible for older / less tech-literate users: large tap targets, prominent hotline/Zalo call button, no mandatory account creation.
- Vietnamese-language interface throughout; no English-only labels on customer-facing pages.
- `prefers-reduced-motion` respected: all Motion/GSAP animations wrapped with reduced-motion guards.
