<?php

class HispaShare
{
    private $username;
    private $password;
    private $cookieFile;
    private $baseUrl = 'https://www.hispashare.org';

    public function __construct($username = '${MB_HISPASHARE_USER}', $password = '${MB_HISPASHARE_PASS}')
    {
        $this->username = $username;
        $this->password = $password;
        // Use a cookie file in the same directory to ensure we can write to it (usually)
        // and to avoid issues with system temp dirs on some setups.
        $this->cookieFile = sys_get_temp_dir() . '/cookies_' . md5($username) . '.txt';
    }

    private function log($message)
    {
        $logFile = __DIR__ . '/debug_hispashare.log';
        $timestamp = date('Y-m-d H:i:s');
        file_put_contents($logFile, "[$timestamp] $message" . PHP_EOL, FILE_APPEND);
    }

    /**
     * Logs in to HispaShare.org
     * @return bool True if login seems successful, False otherwise.
     */
    public function login()
    {
        $postData = [
            'username' => $this->username,
            'password' => $this->password,
            'login' => 'Iniciar'
        ];

        $response = $this->_request($this->baseUrl . '/', 'POST', $postData);

        if (strpos($response, 'logout') !== false || strpos($response, 'Cerrar') !== false) {
            return true;
        }

        if (strpos($response, 'name="login"') !== false || strpos($response, 'Nombre de usuario') !== false) {
            $this->log("Login check failed: 'logout' or 'Cerrar' not found, and 'login' form present.");
            return false;
        }

        return true;
    }

    /**
     * Searches for movies by title with optional filters.
     * @param string $query The search query.
     * @param array $params Optional filters:
     *  - imdb_min (float): Minimum IMDb score (0-10)
     *  - imdb_max (float): Maximum IMDb score (0-10)
     *  - duration_min (int): Minimum duration in minutes
     *  - duration_max (int): Maximum duration in minutes
     *  - year_min (int): Minimum year
     *  - year_max (int): Maximum year
     * @return array List of results (Title, Year, URL).
     */
    public function search($query, $params = [])
    {
        // Base parameters
        $queryParams = [
            'view' => 'advsearch',
            'advsrch' => '1',
            'advtit' => $query // Use advtit for advanced search title
        ];

        // Map user-friendly params to internal params
        if (isset($params['imdb_min']))
            $queryParams['advscomin'] = $params['imdb_min'];
        if (isset($params['imdb_max']))
            $queryParams['advscomax'] = $params['imdb_max'];
        if (isset($params['duration_min']))
            $queryParams['advdurmin'] = $params['duration_min'];
        if (isset($params['duration_max']))
            $queryParams['advdurmax'] = $params['duration_max'];
        if (isset($params['year_min']))
            $queryParams['advdatmin'] = $params['year_min'];
        if (isset($params['year_max']))
            $queryParams['advdatmax'] = $params['year_max'];

        $url = $this->baseUrl . '/?' . http_build_query($queryParams);
        $this->log("Searching URL: $url");
        $html = $this->_request($url);

        if (strpos($html, 'name="login"') !== false || strpos($html, 'Nombre de usuario') !== false) {
            $this->log("Login required during search. Attempting re-login.");
            if ($this->login()) {
                $html = $this->_request($url);
            } else {
                return [];
            }
        }

        $dom = new DOMDocument();
        @$dom->loadHTML($html);
        $xpath = new DOMXPath($dom);

        $results = [];
        $nodes = $xpath->query('//a[starts-with(@href, "?view=title&id=")]');

        foreach ($nodes as $node) {
            if ($node->getElementsByTagName('small')->length > 0) {
                $fullTitle = trim($node->textContent);
                $href = $this->baseUrl . '/' . $node->getAttribute('href');

                // Extract year from the end of the string, e.g., "(Director, 2010)" or "(2010)"
                $year = null;
                if (preg_match('/\(.*?(\d{4})\)$/', $fullTitle, $matches)) {
                    $year = (int) $matches[1];
                }

                $results[] = [
                    'title' => $fullTitle,
                    'year' => $year,
                    'url' => $href
                ];
            }
        }

        $this->log("Search found " . count($results) . " results.");
        return $results;
    }

    /**
     * Smart search to find a specific movie.
     * @param string $query The movie title to search for.
     * @param int|null $year Optional year to filter by.
     * @return array|null The best matching result (Title, Year, URL) or null if not found.
     */
    public function getMovie($query, $year = null)
    {
        $results = $this->search($query);

        if (empty($results)) {
            return null;
        }

        // If year is provided, find the exact match
        if ($year !== null) {
            foreach ($results as $res) {
                if ($res['year'] === $year) {
                    return $res;
                }
            }
            // If specific year not found, return null
            return null;
        }

        // If no year provided, return the first result (usually the most relevant)
        return $results[0];
    }

