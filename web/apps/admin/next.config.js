const createNextIntlPlugin = require('next-intl/plugin');             // next-intl, as yoii web/apps/site

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');  // per-request locale + messages
const path = require('path');                                        // absolute paths for the shared 3D code
const ROOT = path.resolve(__dirname, '../../..');                     // repo root: admin may read game/src/district (owner 12-04 Metros preview)
const MOD = path.resolve(__dirname, '../../node_modules');           // web's own packages: one React, one three for the whole page
const ONE = Object.fromEntries(['react', 'react-dom', 'three', '@react-three/fiber', '@react-three/drei']
  .map((m) => [m, path.join(MOD, m)]));                              // game files resolve these to admin's copies, never game/node_modules

/** @type {import('next').NextConfig} */
const nextConfig = {
  turbopack: { root: ROOT, resolveAlias: ONE },                      // dev (Turbopack): the repo is the root; shared packages pinned
  outputFileTracingRoot: ROOT,                                       // same root for the standalone build
  webpack: (c) => { c.resolve.alias = { ...c.resolve.alias, ...ONE }; return c; },   // build (webpack): same pinning
  // next dev answers pages opened through the dev domain (Next 16 blocks other hosts' dev requests)
  allowedDevOrigins: ['*.yoii.ai'],
  output: 'standalone',
  poweredByHeader: false,
  async headers() {
    return [{ source: '/:path*', headers: [{ key: 'Referrer-Policy', value: 'same-origin' }] }];
  },
};

module.exports = withNextIntl(nextConfig);
