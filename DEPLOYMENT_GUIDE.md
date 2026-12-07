# Deploying CareerSync

CareerSync's Docker image serves the React dashboard and the FastAPI API on
the same HTTPS origin. Deploy one web service and one persistent disk. A single
worker preserves the behavior of in-memory sign-in sessions and OAuth state.
Restarts require a new CareerSync sign-in.

## Vercel Hobby and Oracle Always Free

Use a Linux Ampere A1 VM in the Oracle tenancy's home region, sized within its
available Always Free compute and storage allowance. Keep SSH restricted to
the operator and allow public HTTPS and HTTP for certificate issuance. Point
a public DNS hostname at the VM. The Compose stack exposes Caddy on ports
80 and 443 and keeps the FastAPI port inside the Docker network.

Create a Vercel Hobby Vite project with its Root Directory set to `frontend`.
Set `CAREERSYNC_BACKEND_ORIGIN` in Vercel to the VM's HTTPS origin and leave
`VITE_API_BASE` unset. The Vercel routing configuration serves the React pages
and forwards API paths to the VM under the browser's Vercel origin.

On the VM, create a private `.env` file from these settings. Use the stable
Vercel production hostname in the OAuth redirect, even though the OAuth router
runs on the VM. Register that exact HTTPS URL on the Google OAuth web client.
Keep Google OAuth secrets on the VM.

```dotenv
CAREERSYNC_BACKEND_HOST=backend.example.com
GMAIL_REDIRECT_URI=https://your-project.vercel.app/gmail/callback
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
REGISTRATION_ENABLED=false
```

Run `docker compose up -d --build` from the root on the VM. Verify the backend
and Vercel `/health` endpoints, then follow the account provisioning and Google
consent steps below. Back up the `careersync-data` Docker volume to preserve
accounts, workspaces and Google connections if the VM is reclaimed. Keep the
Caddy data volume mounted across container restarts.

## Render

Deploy the repository root as a Render Blueprint using `render.yaml`. It
declares one Docker web service with 1 CPU and 2 GB RAM, a 1 GB disk mounted at `/var/data`,
and the `/health` health check. Review the Render billing estimate before
creating the service. The app uses SQLite, including SQLite-specific writes.

Configure a Google OAuth **web application** client with the Gmail and Calendar
APIs enabled. Register the exact production callback URI
`https://<service-hostname>/gmail/callback`. Use that same value for
`GMAIL_REDIRECT_URI`. Both Google integrations use this callback and request
permissions separately. Enter the client ID and secret in Render's environment
settings. Keep registration closed after creating the initial local account.
Google sign-in is disabled separately from Gmail and Calendar consent.

A fresh deployment has an empty database. For first-time setup, temporarily
enable `REGISTRATION_ENABLED`, create the owner account, then disable it again.
Keep the deployment restricted to the owner during provisioning. Connect
Gmail and Calendar from the dashboard on the deployed HTTPS origin.

To move existing data, stop writers, back up the SQLite databases consistently,
and restore the account database and individual databases from the local
workspace directory to the configured persistent paths. Keep the same account
email for each restored workspace. Reconnect Gmail and Calendar on the deployed
origin. Store backups securely and confirm that they can be restored.

Verify the public `/health` response, the sign-in screen and its assets, a
signed-in Gmail sync, and a Calendar approval with a synthetic event. Confirm
that the private workspace survives a redeploy.

## Local container smoke test

```sh
docker build -t careersync .
docker run --rm -p 127.0.0.1:8000:8000 careersync
```

Open `http://localhost:8000`. To run the CLI inside the container, override
the default command with `python main.py --limit 5`. The optional Ollama-backed
CLI needs its own reachable Ollama service for live model inference.
