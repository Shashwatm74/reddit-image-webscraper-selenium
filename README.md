# Reddit Image Scraper (simple Selenium wrapper)

This small script uses Selenium + Requests to load a lightweight Reddit-like page, ensure images are visible, collect image URLs from the first page (and subsequent pages via pagination), and download them to a local `downloads/` folder per-subreddit.

## What this repository contains

- `main.py` — the scraper driver. It reads `subreddit.txt` (one subreddit per line), opens the page, populates the subreddit input, toggles the "show images" control, scrapes image URLs, paginates, and downloads images.
- `.gitignore` — excludes virtualenvs, caches, OS/IDE files, and the `downloads/` output directory.

## Prerequisites

- Python 3.8+ (3.10/3.11 recommended)
- Firefox browser installed
- geckodriver on your PATH (or available to the system). Download from https://github.com/mozilla/geckodriver/releases
- pip-installed packages: `selenium`, `requests`

Install the Python dependencies:

```powershell
# create & activate virtualenv (optional but recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install selenium requests
```

## Usage

1. Create `subreddit.txt` at the project root containing one subreddit per line (example):

```
r/pics
# comment lines starting with # are ignored
r/aww
```

2. Run the scraper:

```powershell
python .\main.py
```

3. Downloaded images are stored in `downloads/<subreddit>/`.

Notes:

- The script expects the page at `URL` (configured in `main.py`) to expose an element with id `toggle-images-checkbox` and a styled `label.switch` that can be clicked to toggle images. The default URL used in `main.py` is `https://ihsoyct.github.io/index.html`.
- If images are not appearing, make sure the toggle is being clicked (the script attempts to click it) and that Firefox + geckodriver are correctly installed.

## Troubleshooting

- If Selenium cannot find `geckodriver`, put the `geckodriver` binary on your PATH or specify the driver path in the code.
- If the script times out waiting for elements, consider increasing the `WebDriverWait` timeout in `main.py`.

## Optional improvements

- Add a `requirements.txt` for reproducible installs.
- Add command-line flags for URL, output folder, or headless mode.

## License

This repository has no license specified. If you intend to share this repository, add a LICENSE file.
