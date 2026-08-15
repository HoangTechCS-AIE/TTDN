FROM node:22-bookworm-slim AS deps

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-bookworm-slim AS builder

WORKDIR /app

# NEXT_PUBLIC_* are inlined into the client bundle by `next build`, so they have
# to be present as real environment variables at build time. docker-compose feeds
# these from the root .env, which keeps the port defined in exactly one place.
#
# Next.js resolves env vars in this order (node_modules/next/dist/docs/01-app/
# 02-guides/environment-variables.md): process.env > .env.local > .env — so the
# ENV lines below take precedence over any frontend/.env.local in the build
# context. An empty value is intentional for URL/PROTOCOL: the client then
# derives them from the browser's own location.
ARG NEXT_PUBLIC_API_PORT=8000
ARG NEXT_PUBLIC_API_URL=
ARG NEXT_PUBLIC_API_PROTOCOL=

ENV NEXT_PUBLIC_API_PORT=${NEXT_PUBLIC_API_PORT} \
    NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_PUBLIC_API_PROTOCOL=${NEXT_PUBLIC_API_PROTOCOL}

COPY --from=deps /app/node_modules ./node_modules
COPY . .

RUN npm run build

FROM node:22-bookworm-slim AS runner

ENV NODE_ENV=production \
    HOSTNAME=0.0.0.0 \
    PORT=3000

WORKDIR /app

COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3000

CMD ["node", "server.js"]
