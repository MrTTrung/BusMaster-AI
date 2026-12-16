/**
 * Static route data used only by the RoutesPage prototype, which is not
 * routed yet (/admin/routes shows a "deferred" page). No live screen imports
 * this file. TASK 18 BUG-07 removed the unused mock arrays and moved the real
 * status labels to lib/status-labels.ts.
 */

// ─── ROUTES ────────────────────────────────────────────────────────────────────

export interface Route {
  id: string;
  name: string;
  pickup: string;
  destination: string;
  distanceKm: number;
  estimatedHours: number;
  tollFee: number;
  basePrice29: number;
  basePrice35: number;
  basePrice45: number;
  popular: boolean;
}

export const mockRoutes: Route[] = [
  {
    id: 'rt-001',
    name: 'Thái Nguyên → Hà Nội',
    pickup: 'Thái Nguyên',
    destination: 'Hà Nội',
    distanceKm: 80,
    estimatedHours: 2,
    tollFee: 100000,
    basePrice29: 3500000,
    basePrice35: 4500000,
    basePrice45: 6000000,
    popular: true,
  },
  {
    id: 'rt-002',
    name: 'Hà Nội → Hạ Long',
    pickup: 'Hà Nội',
    destination: 'Hạ Long, Quảng Ninh',
    distanceKm: 170,
    estimatedHours: 3,
    tollFee: 200000,
    basePrice29: 6000000,
    basePrice35: 8000000,
    basePrice45: 12000000,
    popular: true,
  },
  {
    id: 'rt-003',
    name: 'Hà Nội → Ba Vì',
    pickup: 'Hà Nội',
    destination: 'Ba Vì, Hà Nội',
    distanceKm: 55,
    estimatedHours: 1.5,
    tollFee: 50000,
    basePrice29: 3000000,
    basePrice35: 4000000,
    basePrice45: 5500000,
    popular: true,
  },
  {
    id: 'rt-004',
    name: 'Hà Nội → Ninh Bình',
    pickup: 'Hà Nội',
    destination: 'Ninh Bình',
    distanceKm: 93,
    estimatedHours: 2,
    tollFee: 120000,
    basePrice29: 4000000,
    basePrice35: 5500000,
    basePrice45: 7500000,
    popular: false,
  },
  {
    id: 'rt-005',
    name: 'Hà Nội → Nghệ An',
    pickup: 'Hà Nội',
    destination: 'Nghệ An',
    distanceKm: 295,
    estimatedHours: 5,
    tollFee: 350000,
    basePrice29: 8000000,
    basePrice35: 10000000,
    basePrice45: 14000000,
    popular: false,
  },
];
