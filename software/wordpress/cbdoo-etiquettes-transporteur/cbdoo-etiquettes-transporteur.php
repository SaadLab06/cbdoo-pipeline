<?php
/**
 * Plugin Name: CBDOO Étiquettes transporteur
 * Description: Le poste d'expédition crée chaque étiquette Chronopost, Colissimo ou GLS une seule fois, par les extensions de la boutique, puis l'imprime. Ne fait rien sans la clé du poste.
 * Version: 1.0.0
 * Requires PHP: 8.0
 * Author: CBDOO
 * Update URI: false
 */

// On every request but the station's own call, this file is all PHP reads and it stops here:
// no hook, no query, no option, no other file. The label code (etiquettes.php) is only read
// for a POST to admin-post.php with action=cbdoo_label. What it does: see etiquettes.php.
defined('ABSPATH') || exit;
if (($_POST['action'] ?? '') === 'cbdoo_label') {
    require __DIR__ . '/etiquettes.php';
}
