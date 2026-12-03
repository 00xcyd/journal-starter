# Kubernetes manifests

## Local kind cluster

```bash
# build an arm64 image for the local Docker/kind node
docker buildx build --platform linux/arm64 --load -t journal-api:local-arm64 .

kind create cluster --name journal-lab --config k8s/kind-config.yaml
kind load docker-image journal-api:local-arm64 --name journal-lab

kubectl apply -f k8s/postgres.yaml
kubectl rollout status deployment/journal-db

kubectl create secret generic journal-api-secrets \
  --from-literal=DATABASE_URL='postgresql://postgres:postgres@journal-db:5432/career_journal' \
  --from-literal=OPENAI_API_KEY='<groq-key>' \
  --from-literal=OPENAI_BASE_URL='https://api.groq.com/openai/v1' \
  --from-literal=OPENAI_MODEL='openai/gpt-oss-20b'

kubectl apply -f k8s/journal-api.yaml
kubectl rollout status deployment/journal-api

# NodePort 30080 is mapped to localhost by kind-config.yaml
curl http://localhost:30080/entries
```

Delete the local cluster:

```bash
kind delete cluster --name journal-lab
```

## Amazon EKS

The EKS cluster uses the existing default VPC public subnets and no NAT gateway. The app image comes from ECR (`journal-api:latest`).

```bash
eksctl create cluster \
  --name journal-eks --region us-east-1 \
  --vpc-public-subnets <public-subnet-a>,<public-subnet-b> \
  --vpc-nat-mode Disable \
  --nodegroup-name workers --node-type t3.small \
  --nodes 1 --nodes-min 1 --nodes-max 2 \
  --node-volume-size 20 --managed --with-oidc --full-ecr-access

aws eks update-kubeconfig --name journal-eks --region us-east-1

kubectl apply -f k8s/postgres.yaml
kubectl rollout status deployment/journal-db

kubectl create secret generic journal-api-secrets \
  --from-literal=DATABASE_URL='postgresql://postgres:postgres@journal-db:5432/career_journal' \
  --from-literal=OPENAI_API_KEY='<groq-key>' \
  --from-literal=OPENAI_BASE_URL='https://api.groq.com/openai/v1' \
  --from-literal=OPENAI_MODEL='openai/gpt-oss-20b'

kubectl apply -f k8s/journal-api.yaml
kubectl set image deployment/journal-api journal-api=<account>.dkr.ecr.us-east-1.amazonaws.com/journal-api:latest
kubectl rollout status deployment/journal-api

kubectl port-forward service/journal-api 8080:8000
curl http://127.0.0.1:8080/entries
```

The in-cluster Postgres is for the lab only; production should use RDS or another managed database.
