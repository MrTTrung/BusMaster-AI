/* Where to go after signing in. The return path comes from the address bar, so
 * only known in-app paths are accepted; the query string is kept (filters, tabs). */

const routeForRole = (role: string): string => {
  const normalized = role.trim().toUpperCase();
  if (normalized === 'ADMIN' || normalized === 'STAFF') return '/admin/dashboard';
  if (normalized === 'DRIVER') return '/driver/trips';
  return '/';
};

const under = (path: string, root: string) => path === root || path.startsWith(`${root}/`);

// Social pages are open to every role; only these exact shapes are accepted.
const SHARED = /^\/(trips\/[\w-]+|operators?(\/[\w-]+)?|members|notifications|me\/activity|profile)$/;
const CUSTOMER = ['/book', '/driver-application', '/my-driver-application', '/rides', '/my-rides', '/my-reviews', '/copilot'];

export const safeDestination = (role: string, redirect: string | null): string => {
  const home = routeForRole(role);
  if (!redirect || !redirect.startsWith('/') || redirect.startsWith('//') || redirect.includes('\\')) return home;
  const path = redirect.split(/[?#]/, 1)[0];
  if (path.split('/').includes('..')) return home;
  if (SHARED.test(path)) return redirect;
  const normalized = role.trim().toUpperCase();
  if ((normalized === 'ADMIN' || normalized === 'STAFF') && under(path, '/admin')) return redirect;
  if (normalized === 'DRIVER' && (under(path, '/driver') || path === '/my-driver-application')) return redirect;
  if (normalized === 'CUSTOMER' && (CUSTOMER.includes(path) || under(path, '/my-bookings'))) return redirect;
  return home;
};

/** Sign-in address that comes back to the current page, query string included. */
export const loginPath = ({ pathname, search }: { pathname: string; search: string }): string =>
  `/login?redirect=${encodeURIComponent(pathname + search)}`;
