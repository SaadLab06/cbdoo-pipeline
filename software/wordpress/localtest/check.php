<?php
// Label plugin checks. Run by wp eval-file in the throwaway container AFTER setup.php; calls the real
// admin-post.php over HTTP. The network has no way out, so any attempt to book fails with 502: a 200
// on an order with a stored label therefore proves it was read back, never booked a second time.
if (DB_HOST !== 'db:3306') { fwrite(STDERR, "refusing: not the local test database\n"); exit(1); }
if (!defined('CBDOO_LABEL_TOKEN')) { fwrite(STDERR, "no CBDOO_LABEL_TOKEN in wp-config\n"); exit(1); }
global $wpdb;

$fails = 0;
$ok = function ($cond, $what) use (&$fails) {
    echo ($cond ? 'PASS ' : 'FAIL ') . $what . "\n";
    $fails += $cond ? 0 : 1;
};
$call = function (array $body, $token = CBDOO_LABEL_TOKEN, $method = 'POST') {
    $url = 'http://wordpress/wp-admin/admin-post.php' . ($method === 'GET' ? '?action=cbdoo_label' : '');
    $r = wp_remote_request($url, ['method' => $method, 'timeout' => 60, 'redirection' => 0,
        'headers' => ['X-Cbdoo-Token' => $token], 'body' => $method === 'POST' ? $body + ['action' => 'cbdoo_label'] : null]);
    if (is_wp_error($r)) {
        return ['code' => 0, 'body' => $r->get_error_message(), 'json' => null, 'h' => []];
    }
    $b = wp_remote_retrieve_body($r);
    return ['code' => wp_remote_retrieve_response_code($r), 'body' => $b, 'json' => json_decode($b, true),
            'h' => wp_remote_retrieve_headers($r)];
};
$fresh = function ($id) { wp_cache_flush(); return wc_get_order($id); };
$lock_left = function ($id) use ($wpdb) {
    return (bool) $wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$wpdb->options} WHERE option_name = %s",
        'cbdoo_label_lock_' . $id));
};

// Orders with a made-up address.
$product = wc_get_products(['status' => 'publish', 'type' => 'simple', 'limit' => 1])[0] ?? null;
if (!$product) { fwrite(STDERR, "no product\n"); exit(1); }
$make = function ($method, $instance, $status = 'processing') use ($product) {
    $o = wc_create_order();
    $o->add_product($product, 1);
    $ship = new WC_Order_Item_Shipping();
    $ship->set_props(['method_id' => $method, 'instance_id' => $instance, 'method_title' => $method, 'total' => 0]);
    $o->add_item($ship);
    $addr = ['first_name' => 'Test', 'last_name' => 'CBDOO', 'address_1' => '1 rue de la Paix', 'city' => 'Paris',
             'postcode' => '75002', 'country' => 'FR', 'phone' => '0600000000', 'email' => 'test@example.com'];
    $o->set_address($addr, 'billing');
    unset($addr['email']);
    $o->set_address($addr, 'shipping');
    $o->calculate_totals(false);
    $o->set_status($status);
    $o->save();
    return $o->get_id();
};
$pdf = function ($who) { return "%PDF-1.4\n% CBDOO test label $who\n%%EOF\n"; };

$id = [
    'col'      => $make('lpc_sign', 0),
    'chrono'   => $make('chrono18', 275),
    'gls'      => $make('gls_chezvousplus', 0),
    'on_hold'  => $make('lpc_sign', 0, 'on-hold'),
    'none'     => $make('flat_rate', 0),
    'col_bk'   => $make('lpc_sign', 0),
    'chr_bk'   => $make('chrono18', 275, 'completed'),
    'gls_bk'   => $make('gls_chezvousplus', 0),
    'gls_hand' => $make('gls_relais', 0),
    'locked'   => $make('lpc_relay', 0),
];
echo 'orders ' . json_encode($id) . "\n";

// Labels already made, one per carrier, stored where each plugin keeps them.
$o = wc_get_order($id['col_bk']);
$o->update_meta_data('lpc_outward_parcel_number', 'TESTCOL0001FR');
$o->save();
$wpdb->insert($wpdb->prefix . 'lpc_outward_label', ['order_id' => $id['col_bk'], 'label' => $pdf('colissimo'),
    'label_format' => 'PDF', 'tracking_number' => 'TESTCOL0001FR', 'label_created_at' => current_time('mysql')]);

$o = wc_get_order($id['chr_bk']);
$o->update_meta_data('_shipment_datas', [['_reservation_number' => 'TESTRES0001',
    '_parcels' => [['_skybill_number' => 'XT000000001FR']]]]);
