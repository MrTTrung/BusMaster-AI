import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';

// Layout Shells
import { AdminLayout } from '@/components/layout/AdminLayout';
import { PublicLayout } from '@/components/layout/PublicLayout';
import { DriverLayout } from '@/components/layout/DriverLayout';

// Pages are loaded on demand (route-level code splitting, TASK 18 BUG-08):
// each page becomes its own chunk, so the first load only downloads the
// shell and the page being opened. Layouts and the route guard stay eager.
// Pages use named exports, so each loader maps the export to `default`.
const HomePage = lazy(() => import('@/pages/public/HomePage').then(m => ({ default: m.HomePage })));
const BookingRequestPage = lazy(() => import('@/pages/public/BookingRequestPage').then(m => ({ default: m.BookingRequestPage })));
const BookingLookupPage = lazy(() => import('@/pages/public/BookingLookupPage').then(m => ({ default: m.BookingLookupPage })));
const MyBookingsPage = lazy(() => import('@/pages/public/MyBookingsPage').then(m => ({ default: m.MyBookingsPage })));
const ProfilePage = lazy(() => import('@/pages/public/ProfilePage').then(m => ({ default: m.ProfilePage })));
const DriverApplicationPage = lazy(() => import('@/pages/public/DriverApplicationPages').then(m => ({ default: m.DriverApplicationPage })));
const MyDriverApplicationPage = lazy(() => import('@/pages/public/DriverApplicationPages').then(m => ({ default: m.MyDriverApplicationPage })));
const DriverApplicationsPage = lazy(() => import('@/pages/admin/DriverApplicationsPage').then(m => ({ default: m.DriverApplicationsPage })));
const RideSearchPage = lazy(() => import('@/pages/public/SharedRidePages').then(m => ({ default: m.RideSearchPage })));
const MyRidesPage = lazy(() => import('@/pages/public/SharedRidePages').then(m => ({ default: m.MyRidesPage })));
const SharedRidePage = lazy(() => import('@/pages/admin/shared-ride/SharedRidePage').then(m => ({ default: m.SharedRidePage })));
const VehicleDocumentsPage = lazy(() => import('@/pages/admin/VehicleDocumentsPage').then(m => ({ default: m.VehicleDocumentsPage })));
const ProfilesPage = lazy(() => import('@/pages/admin/ProfilesPage').then(m => ({ default: m.ProfilesPage })));
const DriverProfilePage = lazy(() => import('@/pages/driver/DriverProfilePage').then(m => ({ default: m.DriverProfilePage })));
const MyReviewsPage = lazy(() => import('@/pages/public/MyReviewsPage').then(m => ({ default: m.MyReviewsPage })));
const ReviewsPage = lazy(() => import('@/pages/admin/ReviewsPage').then(m => ({ default: m.ReviewsPage })));
const ShowcasePage = lazy(() => import('@/pages/public/ShowcasePages').then(m => ({ default: m.ShowcasePage })));
const ShowcaseVehiclePage = lazy(() => import('@/pages/public/ShowcasePages').then(m => ({ default: m.ShowcaseVehiclePage })));
const ShowcaseDriverPage = lazy(() => import('@/pages/public/ShowcasePages').then(m => ({ default: m.ShowcaseDriverPage })));
const BlogListPage = lazy(() => import('@/pages/public/BlogPages').then(m => ({ default: m.BlogListPage })));
const BlogPostPage = lazy(() => import('@/pages/public/BlogPages').then(m => ({ default: m.BlogPostPage })));
const BlogPage = lazy(() => import('@/pages/admin/BlogPage').then(m => ({ default: m.BlogPage })));
const TripPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.TripPage })));
const OperatorPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.OperatorPage })));
const OperatorsPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.OperatorsPage })));
const OperatorDetailPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.OperatorDetailPage })));
const MembersPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.MembersPage })));
const NotificationsPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.NotificationsPage })));
const ActivityPage = lazy(() => import('@/pages/public/SocialPages').then(m => ({ default: m.ActivityPage })));
const SocialModerationPage = lazy(() => import('@/pages/admin/SocialModerationPage').then(m => ({ default: m.SocialModerationPage })));
const VehicleCostsPage = lazy(() => import('@/pages/admin/VehicleCostsPage').then(m => ({ default: m.VehicleCostsPage })));
const DriverBlogPage = lazy(() => import('@/pages/driver/DriverBlogPage').then(m => ({ default: m.DriverBlogPage })));
const DriverRidesPage = lazy(() => import('@/pages/driver/DriverRidesPage').then(m => ({ default: m.DriverRidesPage })));
const BookingAnalyticsPage = lazy(() => import('@/pages/admin/BookingAnalyticsPage').then(m => ({ default: m.BookingAnalyticsPage })));

