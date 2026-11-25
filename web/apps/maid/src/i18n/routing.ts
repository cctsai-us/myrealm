import { defineRouting } from 'next-intl/routing';

// Static locales (no platform list as in yoii): Traditional Chinese (Taiwan) first, English mirrors the keys.
export const routing = defineRouting({ locales: ['zh-TW', 'en'], defaultLocale: 'zh-TW' });
