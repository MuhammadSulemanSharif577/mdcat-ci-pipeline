# Task 3 — AI-Assisted Deployment Automation

## Deployment strategy diagram

```mermaid
flowchart TD
  A[Developer push] --> B[GitHub Actions: build and tests]
  B --> C[AI risk assessment: diff + test result + deployment history]
  C --> D{Risk acceptable?}
  D -- No / High --> E[Block deployment and request review]
  D -- Yes --> F[Build Docker image and push to GHCR]
  F --> G[Connect to staging server]
  G --> H[Identify active Blue/Green color]
  H --> I[Start inactive color with new image]
  I --> J[Container + HTTP health checks]
  J -- Fail --> K[Keep old color active]
  J -- Pass --> L[Switch Nginx upstream]
  L --> M[Post-switch health check]
  M -- Fail --> N[Restore previous upstream and reload Nginx]
  M -- Pass --> O[Mark new color active; retain old for rollback]
```

## Why Blue-Green?
Blue-Green runs the new release beside the stable release. It checks the candidate before switching traffic, minimizes downtime, and makes rollback simple: restore the previous Nginx upstream. Canary is less suitable for this small demonstration because it requires gradual traffic splitting and more traffic-management configuration.

## Included files
- `Dockerfile`: container image for FastAPI.
- `docker-compose.yml`: blue, green, and Nginx proxy services.
- `scripts/deploy_blue_green.sh`: inactive-color deployment, health checks, traffic switch, and rollback.
- `scripts/assess_deployment_risk.py`: LLM-based risk analysis when `OPENAI_API_KEY` is supplied; otherwise a clearly labeled weighted heuristic fallback.
- `.github/workflows/deploy-staging.yml`: test, risk gate, GHCR image build/push, and SSH deployment to staging.

## Local container and health-check demo (Windows PowerShell)
Prerequisite: Docker Desktop running with Compose v2.

```powershell
docker compose up -d --build
Invoke-RestMethod http://localhost:8080/health
docker compose ps
```
Expected health response: `status : ok`. The local Compose file exposes Blue on port 8001, Green on 8002, and Nginx on 8080. Stop with `docker compose down`.

## Configure GitHub staging deployment
1. Provision a Linux staging VM with Docker Engine, Compose v2, and SSH.
2. Clone this project on the VM, e.g. `/opt/mdcat-ci-pipeline`.
3. Initialize the proxy and Blue service once: `docker compose up -d proxy blue`.
4. Add repository secrets: `STAGING_HOST`, `STAGING_USER`, `STAGING_SSH_KEY`, `GHCR_USERNAME`, `GHCR_TOKEN` (read:packages), and optional `OPENAI_API_KEY`.
5. Add repository variable `STAGING_PATH` with the absolute clone path.
6. Create GitHub Environment `staging`; optionally require reviewer approval.
7. Push to `main` or manually run the workflow.

The server must be reachable over SSH from GitHub-hosted runners. Keep keys and tokens in GitHub Secrets, never in source code.

## AI deployment risk assessment
The LLM receives changed file paths, whether automated tests passed, and recent deployment history. It returns a risk score, risk level, rationale, and recommended checks. High risk blocks deployment. If no API key is configured or the LLM request fails, the script uses a transparent weighted heuristic and labels it `heuristic_fallback`; do not claim this fallback is an AI model. The risk report is uploaded as a workflow artifact.

## Rollback demonstration
On staging, deploy a test-only broken image or deliberately make the candidate fail `/health`. The script waits for container and HTTP health checks. If the candidate is unhealthy, it stops the candidate and leaves the old color serving traffic. If the post-switch proxy check fails, it restores the saved Nginx upstream and reloads Nginx. Do not test by breaking a real production service.

## Limitations
This is an academic demonstration. Student data is in memory and is not shared across Blue/Green containers. A production system needs a shared database, backward-compatible migrations, TLS, secure secrets management, image scanning/signing, and durable deployment history.
