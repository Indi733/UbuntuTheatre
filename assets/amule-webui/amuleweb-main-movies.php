<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN">
<html>

<head>
    <title>aMule - Control Panel - Popular Movies</title>
    <meta http-equiv="Content-Type" content="text/html; charset=UTF-8">

    <!-- Bootstrap & jQuery -->
    <script src="//ajax.googleapis.com/ajax/libs/jquery/1.11.0/jquery.min.js"></script>
    <link rel="stylesheet" href="//netdna.bootstrapcdn.com/bootstrap/3.1.1/css/bootstrap.min.css">
    <link rel="stylesheet" href="//netdna.bootstrapcdn.com/bootstrap/3.1.1/css/bootstrap-theme.min.css">
    <script src="//netdna.bootstrapcdn.com/bootstrap/3.1.1/js/bootstrap.min.js"></script>

    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap" rel="stylesheet">

    <style>
        /* Navbar Styles */
        body {
            padding-top: 60px;
            background-color: #0f172a;
            /* Dark theme from popular.html */
            font-family: 'Outfit', sans-serif;
            color: #f8fafc;
        }

        .logo-nav {
            height: 40px;
            width: 40px;
        }

        .navbar-brand {
            padding-top: 5px;
        }

        .navbar-link:hover {
            color: white !important;
        }

        /* Brax Theme Styles for Navbar */
        .navbar {
            background-color: #2f303d;
        }

        .glyphicon {
            color: #319a9b;
        }

        .btn:hover .glyphicon {
            color: #fff;
        }

        a:hover {
            color: #fff;
        }

        a {
            color: #4db6ac;
        }

        /* Popular Movies Styles */
        :root {
            --bg-color: #0f172a;
            --card-bg: #1e293b;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --accent: #38bdf8;
            --accent-hover: #0ea5e9;
            --shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.5);
            --modal-bg: #1e293b;
            --modal-overlay: rgba(0, 0, 0, 0.8);
        }

        header {
            margin-bottom: 3rem;
            text-align: center;
            margin-top: 2rem;
        }

        h1 {
            font-size: 3rem;
            font-weight: 700;
            background: linear-gradient(to right, var(--accent), #818cf8);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
        }

        p.subtitle {
            color: var(--text-secondary);
            font-size: 1.1rem;
        }

        .movie-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
            gap: 2rem;
            max-width: 1400px;
            margin: 0 auto;
            padding: 0 2rem 2rem 2rem;
        }

        .movie-card {
            background-color: var(--card-bg);
            border-radius: 1rem;
            overflow: hidden;
            box-shadow: var(--shadow);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
            cursor: pointer;
            position: relative;
            display: flex;
            flex-direction: column;
        }

        .movie-card:hover {
            transform: translateY(-10px);
            box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.6);
        }

        .poster-container {
            position: relative;
            padding-top: 150%;
            overflow: hidden;
        }

        .poster-image {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.5s ease;
        }

        .movie-card:hover .poster-image {
            transform: scale(1.05);
        }

        .movie-info {
            padding: 1.25rem;
            flex-grow: 1;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            background: linear-gradient(to top, var(--card-bg) 0%, rgba(30, 41, 59, 0.9) 100%);
        }

        .movie-title {
            font-size: 1.1rem;
            font-weight: 600;
            margin-bottom: 0.5rem;
            line-height: 1.4;
            color: var(--text-primary);
        }

        .movie-meta {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.9rem;
            color: var(--text-secondary);
            margin-top: auto;
        }

        .rating {
            display: flex;
            align-items: center;
            gap: 0.25rem;
            color: #fbbf24;
            font-weight: 600;
        }

        .rating span {
            color: var(--text-secondary);
            font-weight: 400;
        }

        .release-date {
            font-size: 0.85rem;
        }

        /* Modal Styles */
        .modal-overlay {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background-color: var(--modal-overlay);
            display: flex;
            justify-content: center;
            align-items: center;
            z-index: 1000;
            opacity: 0;
            visibility: hidden;
            transition: opacity 0.3s ease, visibility 0.3s ease;
            backdrop-filter: blur(5px);
        }

        .modal-overlay.active {
            opacity: 1;
            visibility: visible;
        }

        .modal-content {
            background-color: var(--modal-bg);
            width: 90%;
            max-width: 800px;
            max-height: 90vh;
            border-radius: 1rem;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
            display: flex;
            flex-direction: column;
            overflow: hidden;
            transform: scale(0.9);
            transition: transform 0.3s ease;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }

        .modal-overlay.active .modal-content {
            transform: scale(1);
        }

        .modal-header {
            padding: 1.5rem;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
            background-color: rgba(15, 23, 42, 0.5);
        }

        .modal-title {
            font-size: 1.5rem;
            font-weight: 700;
            color: var(--accent);
        }

        .close-btn {
            background: none;
            border: none;
            color: var(--text-secondary);
            font-size: 2rem;
            cursor: pointer;
            line-height: 1;
            transition: color 0.2s;
        }

        .close-btn:hover {
            color: var(--text-primary);
        }

        .modal-body {
            padding: 2rem;
            overflow-y: auto;
        }

        .link-list {
            list-style: none;
            display: flex;
            flex-direction: column;
            gap: 1rem;
        }

        .link-item {
            background-color: rgba(255, 255, 255, 0.05);
            padding: 1rem;
            border-radius: 0.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            transition: background-color 0.2s;
        }

        .link-item:hover {
            background-color: rgba(255, 255, 255, 0.1);
        }

        .link-info {
            display: flex;
            flex-direction: column;
            gap: 0.25rem;
        }

        .link-title {
            font-weight: 600;
            font-size: 1rem;
            color: var(--text-primary);
        }

        .link-meta {
            font-size: 0.85rem;
            color: var(--text-secondary);
            display: flex;
            gap: 1rem;
        }

        .download-btn {
            background-color: var(--accent);
            color: #0f172a;
            text-decoration: none;
            padding: 0.5rem 1rem;
            border-radius: 0.5rem;
            font-weight: 600;
            font-size: 0.9rem;
            transition: background-color 0.2s;
            white-space: nowrap;
        }

        .download-btn:hover {
            background-color: var(--accent-hover);
        }

        .loading-spinner {
            text-align: center;
            padding: 2rem;
            color: var(--text-secondary);
            font-size: 1.2rem;
        }

        .error-message {
            color: #ef4444;
            text-align: center;
            padding: 2rem;
            background-color: rgba(239, 68, 68, 0.1);
            border-radius: 0.5rem;
        }

        .no-links {
            text-align: center;
            padding: 2rem;
            color: var(--text-secondary);
        }

        .search-container {
            margin-top: 2rem;
            display: flex;
            justify-content: center;
            gap: 1rem;
        }

        #searchInput {
            padding: 0.75rem 1.5rem;
            border-radius: 2rem;
            border: 2px solid var(--card-bg);
            background-color: var(--card-bg);
            color: var(--text-primary);
            font-size: 1rem;
            width: 100%;
            max-width: 400px;
            outline: none;
            transition: border-color 0.3s, box-shadow 0.3s;
            font-family: inherit;
        }

        #searchInput:focus {
            border-color: var(--accent);
            box-shadow: 0 0 0 4px rgba(56, 189, 248, 0.1);
        }

        #searchBtn {
            padding: 0.75rem 2rem;
            border-radius: 2rem;
            border: none;
            background-color: var(--accent);
            color: #0f172a;
            font-weight: 600;
            font-size: 1rem;
            cursor: pointer;
            transition: background-color 0.2s, transform 0.1s;
            font-family: inherit;
        }

        #searchBtn:hover {
            background-color: var(--accent-hover);
        }

        #searchBtn:active {
            transform: scale(0.98);
        }
    </style>
