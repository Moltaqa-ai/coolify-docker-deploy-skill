# syntax=docker/dockerfile:1.7
FROM composer:2.8 AS vendor

WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install \
    --no-dev \
    --optimize-autoloader \
    --no-interaction \
    --no-scripts \
    --prefer-dist
COPY . .
RUN composer dump-autoload --optimize --no-interaction

FROM serversideup/php:8.3-fpm-nginx AS runtime

WORKDIR /var/www/html
COPY --from=vendor --chown=www-data:www-data /app /var/www/html

USER www-data
EXPOSE 8080
