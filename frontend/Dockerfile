# NaqshaAI frontend — Vite build served by nginx.
# Build: docker build -t naqsha-frontend ./frontend
# Run:   docker run --rm -p 8080:80 -e BACKEND_URL=http://host.docker.internal:8000 naqsha-frontend
#
# nginx proxies /api/* -> $BACKEND_URL so the single-origin
# assumption Vite's dev proxy relies on still holds in production.

FROM node:20-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund
COPY frontend/ ./
COPY docs/plan.schema.json ../docs/plan.schema.json
RUN npm run build

FROM nginx:1.27-alpine
ENV BACKEND_URL=http://backend:8000
COPY --from=build /app/dist /usr/share/nginx/html
COPY frontend/nginx.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 80
# nginx:alpine's entrypoint renders /etc/nginx/templates/*.template
# through envsubst with $BACKEND_URL, so changing the env var is the
# only thing needed to repoint the proxy.
