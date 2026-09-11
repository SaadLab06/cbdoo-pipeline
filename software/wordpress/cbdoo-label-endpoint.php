<?php
/**
 * CBDOO: expose the carrier label WordPress already has, so the packing bench can
 * print it.
 *
 * WHY THIS EXISTS
 * The shop already books every parcel. Colissimo (the La Poste "lpc" plugin) and
 * Chronopost both call their carrier at checkout and store the result: 13 of 14
 * completed orders sampled on 2026-09-11 already carried a parcel number issued by
 * the carrier (CB585212228FR, 763088781744320547466, and so on).
 *
 * What is missing is only a way to READ that label from outside WordPress. The
 * WooCommerce REST API does not expose it, so the bench cannot print it.
 *
 * THIS MUST NEVER CREATE A SHIPMENT. The parcel is already booked and already billed.
 * Asking a carrier for a label again would book a second one: two tracking numbers,
 * two shipments charged, for one order. Everything below only reads.
 *
 * INSTALL
 *   Code Snippets plugin (already installed on cbdoo.fr) > Add New > paste > activate,
 *   "Run snippet everywhere". Then set a long random CBDOO_LABEL_TOKEN in wp-config.php:
 *
 *       define('CBDOO_LABEL_TOKEN', 'paste-a-long-random-string-here');
 *
 *   and give the same string to the packing PC as CBDOO_LABEL_TOKEN.
 *
 * CHECK IT
 *   https://cbdoo.fr/wp-json/cbdoo/v1/label?order=453451&token=THE_TOKEN
 *   A label comes back, or a JSON error saying which order and why.
 *
 * IF NOTHING COMES BACK, ADD &probe=1
 *   https://cbdoo.fr/wp-json/cbdoo/v1/label?order=453451&token=THE_TOKEN&probe=1
 *   That returns JSON describing WHERE it looked and what it found: which tables
 *   exist, which meta keys the order carries, how big the stored label is and whether
 *   it is ZPL or PDF. It returns no label bytes and changes nothing.
 *
 *   This exists because the places these plugins keep a label are read off their
 *   source, not off this installation. If a guess below is wrong, the probe says so in
 *   one request instead of costing another round trip through whoever has WP admin.
 *
 * >>> SET THE PLUGIN'S LABEL FORMAT TO ZPL <<<
 * Colissimo's plugin can emit PDF or ZPL. ZPL prints on the Zebra as-is. A PDF has to
 * be rasterised into a picture of a barcode, which scans badly at the depot, and that
 * is the kind of fault nobody notices until parcels start coming back.
 */

add_action('rest_api_init', function () {
    register_rest_route('cbdoo/v1', '/label', [
        'methods'             => 'GET',
        'callback'            => 'cbdoo_get_existing_label',
        // The token below is the check. Returning true here only means "no WordPress
        // login required", which is the point: the bench PC is not a logged-in user.
        'permission_callback' => '__return_true',
    ]);
});

function cbdoo_get_existing_label(WP_REST_Request $req) {
    $token = defined('CBDOO_LABEL_TOKEN') ? CBDOO_LABEL_TOKEN : '';
    if (!$token || !hash_equals($token, (string) $req->get_param('token'))) {
        return new WP_Error('forbidden', 'Bad or missing token', ['status' => 403]);
    }

    $probe    = (bool) $req->get_param('probe');
    $order_no = preg_replace('/[^A-Za-z0-9_-]/', '', (string) $req->get_param('order'));
    if ($order_no === '') {
        return new WP_Error('bad_order', 'No order given', ['status' => 400]);
    }

    $order = wc_get_order($order_no);
    if (!$order) {
        return new WP_Error('no_order', "Unknown order $order_no", ['status' => 404]);
    }

    if ($probe) {
        return rest_ensure_response(cbdoo_probe($order));
    }

    $label = cbdoo_find_label_bytes($order);
    if ($label === null) {
        // Explicit, and NOT an attempt to make one. If no label exists the parcel was
        // never booked, and that is a question for whoever handles shipping, not
        // something to paper over by booking it twice from here.
        return new WP_Error(
            'no_label',
            "No label stored for order $order_no. It has not been booked with a carrier.",
            ['status' => 404]
        );
    }

    // Raw bytes, no JSON wrapper: the bench spools these straight at the printer.
    header('Content-Type: ' . $label['type']);
    header('Content-Length: ' . strlen($label['bytes']));
    echo $label['bytes'];
    exit;
}

