/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Allow the dev server to be reached over the LAN / a tunnel (dev mode only;
  // production `next start` has no such restriction).
  allowedDevOrigins: [
    "192.168.29.182",
    "*.trycloudflare.com",
    "*.ngrok-free.app",
    "*.ngrok.io",
  ],
};

export default nextConfig;
