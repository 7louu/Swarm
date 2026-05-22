#!/bin/bash
set -e

export KUBECONFIG=/home/ubuntu/.kube/config

IMAGE_TAG="$1"

if [ -z "$IMAGE_TAG" ]; then
  echo "Error: IMAGE_TAG argument is required"
  exit 1
fi

export IMAGE_TAG="$IMAGE_TAG"

cd /opt/swarm

echo "Pulling images for tag: $IMAGE_TAG"
docker compose -f compose.prod.yml pull

echo "Starting services..."
docker compose -f compose.prod.yml up -d --remove-orphans

echo "Applying k8s routing..."
kubectl apply -f k8s/swarm-routing.yaml

echo "Applying Traefik TLS config..."
kubectl apply -f k8s/traefik-tls.yaml

echo "Deploy complete."
