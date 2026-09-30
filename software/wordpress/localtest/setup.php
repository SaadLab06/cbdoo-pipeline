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

// 2. The snippet, installed the way Code Snippets installs a pasted one (its editor holds the code
//    WITHOUT the opening tag: the validator adds its own). run.sh deletes the old copy in a separate
//    process first: an old copy loaded in THIS one would fail the new one with "cannot redeclare".
$name = 'CBDOO label endpoint (test)';
$code = preg_replace('/^\s*<\?php\s*/', '', file_get_contents('/tmp/cbdoo-label-endpoint.php'));
$s = new \Code_Snippets\Snippet(['name' => $name, 'code' => $code, 'scope' => 'global', 'active' => true]);
$saved = \Code_Snippets\save_snippet($s);
echo "snippet saved: id " . ($saved ? $saved->id : 'NONE') . ", active " . ($saved ? (int) $saved->active : '-')
    . ", error " . ($saved && $saved->code_error ? json_encode($saved->code_error) : 'none') . "\n";
