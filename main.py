from pathlib import Path
import time
import re
import requests

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

URL = "https://ihsoyct.github.io/index.html"
SUBREDDIT_FILE = Path("subreddit.txt")
OUT_BASE = Path("downloads")

# ---------- helpers ----------
def read_subreddit(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing {path.resolve()} with the subreddit name")
    text = path.read_text(encoding="utf-8").strip()
    return text.removeprefix("r/").strip("/").strip()

def slugify(text: str) -> str:
    # safe-ish filename
    text = re.sub(r"[^\w\-\.]+", "_", text, flags=re.UNICODE)
    return re.sub(r"_+", "_", text).strip("_")

def download(url: str, dest: Path, session: requests.Session, index: int):
    # guess extension from URL
    # keep query off filename; rely on content-type as fallback
    stem = f"{index:03d}_" + slugify(Path(url).stem or "image")
    ext = Path(url.split("?")[0]).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        ext = ""  # decide after HEAD/GET

    # fetch
    resp = session.get(url, timeout=30, stream=True)
    resp.raise_for_status()

    if not ext:
        ctype = resp.headers.get("Content-Type", "").lower()
        if "jpeg" in ctype:
            ext = ".jpg"
        elif "png" in ctype:
            ext = ".png"
        elif "gif" in ctype:
            ext = ".gif"
        elif "webp" in ctype:
            ext = ".webp"
        else:
            ext = ".bin"

    file_path = dest / f"{stem}{ext}"
    with open(file_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 64):
            if chunk:
                f.write(chunk)
    return file_path

# ---------- ADDED: tiny helpers for pagination ----------
def _current_submission_keys(driver):
    """Lightweight signature to detect new content on next page."""
    keys = []
    cards = driver.find_elements(By.CSS_SELECTOR, "#submission .submissionclass")
    for c in cards:
        img = c.find_elements(By.CSS_SELECTOR, ".thumbnail img")
        if img:
            keys.append(img[0].get_attribute("src") or "")
        else:
            a = c.find_elements(By.CSS_SELECTOR, ".thumbnail a")
            keys.append(a[0].get_attribute("href") if a else f"idx:{len(keys)}")
    return keys

def _click_next_and_wait_change(driver, wait, old_keys, max_wait=12):
    # find the >> link
    nxt = driver.find_elements(
        By.XPATH,
        "//div[@id='paginate']//a[contains(@class,'pagination-link') and contains(normalize-space(.), '>>')]"
    )
    if not nxt or not nxt[0].get_attribute("href"):
        return False  # no next link
    nxt[0].click()
    time.sleep(0.5)
    deadline = time.time() + max_wait
    while time.time() < deadline:
        cards = driver.find_elements(By.CSS_SELECTOR, "#submission .submissionclass")
        if len(cards) == 0:
            return False  # page loaded but empty -> stop
        keys = _current_submission_keys(driver)
        if keys and keys != old_keys:
            return True    # changed
        time.sleep(0.5)
    return False  # timed out without change

# ---------- main ----------
def main():
    # ----- ADDED: support multiple subreddits in the same file -----
    # Read all non-empty lines; if only one, behavior is identical to your original.
    lines = [ln.strip() for ln in SUBREDDIT_FILE.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    subreddits = [ln.removeprefix("r/").strip("/").strip() for ln in lines] or [read_subreddit(SUBREDDIT_FILE)]

    driver = webdriver.Firefox()
    wait = WebDriverWait(driver, 20)

    try:
        driver.get(URL)
        # Make sure images are visible (so <img> src is present)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "label.switch"))).click()

        for subreddit in subreddits:
            out_dir = (OUT_BASE / subreddit)
            out_dir.mkdir(parents=True, exist_ok=True)



            # Fill subreddit box
            sub_input = wait.until(EC.element_to_be_clickable((By.ID, "subreddit")))
            sub_input.clear()
            sub_input.send_keys(subreddit)
            sub_input.send_keys(Keys.TAB)  # trigger change/blur

            wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit'], input[type='submit']"))).click()

            # Wait for first-page results to render
            wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#submission .submissionclass")))

            # Collect image elements in the first page only
            imgs = driver.find_elements(By.CSS_SELECTOR, "#submission .submissionclass .thumbnail img")
            urls = []
            for img in imgs:
                src = img.get_attribute("src") or ""
                if src.startswith("http"):
                    urls.append(src)

            # De-duplicate while preserving order
            seen = set()
            unique_urls = []
            for u in urls:
                if u not in seen:
                    seen.add(u)
                    unique_urls.append(u)

            print(f"[r/{subreddit}] Found {len(urls)} image nodes, {len(unique_urls)} unique URLs on the first page.")

            # Download with 3s buffer between files
            session = requests.Session()
            session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Selenium/Requests"})
            saved = 0
            for i, url in enumerate(unique_urls, start=1):
                try:
                    path = download(url, out_dir, session, i)
                    print(f"[{i}/{len(unique_urls)}] Saved -> {path.name}")
                    saved += 1
                except Exception as e:
                    print(f"[{i}] FAILED {url} :: {e}")
                time.sleep(5)  # 5-second buffer between downloads

            # ---------- ADDED: paginate while there are more submissions ----------
            old_keys = _current_submission_keys(driver)
            page_index = 1
            while _click_next_and_wait_change(driver, wait, old_keys):
                page_index += 1
                print(f"[r/{subreddit}] Page {page_index}")

                # If this page has no submissions, stop.
                cards = driver.find_elements(By.CSS_SELECTOR, "#submission .submissionclass")
                if len(cards) == 0:
                    print("[r/{subreddit}] No submissions on this page. Stopping pagination.")
                    break

                # Gather this page's images
                imgs = driver.find_elements(By.CSS_SELECTOR, "#submission .submissionclass .thumbnail img")
                page_urls = []
                for img in imgs:
                    src = img.get_attribute("src") or ""
                    if src.startswith("http") and src not in seen:
                        seen.add(src)
                        page_urls.append(src)

                print(f"[r/{subreddit}] Found {len(page_urls)} new unique image URLs on this page.")

                # Continue index from previous saves
                for url in page_urls:
                    try:
                        saved += 1
                        path = download(url, out_dir, session, saved)
                        print(f"[{saved}] Saved -> {path.name}")
                    except Exception as e:
                        print(f"[{saved}] FAILED {url} :: {e}")
                    time.sleep(3)  # 3-second buffer between downloads

                old_keys = _current_submission_keys(driver)

            print(f"[r/{subreddit}] All done with this subreddit. Waiting 10 seconds...")
            time.sleep(180)  # final buffer per subreddit 3mins

    finally:
        driver.quit()

if __name__ == "__main__":
    main()
