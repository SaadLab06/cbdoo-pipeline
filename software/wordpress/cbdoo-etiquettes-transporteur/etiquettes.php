<?php
/*
 * CBDOO: make each order's carrier label ONCE through the shop's own shipping plugin, and hand
 * the PDF to the station, which prints it on "ZDesigner EXPÉDITION". Read only for the station's
 * own call (see cbdoo-etiquettes-transporteur.php): the shop's pages never load this file.
 *
 * WHY THROUGH THE PLUGINS
 * The team makes these labels by hand in wp-admin (Chronopost > Expédition, WooCommerce >
 * Colissimo, WooCommerce > GLS Étiquettes). This runs the very code those screens run, so the
 * tracking number, the customer's tracking email and the "Terminée" status land exactly where
 * they land today. Nothing here talks to a carrier itself.
 *
 * NEVER TWICE
 * None of the three plugins checks whether an order already has a label: a second click books
 * and bills a second parcel (54 GLS orders were booked 2 or 3 times between March and June
 * 2026). So this checks first, holds a lock while it books, re-checks under the lock, and only
 * books an order that is "En cours" with no label yet. Asking again returns the same label.
 *
 * INSTALL
 *   python software/make_plugin_zip.py  bakes the station's token (label_button/private/woo.json,
 *   made there the first time) into label_button/private/cbdoo-etiquettes-transporteur.zip.
 *   wp-admin > Extensions > Ajouter > Téléverser > that zip > Activer. Nothing else: no settings
 *   page, no table, no wp-config line. Without that token it answers 403 to everything.
 *
 * CALLS: POST https://cbdoo.fr/wp-admin/admin-post.php with header X-Cbdoo-Token
 *   action=cbdoo_label&do=status&order=453640,453641   JSON per order, changes nothing
 *   action=cbdoo_label&do=pdf&order=453640             the label already made, never books
 *   action=cbdoo_label&do=make&order=453640            books once if needed, then the label
 * A label comes back as raw PDF with X-Cbdoo-Carrier, X-Cbdoo-Tracking and X-Cbdoo-New (1 when
 * this very call booked it). Anything else is JSON {error, message} with an HTTP error code; the
 * messages are French because the station shows them to the team as they are.
 *
 * admin-post.php and not the REST API: Chronopost only books from an admin request (is_admin()),
 * and its shipment class only exists after admin_init, which admin-post.php runs first. The
 * shop's cbdoo-plugin-manager never filters an admin request, so the three plugins are all loaded.
 */

defined('ABSPATH') || exit;

add_action('admin_post_nopriv_cbdoo_label', 'cbdoo_label_route');
add_action('admin_post_cbdoo_label', 'cbdoo_label_route');

/* An Error, not an Exception: GLS calls wp_die() INSIDE its own try { } catch (Exception $e)
 * (class-gls-admin-order-label.php, generate_label), which would swallow an Exception after
 * the parcel is booked and throw the label away. Nothing in its way catches an Error. */
class CbdooLabelDie extends Error {}

