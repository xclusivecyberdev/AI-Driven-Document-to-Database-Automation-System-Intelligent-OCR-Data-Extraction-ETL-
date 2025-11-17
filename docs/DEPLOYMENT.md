# Deployment Guide

This guide covers deploying the AI-Driven Document-to-Database Automation System in various environments.

## Prerequisites

- Docker & Docker Compose installed
- At least 4GB RAM available
- 10GB disk space
- (Optional) NVIDIA GPU for accelerated OCR

## Quick Start with Docker

### 1. Clone and Configure

```bash
# Clone the repository
git clone <repository-url>
cd document-automation-system

# Copy environment file
cp .env.example .env

# Edit .env with your configuration
nano .env
```

### 2. Start Services

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f backend
```

### 3. Access the System

- **Frontend Dashboard**: http://localhost:3000
- **API Documentation**: http://localhost:8000/api/docs
- **API Health Check**: http://localhost:8000/health

### 4. Stop Services

```bash
docker-compose down

# Stop and remove volumes (WARNING: deletes data)
docker-compose down -v
```

---

## Manual Installation (Development)

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Set up environment
cp ../.env.example .env
nano .env

# Initialize database
# (PostgreSQL and MongoDB should be running)

# Run migrations (if using Alembic)
alembic upgrade head

# Start server
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Set up environment
echo "VITE_API_URL=http://localhost:8000" > .env

# Start development server
npm run dev
```

### Database Setup

```bash
# PostgreSQL
docker run -d \
  --name postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=document_automation \
  -p 5432:5432 \
  postgres:15-alpine

# MongoDB
docker run -d \
  --name mongodb \
  -e MONGO_INITDB_ROOT_USERNAME=admin \
  -e MONGO_INITDB_ROOT_PASSWORD=admin123 \
  -p 27017:27017 \
  mongo:7

# Redis
docker run -d \
  --name redis \
  -p 6379:6379 \
  redis:7-alpine
```

---

## Production Deployment

### AWS Deployment

#### 1. Architecture

```
CloudFront (CDN)
    │
    ├─→ S3 (Frontend static files)
    │
    └─→ ALB (Application Load Balancer)
          │
          ├─→ ECS (Backend API - Auto-scaling)
          │    └─→ ECS Tasks (3+ instances)
          │
          ├─→ RDS PostgreSQL (Multi-AZ)
          ├─→ DocumentDB (MongoDB-compatible)
          └─→ ElastiCache Redis (Cluster mode)

S3 (Document storage)
Lambda (Async processing triggers)
SQS (Task queue)
CloudWatch (Monitoring & Logs)
```

#### 2. Infrastructure as Code (Terraform)

```hcl
# main.tf
provider "aws" {
  region = "us-east-1"
}

# VPC
resource "aws_vpc" "main" {
  cidr_block = "10.0.0.0/16"

  tags = {
    Name = "document-automation-vpc"
  }
}

# RDS PostgreSQL
resource "aws_db_instance" "postgres" {
  identifier           = "document-automation-db"
  engine              = "postgres"
  engine_version      = "15.3"
  instance_class      = "db.t3.medium"
  allocated_storage   = 100
  storage_encrypted   = true

  username = var.db_username
  password = var.db_password

  multi_az = true

  backup_retention_period = 7
  backup_window          = "03:00-04:00"

  vpc_security_group_ids = [aws_security_group.db.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name
}

# ECS Cluster
resource "aws_ecs_cluster" "main" {
  name = "document-automation-cluster"
}

# ECS Task Definition
resource "aws_ecs_task_definition" "backend" {
  family                   = "document-automation-backend"
  network_mode            = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                     = "2048"
  memory                  = "4096"

  container_definitions = jsonencode([
    {
      name  = "backend"
      image = "${aws_ecr_repository.backend.repository_url}:latest"

      portMappings = [{
        containerPort = 8000
        protocol      = "tcp"
      }]

      environment = [
        {
          name  = "POSTGRES_SERVER"
          value = aws_db_instance.postgres.endpoint
        }
      ]

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.backend.name
          "awslogs-region"        = "us-east-1"
          "awslogs-stream-prefix" = "backend"
        }
      }
    }
  ])
}

# ECS Service
resource "aws_ecs_service" "backend" {
  name            = "backend"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = 3
  launch_type     = "FARGATE"

  network_configuration {
    subnets         = aws_subnet.private[*].id
    security_groups = [aws_security_group.backend.id]
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }
}

# Application Load Balancer
resource "aws_lb" "main" {
  name               = "document-automation-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets           = aws_subnet.public[*].id
}

# S3 for document storage
resource "aws_s3_bucket" "documents" {
  bucket = "document-automation-uploads"

  versioning {
    enabled = true
  }

  server_side_encryption_configuration {
    rule {
      apply_server_side_encryption_by_default {
        sse_algorithm = "AES256"
      }
    }
  }
}

# CloudFront for frontend
resource "aws_cloudfront_distribution" "frontend" {
  enabled = true

  origin {
    domain_name = aws_s3_bucket.frontend.bucket_regional_domain_name
    origin_id   = "S3-frontend"
  }

  default_cache_behavior {
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD"]
    target_origin_id       = "S3-frontend"
    viewer_protocol_policy = "redirect-to-https"

    forwarded_values {
      query_string = false
      cookies {
        forward = "none"
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    acm_certificate_arn = aws_acm_certificate.main.arn
    ssl_support_method  = "sni-only"
  }
}
```

