"""HCAD scraper (Selenium, headless).

Runs without opening a visible Chrome window. PDFs are saved to
``BASE_PATH/HCAD/<YYYY-MM-DD>/`` and a run report is POSTed to the backend.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# -------- CONFIG -------- #
COUNTY = "HCAD"
BASE_URL = os.getenv("HCAD_BASE_URL", "https://onlineprotest.dallascad.org")
ENS_URL = os.getenv("HCAD_ENS_URL", BASE_URL + "/ENS/Default.aspx")

USERNAME = os.getenv("HCAD_USERNAME") or os.getenv("HCAD_USER") or ""
PASSWORD = os.getenv("HCAD_PASSWORD") or os.getenv("HCAD_PASS") or ""

BASE_PATH = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent-2data\downloads"))
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5000")


def get_save_dir() -> Path:
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = BASE_PATH / COUNTY / date_str
    path.mkdir(parents=True, exist_ok=True)
    return path


def notify_backend(filename: str, status: str) -> None:
    try:
        requests.post(
            f"{BACKEND_URL}/api/download",
            json={
                "id": int(time.time()),
                "name": filename,
                "status": status,
                "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
            timeout=5,
        )
    except Exception as e:
        print("API Error:", e)


def post_run_report(new_files: int, failed: int) -> None:
    try:
        requests.post(
            f"{BACKEND_URL}/api/county/report",
            json={
                "county": COUNTY,
                "newFiles": new_files,
                "failed": failed,
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            timeout=5,
        )
    except Exception as e:
        print("Report error:", e)


# -------- SETUP DRIVER (HEADLESS) -------- #
def setup_driver() -> webdriver.Chrome:
    options = Options()
    # Headless mode — no visible browser window
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1920,1080")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


# -------- LOGIN -------- #
def login(driver: webdriver.Chrome) -> bool:
    """Attempt login. Returns True if login form was found and submitted."""
    if not USERNAME or not PASSWORD:
        print(
            "[HCAD] credentials missing — set HCAD_USERNAME and HCAD_PASSWORD "
            "(or HCAD_USER / HCAD_PASS) in scraper/.env to enable HCAD scraping."
        )
        return False
    driver.get(BASE_URL)
    time.sleep(3)
    try:
        driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_Login1_UserName").send_keys(USERNAME)
        driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_Login1_Password").send_keys(PASSWORD)
        driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_Login1_LoginButton").click()
        time.sleep(3)
        return True
    except Exception as e:
        print(f"Login form not found (may not be needed): {e}")
        return False


# -------- EXTRACT PDF LINKS BY CLICK -------- #
def extract_pdf_links(driver: webdriver.Chrome) -> list[str]:
    driver.get(ENS_URL)
    time.sleep(3)

    links: list[str] = []
    elements = driver.find_elements(By.XPATH, "//a[contains(@id,'hrefMethod')]")
    print(f"Found {len(elements)} View Doc links")

    for i in range(len(elements)):
        try:
            elements = driver.find_elements(By.XPATH, "//a[contains(@id,'hrefMethod')]")
            print(f"Opening View Doc {i + 1}")
            elements[i].click()
            time.sleep(3)

            current_url = driver.current_url
            print("Captured:", current_url)
            if ".pdf" in current_url.lower():
                links.append(current_url)

            driver.back()
            time.sleep(2)
        except Exception as e:
            print(f"Error at index {i}: {e}")

    print(f"\nTotal extracted PDF links: {len(links)}")
    return links


# -------- DOWNLOAD PDFs -------- #
def download_pdfs(links: list[str], cookies: list[dict]) -> tuple[int, int]:
    session = requests.Session()
    for cookie in cookies:
        session.cookies.set(cookie["name"], cookie["value"], domain=cookie.get("domain"))

    headers = {"User-Agent": "Mozilla/5.0", "Referer": ENS_URL}
    save_dir = get_save_dir()
    new_files = 0
    failed = 0

    for i, url in enumerate(links):
        filename = url.split("?")[0].split("/")[-1] or f"doc_{i}.pdf"
        filepath = save_dir / filename

        if filepath.exists():
            print(f"Skip (already exists): {filepath}")
            continue

        notify_backend(filename, "Downloading")
        print(f"\nDownloading {i + 1}: {url}")

        try:
            response = session.get(url, headers=headers, stream=True, timeout=60)
            if "pdf" not in response.headers.get("Content-Type", "").lower():
                print("Not a PDF response, skipping...")
                notify_backend(filename, "Failed")
                failed += 1
                continue

            with open(filepath, "wb") as f:
                for chunk in response.iter_content(2048):
                    f.write(chunk)

            print(f"Saved: {filepath}")
            notify_backend(filename, "Completed")
            new_files += 1
        except Exception as e:
            print(f"Download error: {e}")
            notify_backend(filename, "Failed")
            failed += 1

    return new_files, failed


# -------- MAIN -------- #
def main() -> None:
    driver = setup_driver()
    try:
        login(driver)
        pdf_links = extract_pdf_links(driver)
        cookies = driver.get_cookies()
        new_files, failed = download_pdfs(pdf_links, cookies)
    finally:
        driver.quit()

    print(f"\nDone. new={new_files} failed={failed}")
    post_run_report(new_files, failed)


if __name__ == "__main__":
    main()
