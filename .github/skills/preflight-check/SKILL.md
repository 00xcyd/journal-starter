---
name: preflight-check
description: Validate that the Journal API capstone is ready to submit. Use when asked to run the preflight check or before opening the final capstone PR.
---

# Capstone preflight check

Run these checks from the repository root and report a concise pass/fail table. Fix any failure before declaring the capstone ready.

## 1. Required files

Confirm these exist and are non-empty:

- `pyproject.toml`
- `uv.lock`
- `Dockerfile`
- `k8s/journal-api.yaml`
- `k8s/postgres.yaml`
- `.github/workflows/ci.yml`
- `README.md`

Fail if any file is missing.

## 2. Tests

```bash
uv run pytest -q
```

The full suite must pass. Report the final summary line.

## 3. Container build

```bash
docker build --platform linux/amd64 -t journal-api:preflight .
```

The build must succeed and produce an image. Do not push the preflight tag.

## 4. Terraform validation

The Terraform lab lives next to the app repo:

```bash
terraform -chdir=../cloud_prep/terraform-iac validate
```

If the directory is intentionally absent, report a skip instead of a failure. Do not run `terraform apply` or create cloud resources from this skill.

## 5. Kubernetes YAML

Parse every manifest with Python:

```bash
uv run python - <<'PY'
import glob
import yaml
for path in sorted(glob.glob("k8s/*.yaml")):
    with open(path, encoding="utf-8") as fh:
        list(yaml.safe_load_all(fh))
    print(f"valid: {path}")
PY
```

Fail if any file is not valid YAML.

## 6. Report

Return a table with each check, its command, and PASS/FAIL. Include the failing command output when a check fails. Do not include `.env` values, API keys, or other secrets in the report.
