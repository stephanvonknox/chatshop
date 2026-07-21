# syntax=docker/dockerfile:1
FROM nginx:1.27-alpine

# Built from the repo root context so it can copy the actual static site
# (loose root HTML files + static/) - this mirrors what deploy-ecomom.sh
# copies to /var/www/ecomom.in in production, deliberately NOT the whole
# repo (no backend/, tests/, docs/, .git etc. end up servable).
COPY *.html /usr/share/nginx/html/
COPY static/ /usr/share/nginx/html/static/

COPY docker/nginx/nginx.conf /etc/nginx/conf.d/default.conf

# uploads/ is runtime-written data (product/blog/certification images),
# not a build-time asset - it's mounted as a shared volume at runtime
# (see docker-compose.yml), not copied here.
