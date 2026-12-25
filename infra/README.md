# ProtocolPilot infrastructure

All files here are simple reference setups for running ProtocolPilot outside
a laptop. No secrets or env files are committed. All data is synthetic.

## Local full stack with Docker Compose

From the repo root:

```powershell
docker compose up --build
```

- API: http://localhost:8000
- Frontend: http://localhost:3000
- PostgreSQL with pgvector: port 5432
- Redis: port 6379

The compose file starts PostgreSQL with the pgvector image, Redis, the FastAPI
API, the event log worker, and the nginx frontend. The API seeds the four
synthetic demo protocols on first start. Uploads run inline in the API request.
Redis carries audit and request events to the worker, which logs them.

## Kubernetes

`k8s/protocolpilot.yaml` has a namespace, config map, API deployment and
service, worker deployment, frontend deployment and service, and an ingress.
Create the runtime secret with `kubectl` before applying; the command is in the
comment at the top of the file.

## AWS

`aws/README.md` explains the S3 bucket policy, ECS Fargate task, IAM task role,
CloudWatch log groups and alarms, and the Lambda event logger.

## Databricks and Unity Catalog

`databricks/README.md` explains the CSV export and the Unity Catalog loader.

## Render

`../render.yaml` is a Render Blueprint with the API web service and a Render Key
Value instance on free plans. The PostgreSQL database is a Neon free project
with pgvector; set its connection string as `DATABASE_URL` in the Render
service environment variables. The frontend stays on GitHub Pages. Set the
GitHub repository variable `NEXT_PUBLIC_API_BASE` to the Render API URL after
the service is live.