    /**
     * Extracts download links from a movie page.
     * @param string $url The full URL of the movie page.
     * @return array List of links found with metadata.
     */
    public function getLinks($url)
    {
        $this->log("Getting links from: $url");
        $html = $this->_request($url);

        if (strpos($html, 'name="login"') !== false || strpos($html, 'Nombre de usuario') !== false) {
            $this->log("Login required during getLinks. Attempting re-login.");
            if ($this->login()) {
                $html = $this->_request($url);
            } else {
                return [];
            }
        }

        $dom = new DOMDocument();
        @$dom->loadHTML($html);
        $xpath = new DOMXPath($dom);

        // Extract IMDb ID if available
        $imdbId = null;
        $imdbNodes = $xpath->query('//a[contains(@href, "imdb.com/title/")]');
        if ($imdbNodes->length > 0) {
            $imdbHref = $imdbNodes->item(0)->getAttribute('href');
            if (preg_match('/tt\d+/', $imdbHref, $matches)) {
                $imdbId = $matches[0];
            }
        }

        $links = [];

        // Find all rows in T2 tables that contain an ICON (Download button)
        $rows = $xpath->query('//table[@class="T2"]//tr[td[@class="ICON"]]');
        $this->log("Found " . $rows->length . " rows with download buttons.");

        foreach ($rows as $row) {
            // 1. Extract Size and Downloads from the row
            $size = '';
            $downloads = '';
            $sizeNodes = $xpath->query('.//td[@class="SIZE"]', $row);
            if ($sizeNodes->length >= 1)
                $size = trim($sizeNodes->item(0)->textContent);
            if ($sizeNodes->length >= 2)
                $downloads = trim($sizeNodes->item(1)->textContent);

            // 2. Extract Download ID and Code
            $anchor = $xpath->query('.//a[starts-with(@href, "javascript:Download")]', $row)->item(0);
            if (!$anchor)
                continue;

            $href = $anchor->getAttribute('href');
            if (preg_match("/javascript:Download\((\d+)\s*,\s*['\"](\d+)['\"]\)/i", $href, $matches)) {
                $id = $matches[1];
                $code = $matches[2];

                // 3. Extract Languages from the associated T3 table
                $t2Div = $xpath->query('ancestor::div[table[@class="T2"]]', $row)->item(0);

                $audio = [];
                $subtitles = [];

                if ($t2Div) {
                    $nextDiv = $t2Div->nextSibling;
                    while ($nextDiv && ($nextDiv->nodeType !== XML_ELEMENT_NODE || $nextDiv->tagName !== 'div')) {
                        $nextDiv = $nextDiv->nextSibling;
                    }

                    if ($nextDiv) {
                        $flags = $xpath->query('.//table[@class="T3"]//img[@class="FLAG"]', $nextDiv);
                        foreach ($flags as $flag) {
                            $alt = strtolower($flag->getAttribute('alt'));
                            if (strpos($alt, 'sub') !== false || strpos($alt, 'for') !== false) {
                                $subtitles[] = $alt;
                            } else {
                                $audio[] = $alt;
                            }
                        }
                    }
                }

                // 4. Fetch the actual ED2K link via AJAX
                $ajaxUrl = $this->baseUrl . "/ajax/download.php?id=$id&code=$code&nocache=" . mt_rand();
                $this->log("Fetching AJAX URL: $ajaxUrl");
                $ajaxContent = $this->_request($ajaxUrl);
                $this->log("AJAX Response length: " . strlen($ajaxContent));

                preg_match_all('/ed2k:\/\/\|file\|[^|]+\|\d+\|\w+\|(?:\/|h=\w+\|(?:\/)?)/i', $ajaxContent, $ed2kMatches);
                $this->log("Found " . count($ed2kMatches[0]) . " ED2K links in AJAX response.");

                foreach ($ed2kMatches[0] as $ed2k) {
                    $parts = explode('|', $ed2k);
                    $title = isset($parts[2]) ? urldecode($parts[2]) : 'Unknown';

                    $exists = false;
                    foreach ($links as $l) {
                        if ($l['url'] === $ed2k) {
                            $exists = true;
                            break;
                        }
                    }

                    if (!$exists) {
                        $links[] = [
                            'type' => 'ed2k',
                            'title' => $title,
                            'url' => $ed2k,
                            'size' => $size,
                            'downloads' => $downloads,
                            'audio' => $audio,
                            'subtitles' => $subtitles,
                            'imdb_id' => $imdbId
                        ];
                    }
                }
            }
        }

        return $links;
    }

    private function _request($url, $method = 'GET', $data = [])
    {
        $ch = curl_init();
        curl_setopt($ch, CURLOPT_URL, $url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
        curl_setopt($ch, CURLOPT_COOKIEJAR, $this->cookieFile);
        curl_setopt($ch, CURLOPT_COOKIEFILE, $this->cookieFile);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        curl_setopt($ch, CURLOPT_USERAGENT, 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36');
        // Increase timeout
        curl_setopt($ch, CURLOPT_TIMEOUT, 30);
        curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, 10);

        if ($method === 'POST') {
            curl_setopt($ch, CURLOPT_POST, true);
            curl_setopt($ch, CURLOPT_POSTFIELDS, http_build_query($data));
        }

        $output = curl_exec($ch);

        if ($output === false) {
            $error = curl_error($ch);
            $this->log("CURL Error: $error for URL: $url");
        } else {
            $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
            if ($httpCode >= 400) {
                $this->log("HTTP Error $httpCode for URL: $url");
            }
        }

        curl_close($ch);
        return $output;
    }
}
?>