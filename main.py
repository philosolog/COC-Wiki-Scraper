from pathlib import Path
import re
import sys

import requests


API_URL = "https://clashofclans.fandom.com/api.php"
PAGE = "Soundtrack"
OUT_DIR = Path("coc_soundtrack")
USER_AGENT = "Mozilla/5.0 (soundtrack-downloader; personal use)"


def chunks(items, size):
    for index in range(0, len(items), size):
        yield items[index : index + size]


def get_soundtrack_titles(session):
    response = session.get(
        API_URL,
        params={
            "action": "parse",
            "page": PAGE,
            "prop": "wikitext",
            "format": "json",
        },
        timeout=30,
    )
    response.raise_for_status()
    wikitext = response.json()["parse"]["wikitext"]["*"]

    titles = []
    seen = set()
    for match in re.finditer(r"\[\[\s*(File:[^|\]\n]+)", wikitext, re.IGNORECASE):
        title = "File:" + match.group(1).split(":", 1)[1].strip()
        if title not in seen:
            seen.add(title)
            titles.append(title)
    return titles


def get_file_urls(session, titles):
    file_urls = {}
    for batch in chunks(titles, 50):
        response = session.get(
            API_URL,
            params={
                "action": "query",
                "titles": "|".join(batch),
                "prop": "imageinfo",
                "iiprop": "url",
                "format": "json",
            },
            timeout=30,
        )
        response.raise_for_status()
        pages = response.json()["query"]["pages"].values()
        for page in pages:
            imageinfo = page.get("imageinfo")
            if imageinfo:
                file_urls[page["title"]] = imageinfo[0]["url"]
            else:
                print(f"Missing media URL: {page.get('title')}", file=sys.stderr)
    return file_urls


def download_file(session, title, url):
    filename = title.removeprefix("File:").replace(" ", "_")
    destination = OUT_DIR / filename

    if destination.exists() and destination.stat().st_size:
        print(f"Skip existing: {filename}")
        return

    with session.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with destination.open("wb") as file:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    file.write(chunk)
    print(f"Downloaded: {filename}")


def main():
    OUT_DIR.mkdir(exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    titles = get_soundtrack_titles(session)
    file_urls = get_file_urls(session, titles)

    for title in titles:
        url = file_urls.get(title)
        if url:
            download_file(session, title, url)

    print(f"Done: {len(file_urls)} files in {OUT_DIR}")


if __name__ == "__main__":
    main()
