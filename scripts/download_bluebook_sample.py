import csv
import json
import random
import re
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

CATALOG = Path("catalog-export-597821-repaired.json")
OUTPUT = Path("samples")
MANIFEST = Path("bluebook_sample_50.csv")

# Reproducible sampling
SEED = 42

# Number of cases per decade
QUOTAS = {
    1940: 10,
    1950: 20,
    1960: 20,
}

MIN_IMAGES = 2
MAX_IMAGES = 15
MAX_FILE_BYTES = 30 * 1024 * 1024
MAX_ATTEMPTS = 3


def get_decade(title):
    years = re.findall(r"\b(19[4-6]\d)\b", title)

    if not years:
        return None

    year = int(years[-1])

    if 1947 <= year <= 1969:
        return (year // 10) * 10

    return None


def valid_case(record):
    title = record.get("title") or ""
    objects = record.get("digitalObjects") or []

    if not isinstance(objects, list):
        return False

    if "[BLANK]" in title.upper():
        return False

    if "[ILLEGIBLE]" in title.upper():
        return False

    if not (MIN_IMAGES <= len(objects) <= MAX_IMAGES):
        return False

    if get_decade(title) not in QUOTAS:
        return False

    if not isinstance(record.get("naId"), int):
        return False

    # Avoid cases that have already been downloaded.
    if (OUTPUT / str(record["naId"])).exists():
        return False

    # Require downloadable JPG object URLs.
    for obj in objects:
        if not isinstance(obj, dict):
            return False

        url = obj.get("objectUrl") or ""
        parsed = urlparse(url)

        if (
            parsed.scheme != "https"
            or parsed.hostname != "catalog.archives.gov"
            or not parsed.path.lower().endswith(".jpg")
        ):
            return False

    return True


def download_image(url, destination):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "UAP-Oracle-Research/1.0"},
    )

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            # Never follow redirects to unrelated hosts.
            class SafeRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    parsed = urlparse(newurl)
                    if (
                        parsed.scheme != "https"
                        or parsed.hostname != "catalog.archives.gov"
                    ):
                        raise ValueError(f"Unsafe redirect: {newurl}")
                    return super().redirect_request(
                        req, fp, code, msg, headers, newurl
                    )

            opener = urllib.request.build_opener(SafeRedirect)

            temp = destination.with_suffix(".part")

            with opener.open(request, timeout=60) as response:
                data = response.read(MAX_FILE_BYTES + 1)

            if len(data) > MAX_FILE_BYTES:
                raise ValueError("Image exceeds configured size limit")

            if not data.startswith(b"\xff\xd8\xff"):
                raise ValueError("Downloaded file is not a JPEG")

            temp.write_bytes(data)
            temp.replace(destination)
            return len(data)

        except Exception as exc:
            temp = destination.with_suffix(".part")
            temp.unlink(missing_ok=True)

            if attempt == MAX_ATTEMPTS:
                raise RuntimeError(f"Failed: {url}: {exc}") from exc

            time.sleep(2 * attempt)


def main():
    OUTPUT.mkdir(exist_ok=True)

    print("Loading catalog...")
    records = json.loads(CATALOG.read_text())

    rng = random.Random(SEED)
    selected = []

    for decade, quota in QUOTAS.items():
        candidates = [
            record for record in records
            if valid_case(record)
            and get_decade(record["title"]) == decade
        ]

        candidates.sort(key=lambda r: r["naId"])

        if len(candidates) < quota:
            raise RuntimeError(
                f"Not enough {decade}s candidates: "
                f"{len(candidates)} available, {quota} needed"
            )

        chosen = rng.sample(candidates, quota)
        selected.extend(chosen)

        print(f"{decade}s: selected {len(chosen)} cases")

    print(f"\nSelected {len(selected)} cases.")

    # Save the selection before downloading so it is reproducible.
    with MANIFEST.open("w", newline="") as handle:
        writer = csv.writer(handle)

        writer.writerow([
            "naid",
            "decade",
            "title",
            "image_count",
            "status",
        ])

        for record in selected:
            writer.writerow([
                record["naId"],
                get_decade(record["title"]),
                record["title"],
                len(record["digitalObjects"]),
                "selected",
            ])

    print(f"Selection saved to {MANIFEST}\n")

    successful = 0
    failed = 0

    for index, record in enumerate(selected, start=1):
        case_id = record["naId"]
        title = record["title"]
        objects = record["digitalObjects"]

        folder = OUTPUT / str(case_id)
        folder.mkdir(exist_ok=True)

        # Preserve the complete source catalog record.
        metadata = folder / "metadata.json"

        if not metadata.exists():
            metadata.write_text(
                json.dumps(record, indent=2, ensure_ascii=False)
            )

        print(
            f"[{index}/{len(selected)}] "
            f"{case_id} — {title} "
            f"({len(objects)} images)"
        )

        case_ok = True

        for page_number, obj in enumerate(objects, start=1):
            destination = folder / f"page-{page_number:03d}.jpg"

            if destination.exists() and destination.stat().st_size > 0:
                print(f"  Page {page_number}: already exists")
                continue

            try:
                size = download_image(obj["objectUrl"], destination)

                print(
                    f"  Page {page_number}: "
                    f"{size / 1024 / 1024:.2f} MB"
                )

            except Exception as exc:
                case_ok = False
                print(f"  ERROR page {page_number}: {exc}")

        if case_ok:
            successful += 1
        else:
            failed += 1

        print()

    print("=" * 50)
    print("DOWNLOAD SUMMARY")
    print(f"Cases selected:   {len(selected)}")
    print(f"Cases completed:  {successful}")
    print(f"Cases incomplete: {failed}")
    print(f"Output directory: {OUTPUT.resolve()}")
    print(f"Inventory:        {MANIFEST.resolve()}")


if __name__ == "__main__":
    main()
