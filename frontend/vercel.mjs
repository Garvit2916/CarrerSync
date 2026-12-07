const backend = new URL(process.env.CAREERSYNC_BACKEND_ORIGIN ?? '');

if (
  backend.protocol !== 'https:' ||
  backend.username ||
  backend.password ||
  backend.pathname !== '/' ||
  backend.search ||
  backend.hash
) {
  throw new Error('CAREERSYNC_BACKEND_ORIGIN must be the HTTPS origin of the Oracle backend.');
}

const apiPrefixes = ['api', 'applications', 'auth', 'calendar', 'gmail', 'opportunities', 'reviews'];
const appPages = ['/', '/app', '/dashboard', '/login'];

export const config = {
  framework: 'vite',
  buildCommand: 'npm run build',
  outputDirectory: 'dist',
  rewrites: [
    ...apiPrefixes.flatMap((prefix) =>
      [`/${prefix}`, `/${prefix}/:path*`].map((path) => ({
        source: path,
        destination: `${backend.origin}${path}`,
      })),
    ),
    { source: '/health', destination: `${backend.origin}/health` },
    ...appPages.map((source) => ({ source, destination: '/index.html' })),
  ],
};