function cbdoo_label_route() {
    try {
        $token = '__CBDOO_TOKEN__';   // replaced by make_plugin_zip.py; as it stands, 15 characters: refused
        $sent  = isset($_SERVER['HTTP_X_CBDOO_TOKEN']) ? (string) $_SERVER['HTTP_X_CBDOO_TOKEN'] : '';
        if (strlen($token) < 20 || !hash_equals($token, $sent)) {
            cbdoo_label_json(403, 'forbidden', 'Clé du poste absente ou fausse.');
        }
        if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
            cbdoo_label_json(405, 'post_only', 'POST seulement : un aperçu de lien ne doit jamais réserver un colis.');
        }

        $do  = sanitize_key($_POST['do'] ?? '');
        $ids = array_values(array_filter(array_map('absint', explode(',', (string) ($_POST['order'] ?? '')))));
        if (!$ids) {
            cbdoo_label_json(400, 'no_order', 'Aucune commande donnée.');
        }
        if ($do === 'status') {
            cbdoo_label_send_json(200, array_map('cbdoo_label_status', $ids));
        }
        if (!in_array($do, ['pdf', 'make'], true) || count($ids) !== 1) {
            cbdoo_label_json(400, 'bad_request', 'do=status (plusieurs commandes), do=pdf ou do=make (une commande).');
        }

        $order = wc_get_order($ids[0]);
        if (!$order) {
            cbdoo_label_json(404, 'no_order', "Commande {$ids[0]} inconnue de la boutique.");
        }
        $carrier = cbdoo_label_carrier($order);
        if ($carrier === '') {
            cbdoo_label_json(422, 'no_carrier', "La commande {$ids[0]} ne part ni en Chronopost, ni en Colissimo, ni en GLS.");
        }

        $new = false;
        if ($do === 'make' && !cbdoo_label_booked($order, $carrier)) {
            $new   = cbdoo_label_make($order, $carrier);
            $order = wc_get_order($order->get_id());
        }

        $bytes = cbdoo_label_bytes($order, $carrier);
        if ($bytes === null) {
            if (cbdoo_label_booked($order, $carrier)) {
                cbdoo_label_json(409, 'no_stored_label', cbdoo_label_not_kept($order, $carrier));
            }
            cbdoo_label_json(404, 'not_booked', "La commande {$ids[0]} n'a pas encore d'étiquette $carrier.");
        }

        status_header(200);
        nocache_headers();
        header('Content-Type: ' . (strncmp($bytes, '%PDF-', 5) === 0 ? 'application/pdf' : 'text/plain; charset=utf-8'));
        header('X-Cbdoo-Carrier: ' . $carrier);
        header('X-Cbdoo-Tracking: ' . cbdoo_label_tracking($order, $carrier));
        header('X-Cbdoo-New: ' . ($new ? '1' : '0'));
        header('Content-Length: ' . strlen($bytes));
        echo $bytes;
        exit;
    } catch (Throwable $e) {
        cbdoo_label_json(500, 'crash', get_class($e) . ': ' . $e->getMessage());
    }
}

/** Booked, but no label to hand back: where to get it WITHOUT booking a second parcel. */
function cbdoo_label_not_kept(WC_Order $order, $carrier) {
    $what = "Commande {$order->get_id()} déjà réservée chez $carrier (suivi " . cbdoo_label_tracking($order, $carrier)
        . ') mais son étiquette n\'a pas pu être relue : ';
    if ($carrier === 'gls') {   // that screen can only book: its "reprint" is a second paid parcel
        return $what . 'NE PAS la recréer dans WordPress (un 2e colis serait payé), la reprendre sur le site GLS.';
    }
    $screen = $carrier === 'colissimo' ? 'WooCommerce > Colissimo, « Imprimer l\'étiquette aller »' : 'Chronopost > Expédition';
    return $what . "la réimprimer depuis $screen, sans la regénérer.";
}

function cbdoo_label_carrier(WC_Order $order) {
    foreach ($order->get_shipping_methods() as $item) {
        $method = $item->get_method_id();
        if (strpos($method, 'chrono') === 0) {
            return 'chronopost';
        }
        if (strpos($method, 'lpc_') === 0) {
            return 'colissimo';
        }
        if (strpos($method, 'gls_') === 0) {
            return 'gls';
        }
    }
    return '';
}

/** Where each plugin leaves its trace once an order is booked. */
function cbdoo_label_booked(WC_Order $order, $carrier) {
    global $wpdb;
    switch ($carrier) {
        case 'colissimo':
            return (string) $order->get_meta('lpc_outward_parcel_number') !== '';
        case 'chronopost':
            return !empty($order->get_meta('_shipment_datas'));
        case 'gls':
            return (bool) $wpdb->get_var($wpdb->prepare(
                "SELECT COUNT(*) FROM {$wpdb->prefix}woocommerce_gls_label WHERE order_id = %d", $order->get_id()));
    }
    return false;
}

