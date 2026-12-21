"""Small, ordinary browser settings for the public job listing pages."""

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}

# These flags only let Chromium run in a headless local environment.
CHROMIUM_ARGS = ["--no-sandbox", "--disable-dev-shm-usage"]
RECENT_DAYS = 30
