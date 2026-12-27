# Build stage
FROM node:22.23.4-alpine AS builder

WORKDIR /app

# The version in package.json ("packageManager")
RUN corepack enable

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm run build

# Production stage
FROM node:22.23.4-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production
# Listen on every address of the container; compose.yaml opens the port on this computer only
ENV HOSTNAME=0.0.0.0

# The server, and scripts/set-password.mjs
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

USER node

EXPOSE 3000

CMD ["node", "server.js"]
