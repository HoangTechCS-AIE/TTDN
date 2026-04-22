import path from "path";
import type { NextConfig } from "next";

const repoRoot = process.cwd();
const repoName = path.basename(repoRoot);
const workspaceRoot = path.dirname(repoRoot);

const nextConfig: NextConfig = {
  output: "standalone",
  webpack: (config, { dev }) => {
    if (dev) {
      // Prevent Webpack from climbing up above this repository and watching
      // unrelated sibling directories on the same machine.
      config.watchOptions = {
        poll: 1000,
        aggregateTimeout: 300,
        ignored: [
          "**/node_modules/**",
          "**/.git/**",
          `${workspaceRoot}/!(${repoName})/**`,
        ],
      };
    }
    return config;
  },
};

export default nextConfig;
