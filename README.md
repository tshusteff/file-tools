# file-tools

Parse `.html` / `.htm` files and write a CSV report. Safe to run from cron or Windows Task Scheduler.

## Setup

```powershell
cd $HOME\file-tools
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Drop HTML files in `inbox\` (subfolders are scanned by default), or fetch a page first:

```powershell
python parse_html.py --url https://example.com --input inbox --output output\html_extract.csv
```

`--url` can be repeated. `download_url()` uses GNU wget when it is on PATH. This Windows machine usually has no GNU wget (`wget` is a PowerShell alias), so the function falls back to `curl.exe`.

## Run

```powershell
python parse_html.py --input inbox --output output\html_extract.csv
```

Extract HTML tables to extra CSVs as well:

```powershell
python parse_html.py --input inbox --output output\html_extract.csv --tables
```

CSV columns: `source_file`, `title`, `canonical_url`, `meta_description`, `meta_keywords`, `h1`, `headings`, `links`, `emails`, `word_count`, `text_preview`, `parsed_at`.

Exit code `0` means every file parsed; `1` means at least one file failed (check `output\parse_html.log`).

## Schedule (Windows)

Task Scheduler → Create Task → Action: Start a program

- Program: `C:\Users\tamar\file-tools\.venv\Scripts\python.exe`
- Arguments: `parse_html.py --input inbox --output output\html_extract.csv`
- Start in: `C:\Users\tamar\file-tools`

On Linux/macOS cron (hourly):

```cron
0 * * * * /path/to/file-tools/.venv/bin/python /path/to/file-tools/parse_html.py --input /path/to/file-tools/inbox --output /path/to/file-tools/output/html_extract.csv
```
