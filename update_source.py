#!/usr/bin/env python3
"""
Builds an AltStore / SideStore source (source.json) from an app's GitHub Releases,
so BariStore, SideStore or AltStore can offer one-tap updates.

Pre-releases are included (all Nuvio + IPTV iOS builds are marked as pre-release).
Each new .ipa is downloaded once to read its real version, build number and
bundle ID from Info.plist; the result is cached in .cache.json.

Settings: config.json next to this script. Only the Python standard library is used.
"""

import json
import os
import plistlib
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "config.json"
SOURCE_FILE = ROOT / "source.json"
CACHE_FILE = ROOT / ".cache.json"
API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

DEFAULTS = {
    "upstream": "CoreyHayward/NuvioPlusIPTV-IOS",
    "sourceName": "Nuvio + IPTV (iOS builds)",
    "sourceSubtitle": "Unofficial auto-updating source for the Nuvio + IPTV iOS releases",
    "appName": "",
    "developerName": "CoreyHayward",
    "appSubtitle": "Nuvio with Live TV, catch-up and your provider's films and series",
    "appDescription": "Nuvio + IPTV for iPhone and iPad. Builds come straight from the GitHub Releases of CoreyHayward/NuvioPlusIPTV-IOS.",
    "iconURL": "https://github.com/CoreyHayward.png",
    "tintColor": "#6E56CF",
    "category": "entertainment",
    "includePrereleases": True,
    "preferFull": True,
    "assetMatch": "",
    "keepVersions": 5,
}


