#!/bin/bash
# Docker Engine 安装脚本 (Ubuntu 22.04)
# 使用方法: 在终端中运行 bash install_docker.sh

set -e

echo "=== 安装 Docker Engine ==="

sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

sudo usermod -aG docker $USER

echo ""
echo "=== Docker 安装完成 ==="
docker --version
docker compose version
echo ""
echo "提示: 运行 'newgrp docker' 或重新登录以免 sudo 使用 docker"
echo "然后运行: cd $(pwd) && docker compose up -d"
