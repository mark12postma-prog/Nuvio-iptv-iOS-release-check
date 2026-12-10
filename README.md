# Nuvio + IPTV iOS: auto-updating source

A small GitHub repo that turns the Releases of
[CoreyHayward/NuvioPlusIPTV-IOS](https://github.com/CoreyHayward/NuvioPlusIPTV-IOS/releases)
into an AltStore/SideStore source, so BariStore can show updates.

Every 3 hours GitHub runs `update_source.py`. When a new release with an `.ipa` appears,
it reads the app's real version, build number and bundle ID from the IPA and rewrites
`source.json`. Pre-releases are included, because every Nuvio iOS build is marked as one.
The IPAs themselves stay on Corey's release page; this repo only links to them.

## Set it up (about 10 minutes, on your PC)

1. **Make a GitHub account** at github.com if you don't have one (free).
2. **Create a repository:** the **+** top right → *New repository*. Name it e.g. `nuvio-source`,
   set it to **Public** (a source has to be readable without a login), and click *Create repository*.
3. **Upload the files:** click *uploading an existing file* and drag in everything from this
   folder, including the `.github` folder. Click *Commit changes*.
   - If the `.github` folder doesn't come along: *Add file → Create new file*, type the name
     `.github/workflows/update-source.yml`, paste the contents of that file and commit.
4. **Let the job save its result:** *Settings → Actions → General → Workflow permissions* →
   **Read and write permissions** → *Save*.
5. **Run it once by hand:** *Actions* tab (allow workflows if GitHub asks) → **Update source** →
   **Run workflow**. After a minute or two it turns green and `source.json` appears in the repo.

## Add it to BariStore

Your source address is:

```
https://raw.githubusercontent.com/<your-github-name>/nuvio-source/main/source.json
```

Add it under Sources in BariStore. Nuvio + IPTV then shows up with the newest build.
If BariStore doesn't link it to the copy you installed from a file, install it once from the
source; it's the same app, so it replaces the old one and your data stays.

## Settings (`config.json`)

| Setting | What it does |
|---|---|
| `preferFull` | If a release has several IPAs, take the one with "full" in its name (with plugins). |
| `assetMatch` | Pick an IPA by name instead, e.g. `"lite"`. Leave empty normally. |
| `keepVersions` | How many recent builds to list (older ones let you go back a version). |
| `includePrereleases` | Keep `true`: all Nuvio iOS builds are pre-releases. |
| `appName`, `iconURL` | How the app looks in BariStore. |

## Good to know

- **GitHub pauses scheduled jobs** in a public repo after 60 days without any changes. If Corey
  publishes nothing for two months, you'll get an email; re-enable it in the Actions tab.
- **New builds show up within about 3 hours**, or right away if you press *Run workflow*.
- **This is unofficial.** If Corey publishes his own source later, use that one instead.
