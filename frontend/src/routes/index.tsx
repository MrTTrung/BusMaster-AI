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
import { AppRoot, titled } from '@/app/app-root';
import { RouteError } from '@/app/route-error';

export const router = createBrowserRouter([{ element: <AppRoot />, errorElement: <RouteError fullScreen />, children: [
  // 1. Public Customer Portal Shell
  {
    path: '/',
    element: <PublicLayout />,
    children: [{ errorElement: <RouteError />, children: [
      { index: true, element: page(<HomePage />) },
      { path: 'book', handle: titled('Yêu cầu thuê xe'), element: page(<BookingRequestPage />) },
      { path: 'lookup', handle: titled('Tra cứu vé'), element: page(<BookingLookupPage />) },
      // Shared Ride (Smart Mobility Phase B): public search, customer tickets.
      { path: 'rides', handle: titled('Đi chung theo tuyến'), element: page(<RideSearchPage />) },
      { path: 'my-rides', handle: titled('Vé đi chung của tôi'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyRidesPage />)}</ProtectedRoute> },
      // Reviews and public showcase (Smart Mobility Phase E).
      { path: 'my-reviews', handle: titled('Đánh giá chuyến đi'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyReviewsPage />)}</ProtectedRoute> },
      { path: 'fleet', handle: titled('Đội xe và tài xế'), element: page(<ShowcasePage />) },
      { path: 'fleet/vehicles/:id', handle: titled('Hồ sơ xe'), element: page(<ShowcaseVehiclePage />) },
      { path: 'fleet/drivers/:id', handle: titled('Hồ sơ tài xế'), element: page(<ShowcaseDriverPage />) },
      { path: 'blog', handle: titled('BusMaster Journal'), element: page(<BlogListPage />) },
      { path: 'blog/:id', handle: titled('BusMaster Journal'), element: page(<BlogPostPage />) },
      // Social Mobility: public trip posts and operator; notifications and activity need an account.
      { path: 'trips/:id', handle: titled('Chuyến đi'), element: page(<TripPage />) },
      { path: 'operator', handle: titled('Nhà xe'), element: page(<OperatorPage />) },
      { path: 'operators', handle: titled('Nhà xe'), element: page(<OperatorsPage />) },
      { path: 'operators/:slug', handle: titled('Nhà xe'), element: page(<OperatorDetailPage />) },
      { path: 'members', handle: titled('Thành viên'), element: page(<MembersPage />) },
      { path: 'notifications', handle: titled('Thông báo'), element: <ProtectedRoute>{page(<NotificationsPage />)}</ProtectedRoute> },
      { path: 'me/activity', handle: titled('Hoạt động của tôi'), element: <ProtectedRoute>{page(<ActivityPage />)}</ProtectedRoute> },
      // Customer booking tracking (TASK 20): the backend scopes data to the caller.
      { path: 'my-bookings', handle: titled('Đơn thuê xe của tôi'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyBookingsPage />)}</ProtectedRoute> },
      { path: 'my-bookings/:bookingId', handle: titled('Chi tiết đơn'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<MyBookingsPage />)}</ProtectedRoute> },
      { path: 'copilot', handle: titled('Trợ lý AI'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<CopilotPage />)}</ProtectedRoute> },
      // Account and driver membership (TASK 21). The backend enforces every role.
      { path: 'profile', handle: titled('Hồ sơ của tôi'), element: <ProtectedRoute allowedRoles={['CUSTOMER', 'DRIVER', 'STAFF', 'ADMIN']}>{page(<ProfilePage />)}</ProtectedRoute> },
      { path: 'driver-application', handle: titled('Đăng ký làm tài xế'), element: <ProtectedRoute allowedRoles={['CUSTOMER']}>{page(<DriverApplicationPage />)}</ProtectedRoute> },
      { path: 'my-driver-application', handle: titled('Đơn đăng ký tài xế của tôi'), element: <ProtectedRoute allowedRoles={['CUSTOMER', 'DRIVER']}>{page(<MyDriverApplicationPage />)}</ProtectedRoute> },
    ] }],
  },

  // 2. Admin & Fleet Operations Shell (Protected: ADMIN, STAFF)
  {
    path: '/admin',
    element: (
      <ProtectedRoute allowedRoles={['ADMIN', 'STAFF']}>
        <AdminLayout />
      </ProtectedRoute>
    ),
    children: [{ errorElement: <RouteError />, children: [
      { index: true, element: <Navigate to="/admin/dashboard" replace /> },
      { path: 'dashboard', handle: titled('Tổng quan điều hành'), element: page(<DashboardPage />) },
      { path: 'vehicles', handle: titled('Quản lý đội xe'), element: page(<VehiclesPage />) },
      { path: 'vehicle-documents', handle: titled('Giấy tờ xe'), element: page(<VehicleDocumentsPage />) },
      { path: 'vehicle-costs', handle: titled('Chi phí xe'), element: page(<VehicleCostsPage />) },
      { path: 'profiles', handle: titled('Hồ sơ công khai'), element: page(<ProfilesPage />) },
      { path: 'reviews', handle: titled('Đánh giá của khách'), element: page(<ReviewsPage />) },
      { path: 'social', handle: titled('Kiểm duyệt bình luận'), element: page(<SocialModerationPage />) },
      { path: 'blog', handle: titled('BusMaster Journal'), element: page(<BlogPage />) },
      { path: 'drivers', handle: titled('Đội ngũ tài xế'), element: page(<DriversPage />) },
      { path: 'bookings', handle: titled('Đơn thuê xe'), element: page(<BookingsPage />) },
      { path: 'booking-analytics', handle: titled('Phân tích đặt xe'), element: page(<BookingAnalyticsPage />) },
      { path: 'schedule', handle: titled('Lịch điều hành'), element: page(<SchedulePage />) },
      { path: 'routes', handle: titled('Tuyến đường và nhiên liệu'), element: page(<DeferredPage title="Tuyến đường và nhiên liệu" />) },
      { path: 'trips', handle: titled('Chuyến xe'), element: page(<TripsPage />) },
      { path: 'shared-ride', handle: titled('Đi chung theo tuyến'), element: page(<SharedRidePage />) },
      { path: 'finance', handle: titled('Thanh toán & giá'), element: page(<FinancePage />) },
      { path: 'operations', handle: titled('Sự cố & bảo dưỡng'), element: page(<OperationsPage />) },
      { path: 'customers', handle: titled('Khách hàng'), element: page(<CustomersPage />) },
      { path: 'organization', handle: titled('Công ty & chi nhánh'), element: page(<OrganizationPage />) },
      { path: 'ai-assistant', handle: titled('Trợ lý AI điều hành'), element: page(<AIAssistantPage />) },
      { path: 'copilot', handle: titled('Trợ lý AI đa năng'), element: page(<CopilotPage />) },
      { path: 'ai-operations', handle: titled('Copilot vận hành'), element: page(<AIOperationsPage />) },
      { path: 'reports', handle: titled('Báo cáo'), element: page(<DeferredPage title="Báo cáo" />) },
      {
        path: 'users',
        handle: titled('Tài khoản và phân quyền'),
        element: <ProtectedRoute allowedRoles={['ADMIN']}>{page(<UsersPage />)}</ProtectedRoute>,
      },
      {
        path: 'driver-applications',
        handle: titled('Đơn đăng ký tài xế'),
        element: <ProtectedRoute allowedRoles={['ADMIN']}>{page(<DriverApplicationsPage />)}</ProtectedRoute>,
      },
    ] }],
  },

  // 3. Driver Mobile Portal Shell (Protected: DRIVER)
  {
    path: '/driver',
    element: (
      <ProtectedRoute allowedRoles={['DRIVER']}>
        <DriverLayout />
      </ProtectedRoute>
    ),
    children: [{ errorElement: <RouteError />, children: [
      { index: true, element: <Navigate to="/driver/trips" replace /> },
      { path: 'trips', handle: titled('Chuyến được phân công'), element: page(<DriverTripsPage />) },
      { path: 'rides', handle: titled('Chuyến đi chung'), element: page(<DriverRidesPage />) },
      { path: 'my-profile', handle: titled('Hồ sơ công khai của tôi'), element: page(<DriverProfilePage />) },
      { path: 'blog', handle: titled('BusMaster Journal'), element: page(<DriverBlogPage />) },
      { path: 'copilot', handle: titled('Trợ lý AI'), element: page(<CopilotPage />) },
    ] }],
  },

  // 4. Standalone Authentication
  {
    path: '/login',
    handle: titled('Đăng nhập'),
    element: page(<LoginPage />),
  },
  {
    path: '/register',
    handle: titled('Đăng ký tài khoản'),
    element: page(<RegisterPage />),
  },

  // 5. Fallback 404
  {
    path: '*',
    handle: titled('Không tìm thấy trang'),
    element: <NotFoundPage />,
  },
] }]);
