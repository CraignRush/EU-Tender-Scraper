<?php
/**
 * EU-Vergabe-Scraper
 * Durchsucht die TED-API nach öffentlichen Ausschreibungen
 */

// ============================================================
// KONFIGURATION - Hier können Sie die Suchparameter anpassen
// ============================================================

$config = [
    // CPV-Codes (Leistungsarten) - Kommagetrennte Liste
    // 71322200 = Planung von Rohrleitungen
    // 71322300 = Brückenplanung
    // 71322500 = Vermessungsdienste
    'cpv_codes' => ['71322200', '71322300', '71322500'],
    
    // Region (NUTS-Code)
    // DE2 = Bayern
    'region' => 'DE2',
    
    // Zeitraum: Ausschreibungen der letzten X Wochen
    'weeks_back' => 2,
    
    // Maximale Anzahl der Ergebnisse
    'max_results' => 20,
];

// ============================================================
// AB HIER NICHTS ÄNDERN (außer Sie wissen was Sie tun)
// ============================================================

/**
 * Holt die Ausschreibungen von der TED-API
 */
function fetchNotices(array $config): array
{
    $url = "https://api.ted.europa.eu/v3/notices/search";
    
    $cpvList = implode(' ', $config['cpv_codes']);
    $dateFrom = date("Ymd", strtotime("-{$config['weeks_back']} week"));
    
    $body = [
        "query" => "classification-cpv IN ({$cpvList})
            AND place-of-performance={$config['region']} 
            AND publication-date >= {$dateFrom}",
        "fields" => [
            "publication-number",
            "publication-date",
            "notice-title",
            "buyer-name",
            "description-lot",
            "procedure-type",
            "announcement-url",
            "classification-cpv"
        ],
        "limit" => (string) $config['max_results']
    ];

    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
        CURLOPT_POSTFIELDS => json_encode($body),
    ]);

    $response = curl_exec($ch);
    $error = curl_error($ch);
    curl_close($ch);

    if ($error) {
        return ['error' => "API-Fehler: {$error}"];
    }

    return json_decode($response, true) ?? ['error' => 'Ungültige API-Antwort'];
}

/**
 * Extrahiert deutschen Text aus mehrsprachigem Feld
 */
function extractGermanText($field, string $fallback = '—'): string
{
    if (!isset($field)) {
        return $fallback;
    }

    if (is_string($field)) {
        return htmlspecialchars($field);
    }

    if (is_array($field)) {
        // Deutsch bevorzugen
        if (isset($field['deu'])) {
            return is_string($field['deu']) 
                ? htmlspecialchars($field['deu']) 
                : htmlspecialchars(json_encode($field['deu'], JSON_UNESCAPED_UNICODE));
        }
        
        // Fallback: Alle Sprachen kombinieren
        $texts = array_map(function($item) {
            return is_string($item) ? htmlspecialchars($item) : json_encode($item, JSON_UNESCAPED_UNICODE);
        }, $field);
        
        return implode(" / ", $texts);
    }

    return $fallback;
}

/**
 * Extrahiert den Auftraggeber-Namen
 */
function extractBuyerName($buyerField): string
{
    if (!isset($buyerField)) {
        return '—';
    }

    if (is_string($buyerField)) {
        return htmlspecialchars($buyerField);
    }

    if (is_array($buyerField)) {
        $names = array_map(function($item) {
            if (is_array($item)) {
                return implode(" / ", array_map('htmlspecialchars', $item));
            }
            return htmlspecialchars($item);
        }, $buyerField);
        
        return implode(", ", $names);
    }

    return '—';
}

/**
 * Extrahiert die Beschreibung aus den Losen
 */
function extractDescription($lots): string
{
    if (!isset($lots) || !is_array($lots)) {
        return '—';
    }

    foreach ($lots as $lot) {
        if (isset($lot['description']['deu']) && is_string($lot['description']['deu'])) {
            return htmlspecialchars($lot['description']['deu']);
        }
    }

    return '—';
}

/**
 * Extrahiert CPV-Codes als kommagetrennte Liste
 */
function extractCpvCodes($cpvField): string
{
    if (!isset($cpvField)) {
        return '—';
    }

    if (is_array($cpvField)) {
        return implode(", ", array_map('htmlspecialchars', $cpvField));
    }

    return htmlspecialchars($cpvField);
}

