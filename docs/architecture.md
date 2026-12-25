# NuTech Digital — DevSecOps Capstone (Kelompok 3)

Platform e-commerce REST API berbasis **FastAPI + PostgreSQL** dengan pipeline DevSecOps lengkap (GitFlow, GitHub Actions, SonarCloud, Ansible + Vault, Docker Multi-Stage, Prometheus/Alertmanager/Grafana, dan ELK Stack + Filebeat).

## Arsitektur Sistem

```mermaid
flowchart LR
    Dev["Developer (GitFlow)"] -->|Push / PR| GH["GitHub Repo"]
    GH -->|Trigger| GHA["GitHub Actions CI"]
    GHA --> SQ["SonarCloud (Quality Gate)"]
    GHA -->|Self-Hosted Runner| ANS["Ansible + Vault"]
    ANS --> STG["Staging (:8081)"]
    ANS -->|Manual Approval| PRD["Production (:8080)"]
    STG & PRD -->|/metrics| PROM["Prometheus + Alertmanager"]
    PROM --> GRAF["Grafana (8 Panel)"]
    STG & PRD -->|Filebeat| LOG["Logstash (:5044)"]
    LOG --> ES["Elasticsearch"]
    ES --> KIB["Kibana (5 Viz + Alert)"]
```

## Menjalankan Lokal (Ringkas)
1. `.venv/bin/pytest` — jalankan unit test & cek coverage (≥ 70%)
2. `docker network create nutech-net`
3. `docker compose up -d --build`
4. Akses API: `http://localhost:8081/docs` | Health: `http://localhost:8081/health`

## Cara Trigger Pipeline
- **CI (Staging):** push ke `develop` atau buat PR ke `main`.
- **CD (Production):** merge PR `develop` → `main` (berhenti menunggu approval manual).