import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  webpack: (config, { dev }) => {
    if (dev) {
      // Prevent Webpack from climbing up to /home and watching everything
      config.watchOptions = {
        poll: 1000,
        aggregateTimeout: 300,
        ignored: ['**/node_modules/**', '**/.git/**', '/home/hahoang/!(chathrms)/**'],
      };
    }
    return config;
  },
};

export default nextConfig;
