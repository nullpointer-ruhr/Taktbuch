# Landingpage www.taktbuch.de: statische Dateien, eigenes Image (unabhängig von der App).
# Bauen aus dem Repo-Wurzelverzeichnis:  docker build -f packages/site/Dockerfile -t taktbuch-site .
FROM python:3.14-alpine AS build
WORKDIR /src
COPY packages/site packages/site
COPY packages/web/fonts packages/web/fonts
COPY packages/web/brand packages/web/brand
ARG SITE_SIGNUP=self
RUN SITE_SIGNUP=$SITE_SIGNUP python3 packages/site/build.py

FROM nginxinc/nginx-unprivileged:1.30-alpine
COPY packages/site/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist/site /usr/share/nginx/html
EXPOSE 8080
