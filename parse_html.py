#!/usr/bin/env python3
"""Parse HTML files and write extracted fields to CSV. Designed for cron / Task Scheduler."""

from __future__ import annotations

import argparse
import csv
import logging
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

from bs4 import BeautifulSoup

HTML_SUFFIXES = {".html", ".htm"}
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

CSV_FIELDS = [
    "source_file",
    "title",
    "canonical_url",
    "meta_description",
    "meta_keywords",
    "h1",
    "headings",
    "links",
    "emails",
    "word_count",
    "text_preview",
    "parsed_at",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract fields from HTML files into a CSV report."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("inbox"),
        help="Folder to scan for .html / .htm files (default: inbox)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output") / "html_extract.csv",
        help="CSV path to write (default: output/html_extract.csv)",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=Path("output") / "parse_html.log",
        help="Log file path (default: output/parse_html.log)",
    )
    parser.add_argument(
        "--tables",
        action="store_true",
        help="Also write each HTML table to a CSV next to the main report",
    )
    parser.add_argument(
        "--preview-chars",
        type=int,
        default=300,
        help="Length of text_preview column (default: 300)",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        default=True,
        help="Scan subfolders (default: on)",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_false",
        dest="recursive",
        help="Only scan the top-level input folder",
    )
    parser.add_argument(
        "--url",
        action="append",
        default=[],
        help="Download this URL with wget into --input before parsing. Repeatable.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Seconds to wait for each wget download (default: 30)",
    )
    return parser.parse_args()


def _filename_from_url(url: str) -> str:
    path = unquote(urlparse(url).path)
    name = Path(path).name
    if not name or name in {".", ".."}:
        name = "index.html"
    if Path(name).suffix.lower() not in HTML_SUFFIXES:
        name = f"{name}.html"
    safe = re.sub(r"[^\w.\-]+", "_", name)
    return safe or "download.html"


def _wget_command() -> list[str]:
    """Return the wget (or Windows curl.exe fallback) command prefix."""
    for candidate in ("wget", "wget.exe"):
        path = shutil.which(candidate)
        if path:
            return [path]
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        logging.warning("GNU wget not found; using %s instead", curl)
        return [curl]
    raise FileNotFoundError(
        "wget was not found on PATH. Install GNU Wget, or add curl.exe."
    )


def download_url(url: str, dest_dir: Path, timeout: int = 30) -> Path:
    """Fetch a URL with wget and save it under dest_dir. Returns the file path."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Only http(s) URLs are allowed: {url}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / _filename_from_url(url)

    tool = _wget_command()
    name = Path(tool[0]).stem.lower()
    if name == "wget":
        cmd = [
            *tool,
            "--quiet",
            f"--timeout={timeout}",
            "--tries=3",
            "-O",
            str(dest),
            url,
        ]
    else:
        # curl.exe on Windows: curl is also a PowerShell alias, so prefer curl.exe.
        cmd = [
            *tool,
            "--silent",
            "--show-error",
            "--fail",
            "--location",
            "--max-time",
            str(timeout),
            "-o",
            str(dest),
            url,
        ]

    logging.info("Downloading %s -> %s", url, dest)
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        stderr = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(
            f"Download failed for {url} (exit {result.returncode}): {stderr}"
        )
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError(f"Download produced an empty file: {dest}")
    return dest


def setup_logging(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def find_html_files(root: Path, recursive: bool) -> list[Path]:
    if not root.exists():
        raise FileNotFoundError(f"Input folder does not exist: {root}")
    if recursive:
        files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in HTML_SUFFIXES]
    else:
        files = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in HTML_SUFFIXES]
    return sorted(files)


def meta_content(soup: BeautifulSoup, *names: str) -> str:
    for name in names:
        tag = soup.find("meta", attrs={"name": name}) or soup.find(
            "meta", attrs={"property": name}
        )
        if tag and tag.get("content"):
            return tag["content"].strip()
    return ""


def canonical_url(soup: BeautifulSoup) -> str:
    link = soup.find("link", rel=lambda value: value and "canonical" in value.lower())
    if link and link.get("href"):
        return link["href"].strip()
    og = soup.find("meta", attrs={"property": "og:url"})
    if og and og.get("content"):
        return og["content"].strip()
    return ""


def visible_text(soup: BeautifulSoup) -> str:
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def parse_html_file(path: Path, preview_chars: int) -> dict[str, str]:
    html = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")

    title = soup.title.get_text(strip=True) if soup.title else ""
    h1_tags = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]
    headings = [
        f"{tag.name}:{tag.get_text(' ', strip=True)}"
        for tag in soup.find_all(["h1", "h2", "h3"])
        if tag.get_text(strip=True)
    ]
    hrefs = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href and href not in hrefs:
            hrefs.append(href)

    text = visible_text(soup)
    emails = sorted(set(EMAIL_RE.findall(text)))

    return {
        "source_file": str(path),
        "title": title,
        "canonical_url": canonical_url(soup),
        "meta_description": meta_content(soup, "description", "og:description"),
        "meta_keywords": meta_content(soup, "keywords"),
        "h1": " | ".join(h1_tags),
        "headings": " | ".join(headings),
        "links": " | ".join(hrefs),
        "emails": " | ".join(emails),
        "word_count": str(len(text.split()) if text else 0),
        "text_preview": text[:preview_chars],
        "parsed_at": datetime.now(timezone.utc).isoformat(),
    }


def write_tables(path: Path, tables_dir: Path) -> int:
    html = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    written = 0
    for index, table in enumerate(tables, start=1):
        rows = []
        for tr in table.find_all("tr"):
            cells = [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
            if cells:
                rows.append(cells)
        if not rows:
            continue
        out = tables_dir / f"{path.stem}_table_{index}.csv"
        width = max(len(row) for row in rows)
        with out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            for row in rows:
                writer.writerow(row + [""] * (width - len(row)))
        written += 1
    return written


def main() -> int:
    args = parse_args()
    setup_logging(args.log)

    for url in args.url:
        try:
            download_url(url, args.input, timeout=args.timeout)
        except Exception:
            logging.exception("Failed to download %s", url)
            return 1

    try:
        files = find_html_files(args.input, args.recursive)
    except FileNotFoundError as exc:
        logging.error("%s", exc)
        return 1

    if not files:
        logging.warning("No HTML files found in %s", args.input.resolve())

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    failures = 0
    table_count = 0

    for path in files:
        try:
            rows.append(parse_html_file(path, args.preview_chars))
            logging.info("Parsed %s", path)
            if args.tables:
                tables_dir = args.output.parent / "tables"
                tables_dir.mkdir(parents=True, exist_ok=True)
                table_count += write_tables(path, tables_dir)
        except Exception:
            failures += 1
            logging.exception("Failed to parse %s", path)

    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    logging.info(
        "Wrote %s rows to %s (%s table CSV(s), %s failure(s))",
        len(rows),
        args.output,
        table_count,
        failures,
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
