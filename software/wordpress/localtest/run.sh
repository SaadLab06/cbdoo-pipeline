#!/bin/sh
# Label snippet test on the June dump, offline. From Git Bash:  sh software/wordpress/localtest/run.sh
# Needs E:\Saad\CBD\local (compose file + the dump already imported in volume cbdoolabeltest_dbdata).
set -e
export MSYS_NO_PATHCONV=1
HERE="$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)"
docker build -q -t cbdoolabeltest-wp "$HERE" >/dev/null
docker build -q --build-arg BASE=wordpress:cli-php8.2 -t cbdoolabeltest-cli "$HERE" >/dev/null
cd /e/Saad/CBD/local
P="docker compose -p cbdoolabeltest -f docker-compose.yml -f $HERE/nocarrier.yml"
W="php -d memory_limit=1024M /usr/local/bin/wp"

$P up -d
[ "$(docker network inspect cbdoolabeltest_default --format '{{.Internal}}')" = true ] || { echo "network is not internal: stop"; exit 1; }
# Plugins sit on a Windows bind mount: without this every page re-stats thousands of files (15 s -> 10 s).
$P exec -T wordpress sh -c 'printf "opcache.validate_timestamps=0\nrealpath_cache_size=4096K\nrealpath_cache_ttl=3600\n" \
  > /usr/local/etc/php/conf.d/zz-cbdoo-test.ini && apache2ctl graceful 2>/dev/null' || true

for f in ../cbdoo-label-endpoint.php setup.php check.php; do
  $P cp "$HERE/$f" "wpcli:/tmp/$(basename "$f")" >/dev/null
done
$P exec -T wpcli sh -c "$W config has CBDOO_LABEL_TOKEN --type=constant 2>/dev/null ||
  $W config set CBDOO_LABEL_TOKEN \"\$(php -r 'echo bin2hex(random_bytes(24));')\" --type=constant --quiet"
# GLS runs a daily FTP sync on load and this PHP has no ftp extension: mark today's as done.
$P exec -T wpcli $W option update GLS_LAST_SYNCHRO_DATE "$(date '+%Y-%m-%d %H:%M:%S')" --quiet
# NEVER "wp plugin activate/deactivate" on this site (the shop included): cbdoo-plugin-manager filters
# active_plugins outside wp-admin, WP-CLI reads that filtered list and writes it back, silently switching
# off every plugin the filter hid. wp-admin and admin-post.php are not filtered. Check the RAW list.
$P exec -T wpcli $W eval 'global $wpdb; $raw = (array) unserialize($wpdb->get_var("SELECT option_value FROM $wpdb->options WHERE option_name = \"active_plugins\""));
  $miss = array_diff(["chronopost/chronopost.php", "colissimo-shipping-methods-for-woocommerce/index.php", "woocommerce-gls/woocommerce-gls.php", "code-snippets/code-snippets.php"], $raw);
  if ($miss) { fwrite(STDERR, "not active in the dump: " . implode(", ", $miss) . "\n"); exit(1); }'
$P exec -T wpcli $W eval "global \$wpdb; \$wpdb->delete(\$wpdb->prefix . 'snippets', ['name' => 'CBDOO label endpoint (test)']);"
$P exec -T wpcli $W eval-file /tmp/setup.php
$P exec -T wpcli $W eval-file /tmp/check.php
