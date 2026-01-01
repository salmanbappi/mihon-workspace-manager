import json
import os
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

PACKAGE_NAME_REGEX = re.compile(r"package: name='([^']+)'")
VERSION_CODE_REGEX = re.compile(r"versionCode='([^']+)'")
VERSION_NAME_REGEX = re.compile(r"versionName='([^']+)'")
IS_NSFW_REGEX = re.compile(r"'tachiyomi.extension.nsfw' value='([^']+)'")
APPLICATION_LABEL_REGEX = re.compile(r"^application-label:'([^']+)'", re.MULTILINE)
APPLICATION_ICON_320_REGEX = re.compile(r"^application-icon-320:'([^']+)'", re.MULTILINE)
LANGUAGE_REGEX = re.compile(r"tachiyomi-([^.]+)")

# Modified for Termux/System aapt
AAPT_CMD = "aapt"

REPO_DIR = Path("../published-repo")
REPO_APK_DIR = REPO_DIR / "apk"
REPO_ICON_DIR = REPO_DIR / "icon"

REPO_ICON_DIR.mkdir(parents=True, exist_ok=True)

if not os.path.exists("output.json"):
    print("Error: output.json not found. Run Inspector.jar first.")
    exit(1)

with open("output.json", encoding="utf-8") as f:
    inspector_data = json.load(f)

index_min_data = []

print(f"Scanning APKs in {REPO_APK_DIR}...")

for apk in REPO_APK_DIR.iterdir():
    if not apk.name.endswith(".apk"):
        continue
        
    print(f"Processing {apk.name}...")
    try:
        badging = subprocess.check_output(
            [
                AAPT_CMD,
                "dump",
                "--include-meta-data",
                "badging",
                str(apk),
            ]
        ).decode()
    except subprocess.CalledProcessError as e:
        print(f"Error processing {apk.name}: {e}")
        continue

    package_info = next(x for x in badging.splitlines() if x.startswith("package: "))
    package_name = PACKAGE_NAME_REGEX.search(package_info)[1]
    
    # Handle icon extraction
    try:
        application_icon_match = APPLICATION_ICON_320_REGEX.search(badging)
        if application_icon_match:
            application_icon = application_icon_match[1]
            with ZipFile(apk) as z, z.open(application_icon) as i, (
                REPO_ICON_DIR / f"{package_name}.png"
            ).open("wb") as f:
                f.write(i.read())
        else:
            print(f"Warning: No 320px icon found for {apk.name}")
    except Exception as e:
        print(f"Warning: Could not extract icon for {apk.name}: {e}")

    # Determine language
    try:
        language = LANGUAGE_REGEX.search(apk.name)[1]
    except:
        language = "all" # Fallback

    if package_name in inspector_data:
        sources = inspector_data[package_name]
    else:
        print(f"Warning: No inspector data found for {package_name} in output.json")
        sources = []

    if len(sources) == 1:
        source_language = sources[0].get("lang", language)

        if (
            source_language != language
            and source_language not in {"all", "other"}
            and language not in {"all", "other"}
        ):
            language = source_language

    common_data = {
        "name": APPLICATION_LABEL_REGEX.search(badging)[1] if APPLICATION_LABEL_REGEX.search(badging) else package_name,
        "pkg": package_name,
        "apk": apk.name,
        "lang": language,
        "code": int(VERSION_CODE_REGEX.search(package_info)[1]),
        "version": VERSION_NAME_REGEX.search(package_info)[1],
        "nsfw": int(IS_NSFW_REGEX.search(badging)[1]) if IS_NSFW_REGEX.search(badging) else 0,
    }
    min_data = {
        **common_data,
        "sources": [],
    }

    for source in sources:
        min_data["sources"].append(
            {
                "name": source.get("name", "Unknown"),
                "lang": source.get("lang", "en"),
                "id": source.get("id", ""),
                "baseUrl": source.get("baseUrl", ""),
                "versionId": source.get("versionId", 1),
            }
        )

    index_min_data.append(min_data)

output_path = REPO_DIR.joinpath("index.min.json")
with output_path.open("w", encoding="utf-8") as index_file:
    json.dump(index_min_data, index_file, ensure_ascii=False, separators=(",", ":"))

print(f"Successfully generated {output_path} with {len(index_min_data)} entries.")
