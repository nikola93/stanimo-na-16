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
| Admin with reports and cases | http://localhost:8016/admin/ |
| Postgres | `localhost:5436` |

Create the admin account, with the username and password from `.docker.env`:

```bash
docker compose -f docker-compose.dev.yml exec backend python manage.py createsuperuser --noinput
```

Add the first cases, from `backend/cases/first_cases/`. Cases that are already there stay as they are:

```bash
docker compose -f docker-compose.dev.yml exec backend python manage.py add_first_cases
```

Run the backend tests:

```bash
docker compose -f docker-compose.dev.yml exec backend python manage.py test
```

The tests ignore the keys and addresses in `.docker.env` (`backend/config/test_runner.py`), so they give the same result everywhere. A test that needs a key sets it with `override_settings`.

`npm run build` in `frontend/` type-checks the frontend and builds it to `frontend/dist/`.

GitHub runs both for every push and pull request (`.github/workflows/tests.yml`), and also checks that every change of a model has its migration and that the static files can be collected.

## Preview on GitHub Pages

Every push to `main` publishes the frontend to https://nikola93.github.io/stanimo-na-16/ (`.github/workflows/pages.yml`). GitHub Pages has no backend, so this preview says on the report page that reports are not sent or stored, and shows only the first cases, without changes made in the admin. It also asks search engines not to index it.

## Deployment

`deploy/` has the configuration for a Debian 13 server that already runs nginx, PostgreSQL 17 and certbot, possibly with other sites, and is behind Cloudflare.

The site gets its own system user, `stanimo`, so other sites on the server cannot read the reports. It may use up to 768 MB of memory. Large photos need most of that, so they are processed one at a time.

1. Build the site with `npm ci && npm run build` in `frontend/`, and set `VITE_SATELLITE_TILES` for the satellite view. Copy `frontend/dist/` to `/var/www/stanimo-na-16/`, and `backend/` and `deploy/` to a folder on the server.

2. On the server, as root in that folder, for the first deployment:

   ```bash
   apt install --no-install-recommends python3-venv restic rclone rsync
   useradd --system --home-dir /var/lib/stanimo-na-16 --shell /usr/sbin/nologin stanimo
   runuser -u postgres -- createuser stanimo
   runuser -u postgres -- createdb --owner stanimo stanimo
   mkdir -p /opt/stanimo-na-16 /etc/stanimo-na-16
   python3 -m venv /opt/stanimo-na-16/venv
   install -m 640 -g stanimo deploy/backend.example.env /etc/stanimo-na-16/backend.env
   cp deploy/*.service deploy/*.timer /etc/systemd/system/
   cp deploy/nginx.conf /etc/nginx/sites-available/stanimo-na-16
   ```

   Fill in `backend.env`, get a certificate with `certbot certonly --nginx --deploy-hook "systemctl reload nginx" -d bezbednagradnja.org -d www.bezbednagradnja.org`, and link the nginx site in `sites-enabled`.

3. For the first deployment, and by hand for a later one:

   ```bash
   rsync -a --delete --exclude .env --exclude media backend/ /opt/stanimo-na-16/backend/
   ln -sfn /etc/stanimo-na-16/backend.env /opt/stanimo-na-16/backend/.env
   install -m 755 deploy/backup.sh deploy/connect-drive.sh /opt/stanimo-na-16/
   /opt/stanimo-na-16/venv/bin/pip install -r backend/requirements.txt
   cd /opt/stanimo-na-16/backend
   runuser -u stanimo -- ../venv/bin/python manage.py migrate
   ../venv/bin/python manage.py collectstatic --noinput
   systemctl daemon-reload && systemctl enable stanimo-na-16 && systemctl restart stanimo-na-16
   nginx -t && systemctl reload nginx
   ```

4. Create an admin account with `runuser -u stanimo -- ../venv/bin/python manage.py createsuperuser`, and add the first cases with `runuser -u stanimo -- ../venv/bin/python manage.py add_first_cases`.

### Every later deployment

`deploy/deploy.sh` does step 3 from a computer that reaches the server with ssh, after the change is committed and pushed. It builds the frontend, copies the backend, the frontend and `deploy/` to the server, installs new packages, migrates, collects the static files, installs changed systemd units, restarts the backend, and checks the live site. `deploy/nginx.conf` is only compared, and installed with `--nginx`; if `nginx -t` fails, the previous one is put back.

