#!/usr/bin/env python3
"""
Publish an Android app to Onyz Store (catalog: MeerTech0/Onyz-Data).
The store app merges Onyz-Data's apps.json into its catalog on every refresh,
so a new listing goes live within minutes — NO store rebuild/reinstall ever.

Usage:
  GITHUB_TOKEN=... python3 publish_app.py https://github.com/Owner/Repo [--dry-run]
        [--id slug] [--name NAME] [--category Media] [--author "Terz Team"]
        [--keyword Terz-v] [--description "..."]

What it auto-detects from the repo:
  name/description/icon/screenshots  -> fastlane metadata (fallback: README)
  packageName                        -> applicationId in app/build.gradle(.kts)
  releaseKeyword                     -> common prefix of .apk release assets
"""
import argparse, base64, json, os, re, sys, urllib.request, urllib.error

API = "https://api.github.com"
DATA_REPO = "MeerTech0/Onyz-Data"
TOKEN = os.environ.get("GITHUB_TOKEN", "")


def gh(url, method="GET", payload=None):
    req = urllib.request.Request(
        url if url.startswith("http") else API + url,
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "onyz-publish",
                 **({"Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def raw(repo, path):
    try:
        return urllib.request.urlopen(
            f"https://raw.githubusercontent.com/{repo}/HEAD/{path}", timeout=30).read().decode("utf-8", "replace")
    except Exception:
        return None


def contents(repo, path):
    try:
        return gh(f"{API}/repos/{repo}/contents/{path}")
    except Exception:
        return None


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def detect(repo, args):
    meta = {}
    fl = "fastlane/metadata/android/en-US"

    meta["name"] = args.name or (raw(repo, f"{fl}/title.txt") or "").strip() or repo.split("/")[1]
    short = (raw(repo, f"{fl}/short_description.txt") or "").strip()
    full = (raw(repo, f"{fl}/full_description.txt") or "").strip()
    readme = raw(repo, "README.md") or ""
    meta["description"] = args.description or short or (full.split("\n")[0] if full else "") \
        or next((l.strip("# ").strip() for l in readme.splitlines() if l.strip() and not l.startswith("#")), "")

    # icon: fastlane icon -> first README image
    icon = f"https://raw.githubusercontent.com/{repo}/HEAD/{fl}/images/icon.png"
    try:
        urllib.request.urlopen(icon, timeout=15)
    except Exception:
        m = re.search(r"!\[[^\]]*\]\(([^)]+)\)|<img[^>]+src=[\"']([^\"']+)", readme)
        icon = (m.group(1) or m.group(2)) if m else ""
    meta["icon"] = icon

    # screenshots: images/screenshots or images/phoneScreenshots
    shots = []
    for folder in ("screenshots", "phoneScreenshots"):
        listing = contents(repo, f"{fl}/images/{folder}")
        if isinstance(listing, list):
            shots = [f"https://raw.githubusercontent.com/{repo}/HEAD/{fl}/images/{folder}/{x['name']}"
                     for x in listing if x["name"].lower().endswith((".png", ".jpg", ".webp"))]
            if shots:
                break
    meta["screenshots"] = shots

    # packageName from gradle
    pkg = ""
    for g in ("app/build.gradle.kts", "app/build.gradle"):
        t = raw(repo, g)
        if t:
            m = re.search(r"""applicationId\s*=?\s*["']([\w.]+)["']""", t)
            if m:
                pkg = m.group(1)
                break
    meta["packageName"] = pkg

    # releases -> keyword
    try:
        rel = gh(f"{API}/repos/{repo}/releases?per_page=10")
    except Exception:
        rel = []
    apks = [a["name"] for r in rel for a in r.get("assets", []) if a["name"].lower().endswith(".apk")]
    if args.keyword:
        kw = args.keyword
    elif apks:
        kw = re.split(r"[-_]v?\d", os.path.splitext(apks[0])[0])[0].rstrip("-_") or "apk"
    else:
        kw = "apk"
    meta["releaseKeyword"] = kw
    meta["matched"] = [a for a in apks if re.search(kw, a, re.I)]
    meta["versions"] = [r["tag_name"] for r in rel[:3]]
    # resolved facts for a fully-installable listing (version / size / direct download)
    best = next((a for r in rel if not r.get("prerelease")
                 for a in r.get("assets", []) if a["name"] in meta["matched"]), None)
    if best:
        owner_rel = next(r for r in rel if best in r.get("assets", []))
        meta["latest"] = {"ver": owner_rel["tag_name"].lstrip("v"),
                          "url": best["browser_download_url"],
                          "size": f"{round(best['size'] / 1048576)} MB"}
    else:
        meta["latest"] = None
    return meta


def build_entry(repo, meta, args):
    latest = meta.get("latest") or {}
    return {
        "id": args.id or slugify(meta["name"]),
        "name": meta["name"],
        "description": meta["description"],
        "icon": meta["icon"],
        "version": latest.get("ver", "Latest"),
        "latestVersion": latest.get("ver", "Latest"),
        "downloadUrl": latest.get("url", "#"),
        "repoUrl": f"https://github.com/{repo}",
        "githubRepo": repo,
        "gitlabRepo": "", "codebergRepo": "", "gitlabDomain": "",
        "releaseKeyword": meta["releaseKeyword"],
        "packageName": meta["packageName"],
        "category": args.category,
        "platform": "Android",
        "size": latest.get("size", "Varies"),
        "author": args.author or repo.split("/")[0],
        "screenshots": meta["screenshots"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="https://github.com/Owner/Repo or Owner/Repo")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--id"); ap.add_argument("--name"); ap.add_argument("--category", default="Utility")
    ap.add_argument("--author"); ap.add_argument("--keyword"); ap.add_argument("--description")
    args = ap.parse_args()
    repo = re.sub(r"https?://github\.com/", "", args.repo).strip("/")

    print(f"→ detecting {repo} ...")
    meta = detect(repo, args)
    entry = build_entry(repo, meta, args)
    print(json.dumps(entry, indent=1, ensure_ascii=False))
    print(f"\nkeyword {entry['releaseKeyword']!r} matches APKs: {meta['matched']}  (releases: {meta['versions']})")
    if not meta["matched"]:
        print("⚠ no APK matched — pass --keyword explicitly")
    if args.dry_run:
        print("\n[dry-run] nothing published")
        return

    if not TOKEN:
        sys.exit("✗ set GITHUB_TOKEN (needs repo access to " + DATA_REPO + ")")

    f = gh(f"{API}/repos/{DATA_REPO}/contents/apps.json")
    apps = json.loads(base64.b64decode(f["content"]).decode())
    old = [a for a in apps if a.get("id") == entry["id"]]
    apps = [a for a in apps if a.get("id") != entry["id"]] + [entry]
    body = {"message": f"{'Update' if old else 'Publish'} {entry['name']} ({entry['id']})",
            "content": base64.b64encode(json.dumps(apps, indent=1, ensure_ascii=False).encode()).decode(),
            "sha": f["sha"]}
    r = gh(f"{API}/repos/{DATA_REPO}/contents/apps.json", "PUT", body)
    print(f"\n✓ {'updated' if old else 'published'} {entry['name']} → https://github.com/{DATA_REPO}")
    print(f"  commit {r['commit']['sha'][:8]} — live in Onyz Store on next catalog refresh (minutes)")


if __name__ == "__main__":
    main()
