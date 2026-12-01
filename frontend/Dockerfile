FROM node:22.23.5-bookworm-slim

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY tsconfig.json eslint.config.mjs postcss.config.mjs ./
COPY public/ public/
COPY messages/ messages/
COPY src/ src/

CMD ["./node_modules/.bin/next", "dev", "--hostname", "0.0.0.0"]
