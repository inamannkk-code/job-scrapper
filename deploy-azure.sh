#!/usr/bin/env bash
set -e

echo "=== 1. Updating System & Installing Docker ==="
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg lsb-release

if ! command -v docker &> /dev/null; then
    sudo mkdir -p /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
      $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
    sudo apt-get update
    sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
    sudo usermod -aG docker "$USER"
fi

echo "=== 2. Configuring Production Environment ==="
if [ ! -f .env.production ]; then
    cp .env.production.example .env.production
    PUBLIC_IP=$(curl -s ifconfig.me || echo "localhost")
    sed -i "s|NEXT_PUBLIC_API_URL=.*|NEXT_PUBLIC_API_URL=http://${PUBLIC_IP}:8000/api/v1|g" .env.production
fi

echo "=== 3. Building & Starting All Containers ==="
docker compose -f docker-compose.prod.yml up -d --build

echo "=== 4. Verifying Container Status ==="
docker compose -f docker-compose.prod.yml ps

echo "Deployment finished. Access the Web GUI on port 3000."