/**
 * Look for a label the shipping plugins have already stored.
 *
 * Each plugin keeps it somewhere different, so this tries the known places and gives
 * up honestly rather than inventing anything. Add a branch here if a carrier is added.
 */
function cbdoo_find_label_bytes(WC_Order $order) {
    $id = $order->get_id();

    // --- Colissimo (La Poste "lpc" plugin) -------------------------------------
    // It keeps outward labels in its own table, keyed by order.
    global $wpdb;
    $table = $wpdb->prefix . 'lpc_outward_labels';
    if ($wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $table)) === $table) {
        $row = $wpdb->get_row($wpdb->prepare(
            "SELECT label, label_format FROM $table WHERE order_id = %d ORDER BY id DESC LIMIT 1",
            $id
        ));
        if ($row && $row->label) {
            $fmt = strtolower((string) $row->label_format);
            return [
                'bytes' => $row->label,
                'type'  => ($fmt === 'pdf') ? 'application/pdf' : 'text/plain',
            ];
        }
    }

    // --- Chronopost -------------------------------------------------------------
    // Its plugin stores shipment data on the order; the label is usually a file.
    $shipments = $order->get_meta('_shipment_datas');
    if (is_array($shipments)) {
        foreach ($shipments as $s) {
            foreach (['_label_path', '_label_file', '_pdf_path'] as $k) {
                if (!empty($s[$k]) && file_exists($s[$k])) {
                    $bytes = file_get_contents($s[$k]);
                    $isPdf = substr($bytes, 0, 5) === '%PDF-';
                    return ['bytes' => $bytes,
                            'type'  => $isPdf ? 'application/pdf' : 'text/plain'];
                }
            }
        }
    }

    // --- anything stored plainly on the order ----------------------------------
    foreach (['_cbdoo_label_zpl', '_label_zpl', '_wc_shipping_label'] as $k) {
        $v = $order->get_meta($k);
        if (!empty($v)) {
            return ['bytes' => $v, 'type' => 'text/plain'];
        }
    }

    return null;
}

/**
 * Say where a label would have been found, without returning one.
 *
 * Read-only and deliberately chatty: the point is to answer "is the guess in
 * cbdoo_find_label_bytes() right on THIS installation" in a single request.
 */
function cbdoo_probe(WC_Order $order) {
    global $wpdb;
    $id  = $order->get_id();
    $out = [
        'order_id'   => $id,
        'status'     => $order->get_status(),
        'shipping'   => $order->get_shipping_method(),
        'tables'     => [],
        'meta_keys'  => [],
        'found'      => false,
    ];

    // Which of the shipping plugins' tables actually exist here.
    foreach ([$wpdb->prefix . 'lpc_outward_labels',
              $wpdb->prefix . 'lpc_inward_labels'] as $t) {
        $exists = ($wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $t)) === $t);
        $out['tables'][$t] = $exists ? 'exists' : 'missing';
        if (!$exists) {
            continue;
        }
        $out['tables'][$t . ' :columns'] = $wpdb->get_col("DESC $t", 0);
        $row = $wpdb->get_row($wpdb->prepare(
            "SELECT * FROM $t WHERE order_id = %d ORDER BY id DESC LIMIT 1", $id
        ), ARRAY_A);
        if ($row) {
            foreach ($row as $k => $v) {
                // Never echo the label itself: describe it.
                $out['tables'][$t . " :row.$k"] = is_string($v) && strlen($v) > 60
                    ? strlen($v) . ' bytes, starts ' . substr($v, 0, 12)
                    : $v;
            }
        } else {
            $out['tables'][$t . ' :row'] = "no row for order $id";
        }
    }

    // Every meta key on the order, so a label kept somewhere unexpected still shows up.
    foreach ($order->get_meta_data() as $m) {
        $d = $m->get_data();
        $v = $d['value'];
        $out['meta_keys'][$d['key']] = is_scalar($v)
            ? (strlen((string) $v) > 60 ? strlen((string) $v) . ' bytes' : $v)
            : gettype($v);
    }

    $label = cbdoo_find_label_bytes($order);
    if ($label !== null) {
        $out['found']  = true;
        $out['bytes']  = strlen($label['bytes']);
        $out['type']   = $label['type'];
        // The one thing the bench needs to know before it prints anything.
        $out['format'] = (substr($label['bytes'], 0, 5) === '%PDF-') ? 'PDF (set the '
            . 'plugin to ZPL)' : (strpos(substr($label['bytes'], 0, 400), '^XA') !== false
            ? 'ZPL (ready to print)' : 'unrecognised');
    }
    return $out;
}
