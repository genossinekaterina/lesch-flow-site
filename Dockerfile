FROM python:3.13-alpine AS build
WORKDIR /app
COPY content ./content
COPY builder ./builder
COPY public ./public
COPY static ./static
RUN python ./builder/build.py

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD wget -qO- http://127.0.0.1/healthz || exit 1