#### 3. Deployment Steps

```bash
# 1. Build and push Docker images
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

docker build -f docker/Dockerfile.backend -t document-automation-backend:latest .
docker tag document-automation-backend:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/document-automation-backend:latest
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/document-automation-backend:latest

# 2. Deploy infrastructure
terraform init
terraform plan
terraform apply

# 3. Deploy frontend to S3
cd frontend
npm run build
aws s3 sync dist/ s3://document-automation-frontend/

# 4. Invalidate CloudFront cache
aws cloudfront create-invalidation --distribution-id <distribution-id> --paths "/*"

# 5. Update ECS service
aws ecs update-service --cluster document-automation-cluster --service backend --force-new-deployment
```

---

### Google Cloud Platform (GCP)

```yaml
# app.yaml for App Engine
runtime: python311
env: standard
instance_class: F4

env_variables:
  POSTGRES_SERVER: "/cloudsql/<project>:<region>:<instance>"
  MONGODB_URL: "mongodb+srv://..."

automatic_scaling:
  target_cpu_utilization: 0.65
  min_instances: 2
  max_instances: 10
```

Deploy:
```bash
gcloud app deploy app.yaml
```

---

### Azure

```yaml
# azure-pipelines.yml
trigger:
  - main

pool:
  vmImage: 'ubuntu-latest'

steps:
- task: Docker@2
  inputs:
    containerRegistry: 'ACR'
    repository: 'document-automation-backend'
    command: 'buildAndPush'
    Dockerfile: 'docker/Dockerfile.backend'

- task: AzureWebAppContainer@1
  inputs:
    azureSubscription: '<subscription>'
    appName: 'document-automation'
    containers: '$(containerRegistry)/document-automation-backend:$(Build.BuildId)'
```

---

### Kubernetes (K8s)

#### 1. Create Kubernetes Manifests

```yaml
# k8s/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  namespace: document-automation
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      containers:
      - name: backend
        image: document-automation-backend:latest
        ports:
        - containerPort: 8000
        env:
        - name: POSTGRES_SERVER
          valueFrom:
            secretKeyRef:
              name: db-secret
              key: server
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: db-secret
              key: password
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: backend
  namespace: document-automation
spec:
  selector:
    app: backend
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: backend-hpa
  namespace: document-automation
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: backend
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

#### 2. Deploy to Kubernetes

```bash
# Create namespace
kubectl create namespace document-automation

# Create secrets
kubectl create secret generic db-secret \
  --from-literal=server=postgres-service \
  --from-literal=password=your-password \
  -n document-automation

# Apply manifests
kubectl apply -f k8s/

# Check status
kubectl get pods -n document-automation
kubectl get services -n document-automation

# View logs
kubectl logs -f deployment/backend -n document-automation
```

---

## Environment Variables

### Required Variables

```bash
# Security
SECRET_KEY=<random-32-char-string>

# Database
POSTGRES_SERVER=<host>
POSTGRES_USER=<user>
POSTGRES_PASSWORD=<password>
POSTGRES_DB=document_automation

MONGODB_URL=<mongodb-connection-string>

# Redis
REDIS_HOST=<host>
REDIS_PORT=6379

# OCR
OCR_ENGINE=easyocr
```

### Optional Variables

```bash
# External integrations
WEBHOOK_URL=https://your-webhook.com/endpoint
ERP_API_URL=https://erp-system.com/api
ERP_API_KEY=<api-key>

# Performance
MAX_WORKERS=4
BATCH_SIZE=10
PROCESSING_TIMEOUT=300

