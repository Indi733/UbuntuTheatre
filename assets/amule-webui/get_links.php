<?php
header('Content-Type: application/json');
require_once 'hispashareapi.php';

// Enable error reporting for debugging (remove in production)
ini_set('display_errors', 0);
error_reporting(E_ALL);

$title = isset($_GET['title']) ? $_GET['title'] : '';
$year = isset($_GET['year']) ? (int) $_GET['year'] : null;

if (empty($title)) {
    echo json_encode(['success' => false, 'message' => 'Title is required']);
    exit;
}

try {
    $api = new HispaShare();

    // 1. Find the movie
    $movie = $api->getMovie($title, $year);

    if (!$movie) {
        // Fallback: Try searching without year if specific year fails
        if ($year) {
            $movie = $api->getMovie($title);
        }
    }

    if (!$movie) {
        echo json_encode(['success' => false, 'message' => 'Movie not found on HispaShare']);
        exit;
    }

    // 2. Get links
    $links = $api->getLinks($movie['url']);

    echo json_encode([
        'success' => true,
        'movie' => $movie,
        'links' => $links
    ]);

} catch (Exception $e) {
    echo json_encode(['success' => false, 'message' => 'Server error: ' . $e->getMessage()]);
}
?>