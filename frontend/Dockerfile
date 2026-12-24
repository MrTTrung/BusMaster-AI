# AI Smart Bus frontend - production image (TASK 27).
# TASK 28: built and run locally on Docker Desktop (docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md); not yet on a Linux server.
#
# Stage 1 builds the Vite production bundle (tsc + vite build, the same
# "npm run build" the project uses). Stage 2 serves only the static files with
# an unprivileged Nginx: no Vite dev server, no Node at run time, no mock data.
#
# Only PUBLIC values may be passed as build arguments: everything VITE_* is
# compiled into JavaScript that every visitor can read. Never pass AI keys,
# database credentials or SECRET_KEY here (the AI key lives only in the backend).

FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Empty = same origin: the browser calls /api/... on the site's own domain and
# the reverse proxy forwards it to the backend (no CORS, no hard-coded host).
ARG VITE_API_BASE_URL=""
ARG VITE_SUPPORT_PHONE=""
ARG VITE_SUPPORT_ZALO_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_SUPPORT_PHONE=$VITE_SUPPORT_PHONE \
    VITE_SUPPORT_ZALO_URL=$VITE_SUPPORT_ZALO_URL
RUN npm run build

FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime
COPY docker/nginx-spa.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