# Monitoring
SENTRY_DSN=<sentry-dsn>
LOG_LEVEL=INFO
```

---

## SSL/TLS Configuration

### Using Let's Encrypt with Nginx

```nginx
# /etc/nginx/sites-available/document-automation
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # Frontend
    location / {
        proxy_pass http://localhost:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Backend API
    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Generate certificate:
```bash
certbot --nginx -d your-domain.com
```

---

## Monitoring Setup

### Prometheus + Grafana

```yaml
# docker-compose.monitoring.yml
version: '3.8'

services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana:latest
    volumes:
      - grafana_data:/var/lib/grafana
    ports:
      - "3001:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin

volumes:
  prometheus_data:
  grafana_data:
```

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'backend'
    static_configs:
      - targets: ['backend:8000']
```

---

## Backup Strategy

### Database Backups

```bash
# PostgreSQL backup
docker exec postgres pg_dump -U postgres document_automation > backup_$(date +%Y%m%d).sql

# MongoDB backup
docker exec mongodb mongodump --out=/backup --db=document_automation

# Automated daily backups (cron)
0 2 * * * /path/to/backup-script.sh
```

### Backup Script

```bash
#!/bin/bash
# backup-script.sh

BACKUP_DIR="/backups"
DATE=$(date +%Y%m%d_%H%M%S)

# PostgreSQL
docker exec postgres pg_dump -U postgres document_automation | gzip > "$BACKUP_DIR/postgres_$DATE.sql.gz"

# MongoDB
docker exec mongodb mongodump --archive | gzip > "$BACKUP_DIR/mongodb_$DATE.archive.gz"

# Upload to S3
aws s3 cp "$BACKUP_DIR/postgres_$DATE.sql.gz" s3://backups/postgres/
aws s3 cp "$BACKUP_DIR/mongodb_$DATE.archive.gz" s3://backups/mongodb/

# Keep only last 30 days
find "$BACKUP_DIR" -name "*.gz" -mtime +30 -delete
```

---

## Troubleshooting

### Common Issues

1. **OCR engines not working**
   ```bash
   # Check if Tesseract is installed
   docker exec backend tesseract --version

   # Install if missing
   apt-get update && apt-get install -y tesseract-ocr
   ```

2. **High memory usage**
   - Reduce MAX_WORKERS
   - Enable GPU acceleration
   - Use smaller OCR models

3. **Slow processing**
   - Enable Redis caching
   - Use async processing
   - Scale horizontally

4. **Database connection errors**
   ```bash
   # Check database status
   docker-compose ps

   # View database logs
   docker-compose logs postgres

   # Test connection
   docker exec backend python -c "from app.core.database import engine; print(engine)"
   ```

---

## Security Checklist

- [ ] Change default passwords
- [ ] Enable HTTPS/TLS
- [ ] Set up firewall rules
- [ ] Enable database encryption
- [ ] Configure CORS properly
- [ ] Set up API rate limiting
- [ ] Enable audit logging
- [ ] Regular security updates
- [ ] Implement backup strategy
- [ ] Configure monitoring & alerts

---

## Performance Tuning

### Backend Optimization

```python
# app/core/config.py
settings = Settings(
    MAX_WORKERS=8,  # Increase for more parallel processing
    BATCH_SIZE=20,  # Larger batches
    PROCESSING_TIMEOUT=600,  # Longer timeout for complex documents
)
```

### Database Optimization

```sql
-- PostgreSQL indexes
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_type ON documents(document_type);
CREATE INDEX idx_documents_created ON documents(created_at);
CREATE INDEX idx_extractions_invoice_number ON extractions(invoice_number);
```

### Caching Strategy

```python
# Enable Redis caching
CACHE_TTL = 3600  # 1 hour
redis_client.setex(f"document:{document_id}", CACHE_TTL, json.dumps(data))
```

---

## Scaling Guidelines

| Load Level | Configuration |
|------------|--------------|
| **Small** (< 1000 docs/day) | Single server, 4GB RAM, 2 cores |
| **Medium** (1000-10K docs/day) | 2-3 servers, 8GB RAM each, load balancer |
| **Large** (10K-100K docs/day) | Auto-scaling (3-10 instances), dedicated DB servers, CDN |
| **Enterprise** (100K+ docs/day) | Kubernetes cluster, distributed processing, multiple regions |

---

## Support

For issues and questions:
- GitHub Issues: [repository-url]/issues
- Email: support@example.com
- Documentation: [docs-url]