function cbdoo_label_tracking(WC_Order $order, $carrier) {
    global $wpdb;
    switch ($carrier) {
        case 'colissimo':
            return (string) $order->get_meta('lpc_outward_parcel_number');
        case 'chronopost':
            $last = cbdoo_label_last_chrono($order);
            return (string) ($last['_parcels'][0]['_skybill_number'] ?? ($last['_reservation_number'] ?? ''));
        case 'gls':
            return (string) $wpdb->get_var($wpdb->prepare(
                "SELECT shipping_number FROM {$wpdb->prefix}woocommerce_gls_label WHERE order_id = %d ORDER BY id DESC LIMIT 1",
                $order->get_id()));
    }
    return '';
}

/** The newest Chronopost shipment: an order booked twice by hand keeps both, the last one wins. */
function cbdoo_label_last_chrono(WC_Order $order) {
    $datas = $order->get_meta('_shipment_datas');
    return is_array($datas) && $datas ? end($datas) : [];
}

function cbdoo_label_status($id) {
    $order = wc_get_order($id);
    if (!$order) {
        return ['id' => $id, 'error' => 'no_order'];
    }
    $carrier = cbdoo_label_carrier($order);
    $created = $order->get_date_created();
    return [
        'id'       => $order->get_id(),
        'number'   => $order->get_order_number(),
        'status'   => $order->get_status(),
        'carrier'  => $carrier,
        'created'  => $created ? $created->date('c') : '',
        'booked'   => $carrier !== '' && cbdoo_label_booked($order, $carrier),
        'tracking' => $carrier !== '' ? cbdoo_label_tracking($order, $carrier) : '',
    ];
}

/** Book one order, once. Returns true when this call booked it; exits with an error otherwise. */
function cbdoo_label_make(WC_Order $order, $carrier) {
    global $wpdb;
    if (!$order->has_status('processing')) {
        cbdoo_label_json(409, 'not_en_cours', "La commande {$order->get_id()} est « " . wc_get_order_status_name($order->get_status())
            . ' » : seules les commandes « En cours » sont réservées.');
    }

    // The lock is one row that only one request can insert (option_name is UNIQUE). add_option()
    // reads, then upserts: two requests at once would both think they hold it.
    $lock = 'cbdoo_label_lock_' . $order->get_id();
    $now  = time();
    if (!$wpdb->query($wpdb->prepare("INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'off')", $lock, $now))
        // a request that died holding it, 5 minutes ago: taken over by exactly one request
        && !$wpdb->query($wpdb->prepare("UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s AND CAST(option_value AS UNSIGNED) < %d",
            $now, $lock, $now - 300))) {
        cbdoo_label_json(409, 'busy', "La commande {$order->get_id()} est déjà en cours de réservation par une autre demande.");
    }
    try {
        // Under the lock, from the database: a request that just finished must not be booked again.
        $order = wc_get_order($order->get_id());
        if (cbdoo_label_booked($order, $carrier)) {
            return false;
        }
        $error = call_user_func('cbdoo_label_make_' . $carrier, $order);
    } catch (Throwable $e) {
        $error = get_class($e) . ': ' . $e->getMessage();
    } finally {
        $wpdb->delete($wpdb->options, ['option_name' => $lock]);
    }
    if ($error !== '') {
        cbdoo_label_json(502, $carrier, $error);
    }
    return true;
}

/** WooCommerce > Colissimo, bulk "Generate outward labels": the same call, one order. */
function cbdoo_label_make_colissimo(WC_Order $order) {
    if (!class_exists('LpcRegister')) {
        return "L'extension Colissimo n'est pas active.";
    }
    if (LpcRegister::get('labelGenerationOutward')->generate($order, ['items' => $order->get_items()], true)) {
        return '';
    }
    $failed = get_option('lpc_orders_outward_parcel_failed', []);
    return (string) ($failed[$order->get_order_number()]['message'] ?? "Colissimo a refusé l'étiquette.");
}