$o->save();
$chrono_dir = WP_CONTENT_DIR . '/uploads/chronopost/';   // chrono_get_media_path(), admin-only
wp_mkdir_p($chrono_dir);
file_put_contents($chrono_dir . 'TESTRES0001.pdf', $pdf('chronopost'));

foreach (['gls_bk' => 'TESTGLS0001', 'gls_hand' => 'TESTGLS0002'] as $k => $num) {
    $wpdb->insert($wpdb->prefix . 'woocommerce_gls_label', ['order_id' => $id[$k], 'shipping_number' => $num,
        'weight' => 0.1, 'gls_product' => 'test', 'delivery_date' => current_time('mysql'), 'reference1' => '',
        'reference2' => '', 'date_add' => current_time('mysql')]);
}

// 0. Light: this CLI request is not its own, so WordPress read the loader and nothing else.
$dir = WP_PLUGIN_DIR . '/cbdoo-etiquettes-transporteur';
$read = array_map('realpath', get_included_files());
$ok(in_array(realpath("$dir/cbdoo-etiquettes-transporteur.php"), $read, true), 'plugin loaded by WordPress');
$ok(!in_array(realpath("$dir/etiquettes.php"), $read, true) && !has_action('admin_post_nopriv_cbdoo_label')
    && !has_action('admin_post_cbdoo_label'), 'any other request: the label code is not even read, no hook');
require_once "$dir/etiquettes.php";   // from here on, for cbdoo_label_gls_file() only
$gls_file = cbdoo_label_gls_file($id['gls_bk']);   // the GLS label kept as a file, never in the order's meta
wp_mkdir_p(dirname($gls_file));
file_put_contents($gls_file, $pdf('gls'));

// 1. The door.
$r = $call(['do' => 'status', 'order' => $id['col']], '');
$ok($r['code'] === 403, "no token -> 403 (got {$r['code']})");
$r = $call(['do' => 'status', 'order' => $id['col']], str_repeat('x', 40));
$ok($r['code'] === 403, "wrong token -> 403 (got {$r['code']})");
$r = $call([], CBDOO_LABEL_TOKEN, 'GET');   // the loader only wakes for a POST: WordPress's own 400
$ok($r['code'] === 400, "GET -> 400, plugin never woken (got {$r['code']})");
$r = $call(['do' => 'make']);
$ok($r['code'] === 400, "no order -> 400 (got {$r['code']})");
$r = $call(['do' => 'nope', 'order' => $id['col']]);
$ok($r['code'] === 400, "unknown do -> 400 (got {$r['code']})");
$r = $call(['do' => 'make', 'order' => $id['col'] . ',' . $id['gls']]);
$ok($r['code'] === 400, "make on two orders -> 400 (got {$r['code']})");
$r = $call(['do' => 'pdf', 'order' => 999999999]);
$ok($r['code'] === 404 && ($r['json']['error'] ?? '') === 'no_order', "unknown order -> 404 no_order (got {$r['code']})");
$r = $call(['do' => 'make', 'order' => $id['none']]);
$ok($r['code'] === 422, "no carrier -> 422 (got {$r['code']})");

// 2. Status: several orders, changes nothing.
$r = $call(['do' => 'status', 'order' => implode(',', [$id['col'], $id['chrono'], $id['gls'], $id['col_bk'], $id['chr_bk'], $id['gls_bk']])]);
$s = array_column((array) $r['json'], null, 'id');
$ok($r['code'] === 200 && count($s) === 6, "status on 6 orders -> 200 (got {$r['code']})");
$ok(($s[$id['col']]['carrier'] ?? '') === 'colissimo' && ($s[$id['chrono']]['carrier'] ?? '') === 'chronopost'
    && ($s[$id['gls']]['carrier'] ?? '') === 'gls', 'status names the carriers');
$ok(empty($s[$id['col']]['booked']) && empty($s[$id['chrono']]['booked']) && empty($s[$id['gls']]['booked']),
    'status: fresh orders not booked');
$ok(!empty($s[$id['col_bk']]['booked']) && ($s[$id['col_bk']]['tracking'] ?? '') === 'TESTCOL0001FR', 'status: Colissimo booked + tracking');
$ok(!empty($s[$id['chr_bk']]['booked']) && ($s[$id['chr_bk']]['tracking'] ?? '') === 'XT000000001FR', 'status: Chronopost booked + tracking');
$ok(!empty($s[$id['gls_bk']]['booked']) && ($s[$id['gls_bk']]['tracking'] ?? '') === 'TESTGLS0001', 'status: GLS booked + tracking');