def log(*args):
    print(*args, flush=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def make_request(url, accept="application/vnd.github+json", with_token=False):
    headers = {"Accept": accept, "User-Agent": "nuvio-altsource-updater"}
    if with_token and TOKEN:  # only for the GitHub API, never for downloads
        headers["Authorization"] = f"Bearer {TOKEN}"
    return urllib.request.Request(url, headers=headers)


def get_json(url):
    with urllib.request.urlopen(make_request(url, with_token=True), timeout=60) as r:
        return json.load(r)


def pick_asset(assets, cfg):
    ipas = [a for a in assets if str(a.get("name", "")).lower().endswith(".ipa")]
    if not ipas:
        return None
    if cfg.get("assetMatch"):
        ipas = [a for a in ipas if re.search(cfg["assetMatch"], a["name"], re.I)]
        if not ipas:
            return None
    elif cfg.get("preferFull") and len(ipas) > 1:
        full = [a for a in ipas if re.search(r"full", a["name"], re.I)]
        ipas = full or ipas
    return sorted(ipas, key=lambda a: a["name"])[0]


def version_from_tag(tag):
    m = re.search(r"v?(\d+\.\d+(?:\.\d+)?(?:-[0-9A-Za-z.]+?)?)(?:-build(\d+))?$", tag or "")
    return (m.group(1), m.group(2) or "") if m else ("", "")


def read_ipa_info(url):
    """Download an .ipa and read the main app's Info.plist."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "app.ipa"
        with urllib.request.urlopen(make_request(url, "application/octet-stream"), timeout=900) as r, \
                open(path, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        with zipfile.ZipFile(path) as z:
            plists = [n for n in z.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
            if not plists:
                raise ValueError("no Payload/<App>.app/Info.plist inside the IPA")
            info = plistlib.loads(z.read(plists[0]))
    privacy = {k: v for k, v in info.items()
               if k.startswith("NS") and k.endswith("UsageDescription") and isinstance(v, str)}
    return {
        "bundleIdentifier": info.get("CFBundleIdentifier") or "",
        "version": str(info.get("CFBundleShortVersionString") or ""),
        "buildVersion": str(info.get("CFBundleVersion") or ""),
        "minOSVersion": str(info.get("MinimumOSVersion") or ""),
        "displayName": info.get("CFBundleDisplayName") or info.get("CFBundleName") or "",
        "privacy": privacy,
    }


def trim_notes(text, limit=1500):
    text = re.sub(r"\r\n?", "\n", text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def main():
    cfg = {**DEFAULTS, **load_json(CONFIG_FILE, {})}
    cache = load_json(CACHE_FILE, {})
    upstream = cfg["upstream"]

    try:
        releases = get_json(f"{API}/repos/{upstream}/releases?per_page=30")
    except urllib.error.URLError as err:
        log(f"Could not read the releases of {upstream}: {err}")
        return 1

    releases = [r for r in releases if not r.get("draft")
                and (cfg["includePrereleases"] or not r.get("prerelease"))]
    releases.sort(key=lambda r: r.get("published_at") or r.get("created_at") or "", reverse=True)

    versions = []
    bundle_id = ""
    latest_info = None
    for rel in releases:
        if len(versions) >= int(cfg["keepVersions"]):
            break
        asset = pick_asset(rel.get("assets", []), cfg)
        if not asset:
            continue
        url = asset["browser_download_url"]
        info = cache.get(url)
        if info is None:
            log(f"Reading {asset['name']} from {rel.get('tag_name')} …")
            try:
                info = read_ipa_info(url)
            except Exception as err:  # keep going with the other releases
                log(f"  skipped: {err}")
                continue
            cache[url] = info
        if not bundle_id:
            bundle_id = info["bundleIdentifier"]
            latest_info = info
        if info["bundleIdentifier"] and info["bundleIdentifier"] != bundle_id:
            continue  # a different app; don't mix it into the same listing
        tag_version, tag_build = version_from_tag(rel.get("tag_name", ""))
        entry = {
            "version": info["version"] or tag_version or rel.get("tag_name", ""),
            "buildVersion": info["buildVersion"] or tag_build,
            "date": rel.get("published_at") or rel.get("created_at"),
            "localizedDescription": trim_notes(rel.get("body") or rel.get("name") or ""),
            "downloadURL": url,
            "size": asset.get("size", 0),
        }
        if info["minOSVersion"]:
            entry["minOSVersion"] = info["minOSVersion"]
        versions.append(entry)

    if not versions:
        log(f"No releases with an .ipa found in {upstream}; source.json left unchanged.")
        return 1
    if not bundle_id:
        log("The newest IPA has no CFBundleIdentifier; source.json left unchanged.")
        return 1

    # Only remember what is still listed, so the cache doesn't grow forever.
    listed = {v["downloadURL"] for v in versions}
    cache = {k: v for k, v in cache.items() if k in listed}

    latest = versions[0]
    app = {
        "name": cfg["appName"] or latest_info["displayName"] or "Nuvio + IPTV",
        "bundleIdentifier": bundle_id,
        "developerName": cfg["developerName"],
        "subtitle": cfg["appSubtitle"],
        "localizedDescription": cfg["appDescription"],
        "iconURL": cfg["iconURL"],
        "tintColor": cfg["tintColor"],
        "category": cfg["category"],
        "screenshots": [],
        "versions": versions,
        "appPermissions": {"entitlements": [], "privacy": latest_info["privacy"]},
        # Older AltStore / SideStore versions read these top-level fields.
        "version": latest["version"],
        "versionDate": latest["date"],
        "versionDescription": latest["localizedDescription"],
        "downloadURL": latest["downloadURL"],
        "size": latest["size"],
    }

    repo = os.environ.get("GITHUB_REPOSITORY", "")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    owner, _, name = repo.partition("/")
    identifier = f"io.github.{owner}.{name}".lower() if repo else "local.nuvio-iptv-source"
    identifier = re.sub(r"[^a-z0-9.\-]", "-", identifier)

    source = {
        "name": cfg["sourceName"],
        "identifier": identifier,
        "subtitle": cfg["sourceSubtitle"],
        "description": cfg["appDescription"],
        "iconURL": cfg["iconURL"],
        "website": f"https://github.com/{upstream}",
        "tintColor": cfg["tintColor"],
        "apps": [app],
        "news": [],
    }
    if repo:
        source["sourceURL"] = f"https://raw.githubusercontent.com/{repo}/{branch}/source.json"

    new_text = json.dumps(source, indent=2, ensure_ascii=False) + "\n"
    old_text = SOURCE_FILE.read_text(encoding="utf-8") if SOURCE_FILE.exists() else ""
    CACHE_FILE.write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if new_text == old_text:
        log(f"Up to date: {app['name']} {latest['version']} ({latest['buildVersion']}).")
    else:
        SOURCE_FILE.write_text(new_text, encoding="utf-8")
        log(f"Updated: {app['name']} {latest['version']} ({latest['buildVersion']}), {len(versions)} version(s) listed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