</head>

<body>

    <!-- Navigation Bar -->
    <nav class="navbar navbar-fixed-top" role="navigation">
        <div class="container">
            <a class="navbar-brand" href="#"><img src="logo-nav-brax.png" class="logo-nav"> aMule WebUI</a>
            <form class="navbar-form navbar-right" role="form" name="login">
                <div class="collapse navbar-collapse">
                    <div class="btn-group">
                        <!-- Downloads -->
                        <a class="btn navbar-link" title="Downloads and Uploads" href="amuleweb-main-dload.php">
                            <span class="glyphicon glyphicon-transfer"></span>
                            <div style="font-size:9px"><br>Transfer</div>
                        </a>
                        <!-- Shared -->
                        <a class="btn navbar-link" title="Sharing" href="amuleweb-main-shared.php">
                            <span class="glyphicon glyphicon-share"></span>
                            <div style="font-size:9px"><br>Shared</div>
                        </a>
                        <!-- Search -->
                        <a class="btn navbar-link" title="Search" href="amuleweb-main-search.php">
                            <span class="glyphicon glyphicon-search"></span>
                            <div style="font-size:9px"><br>Search</div>
                        </a>
                        <!-- Movies -->
                        <a class="btn navbar-link" title="Popular Movies" href="amuleweb-main-movies.php">
                            <span class="glyphicon glyphicon-film"></span>
                            <div style="font-size:9px"><br>Movies</div>
                        </a>
                        <!-- Servers -->
                        <a class="btn navbar-link" title="Servers" href="amuleweb-main-servers.php">
                            <span class="glyphicon glyphicon-tasks"></span>
                            <div style="font-size:9px"><br>Server</div>
                        </a>
                        <!-- Kad -->
                        <a class="btn navbar-link" title="Kademlia" href="amuleweb-main-kad.php">
                            <span class="glyphicon glyphicon-asterisk"></span>
                            <div style="font-size:9px"><br>Kad</div>
                        </a>
                        <!-- Stats -->
                        <a class="btn navbar-link" title="Statistics" href="amuleweb-main-stats.php">
                            <span class="glyphicon glyphicon-stats"></span>
                            <div style="font-size:9px"><br>Stats</div>
                        </a>
                    </div>
                    <div class="btn-group">
                        <!-- Configuration -->
                        <a class="btn navbar-link" title="Configurations" href="amuleweb-main-prefs.php">
                            <span class="glyphicon glyphicon-cog"></span>
                            <div style="font-size:9px"><br>Settings</div>
                        </a>
                        <!-- Log -->
                        <a class="btn navbar-link" title="Log" href="amuleweb-main-log.php">
                            <span class="glyphicon glyphicon-flag"></span>
                            <div style="font-size:9px"><br>Logs</div>
                        </a>
                        <!-- Exit -->
                        <a class="btn navbar-link" title="Exit" href="login.php">
                            <span class="glyphicon glyphicon-off"></span>
                            <div style="font-size:9px"><br>Exit</div>
                        </a>
                    </div>
                </div>
            </form>
        </div>
    </nav>

    <header>
        <h1>Popular Movies</h1>
        <p class="subtitle">Top trending films from TMDb</p>
        <div class="search-container">
            <input type="text" id="searchInput" placeholder="Search for movies..." autocomplete="off">
            <button id="searchBtn">Search</button>
        </div>
    </header>

    <main class="movie-grid" id="movieGrid">
        <!-- Movies will be injected here -->
        <div class="loading-spinner">Loading movies...</div>
    </main>

    <!-- Modal -->
    <div class="modal-overlay" id="modalOverlay">
        <div class="modal-content">
            <div class="modal-header">
                <h2 class="modal-title" id="modalTitle">Movie Title</h2>
                <button class="close-btn" id="closeModal">&times;</button>
            </div>
            <div class="modal-body" id="modalBody">
                <!-- Links will be injected here -->
            </div>
        </div>
    </div>

    <script>
        // Token de lectura (v4) de TMDB. El instalador lo inyecta aquí a partir
        // de MB_TMDB_WEBUI_TOKEN. Si abres este archivo sin pasar por el instalador,
        // pega tu propio token: https://www.themoviedb.org/settings/api
        const API_TOKEN = '${MB_TMDB_WEBUI_TOKEN}';
        const BASE_URL = 'https://api.themoviedb.org/3';
        const IMAGE_BASE_URL = 'https://image.tmdb.org/t/p/w500';

        const movieGrid = document.getElementById('movieGrid');
        const modalOverlay = document.getElementById('modalOverlay');
        const modalTitle = document.getElementById('modalTitle');
        const modalBody = document.getElementById('modalBody');
        const closeModal = document.getElementById('closeModal');
        const searchInput = document.getElementById('searchInput');
        const searchBtn = document.getElementById('searchBtn');

        // Close Modal Events
        closeModal.addEventListener('click', () => {
            modalOverlay.classList.remove('active');
        });

        modalOverlay.addEventListener('click', (e) => {
            if (e.target === modalOverlay) {
                modalOverlay.classList.remove('active');
            }
        });

        // Search Events
        searchBtn.addEventListener('click', () => {
            searchMovies(searchInput.value);
        });

        searchInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                searchMovies(searchInput.value);
            }
        });

        async function fetchPopularMovies() {
            try {
                const response = await fetch(`${BASE_URL}/movie/popular?language=en-US&page=1`, {
                    method: 'GET',
                    headers: {
                        'Authorization': `Bearer ${API_TOKEN}`,
                        'Content-Type': 'application/json'
                    }
                });

                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }

                const data = await response.json();
                renderMovies(data.results);

            } catch (error) {
                console.error('Error fetching movies:', error);
                movieGrid.innerHTML = `<div class="error-message">Failed to load movies.<br><small>${error.message}</small></div>`;
            }
        }

        async function searchMovies(query) {
            if (!query.trim()) {
                fetchPopularMovies();
                return;
            }

            movieGrid.innerHTML = '<div class="loading-spinner">Searching movies...</div>';

            try {
                const response = await fetch(`${BASE_URL}/search/movie?query=${encodeURIComponent(query)}&language=en-US&page=1&include_adult=false`, {
                    method: 'GET',
                    headers: {
                        'Authorization': `Bearer ${API_TOKEN}`,
                        'Content-Type': 'application/json'
                    }
                });

                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }

                const data = await response.json();
                renderMovies(data.results);

            } catch (error) {
                console.error('Error searching movies:', error);
                movieGrid.innerHTML = `<div class="error-message">Failed to search movies.<br><small>${error.message}</small></div>`;
            }
        }

        function renderMovies(movies) {
            movieGrid.innerHTML = ''; // Clear loading state

            movies.forEach(movie => {
                const card = document.createElement('div');
                card.className = 'movie-card';

                const posterPath = movie.poster_path
                    ? `${IMAGE_BASE_URL}${movie.poster_path}`
                    : 'https://via.placeholder.com/500x750?text=No+Image';

                const releaseYear = movie.release_date ? movie.release_date.split('-')[0] : 'N/A';
                const rating = movie.vote_average ? movie.vote_average.toFixed(1) : 'NR';

                card.innerHTML = `
                    <div class="poster-container">
                        <img src="${posterPath}" alt="${movie.title}" class="poster-image" loading="lazy">
                    </div>
                    <div class="movie-info">
                        <h3 class="movie-title">${movie.title}</h3>
                        <div class="movie-meta">
                            <span class="release-date">${releaseYear}</span>
                            <div class="rating">
                                ★ ${rating}
                            </div>
                        </div>
                    </div>
                `;

                // Add Click Event
                card.addEventListener('click', () => openMovieLinks(movie.title, releaseYear));

                movieGrid.appendChild(card);
            });
        }

        async function openMovieLinks(title, year) {
            modalTitle.textContent = title;
            modalBody.innerHTML = '<div class="loading-spinner">Searching HispaShare...</div>';
            modalOverlay.classList.add('active');

            try {
                // Call our PHP backend
                const response = await fetch(`get_links.php?title=${encodeURIComponent(title)}&year=${year}`);
                const data = await response.json();

                if (data.success) {
                    renderLinks(data.links);
                } else {
                    modalBody.innerHTML = `<div class="no-links">No links found.<br><small>${data.message}</small></div>`;
                }

            } catch (error) {
                console.error('Error fetching links:', error);
                modalBody.innerHTML = `<div class="error-message">Error connecting to server.<br><small>${error.message}</small></div>`;
            }
        }

        function renderLinks(links) {
            if (!links || links.length === 0) {
                modalBody.innerHTML = '<div class="no-links">No download links available for this movie.</div>';
                return;
            }

            const ul = document.createElement('ul');
            ul.className = 'link-list';

            links.forEach(link => {
                const li = document.createElement('li');
                li.className = 'link-item';

                const size = link.size || 'Unknown size';
                const downloads = link.downloads ? `${link.downloads} downloads` : '';
                const audio = link.audio && link.audio.length > 0 ? `Audio: ${link.audio.join(', ')}` : '';
                const subtitles = link.subtitles && link.subtitles.length > 0 ? `Subs: ${link.subtitles.join(', ')}` : '';

                li.innerHTML = `
                    <div class="link-info">
                        <span class="link-title">${link.title}</span>
                        <div class="link-meta">
                            <span>${size}</span>
                            <span>${downloads}</span>
                            <span>${audio}</span>
                            <span>${subtitles}</span>
                        </div>
                    </div>
                    <a href="${link.url}" class="download-btn">Download</a>
                `;
                ul.appendChild(li);
            });

            modalBody.innerHTML = '';
            modalBody.appendChild(ul);
        }

        // Initialize
        document.addEventListener('DOMContentLoaded', fetchPopularMovies);

    </script>
</body>

</html>