# Stanimo na 16

Public safety appeal: inspect schools, hospitals and other public buildings, so that the number of lives lost in the Novi Sad station canopy collapse (1 November 2024) never grows. Visitors can anonymously report buildings that seem unsafe.

- `frontend/`: Vue 3, TypeScript, Vite, Tailwind CSS
- `backend/`: Django, Django REST Framework, PostgreSQL

## Development

Copy `.docker.example.env` to `.docker.env`, change the passwords, then start everything with hot reload:

```bash
docker compose -f docker-compose.dev.yml up --build
```

| What | Where |
| --- | --- |
| Site | http://localhost:1616 |
| Report form | http://localhost:1616/prijava |
| Admin with received reports | http://localhost:8016/admin/ |
| Postgres | `localhost:5436` |

Create the admin account, with the username and password from `.docker.env`:

```bash
docker compose -f docker-compose.dev.yml exec backend python manage.py createsuperuser --noinput
```

Run the backend tests:

```bash
docker compose -f docker-compose.dev.yml exec backend python manage.py test
```

`npm run build` in `frontend/` type-checks the frontend and builds it to `frontend/dist/`.

## Preview on GitHub Pages

Every push to `main` publishes the frontend to https://nikola93.github.io/stanimo-na-16/ (`.github/workflows/pages.yml`). GitHub Pages has no backend, so this preview says on the report page that reports are not sent or stored. It also asks search engines not to index it.

## Changing the content

- Landing page text and images: `frontend/src/content/landing.ts`. Images go to `frontend/public/images/`; an empty `src` shows a placeholder.
- Report form text: `frontend/src/content/reportPage.ts`.
- Building types and issues offered in the form: `backend/reports/models.py` (run `makemigrations` after a change).
- Colors, the font and shared form styles: `frontend/src/style.css`.

## Reports API

| Endpoint | Purpose |
| --- | --- |
| `GET /api/report-options/` | Choices and limits for the form |
| `POST /api/address-search/` | Finds an address, so that the map in the form can open there |
| `POST /api/reports/` | Creates a report (`multipart/form-data`, up to 5 photos of 10 MB) and returns its reference |

There is no public endpoint for reading reports.

### Address search

The search uses the public [Nominatim](https://nominatim.org/) server, which has a strict [usage policy](https://operations.osmfoundation.org/policies/nominatim/): at most one request per second for the whole site, a moderate number of users, no search while typing, and cached results. `backend/reports/geocoding.py` follows it. Before going live:

- Set `GEOCODER_USER_AGENT` to the name and address of the site.
- With more than one backend worker, set up a cache that they share, so that the limit holds for all of them.
- For a lot of traffic, set `GEOCODER_URL` to a paid or self-hosted Nominatim server.

### Satellite images

The map offers a satellite view when `VITE_SATELLITE_TILES` is set. Locally, `docker-compose.dev.yml` sets it to the World Imagery tiles of Esri. A public site needs an API key from a free [ArcGIS Location Platform](https://location.arcgis.com/) account.

The preview on GitHub Pages takes the key from the repository secret `ESRI_API_KEY`, and has no satellite view without it. Visitors can see the key in the page, so give it only the Basemaps privilege and limit its referrer URLs to the address of the site. A key is valid for up to one year. After replacing it, run the workflow again.

### Anonymity

- The database has no field for the sender, and IP addresses are not written to it. They are held only in memory, to limit how many reports one address can send per hour.
- Photos are re-encoded on upload, which removes the GPS position, device data and original file name. They can be opened only by signed-in staff.
- The map in the form loads from OpenStreetMap only after the visitor opens it, and the satellite images from Esri only after the visitor chooses them, because their servers then see the visitor's IP address.
- The address search goes through the backend, so the search server does not see the visitor. Addresses are not logged.
- Before going live, turn off or anonymize IP logging in the web server and hosting, and set `NUM_PROXIES` to the number of reverse proxies.

## Credits

Photo of the collapsed canopy: [Mishyac, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Novi_Sad_railway_station_canopy_collapse.jpg), CC0.
