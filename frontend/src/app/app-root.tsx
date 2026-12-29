import { useEffect, useRef } from 'react';
import { Outlet, useLocation, useMatches, useNavigationType } from 'react-router-dom';

const APP_NAME = 'AI Smart Bus';
/** The home page keeps the title of index.html. */
const HOME_TITLE = typeof document === 'undefined' ? APP_NAME : document.title || APP_NAME;

/** `handle` of a route: the browser tab title of its page. */
export const titled = (title: string) => ({ title });

/** Around every page: tab title, and a new page opens at its top. */
export const AppRoot = () => {
  const { pathname, hash } = useLocation();
  const navigation = useNavigationType();
  const title = useMatches().reduce<string | null>(
    (found, m) => (m.handle as { title?: string } | undefined)?.title ?? found, null);

  useEffect(() => { document.title = title ? `${title} | ${APP_NAME}` : HOME_TITLE; }, [title]);
  // Only a change of page: filters and tabs in the query string do not move the reader.
  // Back and forward (POP) keep the browser's own scroll position.
  const shown = useRef<string | null>(null);
  useEffect(() => {
    if (shown.current === pathname) return;
    shown.current = pathname;
    if (navigation !== 'POP' && !hash) window.scrollTo(0, 0);
  }, [pathname, navigation, hash]);
  return <Outlet />;
};
