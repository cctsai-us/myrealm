import { defineRouting } from 'next-intl/routing';

// Admin site: the four owner-approved languages, Traditional Chinese (Taiwan) first.
export const routing = defineRouting({ locales: ['zh-TW', 'zh-CN', 'en', 'ja'], defaultLocale: 'zh-TW' });