The backend and `deploy/` are taken from the last commit, never from uncommitted changes or local files such as `backend/media`. They are unpacked in a temporary folder on the server and copied by the server's rsync, by content and with modes the site's user can read, so the rsync of macOS does not matter. The server keeps the deployed commit in `/opt/stanimo-na-16/REVISION`.

```bash
deploy/deploy.sh --dry-run   # changes nothing on the site, shows what would change
deploy/deploy.sh
```

The ssh host is `orasac`, or `DEPLOY_HOST`. It needs root, or sudo without a password. The satellite view needs `VITE_SATELLITE_TILES` in `frontend/.env.production.local`, see "Satellite images".

collectstatic adds a hash of the content to the name of every static file of the admin, such as `admin.9fbb51bb2a44.css`. A changed file gets a new address, so Cloudflare never serves an old copy and nothing has to be purged there.

### Sending petitions

The admin sends petitions to the inspections through [Resend](https://resend.com/), from the address in `PETITION_SENDER` in `backend/config/settings.py`. Its domain must be verified there. Replies go to the same address, unless another one is entered with the petition, so it must also receive mail. On the live site, Cloudflare Email Routing forwards it to the mailbox of the project.

1. In Resend, create an API key with "Sending access", limited to the domain of the site.
2. On the server, put it in `/etc/stanimo-na-16/backend.env` as `RESEND_API_KEY` and run `systemctl restart stanimo-na-16`. Without the key, petitions can only be saved and copied.

Every petition belongs to a case. If its reports have none, they get the case of the same building, or a new one that is not published. The daily job can also choose one of the existing cases, and a person can change it in the draft. A report belongs to only one petition, and everything after it is sent goes through its messages: answer an email, or choose "Napiši poruku" if the inspection is silent. One petition can hold several reports about the same building: mark them in the list of reports and choose "Napravi jednu predstavku od označenih", or add them on the page of the petition, which suggests reports with a similar name or address, a close place on the map, or the same case (`backend/reports/similar.py`).

With `DEBUG` on, petitions are never sent: the emails are saved in `backend/media/emails/`. With a separate key as `RESEND_API_KEY` in `.docker.env`, only the trials ("Pošalji probu sebi") are really sent, to the address for replies. Run `docker compose -f docker-compose.dev.yml up -d backend` after changing that file.

### Receiving replies

Cloudflare Email Routing receives the mail for the domain. A small [Email Worker](https://developers.cloudflare.com/email-routing/email-workers/), `deploy/mail-worker.js`, forwards every email to the mailbox of the project and delivers a copy to `/api/mail/` (`backend/reports/mail.py`). The backend saves it with its attachments and finds the petition that it answers: by the number of the petition in the subject, the numbers of the reports, or the address of the inspection. The admin shows it with that petition, and an answer can be written and sent from there.

1. Make a key with `openssl rand -hex 32`. On the server, put it in `/etc/stanimo-na-16/backend.env` as `MAIL_KEY` and run `systemctl restart stanimo-na-16`.
2. In Cloudflare, create a worker with the code from `deploy/mail-worker.js`. In its settings, add the secret `MAIL_KEY` with the same key, and the variable `FORWARD_TO` with the mailbox, which must be a verified destination address of Email Routing.
3. In Email Routing, change the rule of the address so that it sends to the worker.

Anyone can write to the address, and with any address in From, so the admin warns when an email does not come from an inspection that got the petition. The page of a case shows a received email only when its sender's domain signed it, together with the From line and the whole text (DKIM, checked with a key from DNS when it arrives), or a person ticked "Pošiljalac je proveren" in the admin. Attachments are only downloaded, never opened in the admin.

### Daily job

A scheduled AI assistant can read open reports and received emails, and prepare petitions and answers through `/api/assistant/` (`backend/reports/assistant.py`). It can create drafts and change its own ones until a person saves them. It cannot send or delete anything, because anyone can write a report or an email, and the text in it may try to give the assistant orders. A person checks every draft in the admin and sends it.

Every request needs the header `Authorization: Bearer <key>`. The key is `ASSISTANT_KEY` in `/etc/stanimo-na-16/backend.env`, at least 32 random characters, for example from `openssl rand -hex 32`. Without it, the API refuses everything. To stop the job at once, remove the key and run `systemctl restart stanimo-na-16`.

The job is a [scheduled Claude task](https://code.claude.com/docs/en/routines) in the cloud, and its instructions are in `deploy/daily-job.md`. Its cloud environment needs the key as a [network secret](https://code.claude.com/docs/en/cloud-environments#add-network-secrets) for `bezbednagradnja.org`, so the job can use the key but not see it. Remove all connectors from the task.

The button "Kreiraj odgovor" starts the same job at once, to draft one answer. For it, add an API trigger to the task, and put its "Fire URL" and token on the server as `ASSISTANT_FIRE_URL` and `ASSISTANT_FIRE_TOKEN`. Without them there is no button. With `DEBUG` on, the button never starts the job, because the job works only with the live site.

### Backups

Every night, [restic](https://restic.net/) sends an encrypted copy of the database and the photos to Google Drive through [rclone](https://rclone.org/drive/), and keeps the last 14 days. Google cannot read the copies, and rclone sees only the files that it made, not the rest of the Drive. Set it up once:

1. With the Google account whose Drive will hold the copies, create a "Desktop app" client on the [personal mode page](https://console.cloud.google.com/auth/overview/personal), and turn on the [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) in the same project.
2. From your own computer, run this, paste the client ID and secret, and open the link that it prints:

   ```bash
   ssh -t -L 53682:127.0.0.1:53682 <server> /opt/stanimo-na-16/connect-drive.sh
   ```

3. Keep the client ID, the client secret and the password that it shows in a password manager. They are needed to open the copies if the server is lost.
4. On the server, as root: `systemctl enable --now stanimo-na-16-backup.timer`, and `systemctl start stanimo-na-16-backup` for the first copy.

After every run, the backup service records in the admin, under "Podešavanja" → "Obaveštenja", whether the copy was made (`manage.py backup_result`). Errors that the backend logs are listed there too, and the menu shows how many nobody has seen yet. After changing `deploy/stanimo-na-16-backup.service`, copy it to `/etc/systemd/system/` and run `systemctl daemon-reload`.

To use the copies, load the settings as root first. `restic snapshots` then lists them.

```bash
set -a && . /etc/stanimo-na-16/backup.env && RCLONE_CONFIG=/etc/stanimo-na-16/rclone.conf && set +a
```

To restore into an empty database:

```bash
restic dump --tag database latest database.dump | runuser -u stanimo -- pg_restore --no-owner --dbname=stanimo
restic restore --tag photos latest --target /
```

## Changing the content

- Landing page text and images: `frontend/src/content/landing.ts`. Images go to `frontend/public/images/`; an empty `src` shows a placeholder.
- Report form text: `frontend/src/content/reportPage.ts`.
- Cases (articles about specific buildings): in the admin, under "Slučajevi". Every claim needs a source in the list. The text around them is in `frontend/src/content/casesPage.ts`.
- Contacts of the building inspections: `backend/reports/inspections.json`. The site and the admin both use them, so deploy both after a change.
- Text of the petition made from reports in the admin: `LETTER` in `backend/reports/petition.py`. It follows the example in `frontend/src/content/guidePage.ts`.
- Building types and issues offered in the form: `backend/reports/models.py` (run `makemigrations` after a change).
- Colors, the font and shared form styles: `frontend/src/style.css`. The admin repeats them in `backend/static/theme/admin.css`.

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /api/report-options/` | Choices and limits for the form |
| `POST /api/address-search/` | Finds an address, so that the map in the form can open there |
| `GET /api/cases/` | All published cases with their text |
| `GET /api/cases/<name>.jpg` | Photo of a case |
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
- Photos in reports are re-encoded on upload, which removes the GPS position, device data and original file name. They can be opened only by signed-in staff.
- The map in the form loads from OpenStreetMap only after the visitor opens it, and the satellite images from Esri only after the visitor chooses them, because their servers then see the visitor's IP address.
- The address search goes through the backend, so the search server does not see the visitor. Addresses are not logged.
- `deploy/nginx.conf` logs requests without addresses, and no errors, because nginx adds the address to them. Set `NUM_PROXIES` to the number of reverse proxies, so that the limit on reports counts visitors and not the proxy.
- A service in front of the server, such as Cloudflare, sees the visitor's address and the report itself.

## Credits

Photo of the collapsed canopy: [Mishyac, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Novi_Sad_railway_station_canopy_collapse.jpg), CC0.

Photos of the first cases, both under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/):

- Belgrade Centre station: [Nikolina Šepić, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:%C5%BDelezni%C4%8Dka_stanica_Beograd_centar_01.jpg).
- Clinic in Višegradska: [BrackoNe, Panoramax](https://api.panoramax.xyz/#focus=pic&pic=be579d2b-8346-4a7f-913e-70cfb921b95d), cropped.
