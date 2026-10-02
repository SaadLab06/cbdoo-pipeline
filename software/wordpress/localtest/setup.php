<?php
// Throwaway label test setup. Run by wp eval-file inside the test container, never on the shop.
if (DB_HOST !== 'db:3306') { fwrite(STDERR, "refusing: not the local test database\n"); exit(1); }

// 1. Chronopost accounts -> dummies (Colissimo and GLS were done in SQL before WordPress started).
//    Belt and braces: the test network has no way out anyway (nocarrier.yml).
$c = get_option('chronopost_settings');
$changed = [];
$walk = function (&$a, $path) use (&$walk, &$changed) {
    foreach ($a as $k => &$v) {
        if (is_array($v)) { $walk($v, "$path.$k"); continue; }
        if (preg_match('/number|password|pwd|login|contract|account/i', (string) $k) && (string) $v !== '') {
            $v = preg_match('/number|contract/i', (string) $k) ? '00000000' : 'CBDOO-TEST-DUMMY';
            $changed[] = "$path.$k";
        }
    }
};
if (is_array($c)) {
    $walk($c, 'chronopost_settings');
    update_option('chronopost_settings', $c);
}
echo "chronopost dummied: " . count($changed) . " fields\n";

// 2. The plugin (run.sh put the baked copy in the plugins folder), switched on in the RAW option the
//    way wp-admin's Activer writes it. Never activate_plugin()/wp plugin activate here: outside wp-admin
//    they start from cbdoo-plugin-manager's filtered list and would write that back.
global $wpdb;
$plugin = 'cbdoo-etiquettes-transporteur/cbdoo-etiquettes-transporteur.php';
if (!is_file(WP_PLUGIN_DIR . '/' . $plugin)) { fwrite(STDERR, "plugin file missing\n"); exit(1); }
$raw = (array) unserialize($wpdb->get_var("SELECT option_value FROM $wpdb->options WHERE option_name = 'active_plugins'"));
if (!in_array($plugin, $raw, true)) {
    $raw[] = $plugin;
    $wpdb->update($wpdb->options, ['option_value' => serialize(array_values($raw))], ['option_name' => 'active_plugins']);
}
echo "plugin active: $plugin (" . count($raw) . " plugins in the raw list)\n";
