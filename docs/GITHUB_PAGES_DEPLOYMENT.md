# GitHub Pages deployment

Live dashboard: <https://dhruvshah-dev.github.io/nyc-holidaypulse/>

GitHub Pages is configured with `build_type: workflow`. The Vite base is `/nyc-holidaypulse/`, and JSON requests use `import.meta.env.BASE_URL`. The dashboard uses in-page state and needs no backend or secret.

## Publish

The [Dashboard Pages workflow](../.github/workflows/dashboard-pages.yml) runs on manual dispatch from `main`. Its build job installs dependencies, runs unit and Chromium browser tests, builds the app, audits the production artifact, and uploads `dashboards/app/dist`. A dependent deploy job publishes that artifact after the build job completes. The separate jobs give GitHub time to register the upload before the deploy action queries it.

```powershell
gh workflow run dashboard-pages.yml --ref main
gh run list --workflow dashboard-pages.yml --limit 1
gh run watch <run-id> --exit-status
```

The [CI workflow](../.github/workflows/ci.yml) runs on pushes to `main` and checks public contracts and the dashboard independently.

## Verified release

- Source commit: `159a08a2064a552983413ebc8d638aa98f38ce8e`
- [CI run](https://github.com/DhruvShah-Dev/nyc-holidaypulse/actions/runs/46308881484): both jobs passed.
- [Dashboard Pages run](https://github.com/DhruvShah-Dev/nyc-holidaypulse/actions/runs/46308884883): build and deploy jobs passed.
- Live URL returned HTTP 200 with the expected title and dashboard assets. A Chromium smoke check rendered the dashboard without page errors or failed requests.

The first deployment attempt on the preceding source commit uploaded its artifact but the publish action queried GitHub before the artifact was listed. The two-job workflow resolved that timing issue.
