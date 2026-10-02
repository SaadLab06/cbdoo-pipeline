<?php
// GLS answers with wp_die(json) INSIDE its own try { } catch (Exception $e) (generate_label() in
// woocommerce-gls/classes/class-gls-admin-order-label.php). Does the label still come back and get
// kept? Docker's run.sh cannot see it: GLS is unreachable there and fails before wp_die. This runs
// the plugin's real code against a stand-in with GLS's shape, plain PHP CLI, nothing else:
//   php software/wordpress/localtest/gls_die.php
define('ABSPATH', __DIR__);
define('DAY_IN_SECONDS', 86400);
$GLOBALS['filters'] = [];
$GLOBALS['gls_booked'] = [];
$GLOBALS['tmp'] = sys_get_temp_dir() . '/cbdoo_gls_die_' . getmypid();

function add_action() {}
function add_filter($h, $f, $p = 10) { $GLOBALS['filters'][$h][] = $f; }
function remove_filter($h, $f, $p = 10) {
    $GLOBALS['filters'][$h] = array_values(array_filter($GLOBALS['filters'][$h] ?? [], function ($x) use ($f) { return $x !== $f; }));
}
function apply_filters($h, $v) { foreach ($GLOBALS['filters'][$h] ?? [] as $f) { $v = $f($v); } return $v; }
function wp_die($message = '') {   // admin-post.php is neither ajax nor JSON: WordPress picks wp_die_handler
    call_user_func(apply_filters('wp_die_handler', 'default'), $message);
}
function wp_create_nonce() { return 'nonce'; }
function wp_strip_all_tags($s) { return strip_tags($s); }
function wp_upload_dir() { return ['basedir' => $GLOBALS['tmp']]; }
function wp_mkdir_p($d) { return is_dir($d) || mkdir($d, 0777, true); }
function wp_hash($s) { return md5('salt' . $s); }
function wc_get_order($id) { return new FakeOrder($id); }

class WC_Order {}
class FakeItem { function get_method_id() { return 'gls_chezvousplus'; } }
class FakeOrder extends WC_Order {
    public $id;
    function __construct($id) { $this->id = $id; }
    function get_id() { return $this->id; }
    function get_shipping_methods() { return [new FakeItem()]; }
}
class FakeWpdb {
    public $prefix = 'wp_';
    function prepare($q, ...$a) { return [$q, $a]; }
    function get_var($q) {
        $id = $q[1][0];
        return strpos($q[0], 'COUNT') !== false ? (int) isset($GLOBALS['gls_booked'][$id]) : ($GLOBALS['gls_booked'][$id] ?? '');
    }
}
$wpdb = new FakeWpdb();

class WC_Gls_Admin_Order_Label {   // generate_label()'s shape: book, then answer by wp_die, all inside try
    function generate_label() {
        try {
            $id = (int) $_POST['order'];
            if ($GLOBALS['mode'] === 'refused') {
                wp_die(json_encode(['hasError' => true, 'errors' => '<b>Adresse invalide</b>', 'data' => '']));
            }
            $GLOBALS['gls_booked'][$id] = 'GLS' . $id;   // from here the parcel is paid for
            if ($GLOBALS['mode'] === 'throws_after_booking') {
                throw new Exception('mail failed');
            }
            wp_die(json_encode(['hasError' => false, 'errors' => '',
                                'data' => ['labels' => [base64_encode("%PDF-1.4 label $id")]]]));
        } catch (Exception $e) {
            // the real plugin logs and falls through
        }
        return false;
    }
}

require __DIR__ . '/../cbdoo-etiquettes-transporteur/etiquettes.php';

$fails = 0;
$ok = function ($cond, $what) use (&$fails) {
    echo ($cond ? 'PASS ' : 'FAIL ') . $what . "\n";
    $fails += $cond ? 0 : 1;
};
wp_mkdir_p($GLOBALS['tmp'] . '/cbdoo-etiquettes');
$stale = $GLOBALS['tmp'] . '/cbdoo-etiquettes/gls-1-old.pdf';
file_put_contents($stale, '%PDF- old');
touch($stale, time() - 200 * DAY_IN_SECONDS);
$_POST = $_REQUEST = ['order' => 'untouched'];

$GLOBALS['mode'] = 'ok';
$err = cbdoo_label_make_gls(new FakeOrder(501));
$ok($err === '', "booked, answered inside GLS's catch (Exception): label kept (got '$err')");
$ok(cbdoo_label_bytes(new FakeOrder(501), 'gls') === '%PDF-1.4 label 501', 'the kept label reads back, same bytes');
$ok(strpos(cbdoo_label_gls_file(501), '/cbdoo-etiquettes/gls-501-' . md5('saltcbdoo-gls-501') . '.pdf') !== false,
    'kept under a name nobody can guess');
$ok(is_file($GLOBALS['tmp'] . '/cbdoo-etiquettes/index.php'), 'no folder listing');
$ok(!is_file($stale), 'a label older than 120 days is cleared');
$ok(empty($GLOBALS['filters']['wp_die_handler']) && empty($GLOBALS['filters']['wp_die_ajax_handler']), 'wp_die handlers removed');
$ok($_POST['order'] === 'untouched' && $_REQUEST['order'] === 'untouched', '$_POST and $_REQUEST given back');

$GLOBALS['mode'] = 'refused';
$err = cbdoo_label_make_gls(new FakeOrder(502));
$ok($err === 'Adresse invalide' && cbdoo_label_bytes(new FakeOrder(502), 'gls') === null, "refused: GLS's reason, nothing kept");

$GLOBALS['mode'] = 'throws_after_booking';
$err = cbdoo_label_make_gls(new FakeOrder(503));
$ok(strpos($err, 'NE PAS') !== false && strpos($err, 'GLS503') !== false,
    "booked then GLS's own code failed: says never to book again, with the tracking (got '$err')");

array_map('unlink', glob($GLOBALS['tmp'] . '/cbdoo-etiquettes/*'));
rmdir($GLOBALS['tmp'] . '/cbdoo-etiquettes');
rmdir($GLOBALS['tmp']);
echo $fails ? "\n$fails FAILED\n" : "\nALL PASS\n";
exit($fails ? 1 : 0);
