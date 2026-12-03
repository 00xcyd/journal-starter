# Secure Your Journal API — capstone retrospective

> The live AWS environment was torn down after the Learn to Cloud Phase 6 verification. This document records the controls, evidence, and the gaps that remain.

## What shipped

| Area | Control |
|---|---|
| Human access | `l2c-admin-user` sign-in identity with MFA, assuming `l2c-admin`; root is break-glass only |
| CI/CD identity | GitHub OIDC roles `l2c-journal-gha-ecr` and `l2c-journal-gha-deploy`; no static AWS keys in GitHub |
| Workload identity | Dedicated `journal-api` Kubernetes ServiceAccount with `automountServiceAccountToken: false`; ESO runs as `l2c-journal-eso` through IRSA |
| Secrets | AWS Secrets Manager `l2c/journal-api`; External Secrets Operator syncs `journal-api-secrets` hourly; no plaintext `.env` in production |
| Database | RDS private (`PubliclyAccessible=false`), app-SG-only ingress, encrypted storage; EKS Postgres is ClusterIP-only |
| Transport | Caddy + Let's Encrypt, HTTP→HTTPS 308, HSTS `max-age=31536000`, `nosniff` |
| Audit | Multi-region CloudTrail `l2c-trail`, log-file validation, S3 + CloudWatch Logs, 365-day S3 retention |
| Alerts | Security-group change, failed console login, and root-usage alarms → SNS email; live test delivered |
| Scanning | Advanced CodeQL for Python on push/PR/schedule; 0 open alerts on main |
| Network evidence | VPC flow logs for both VPCs; rejected internet scans visible, HTTPS accepted |
| WAF lab | Temporary CloudFront + WAF blocked SQLi/XSS with 403; destroyed after proof |

## Evidence

- Main commit: `158e74ced538beb294453ab8a3f594b66e5326b8`.
- `GET /version` and `HEAD /version` both return 200; HSTS present.
- `http://3-93-215-24.sslip.io/entries` returns 308, never a plaintext 200.
- Production deployment recorded for the same SHA.
- ESO `SecretSynced`; secret values hash-match the original values.
- CodeQL run green for `158e74c`; 0 open code-scanning alerts.
- Local RDS connection fails; EC2→RDS succeeds; EKS pod→`journal-db` succeeds.
- CloudTrail logging with no delivery errors; root-usage alarm fired during break-glass work, proving the alert path.
- EC2 `/opt/journal/.env` removed; the service now fetches `/l2c/journal/*` from SSM at startup.

## What I would do differently

1. **Enable GuardDuty before the phase.** The account returns `SubscriptionRequiredException` for GuardDuty and Security Hub, so the managed threat-detection step is blocked. The compensating controls are CloudTrail, three alarms, and flow logs. Next time: verify the account plan/payment method before relying on the service.
2. **Use a managed RDS database for the EKS deployment.** The EKS app currently uses an in-cluster Postgres because the EKS VPC and the RDS VPC are not peered. A production design would peer the VPCs or put EKS and RDS in the same VPC and use RDS.
3. **Keep CloudFront + WAF permanently.** The temporary lab proved the controls, but the production URL still goes straight to the node. A permanent design needs an ALB/ACM origin or a trusted origin certificate, and the origin SG restricted to CloudFront.
4. **Run the EC2 app as a non-root OS user.** The app now uses SSM, but the uv-managed venv lives under `/root`, so the `journal` user could not execute it. The cloud identity is scoped; the OS user is a remaining gap. Rebuild the venv with a system Python or a `/opt` runtime.
5. **Add Dependabot and update CodeQL to v4.** CodeQL v3 still runs but is deprecated; Dependabot is the recommended defense-in-depth.
6. **Use IAM Identity Center instead of an IAM sign-in user.** The current setup is MFA-gated and works, but Identity Center is the cleaner human-access model.
7. **Manage the capstone infrastructure with Terraform.** The EKS/RDS/EC2 resources were bootstrapped with eksctl and manual steps; the Terraform lab covered the VM workflow but not the full capstone.

## Key takeaways

- Least privilege is a chain: human identity, CI identity, workload identity, and the secret-reading identity are separate.
- Secrets Manager is the source of truth; Kubernetes Secrets and ESO are projections, not copies.
- Test controls from both outside and inside: private DB, HTTPS redirect, and HSTS all need external evidence.
- An alert without a confirmed notification channel is only a dashboard. Confirm the SNS subscription and trigger a test.
- CloudFront + WAF is easy to attach, but the origin path (Host header, TLS chain) is the hard part.
- Document blockers honestly. The GuardDuty restriction is an account issue, not a missing control.

## LinkedIn post draft

> I just finished the Learn to Cloud “Secure Your Journal API” capstone. The app is a FastAPI journal with an AI analysis endpoint, deployed on EKS with GitHub Actions OIDC, ECR, and External Secrets Operator.
>
> Security work that shipped:
> - Dedicated IAM roles and MFA for human access; no static AWS keys in CI
> - Secrets Manager → ESO → Kubernetes, with a workload service account and IRSA
> - Private RDS, app-SG-only database access, and no public database endpoint
> - HTTPS everywhere, HTTP→HTTPS redirect, and HSTS
> - Multi-region CloudTrail, security-group/login/root alarms, and VPC flow logs
> - CodeQL advanced setup for Python, green on main with zero open alerts
> - A temporary CloudFront + WAF lab that blocked SQLi and XSS with 403 before I tore it down
>
> The honest gap: GuardDuty and Security Hub are blocked by an account subscription restriction, so I compensated with CloudTrail, CloudWatch alarms, and flow logs. That was a good reminder that controls are only useful when the notification channel is confirmed and the account can actually enable the service.
>
> Repo: https://github.com/00xcyd/journal-starter
>
> #CloudSecurity #AWS #DevSecOps #Kubernetes #LearnToCloud