const DashboardPage = lazy(() => import('@/pages/admin/DashboardPage').then(m => ({ default: m.DashboardPage })));
const VehiclesPage = lazy(() => import('@/pages/admin/VehiclesPage').then(m => ({ default: m.VehiclesPage })));
const DriversPage = lazy(() => import('@/pages/admin/DriversPage').then(m => ({ default: m.DriversPage })));
const BookingsPage = lazy(() => import('@/pages/admin/BookingsPage').then(m => ({ default: m.BookingsPage })));
const SchedulePage = lazy(() => import('@/pages/admin/SchedulePage').then(m => ({ default: m.SchedulePage })));
const TripsPage = lazy(() => import('@/pages/admin/TripsPage').then(m => ({ default: m.TripsPage })));
const FinancePage = lazy(() => import('@/pages/admin/FinancePage').then(m => ({ default: m.FinancePage })));
const OperationsPage = lazy(() => import('@/pages/admin/OperationsPage').then(m => ({ default: m.OperationsPage })));
const CustomersPage = lazy(() => import('@/pages/admin/CustomersPage').then(m => ({ default: m.CustomersPage })));
const DeferredPage = lazy(() => import('@/pages/admin/DeferredPage').then(m => ({ default: m.DeferredPage })));
const OrganizationPage = lazy(() => import('@/pages/admin/OrganizationPage').then(m => ({ default: m.OrganizationPage })));
const UsersPage = lazy(() => import('@/pages/admin/UsersPage').then(m => ({ default: m.UsersPage })));
const CopilotPage = lazy(() => import('@/pages/copilot/CopilotPage'));
const AIAssistantPage = lazy(() => import('@/pages/admin/AIAssistantPage').then(m => ({ default: m.AIAssistantPage })));
const AIOperationsPage = lazy(() => import('@/pages/admin/AIOperationsPage').then(m => ({ default: m.AIOperationsPage })));

const DriverTripsPage = lazy(() => import('@/pages/driver/DriverTripsPage').then(m => ({ default: m.DriverTripsPage })));