/**
 * Extrahiert eine URL aus einem Feld
 */
function extractUrl($urlField, string $fallback = '#'): string
{
    if (!isset($urlField)) {
        return $fallback;
    }

    if (is_array($urlField)) {
        return htmlspecialchars($urlField[0] ?? $fallback);
    }

    return htmlspecialchars($urlField);
}

/**
 * Verarbeitet eine einzelne Ausschreibung zu einem Daten-Array
 */
function processNotice(array $notice): array
{
    return [
        'number'      => htmlspecialchars($notice['publication-number'] ?? '—'),
        'date'        => htmlspecialchars($notice['publication-date'] ?? '—'),
        'title'       => extractGermanText($notice['notice-title'] ?? null),
        'buyer'       => extractBuyerName($notice['buyer-name'] ?? null),
        'description' => extractDescription($notice['description-lot'] ?? null),
        'procedure'   => htmlspecialchars($notice['procedure-type'] ?? '—'),
        'cpv'         => extractCpvCodes($notice['classification-cpv'] ?? null),
        'link'        => extractUrl($notice['announcement-url'] ?? null),
    ];
}

/**
 * Rendert die HTML-Tabelle
 */
function renderTable(array $notices): void
{
    ?>
    <style>
        .tender-table {
            border-collapse: collapse;
            width: 100%;
            font-family: Arial, sans-serif;
            font-size: 14px;
        }
        .tender-table th {
            background-color: #003399;
            color: white;
            padding: 12px 8px;
            text-align: left;
        }
        .tender-table td {
            padding: 10px 8px;
            border-bottom: 1px solid #ddd;
            vertical-align: top;
        }
        .tender-table tr:hover {
            background-color: #f5f5f5;
        }
        .tender-table a {
            color: #003399;
            text-decoration: none;
        }
        .tender-table a:hover {
            text-decoration: underline;
        }
        .description-cell {
            max-width: 300px;
            overflow: hidden;
            text-overflow: ellipsis;
        }
    </style>
    
    <table class="tender-table">
        <thead>
            <tr>
                <th>Vergabenummer</th>
                <th>Datum</th>
                <th>Projektbezeichnung</th>
                <th>Auftraggeber</th>
                <th>Beschreibung</th>
                <th>Verfahrensart</th>
                <th>CPV-Codes</th>
                <th>TED-Link</th>
            </tr>
        </thead>
        <tbody>
            <?php foreach ($notices as $notice): 
                $data = processNotice($notice);
            ?>
            <tr>
                <td><?= $data['number'] ?></td>
                <td><?= $data['date'] ?></td>
                <td><?= $data['title'] ?></td>
                <td><?= $data['buyer'] ?></td>
                <td class="description-cell"><?= $data['description'] ?></td>
                <td><?= $data['procedure'] ?></td>
                <td><?= $data['cpv'] ?></td>
                <td><a href="<?= $data['link'] ?>" target="_blank">🔗 Öffnen</a></td>
            </tr>
            <?php endforeach; ?>
        </tbody>
    </table>
    <?php
}

/**
 * Zeigt eine Fehlermeldung an
 */
function renderError(string $message): void
{
    echo "<div style='padding: 20px; background: #ffebee; color: #c62828; border-radius: 4px;'>";
    echo "<strong>Fehler:</strong> " . htmlspecialchars($message);
    echo "</div>";
}

/**
 * Zeigt eine Info-Meldung an
 */
function renderInfo(string $message): void
{
    echo "<div style='padding: 20px; background: #e3f2fd; color: #1565c0; border-radius: 4px;'>";
    echo htmlspecialchars($message);
    echo "</div>";
}

// ============================================================
// HAUPTPROGRAMM
// ============================================================

// Daten von der API holen
$data = fetchNotices($config);

// Fehlerbehandlung
if (isset($data['error'])) {
    renderError($data['error']);
    exit;
}

// Ergebnisse prüfen und anzeigen
if (isset($data['notices']) && is_array($data['notices']) && count($data['notices']) > 0) {
    echo "<p><strong>" . count($data['notices']) . " Ausschreibungen gefunden</strong> ";
    echo "(Region: {$config['region']}, letzte {$config['weeks_back']} Wochen)</p>";
    renderTable($data['notices']);
} else {
    renderInfo("Keine Ausschreibungen gefunden für die gewählten Kriterien.");
}
?>