/** Chronopost > Expédition, "Générer l'étiquette" with 0.1 kg, as the team does it. */
function cbdoo_label_make_chronopost(WC_Order $order) {
    if (!class_exists('Chronopost_Webservice')) {
        return "L'extension Chronopost n'est pas active.";
    }
    $item   = current($order->get_shipping_methods());
    $method = $item->get_method_id();

    // The weight typed on the screen. The other sizes are the plugin's own defaults.
    $order->update_meta_data('_parcels_dimensions', wp_json_encode(
        ['1' => ['weight' => '0.1', 'length' => '1', 'height' => '1', 'width' => '1']]));

    // Saturday: what the team's NON then OUI does. In the plugin's Saturday window the screen
    // shows "Oui", but the plugin only reads a value somebody saved, so without the toggle it
    // would not ask for Saturday delivery. Outside the window nobody touches it: neither do we.
    if ($order->get_meta('_ship_on_saturday') === ''
        && $order->get_meta('_ship_on_saturday_user_defined') !== 'yes'
        && chrono_get_method_settings($method, $item->get_instance_id(), 'deliver_on_saturday') === 'yes'
        && !chrono_is_shipping_methods_without_saturday($method)
        && chrono_is_sending_day()) {
        $order->update_meta_data('_ship_on_saturday', 'yes');
    }
    $order->save();

    $ws    = new Chronopost_Webservice();
    $datas = $ws->saveAndCreateShipmentLabel($order);
    if (!$datas || isset($datas['error'])) {
        $why = trim(wp_strip_all_tags((string) $ws->admin_notice));
        return $why !== '' ? $why : "Chronopost a refusé l'étiquette.";
    }

    // The shop's Chronopost button then marks the order Terminée (a local patch in the plugin).
    $order = wc_get_order($order->get_id());
    if (!$order->has_status('completed')) {
        $order->update_status('completed', 'Chronopost label printed');
    }
    return '';
}

/** WooCommerce > GLS Étiquettes, one order, with what that screen posts for it. */
function cbdoo_label_make_gls(WC_Order $order) {
    // The plugin's own $gls_admin_order_label is a local of its init method, never a global: make
    // one. Its constructor only reads settings on the GLS page; generate_label() loads its own.
    if (!class_exists('WC_Gls_Admin_Order_Label')) {
        return "L'extension GLS n'est pas active.";
    }
    $gls_admin_order_label = new WC_Gls_Admin_Order_Label();
    $item = current($order->get_shipping_methods());
    $post = [   // views/templates/admin/order-label-step3.php
        'order'                 => (string) $order->get_id(),
        'local_print'           => '0',
        'weight'                => ['0.1'],
        'gls_service'           => $item->get_method_id(),
        'delivery_date'         => date('Y-m-d'),
        'mobile'                => '',   // the plugin then takes the relay mobile or the billing phone
        'reference1'            => (string) $order->get_id(),
        'reference2'            => '',
        'gls_label_single_type' => '',
        '_wpnonce'              => wp_create_nonce('gls-admin-ajax-request'),
    ];

    // The plugin answers with wp_die(json): keep the answer, then leave its code by an Error. The
    // answer is kept BEFORE the throw, so even a catch we did not foresee cannot lose the label.
    $raw      = '';
    $handler  = function () use (&$raw) {
        return function ($message) use (&$raw) {
            $raw = is_scalar($message) ? (string) $message : '';
            throw new CbdooLabelDie('gls answered');
        };
    };
    $handlers = ['wp_die_handler', 'wp_die_ajax_handler', 'wp_die_json_handler', 'wp_die_xml_handler'];
    $saved    = [$_POST, $_REQUEST];
    $_POST    = $post;
    $_REQUEST = $post;
    foreach ($handlers as $h) {
        add_filter($h, $handler, 999);
    }
    try {
        $gls_admin_order_label->generate_label();
    } catch (CbdooLabelDie $e) {
        // $raw holds the answer
    } finally {
        foreach ($handlers as $h) {
            remove_filter($h, $handler, 999);
        }
        [$_POST, $_REQUEST] = $saved;
    }

    $res = json_decode($raw);
    $pdf = is_object($res) && empty($res->hasError) ? (string) base64_decode((string) ($res->data->labels[0] ?? '')) : '';
    if (!is_object($res) || !empty($res->hasError) || strncmp($pdf, '%PDF-', 5) !== 0) {
        if (cbdoo_label_booked(wc_get_order($order->get_id()), 'gls')) {   // paid: never "try again"
            return 'GLS a réservé le colis mais n\'a pas rendu son étiquette. ' . cbdoo_label_not_kept($order, 'gls');
        }
        $why = is_object($res) ? trim(wp_strip_all_tags((string) $res->errors)) : '';
        return $why !== '' ? $why : (is_object($res) ? "GLS a refusé l'étiquette." : "GLS n'a rien répondu (journal dans le dossier de l'extension GLS).");
    }
    // GLS never keeps the label: keep it, so a reprint never books a second parcel.
    $file = cbdoo_label_gls_file($order->get_id());
    wp_mkdir_p(dirname($file));
    if (!is_file(dirname($file) . '/index.php')) {
        file_put_contents(dirname($file) . '/index.php', "<?php\n// Silence is golden.\n");
    }
    foreach (glob(dirname($file) . '/gls-*.pdf') ?: [] as $old) {   // nobody reprints a 4-month-old parcel
        if (filemtime($old) < time() - 120 * DAY_IN_SECONDS) {
            @unlink($old);
        }
    }
    if (file_put_contents($file, $pdf) === false) {
        return 'GLS a réservé le colis mais son étiquette n\'a pas pu être enregistrée (dossier uploads). '
            . cbdoo_label_not_kept($order, 'gls');
    }
    return '';
}

