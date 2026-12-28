# README screenshots

`capture.mjs` takes the images of `docs/img/` from a running installation that
holds the demo data. Nothing is mocked: each image is a screen of the
application, or the first page of a PDF it generates.

## Requirements

- Node 22 or later (no npm dependency).
- Google Chrome. Set `CHROME_BIN` to use another binary.
- `pdftoppm`, from poppler, for the management review minutes.

## Steps

1. Start an installation on an empty database and load the demo data with a
   password you know:

   ```bash
   docker compose up -d --build
   docker compose exec -e ISO9001_DEMO_PASSWORD='A-PASSWORD' web flask --app run.py seed-demo
   ```

2. Take the screenshots:

   ```bash
   ISO9001_DEMO_PASSWORD='A-PASSWORD' node tools/screenshots/capture.mjs
   ```

   The first argument is the base URL (default `http://localhost:8000`) and the
   second the output directory (default `docs/img`).

3. Look at every image before committing it.

## Notes

- Use `http://localhost`. The session cookie is `Secure`, so the browser does
  not keep the session on another plain-HTTP address.
- The record identifiers in `capture.mjs` are those of a freshly seeded
  database. If the demo data changes its order, update the `SCREENS` list.
- The nonconformity is captured as `auditor.demo`, the role that verifies
  corrective actions; the rest as `admin.demo`.
- Images are 1440 × 900 pixels. Keep each one under about 300 KB.
