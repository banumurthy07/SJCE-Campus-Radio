import json
import subprocess
import urllib.request
import urllib.parse
import hashlib
import csv
import html
import shutil
import time
import re
from pathlib import Path

ROOT = Path.cwd()
MUSIC = ROOT / "music"
EVIDENCE = ROOT.parent / "evidence"
TEMP = ROOT.parent / "music-downloads"

TEMP.mkdir(exist_ok=True)
EVIDENCE.mkdir(exist_ok=True)

TARGET = 83 * 60
added = 0
deadline = time.monotonic() + 20 * 60

def get_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SJCE-CampusRadio/1.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def probe(p):
    data = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries",
        "format=duration:format_tags=title,artist",
        "-of", "json", str(p)
    ])
    return json.loads(data)["format"]

def normalize(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

def license_ok(url):
    if not isinstance(url, str):
        return False
    return bool(re.fullmatch(
        r"https?://creativecommons\.org/"
        r"(publicdomain/zero/1\.0|licenses/by/[0-9.]+)/?",
        url.strip()
    ))

seen_hashes = set()
seen_titles = set()

for p in MUSIC.glob("*.mp3"):
    seen_hashes.add(hashlib.sha256(
        p.read_bytes()).hexdigest())
    try:
        tags = probe(p).get("tags", {})
        title = tags.get("title", p.stem)
        seen_titles.add(normalize(title))
    except Exception:
        pass

manifest = EVIDENCE / "additional-music-licenses.csv"

fields = [
    "filename", "title", "artist",
    "license", "source", "duration_seconds"
]

records = []

if manifest.exists():
    with manifest.open() as f:
        records = list(csv.DictReader(f))
    added = sum(
        float(r["duration_seconds"])
        for r in records
        if (MUSIC / r["filename"]).exists()
    )

def save_records():
    with manifest.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


query = 'mediatype:audio AND collection:netlabels AND licenseurl:http*by*'

params = urllib.parse.urlencode({
    "q": query,
    "fl[]": "identifier",
    "rows": 100,
    "output": "json"
})

print("Searching licensed music...", flush=True)

data = get_json(
    "https://archive.org/advancedsearch.php?" + params
)

if "response" not in data:
    print("API error:", json.dumps(data, indent=2))
    raise SystemExit(1)

items = data["response"]["docs"]

print("Candidate collections:", len(items), flush=True)

for item in items:
    if added >= TARGET or time.monotonic() >= deadline:
        break

    ident = item["identifier"]

    try:
        meta = get_json(
            "https://archive.org/metadata/" +
            urllib.parse.quote(ident)
        )
    except Exception as e:
        print("Metadata unavailable:", ident, e)
        continue

    md = meta.get("metadata", {})
    license_url = md.get("licenseurl", "")

    if not license_ok(license_url):
        continue

    artist = md.get("creator")

    if isinstance(artist, list):
        artist = ", ".join(artist)

    if not artist:
        continue

    print("\nCollection:", ident, flush=True)
    print("Artist:", artist, flush=True)
    print("License:", license_url, flush=True)

    files = [
        f for f in meta.get("files", [])
        if f.get("name", "").lower().endswith(".mp3")
        and not f.get("private")
    ]

    files.sort(key=lambda f: int(f.get("size") or 0))

    for file in files:
        if added >= TARGET or time.monotonic() >= deadline:
            break

        name = file["name"]
        size = int(file.get("size") or 0)

        if size < 100000 or size > 30000000:
            continue

        title = file.get("title", Path(name).stem)
        key = normalize(title)

        if key in seen_titles:
            continue

        uid = hashlib.sha256(
            (ident + "/" + name).encode()
        ).hexdigest()[:16]

        tmp = TEMP / (uid + ".part")
        converted = TEMP / (uid + ".mp3")
        final = MUSIC / ("cc_" + uid + ".mp3")

        if final.exists():
            continue

        url = (
            "https://archive.org/download/" +
            urllib.parse.quote(ident) + "/" +
            urllib.parse.quote(name)
        )

        print("Downloading:", title, flush=True)

        remaining = max(
            1, int(deadline - time.monotonic())
        )

        result = subprocess.run([
            "curl", "-L", "--fail", "-sS",
            "--connect-timeout", "10",
            "--max-time", str(min(90, remaining)),
            "-o", str(tmp), url
        ])

        if result.returncode != 0:
            tmp.unlink(missing_ok=True)
            continue

        if tmp.stat().st_size != size:
            tmp.unlink(missing_ok=True)
            continue

        try:
            info = probe(tmp)
            duration = float(info["duration"])
            tags = info.get("tags", {})
            title = tags.get("title", title)
            key = normalize(title)

            digest = hashlib.sha256(
                tmp.read_bytes()
            ).hexdigest()

            if (duration < 60 or
                digest in seen_hashes or
                key in seen_titles):
                tmp.unlink(missing_ok=True)
                continue

            result = subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-xerror", "-i", str(tmp),
                "-vn", "-c:a", "libmp3lame",
                "-b:a", "128k",
                "-metadata", "title=" + title,
                "-metadata", "artist=" + artist,
                "-metadata",
                "copyright=" + license_url,
                str(converted)
            ])

            if result.returncode != 0:
                raise ValueError("Conversion failed")

            duration = float(probe(converted)["duration"])

            record = {
                "filename": final.name,
                "title": title,
                "artist": artist,
                "license": license_url,
                "source": "https://archive.org/details/" + ident,
                "duration_seconds": round(duration, 2)
            }

            records.append(record)
            save_records()

            converted.rename(final)

            seen_hashes.add(digest)
            seen_titles.add(key)
            added += duration

            print(
                f"IMPORTED: {title} | "
                f"{duration/60:.2f} min | "
                f"Additional: {added/60:.2f} min",
                flush=True
            )

            # Save a separate attribution page.
            rows = []
            for r in records:
                rows.append(
                    "<tr>" + "".join(
                        "<td>" + html.escape(str(r[k])) +
                        "</td>" for k in fields
                    ) + "</tr>"
                )

            (ROOT / "additional-credits.html").write_text(
                "<html><head><title>Additional Music Credits"
                "</title></head><body>"
                "<h1>SJCE Campus Radio - Additional Credits</h1>"
                "<p>Audio transcoded to 128 kbps MP3.</p>"
                "<table border='1'><tr>" +
                "".join("<th>" + k + "</th>" for k in fields) +
                "</tr>" + "".join(rows) +
                "</table></body></html>"
            )

        except Exception as e:
            print("Skipped:", title, e, flush=True)

        finally:
            tmp.unlink(missing_ok=True)
            converted.unlink(missing_ok=True)

        time.sleep(1)

print("\n===== COLLECTION RESULTS =====")
print("Additional minutes:", round(added/60, 2))
print("Combined minutes:", round(37.74 + added/60, 2))
print("New tracks:", len(records))

report = (
    f"Original music: 37.74 minutes\n"
    f"Additional music: {added/60:.2f} minutes\n"
    f"Combined: {37.74 + added/60:.2f} minutes\n"
    f"Additional track records: {len(records)}\n"
)

(EVIDENCE / "final-music-duration.txt").write_text(report)

subprocess.run([
    "campusradio", "telnet", "music.reload"
])

subprocess.run(["campusradio", "check"])

if added/60 + 37.74 >= 120:
    print("SUCCESS: Duration target reached.")
else:
    print("PARTIAL: More licensed music required.")
