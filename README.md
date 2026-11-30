# Onyz Data

App catalog data for **Onyz Store** — the transparent, open source Android app store.
Managed by **Onyz Team** · Onyz Store By Sameer.

## How publishing works (no store reinstall — ever)

The Onyz Store app merges `apps.json` from this repo into its catalog on **every refresh**.
Adding a listing here makes it **live in the store within minutes** — users just open or
refresh the store. The store app itself never needs a rebuild or reinstall for new apps.

Only store *feature* changes need a new store release (and those update in-app automatically).

## Publish an app

Option A — ask **Onyz Team** with the app's GitHub repo link.

Option B — run the publisher:

```bash
GITHUB_TOKEN=... python3 publish_app.py https://github.com/Owner/Repo \
    --category Media --author "Team Name" [--keyword APK-keyword] [--dry-run]
```

It auto-detects name, description, icon, screenshots (fastlane metadata), the
`applicationId`, and the release-asset keyword, then appends/updates the entry in `apps.json`.

## Entry schema

```json
{
  "id": "app-slug", "name": "App Name", "description": "Short description",
  "icon": "https://.../icon.png", "version": "Latest", "latestVersion": "Latest",
  "downloadUrl": "#", "repoUrl": "https://github.com/Owner/Repo",
  "githubRepo": "Owner/Repo", "releaseKeyword": "APK-name-keyword",
  "packageName": "com.example.app", "category": "Media", "platform": "Android",
  "size": "Varies", "author": "Team Name", "screenshots": ["https://.../shot1.png"]
}
```

Versions and download links resolve **live from GitHub Releases** (`githubRepo` +
`releaseKeyword` pick the right APK asset), so updates publish themselves.
