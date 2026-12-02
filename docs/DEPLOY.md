# Deploying 5thEdict

The app (FastAPI) and the database (Postgres) run on a host; the game data is
loaded into the hosted database from your PC, because the export is too big to
commit and belongs to GGG.

## 1. Push to GitHub

```powershell
cd D:\Gaming\poe\5thEdict
mkdir .github\workflows -Force
move scripts\github-tests-workflow.yml .github\workflows\tests.yml
move scripts\github-pages-workflow.yml .github\workflows\pages.yml
git add .
git commit -m "1.0: essences, share-link access, CI and deploy config"
```

Create an empty repository on github.com (no README), then follow GitHub's
"push an existing repository" commands, e.g.:

```powershell
git remote add origin https://github.com/YOUR_NAME/5thEdict.git
git branch -M main
git push -u origin main
```

The **Actions** tab should show the tests running and turn green.

## 2. Create the host

Two config files are included; use whichever host you picked.

- **Railway:** New Project → Deploy from GitHub repo → pick 5thEdict. Add a
  Postgres database to the project. In the web service's Variables, set
  `DATABASE_URL` to the database's connection URL and `ACCESS_KEY` to a long
  random string. Railway reads `Procfile` for the start command. Generate a
  public domain under the service's Settings → Networking.
- **Render:** New → Blueprint → pick the repository. It reads `render.yaml`
  (web service + Postgres) and asks for `ACCESS_KEY`.

Make a key with: `python -c "import secrets; print(secrets.token_urlsafe(16))"`

## 3. Load the data into the hosted database

Use Railway's encrypted tunnel, so the database never needs public access (no
TCP proxy to switch on and off, no egress warning).

One-time setup: install the Railway CLI (`scoop install railway`, or
`npm i -g @railway/cli` if you have Node.js), then in the project folder:

```powershell
railway login
railway link        # pick the project (Railway named it splendid-nourishment)
ssh-keygen -t ed25519   # Enter through the prompts; the tunnel runs over SSH
```

The first `railway connect` offers to register that key with your Railway
account; say yes (or add `~/.ssh/id_ed25519.pub` under Account → SSH keys).

Each load:

1. Window 1, leave it open: `railway connect Postgres --tunnel-only`
   It prints the full connection URL (with the password) for the local end of
   the tunnel. Don't paste it anywhere public.
2. Window 2, in the project folder with `(.venv)` active. Keep the quotes:

```powershell
$env:DATABASE_URL = "<URL printed by window 1>"
python -m edict.load --game ..\gamedata --pob ..\pob
Remove-Item Env:DATABASE_URL
```

3. Close window 1 (Ctrl+C) to shut the tunnel.

Fallback if the tunnel doesn't work: Postgres service → Settings → Networking →
Add Public Access (TCP proxy), use `DATABASE_PUBLIC_URL` instead of the local
address, and remove public access again after loading.

## 4. Turn on the wake-up / landing page (GitHub Pages)

1. Edit `site/config.js`: set `appUrl` to your Railway address (no trailing
   slash) and `repoUrl` to your GitHub repository. Commit and push.
2. On GitHub: Settings → Pages → Source: **GitHub Actions**.
3. The **pages** workflow publishes `site/` to
   `https://YOUR_NAME.github.io/5thEdict/`. Without a key it shows the project
   landing page; it contains no game data.

## 5. Share it

Share this link:

```
https://YOUR_NAME.github.io/5thEdict/?key=YOUR_ACCESS_KEY
```

It shows "Waking up the server…", pings the app's `/health` until it answers,
then forwards to the app with the key. Use `?key=`, not `#key=`: Discord's link
preview links to the page without anything after `#`, so people clicking the
preview landed on the project page. (Old `#key=` links still work when the link
itself is clicked.) The direct link `https://YOUR-APP-DOMAIN/?key=YOUR_ACCESS_KEY`
also works, it just shows a blank tab while the app wakes.

Anyone without the key sees "This site is private". To revoke all links,
change `ACCESS_KEY` on the host.

Free plans put the app and database to sleep when idle, so the first visit
after a while takes up to a minute; the search page says so if a search is slow.

## After a game patch

1. Double-click `scripts\export_game_data.bat`.
2. Run step 3 again.
