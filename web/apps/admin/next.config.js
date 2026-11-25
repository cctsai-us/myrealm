const createNextIntlPlugin = require('next-intl/plugin');             // next-intl, as yoii web/apps/site

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');  // per-request locale + messages

/** @type {import('next').NextConfig} */
const nextConfig = {
  // next dev answers pages opened through the dev domain (Next 16 blocks other hosts' dev requests)
  allowedDevOrigins: ['*.yoii.ai'],
  output: 'standalone',
  poweredByHeader: false,
  async headers() {
    return [{ source: '/:path*', headers: [{ key: 'Referrer-Policy', value: 'same-origin' }] }];
  },
};

module.exports = withNextIntl(nextConfig);
