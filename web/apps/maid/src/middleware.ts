import createMiddleware from 'next-intl/middleware';
import { routing } from './i18n/routing';

/** Locale routing: / -> /zh-TW. API calls, Next assets and files are left alone. */
export default createMiddleware(routing);

export const config = {
  matcher: '/((?!api|_next|_vercel|.*\\..*).*)',
};
