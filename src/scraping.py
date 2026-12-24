
import os
import time
import pandas as pd

from bs4 import BeautifulSoup
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from ingestion import (
    ROOT,
    CONFIG,
    START,
    END,
    STATION,
    manifest,
    session,
    fetch_data,
    save_raw,
    already_downloaded,
    logger
)


# ==================================================
# 1. Configure Web Scraper
# ==================================================

PAGE_URL = CONFIG["sources"]["station_metadata"]

parsed_url = urlsplit(PAGE_URL)

ROBOTS_URL = (
    f"{parsed_url.scheme}://"
    f"{parsed_url.netloc}/robots.txt"
)

USER_AGENT_NAME = "CairoAirQualityAcademicProject"


def cached_file(source):

    for record in manifest:

        if (
            record["source"] == source
            and record["window_start"] == str(START)
            and record["window_end"] == str(END)
        ):

            return ROOT / record["file"]

    return None


def configure_contact():

    contact = os.environ.get("SCRAPER_CONTACT", "")

    if "@" not in contact:

        raise ValueError(
            "A valid contact email is required."
        )

    session.headers.update({

        "User-Agent": (
            f"{USER_AGENT_NAME}/1.0 "
            f"(Academic research; contact: {contact})"
        )
    })


# ==================================================
# 2. Check robots.txt
# ==================================================

def check_robots():

    source = "station_robots_canonical"

    if already_downloaded(source, START, END):

        robots_text = cached_file(source).read_text(
            encoding="utf-8"
        )

    else:

        configure_contact()

        response = fetch_data(ROBOTS_URL, {}, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError(f'Unexpected status: {response.status_code}, Location: {response.headers.get("Location")}')

        robots_text = response.text

        save_raw(
            response,
            source,
            START,
            END,
            "txt",
            len(robots_text.splitlines())
        )

    robots = RobotFileParser()

    robots.set_url(ROBOTS_URL)

    robots.parse(robots_text.splitlines())

    allowed = robots.can_fetch(
        USER_AGENT_NAME,
        PAGE_URL
    )

    logger.info("Robots.txt allows scraping: %s", allowed)

    if not allowed:

        raise PermissionError(
            "Scraping is not allowed by robots.txt."
        )

    crawl_delay = (
        robots.crawl_delay(USER_AGENT_NAME)
        or robots.crawl_delay("*")
        or 1
    )

    return max(1, crawl_delay)


# ==================================================
# 3. Parse HTML Station Table
# ==================================================

def parse_station_table(html):

    soup = BeautifulSoup(html, "html.parser")

    for table in soup.find_all("table"):

        records = []

        for row_number, row in enumerate(
            table.find_all("tr")
        ):

            cells = [
                cell.get_text(" ", strip=True)
                for cell in row.find_all("td")
            ]

            if len(cells) >= 8:

                records.append({

                    "station_id": cells[0],
                    "station_name": cells[1],
                    "latitude": cells[2],
                    "longitude": cells[3],
                    "elevation_m": cells[4],
                    "archive_start": cells[5],
                    "archive_end": cells[6],
                    "network": cells[7],
                    "raw_table_row": row_number
                })

        if any(
            record["station_id"] == STATION
            for record in records
        ):

            return pd.DataFrame(records)

    raise ValueError("Target station table not found.")


# ==================================================
# 4. Download or Read Cached HTML
# ==================================================

def scrape_station_metadata():

    source = "station_metadata"

    if already_downloaded(source, START, END):

        path = cached_file(source)

        html = path.read_text(
            encoding="utf-8",
            errors="replace"
        )

        logger.info("Using cached HTML page.")

        df = parse_station_table(html)

    else:

        delay = check_robots()

        configure_contact()

        time.sleep(delay)

        response = fetch_data(PAGE_URL, {}, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError(f'Unexpected status: {response.status_code}, Location: {response.headers.get("Location")}')

        # Stop if redirected to a different host
        if urlsplit(response.url).netloc != parsed_url.netloc:

            raise ValueError(
                "Page redirected to another host. "
                "Verify the target host robots.txt first."
            )

        html = response.text

        df = parse_station_table(html)

        save_raw(
            response,
            source,
            START,
            END,
            "html",
            len(df)
        )

        path = cached_file(source)

    df["raw_file"] = path.relative_to(ROOT).as_posix()

    selected = df[
        df["station_id"] == STATION
    ].copy()

    if selected.empty:

        raise ValueError("HECA station was not found.")

    # Preserve all parsed station records
    df.to_csv(
        ROOT / "data/interim/station_metadata_all.csv",
        index=False
    )

    # Keep the required study station
    selected.to_csv(
        ROOT / "data/interim/station_metadata.csv",
        index=False
    )

    print("\nTotal stations extracted:", len(df))

    print("\nTarget station:")

    print(selected.to_string(index=False))

    print("\nWeb scraping completed successfully.")


if __name__ == "__main__":
    scrape_station_metadata()