// 3. pdf never books.
$r = $call(['do' => 'pdf', 'order' => $id['col']]);
$ok($r['code'] === 404 && ($r['json']['error'] ?? '') === 'not_booked', "pdf on an unbooked order -> 404 not_booked (got {$r['code']})");

// 4. Refusals before any booking.
$r = $call(['do' => 'make', 'order' => $id['on_hold']]);
$ok($r['code'] === 409 && ($r['json']['error'] ?? '') === 'not_en_cours', "make on an on-hold order -> 409 not_en_cours (got {$r['code']})");

// 5. Booking with the carrier unreachable: a clean 502 with the reason, nothing half-done, lock released.
foreach (['col' => 'colissimo', 'chrono' => 'chronopost', 'gls' => 'gls'] as $k => $carrier) {
    $r = $call(['do' => 'make', 'order' => $id[$k]]);
    // "n'est pas active" is also a 502: it would mean our code never reached the carrier plugin's.
    $ok($r['code'] === 502 && ($r['json']['error'] ?? '') === $carrier
        && strpos((string) ($r['json']['message'] ?? ''), "n'est pas active") === false,
        "make $carrier, carrier unreachable -> 502 from the plugin's own code (got {$r['code']}: " . substr((string) ($r['json']['message'] ?? $r['body']), 0, 120) . ')');
    $o = $fresh($id[$k]);
    $ok($o->get_status() === 'processing', "$carrier: order still En cours (got {$o->get_status()})");
    $ok(!$lock_left($id[$k]), "$carrier: lock released");
}
$o = $fresh($id['chrono']);
$ok($o->get_meta('_parcels_dimensions') !== '', 'chronopost: 0.1 kg written before booking');
$r = $call(['do' => 'status', 'order' => $id['col'] . ',' . $id['chrono'] . ',' . $id['gls']]);
$ok(!array_filter(array_column((array) $r['json'], 'booked')), 'after the failures: still nothing booked');

// 6. Already booked: the stored label comes back, X-Cbdoo-New 0, no booking (a booking would 502 here).
foreach (['col_bk' => ['colissimo', 'TESTCOL0001FR'], 'chr_bk' => ['chronopost', 'XT000000001FR'], 'gls_bk' => ['gls', 'TESTGLS0001']] as $k => [$carrier, $track]) {
    foreach (['make', 'make', 'pdf'] as $do) {
        $r = $call(['do' => $do, 'order' => $id[$k]]);
        $ok($r['code'] === 200 && $r['body'] === $pdf($carrier) && ($r['h']['content-type'] ?? '') === 'application/pdf'
            && ($r['h']['x-cbdoo-carrier'] ?? '') === $carrier && ($r['h']['x-cbdoo-tracking'] ?? '') === $track
            && ($r['h']['x-cbdoo-new'] ?? '') === '0',
            "$do $carrier already booked -> 200, same PDF, New 0 (got {$r['code']} " . substr($r['body'], 0, 80) . ')');
    }
}
$ok($wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$wpdb->prefix}lpc_outward_label WHERE order_id = %d", $id['col_bk'])) === '1',
    'colissimo: still one label row');
$ok($wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM {$wpdb->prefix}woocommerce_gls_label WHERE order_id = %d", $id['gls_bk'])) === '1',
    'gls: still one label row');
$ok(count((array) $fresh($id['chr_bk'])->get_meta('_shipment_datas')) === 1, 'chronopost: still one shipment');

// 7. GLS booked by hand: its label was never kept, so say where to reprint, never book again.
$r = $call(['do' => 'make', 'order' => $id['gls_hand']]);
$ok($r['code'] === 409 && ($r['json']['error'] ?? '') === 'no_stored_label', "gls booked by hand -> 409 no_stored_label (got {$r['code']})");

// 8. The lock: a live one refuses, a dead one (older than 5 min) is taken over and released.
add_option('cbdoo_label_lock_' . $id['locked'], time(), '', false);
$r = $call(['do' => 'make', 'order' => $id['locked']]);
$ok($r['code'] === 409 && ($r['json']['error'] ?? '') === 'busy', "live lock -> 409 busy (got {$r['code']})");
$ok($lock_left($id['locked']), 'live lock left alone');
$wpdb->update($wpdb->options, ['option_value' => time() - 400], ['option_name' => 'cbdoo_label_lock_' . $id['locked']]);
$r = $call(['do' => 'make', 'order' => $id['locked']]);
$ok($r['code'] === 502, "dead lock taken over -> goes on to the carrier, 502 here (got {$r['code']})");
$ok(!$lock_left($id['locked']), 'dead lock released');

echo $fails ? "\n$fails FAILED\n" : "\nALL PASS\n";
exit($fails ? 1 : 0);
