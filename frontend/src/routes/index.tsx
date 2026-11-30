import { createBrowserRouter, Navigate } from 'react-router-dom';

// Layout Shells
import { AdminLayout } from '@/components/layout/AdminLayout';
import { PublicLayout } from '@/components/layout/PublicLayout';
import { DriverLayout } from '@/components/layout/DriverLayout';

// Public Pages
import { HomePage } from '@/pages/public/HomePage';
import { BookingRequestPage } from '@/pages/public/BookingRequestPage';
import { BookingLookupPage } from '@/pages/public/BookingLookupPage';

// Admin Pages
import { DashboardPage } from '@/pages/admin/DashboardPage';
import { VehiclesPage } from '@/pages/admin/VehiclesPage';
import { DriversPage } from '@/pages/admin/DriversPage';
import { BookingsPage } from '@/pages/admin/BookingsPage';
import { SchedulePage } from '@/pages/admin/SchedulePage';
import { RoutesPage } from '@/pages/admin/RoutesPage';
import { TripsPage } from '@/pages/admin/TripsPage';
import { FinancePage } from '@/pages/admin/FinancePage';
import { OperationsPage } from '@/pages/admin/OperationsPage';
import { CustomersPage } from '@/pages/admin/CustomersPage';
import { AIAssistantPage } from '@/pages/admin/AIAssistantPage';
import { ReportsPage } from '@/pages/admin/ReportsPage';
import { UsersPage } from '@/pages/admin/UsersPage';

// Driver Pages
import { DriverTripsPage } from '@/pages/driver/DriverTripsPage';

// Auth & Fallback
import { LoginPage } from '@/pages/auth/LoginPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';

export const router = createBrowserRouter([
  // 1. Public Customer Portal Shell
  {
    path: '/',
    element: <PublicLayout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'book', element: <BookingRequestPage /> },
      { path: 'lookup', element: <BookingLookupPage /> },
    ],
  },

  // 2. Admin & Fleet Operations Shell (Protected: ADMIN, STAFF)
  {
    path: '/admin',
    element: (
      <ProtectedRoute allowedRoles={['ADMIN', 'STAFF']}>
        <AdminLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <Navigate to="/admin/dashboard" replace /> },
      { path: 'dashboard', element: <DashboardPage /> },
      { path: 'vehicles', element: <VehiclesPage /> },
      { path: 'drivers', element: <DriversPage /> },
      { path: 'bookings', element: <BookingsPage /> },
      { path: 'schedule', element: <SchedulePage /> },
      { path: 'routes', element: <RoutesPage /> },
      { path: 'trips', element: <TripsPage /> },
      { path: 'finance', element: <FinancePage /> },
      { path: 'operations', element: <OperationsPage /> },
      { path: 'customers', element: <CustomersPage /> },
      { path: 'ai-assistant', element: <AIAssistantPage /> },
      { path: 'reports', element: <ReportsPage /> },
      { path: 'users', element: <UsersPage /> },
    ],
  },

  // 3. Driver Mobile Portal Shell (Protected: DRIVER, ADMIN, STAFF)
  {
    path: '/driver',
    element: (
      <ProtectedRoute allowedRoles={['DRIVER']}>
        <DriverLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <Navigate to="/driver/trips" replace /> },
      { path: 'trips', element: <DriverTripsPage /> },
    ],
  },

  // 4. Standalone Authentication
  {
    path: '/login',
    element: <LoginPage />,
  },

  // 5. Fallback 404
  {
    path: '*',
    element: <NotFoundPage />,
  },
]);
