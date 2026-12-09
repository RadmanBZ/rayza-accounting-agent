import type { NextConfig } from 'next';

const API_URL = process.env.API_URL ?? 'http://localhost:8000';
const isDev = process.env.NODE_ENV !== 'production';
/** Static live demo for GitHub Pages: no server, API answered from a recorded snapshot (src/lib/demo.ts). */
const isDemo = process.env.NEXT_PUBLIC_DEMO === '1';

/**
 * The browser only ever talks to this origin. `/api/*` is proxied to the FastAPI service, so the
 * API needs no public CORS surface and the CSP can stay at connect-src 'self'.
 */
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ''}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join('; ');

const securityHeaders = [
  { key: 'Content-Security-Policy', value: csp },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=(), payment=()' },
  { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains; preload' },
  { key: 'Cross-Origin-Opener-Policy', value: 'same-origin' },
];

const demo: NextConfig = {
  output: 'export',
  basePath: process.env.NEXT_PUBLIC_BASE_PATH || undefined,
  trailingSlash: true,
  images: { unoptimized: true },
};

const config: NextConfig = {
  output: 'standalone',
  reactStrictMode: true,
  poweredByHeader: false,
  agentRules: false,
  devIndicators: false,
  experimental: { optimizePackageImports: ['lucide-react', 'recharts', 'motion'], agentUpgrade: false },
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }];
  },
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${API_URL}/api/:path*` }];
  },
};

export default isDemo
  ? { ...config, ...demo, headers: undefined, rewrites: undefined }
  : config;
