# The shop's PHP has soap (Chronopost) and ftp (GLS daily sync); the stock images do not, and the
# carrier plugins switch themselves off without them. Built with internet, RUN offline (nocarrier.yml).
ARG BASE=wordpress:php8.2-apache
FROM ${BASE}
USER root
RUN if command -v apk >/dev/null; then \
      apk add --no-cache --virtual .b $PHPIZE_DEPS libxml2-dev && docker-php-ext-install soap ftp && apk del .b && apk add --no-cache libxml2; \
    else \
      apt-get update && apt-get install -y --no-install-recommends libxml2-dev && docker-php-ext-install soap ftp && rm -rf /var/lib/apt/lists/*; \
    fi
