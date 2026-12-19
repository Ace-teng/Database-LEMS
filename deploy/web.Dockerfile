FROM node:22-alpine AS build
WORKDIR /app/src/frontend
COPY src/frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY deploy/native.cjs ./
RUN node native.cjs
COPY src/frontend/ ./
COPY database/ /app/database/
RUN npm run build
FROM nginx:alpine
COPY --from=build /app/src/frontend/dist/ /usr/share/nginx/html/