/** A file, not order meta: WooCommerce loads every meta with the order (admin list, REST API,
 * My Account), so ~60 KB of PDF there would slow all of those. An unguessable name in uploads,
 * as Chronopost keeps its own PDFs in uploads/chronopost/: the label carries an address. */
function cbdoo_label_gls_file($order_id) {
    return wp_upload_dir(null, false)['basedir'] . '/cbdoo-etiquettes/gls-' . (int) $order_id . '-'
        . wp_hash('cbdoo-gls-' . (int) $order_id) . '.pdf';
}

/** The label bytes, only ever read: never books. */
function cbdoo_label_bytes(WC_Order $order, $carrier) {
    switch ($carrier) {
        case 'colissimo':
            $tracking = (string) $order->get_meta('lpc_outward_parcel_number');
            if ($tracking === '' || !class_exists('LpcRegister')) {
                return null;
            }
            $label = LpcRegister::get('outwardLabelDb')->getLabelFor($tracking);
            return !empty($label['label']) ? $label['label'] : null;
        case 'chronopost':
            $last = cbdoo_label_last_chrono($order);
            $ref  = (string) ($last['_reservation_number'] ?? ($last['_parcels'][0]['_skybill_number'] ?? ''));
            if ($ref === '' || !class_exists('Chronopost_Shipment')) {
                return null;
            }
            // The plugin's own reprint: its cached PDF, or the existing reservation read back.
            try {
                $file = (new Chronopost_Shipment())->getShipmentLabel($ref);
            } catch (Throwable $e) {
                return null;   // Chronopost unreachable: "reprint it by hand", never a new booking
            }
            return is_file($file) ? file_get_contents($file) : null;
        case 'gls':
            $file = cbdoo_label_gls_file($order->get_id());
            return is_file($file) ? file_get_contents($file) : null;
    }
    return null;
}

function cbdoo_label_json($code, $error, $message) {
    cbdoo_label_send_json($code, ['error' => $error, 'message' => $message]);
}

function cbdoo_label_send_json($code, $data) {
    status_header($code);
    nocache_headers();
    header('Content-Type: application/json; charset=utf-8');
    echo wp_json_encode($data);
    exit;
}