const LoginPage = lazy(() => import('@/pages/auth/LoginPage').then(m => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('@/pages/auth/RegisterPage').then(m => ({ default: m.RegisterPage })));

// Shown inside the current layout while a page chunk downloads.
const PageFallback = () => (
  <div role="status" aria-live="polite" className="flex min-h-[40vh] items-center justify-center text-sm text-muted-foreground">
    Đang tải trang…
  </div>
);

const page = (element: ReactNode) => <Suspense fallback={<PageFallback />}>{element}</Suspense>;

// Auth & Fallback
import { NotFoundPage } from '@/pages/NotFoundPage';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';

export const router = createBrowserRouter([
  // 1. Public Customer Portal Shell
  {
    path: '/',
    element: <PublicLayout />,
    children: [
      { index: true, element: page(<HomePage />) },
      { path: 'book', element: page(<BookingRequestPage />) },
      { path: 'lookup', element: page(<BookingLookupPage />) },
      // Shared Ride (Smart Mobility Phase B): public search, customer tickets.
      { path: 'rides', element: page(<RideSearchPage />) },
      { path: 'my-rides', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyRidesPage />)}</ProtectedRoute> },
      // Reviews and public showcase (Smart Mobility Phase E).
      { path: 'my-reviews', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyReviewsPage />)}</ProtectedRoute> },
      { path: 'fleet', element: page(<ShowcasePage />) },
      { path: 'fleet/vehicles/:id', element: page(<ShowcaseVehiclePage />) },
      { path: 'fleet/drivers/:id', element: page(<ShowcaseDriverPage />) },
      { path: 'blog', element: page(<BlogListPage />) },
      { path: 'blog/:id', element: page(<BlogPostPage />) },
      // Social Mobility: public trip posts and operator; notifications and activity need an account.
      { path: 'trips/:id', element: page(<TripPage />) },
      { path: 'operator', element: page(<OperatorPage />) },
      { path: 'operators', element: page(<OperatorsPage />) },
      { path: 'operators/:slug', element: page(<OperatorDetailPage />) },
      { path: 'members', element: page(<MembersPage />) },
      { path: 'notifications', element: <ProtectedRoute>{page(<NotificationsPage />)}</ProtectedRoute> },
      { path: 'me/activity', element: <ProtectedRoute>{page(<ActivityPage />)}</ProtectedRoute> },
      // Customer booking tracking (TASK 20): the backend scopes data to the caller.
      { path: 'my-bookings', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyBookingsPage />)}</ProtectedRoute> },
      { path: 'my-bookings/:bookingId', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyBookingsPage />)}</ProtectedRoute> },
      { path: 'copilot', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<CopilotPage />)}</ProtectedRoute> },
      // Account and driver membership (TASK 21). The backend enforces every role.
      { path: 'profile', element: <ProtectedRoute allowedRoles={['CUSTOMER', 'DRIVER', 'STAFF', 'ADMIN']}>{page(<ProfilePage />)}</ProtectedRoute> },
      { path: 'driver-application', element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<DriverApplicationPage />)}</ProtectedRoute> },
      { path: 'my-driver-application', element: <ProtectedRoute allowedRoles={['CUSTOMER', 'DRIVER']}>{page(<MyDriverApplicationPage />)}</ProtectedRoute> },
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
      { path: 'dashboard', element: page(<DashboardPage />) },
      { path: 'vehicles', element: page(<VehiclesPage />) },
      { path: 'vehicle-documents', element: page(<VehicleDocumentsPage />) },
      { path: 'vehicle-costs', element: page(<VehicleCostsPage />) },
      { path: 'profiles', element: page(<ProfilesPage />) },
      { path: 'reviews', element: page(<ReviewsPage />) },
      { path: 'social', element: page(<SocialModerationPage />) },
      { path: 'blog', element: page(<BlogPage />) },
      { path: 'drivers', element: page(<DriversPage />) },
      { path: 'bookings', element: page(<BookingsPage />) },
      { path: 'booking-analytics', element: page(<BookingAnalyticsPage />) },
      { path: 'schedule', element: page(<SchedulePage />) },
      { path: 'routes', element: page(<DeferredPage title="Tuyến đường và nhiên liệu" />) },
      { path: 'trips', element: page(<TripsPage />) },
      { path: 'shared-ride', element: page(<SharedRidePage />) },
      { path: 'finance', element: page(<FinancePage />) },
      { path: 'operations', element: page(<OperationsPage />) },
      { path: 'customers', element: page(<CustomersPage />) },
      { path: 'organization', element: page(<OrganizationPage />) },
      { path: 'ai-assistant', element: page(<AIAssistantPage />) },
      { path: 'copilot', element: page(<CopilotPage />) },
      { path: 'ai-operations', element: page(<AIOperationsPage />) },
      { path: 'reports', element: page(<DeferredPage title="Báo cáo" />) },
      {
        path: 'users',
        element: <ProtectedRoute allowedRoles={['ADMIN']}>{page(<UsersPage />)}</ProtectedRoute>,
      },
      {
        path: 'driver-applications',
        element: <ProtectedRoute allowedRoles={['ADMIN']}>{page(<DriverApplicationsPage />)}</ProtectedRoute>,
      },
    ],
  },

  // 3. Driver Mobile Portal Shell (Protected: DRIVER)
  {
    path: '/driver',
    element: (
      <ProtectedRoute allowedRoles={['DRIVER']}>
        <DriverLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <Navigate to="/driver/trips" replace /> },
      { path: 'trips', element: page(<DriverTripsPage />) },
      { path: 'rides', element: page(<DriverRidesPage />) },
      { path: 'my-profile', element: page(<DriverProfilePage />) },
      { path: 'blog', element: page(<DriverBlogPage />) },
      { path: 'copilot', element: page(<CopilotPage />) },
    ],
  },

  // 4. Standalone Authentication
  {
    path: '/login',
    element: page(<LoginPage />),
  },
  {
    path: '/register',
    element: page(<RegisterPage />),
  },

  // 5. Fallback 404
  {
    path: '*',
    element: <NotFoundPage />,
  },
]);
