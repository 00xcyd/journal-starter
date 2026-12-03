# Learn to Cloud Phase 3 Capstone: Journal API

[![CI](https://github.com/00xcyd/journal-starter/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/00xcyd/journal-starter/actions/workflows/ci.yml)

Welcome to [Learn to Cloud's](https://learntocloud.com) Phase 3 capstone. You will be guided to building a journal API with **FastAPI**, **PostgreSQL**, structured logging, input validation, and AI-powered entry analysis.

## Capstone

These chapters will guide you and are meant to be completed in order. Each chapter builds on the previous one, so do not skip ahead. 

1. [Check the prerequisites](docs/01-prerequisites.md)
2. [Set up the project](docs/02-project-setup.md)
3. [Run the API](docs/03-run-the-api.md)
4. [Build GET for one entry](docs/04-get-entry.md)
5. [Build DELETE for one entry](docs/05-delete-entry.md)
6. [Add input validation and debug a partial update](docs/06-input-validation.md)
7. [Use logs to understand the API](docs/07-logging.md)
8. [Set up an AI provider](docs/08-ai-setup.md)
9. [Build AI-powered analysis](docs/09-ai-analysis.md)
10. [Finish the capstone](docs/10-finish.md)

**[Start the capstone →](docs/01-prerequisites.md)**

## DevOps capstone: EKS deployment

> **Deployment status:** The AWS environment was used for the Learn to Cloud Phase 6 verification and has been torn down to avoid charges. The live URL is no longer available. The manifests, workflow, and Terraform lab remain as a reproducible reference; re-provisioning requires the ECR repository, EKS cluster, OIDC roles, and the runtime secret.

Public base URL (last verified): **https://3-93-215-24.sslip.io**

The DevOps capstone runs the same Journal API image on Amazon EKS (`journal-eks`, one `t3.small` node) behind Caddy with a Let's Encrypt certificate. The GitHub Actions workflow has three jobs:

- `test` runs linting and the full pytest suite.
- `build` assumes the GitHub OIDC role, pushes a commit-tagged image to ECR, and publishes `latest` on `main`.
- `deploy` assumes a separate OIDC role, applies the Kubernetes manifests, sets the image to `github.sha`, and waits for the rollout. It records a `production` deployment for the environment URL.

`GET /version` returns the commit baked into the running image with the `GIT_SHA` build argument. The EKS lab uses the in-cluster PostgreSQL manifest; the earlier EC2 deployment uses private RDS.

### Runtime secrets

Runtime configuration lives in AWS Secrets Manager (`l2c/journal-api`): `DATABASE_URL`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL`. External Secrets Operator runs in the `external-secrets` namespace, assumes `l2c-journal-eso` through IRSA, and syncs the secret into `journal-api-secrets` every hour. The Deployment consumes that Secret with `envFrom`; no secret values are committed to Git or stored in the manifests.

The store and sync objects are in [`k8s/external-secrets.yaml`](k8s/external-secrets.yaml). Bootstrap the controller once per cluster:

1. Install the chart: `helm upgrade --install external-secrets external-secrets/external-secrets -n external-secrets --create-namespace --set installCRDs=true`.
2. Create `l2c-journal-eso` with an IRSA trust for `system:serviceaccount:external-secrets:external-secrets` and `secretsmanager:GetSecretValue` on `l2c/journal-api`.
3. Annotate the `external-secrets` service account with the role ARN and restart the controller.
4. Apply `kubectl apply -f k8s/external-secrets.yaml`.

The deploy job applies the `ExternalSecret` when the CRD is present and waits for it to become Ready.

### Security posture

The security phase is documented in [`docs/security-capstone.md`](docs/security-capstone.md). Verified on `158e74c`:

| Control | Evidence |
|---|---|
| Human and CI identity | `l2c-admin` MFA role; GitHub OIDC roles; no static AWS keys in CI |
| Workload identity | `journal-api` ServiceAccount; ESO IRSA role scoped to one secret |
| Secrets | Secrets Manager `l2c/journal-api` → ESO → Kubernetes; no `.env` in production |
| Database | RDS private, app-SG-only; local connection fails, EC2→RDS succeeds |
| Transport | Let's Encrypt TLS, HTTP→HTTPS 308, HSTS `max-age=31536000` |
| Audit and alerts | Multi-region CloudTrail, 365-day S3 retention, security-group/login/root alarms, VPC flow logs |
| Code scanning | Advanced CodeQL for Python, 0 open alerts |

A temporary CloudFront + WAF lab blocked SQLi and XSS with 403 before it was destroyed. GuardDuty and Security Hub were blocked by the account subscription; the compensating controls are CloudTrail, alarms, and flow logs.

## Phase 4 EC2 deployment

Public base URL: **https://3-223-15-188.sslip.io**

```mermaid
flowchart LR
    client["Client"] -->|"HTTPS 443"| caddy["Caddy<br/>EC2 public subnet"]
    caddy -->|"127.0.0.1:8000"| api["Journal API<br/>FastAPI + Uvicorn"]
    api -->|"PostgreSQL 5432, TLS"| db[("RDS PostgreSQL<br/>private DB subnets")]
    admin["Administrator"] -->|"SSM Session Manager"| api
    api -->|"HTTPS"| llm["Groq Responses API<br/>openai/gpt-oss-20b"]
```

### Services and controls

- **Compute:** one `t3.micro` Amazon Linux 2023 instance in a public subnet, running Uvicorn behind Caddy. Caddy obtains and renews a Let's Encrypt certificate for the public hostname.
- **Database:** RDS PostgreSQL 18.3, `db.t4g.micro`, 20 GB encrypted gp3, single-AZ, in private subnets. Public access is disabled.
- **Network:** VPC `10.40.0.0/16`; application subnet `10.40.1.0/24`; database subnets `10.40.21.0/24` and `10.40.22.0/24`.
- **Firewall:** app SG allows 80/443 from the internet and 5432 to the DB SG only. DB SG allows 5432 from the app SG only. No SSH or RDP ingress.
- **Administration:** SSM Session Manager only. `sshd` is disabled; no key pair is attached.
- **Credentials:** the app reads the Groq key and database URL from SSM Parameter Store SecureString parameters at setup. The runtime `.env` is mode `600` and is git-ignored. No credentials are committed or logged.
- **AI:** Groq `openai/gpt-oss-20b` through the OpenAI-compatible Responses API with strict JSON schema. A Bedrock Guardrail (`l2c-journal-guardrail`, version 1) is configured for hate, violence, sexual, insults, misconduct, and prompt-attack filtering; blocked content is returned to the application as a safety rejection, not a provider failure.
- **Persistence:** data lives in RDS. Restarting `journal.service` left the entry readable through `GET /entries/{id}`.

### Evidence

- `POST /entries` -> HTTP 201 with a non-empty `entry.id`.
- `POST /entries/{id}/analyze` -> HTTP 200 in ~3.1 s with matching `entry_id`, sentiment, summary, and topics.
- Public certificate: Let's Encrypt, `CN=3-223-15-188.sslip.io`, valid through 2027-03-03.
- `GET /entries/{id}` after an application restart -> HTTP 200.
- `nc` to port 22 -> timeout; `ss -ltn` shows no SSH listener.
- RDS `PubliclyAccessible=false`; the endpoint resolves only to a private `10.40.x` address.
- `.env` permissions: `600`.

### Cost

Estimated on-demand: ~$26/month (EC2 ~$7.96, 8 GB gp3 ~$0.64, public IPv4 ~$3.65, RDS ~$14). A `phase4-capstone` budget of **$35/month** has 50/80/100% email alerts. Free-tier eligibility may reduce the compute and storage charges.

### Known limitation

The app runs on a single EC2 instance behind Caddy, and RDS is single-AZ, so there is no application or database high availability. A production deployment would use an ALB with ACM, at least two app instances across AZs, and a Multi-AZ RDS instance.

## Reference

This is additional reference material for the capstone in case you want to explore further or need help:

- [Testing and CI](docs/reference/testing-and-ci.md)
- [Troubleshooting](docs/reference/troubleshooting.md)
- [Sync your fork with upstream](docs/reference/upstream-sync.md)
- [Explore your database](docs/reference/explore-database.md)

> **Learning environment only:** This application has no authentication or
> per-user data isolation. Do not expose it publicly or store personal or
> sensitive journal content in it.

## License

MIT License - see [LICENSE](LICENSE).
