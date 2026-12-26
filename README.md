# NuTech Digital — DevSecOps Capstone (Kelompok 3)

Platform REST API e-commerce berbasis **FastAPI + PostgreSQL** yang dilengkapi pipeline **DevSecOps end-to-end** untuk UAS Mata Kuliah **DevOpsSec (`KBTI210102`)**, STT Terpadu Nurul Fikri.

> **Catatan Arsitektur CI/CD:** Atas kesesuaian kebutuhan proyek dan efisiensi resource laptop lokal, engine CI/CD menggunakan **GitHub Actions + Self-Hosted Runner** dan SAST menggunakan **SonarQube Community (Docker lokal)** sebagai pengganti Jenkins sehingga tetap hemat RAM dan tidak memerlukan tunneling eksternal.

---

## Anggota Kelompok 3

1. Ikhsan Rabbani
2. Alexander
3. Danish
4. Salman
5. Ahmad Wildan
6. M. Faras
7. Fatudin Wicaksono
8. Fahmi Radiansyah
9. Ryandra Athaya Saleh

---

## Arsitektur Sistem

```mermaid
flowchart LR
    Dev["Developer (GitFlow)"] -->|Push / PR| GH["GitHub Repository"]
    GH -->|Trigger| CI["GitHub Actions CI (Self-Hosted Runner)"]
    CI --> TEST["Pytest (Coverage >= 70%) + Ruff"]
    TEST --> SQ["SonarQube Lokal (:9000) + Quality Gate"]
    SQ -->|Pass| ART["Archive & Upload Artifact"]
    SQ -->|Push develop| CD_STG["CD Staging (Ansible + Vault)"]
    CD_STG --> STG["Staging (:8081) + Health Check 3x30s"]
    SQ -->|Merge main| GATE["Production Gate (Manual Approval)"]
    GATE --> CD_PRD["CD Production (Ansible + Vault)"]
    CD_PRD --> PRD["Production (:8080) + Auto-Rollback"]
    STG & PRD -->|/metrics| PROM["Prometheus (:9090) + Alertmanager (:9093)"]
    PROM --> GRAF["Grafana (:3000) - 8 Panel YAML"]
    PROM -->|Alert| SLACK["Slack #devsecops-alerts"]
    STG & PRD -->|docker-log-bridge + Filebeat| LS["Logstash (:5044) Grok"]
    LS --> ES["Elasticsearch (:9200): nginx-logs-* & app-logs-*"]
    ES --> KIB["Kibana (:5601) - 5 Viz + Alert"]
```

---

## Pemetaan Komponen & Port

| Komponen UAS | Tools / Konfigurasi | Port Host | Lokasi File |
|---|---|---|---|
| **Aplikasi Target** | FastAPI + PostgreSQL + Pytest (`98.6%` cov) | `8081` (staging), `8080` (prod) | `app/`, `tests/` |
| **(a) SCM & GitFlow** | GitHub (`main`, `develop`, `feature/*`, `hotfix/*`) + Ruleset | — | `README.md`, `docs/`, `.gitignore` |
| **(b) CI & SAST** | GitHub Actions 5 stage + SonarQube Custom QG + Slack | `9000` (SonarQube) | `.github/workflows/ci.yml`, `sonar/`, `sonar-project.properties` |
| **(c) Config Management** | Ansible (`provision.yml`, `deploy.yml`) + Vault AES-256 | — | `ansible/` |
| **(d) CD, Gate & Rollback** | GitHub Environments (`production`) + Self-Hosted Runner | — | `.github/workflows/cd.yml` |
| **(e) Container & Orchestration** | Multi-stage `Dockerfile` (`435 MB` → `138 MB`), Nginx, Compose | `8081`/`8080` | `Dockerfile`, `docker-compose.yml`, `nginx/nginx.conf` |
| **(f) Monitoring** | Prometheus (4 targets, 5 alerts), Alertmanager, Grafana (8 panels) | `9090`, `9093`, `3000`, `9100`, `8082`, `9113` | `monitoring/`, `grafana/provisioning/` |
| **(g) Logging (ELK)** | Elasticsearch single-node, Logstash, Kibana, Filebeat autodiscover | `9200`, `5044`, `5601` | `elk/` |

---

## Menjalankan Proyek Secara Lokal (Step-by-Step)

### 1. Prasyarat
- Docker Engine / Docker Desktop (WSL2) + Docker Compose v2
- Python 3.12+
- Ansible (`ansible-core`)

### 2. Jalankan Aplikasi & Unit Test
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check app tests
.venv/bin/pytest # Otomatis gagal jika coverage < 70%
```

### 3. Buat Docker Network & Jalankan Stack Aplikasi via Ansible + Vault
```bash
docker network create nutech-net

# Siapkan password Vault lokal (JANGAN di-commit; sudah ada di .gitignore)
echo "PASSWORD_VAULT_ANDA" > .vault_pass
chmod 600 .vault_pass

# Provision & Deploy ke Staging (idempotent)
ansible-playbook ansible/provision.yml -i ansible/inventory/staging --vault-password-file .vault_pass
ansible-playbook ansible/deploy.yml -i ansible/inventory/staging --vault-password-file .vault_pass
```
Verifikasi: `curl http://localhost:8081/health`

### 4. Jalankan SonarQube Lokal (SAST)
```bash
# Pastikan .env lokal sudah diisi SONAR_DB_PASSWORD (contoh di .env.example)
docker compose --env-file .env -f sonar/docker-compose.sonarqube.yml up -d
```
Akses UI: `http://localhost:9000` (login awal `admin`/`admin`, lalu ganti password & buat Quality Gate `NuTech-UAS-QG`).

### 5. Jalankan Monitoring (Prometheus, Alertmanager & Grafana)
```bash
cp monitoring/alertmanager/alertmanager.yml.example monitoring/alertmanager/alertmanager.yml
# Isi api_url Slack Incoming Webhook di monitoring/alertmanager/alertmanager.yml (di-gitignore)
docker compose -p nutech-monitoring -f monitoring/docker-compose.monitoring.yml up -d
```
- Prometheus Targets: `http://localhost:9090/targets`
- Prometheus Alerts: `http://localhost:9090/alerts`
- Alertmanager: `http://localhost:9093`
- Grafana (`admin`/`admin`): `http://localhost:3000` → Folder **NuTech DevSecOps** → **NuTech Digital - DevSecOps Overview**

### 6. Jalankan ELK Stack & Filebeat
```bash
docker compose -p nutech-elk -f elk/docker-compose.elk.yml up -d
```
- Verifikasi indeks terpisah: `curl http://localhost:9200/_cat/indices?v` (harus muncul `nginx-logs-*` dan `app-logs-*`).
- Akses Kibana: `http://localhost:5601`.
- Import backup Dashboard 5 visualisasi: **Stack Management → Saved Objects → Import** → pilih file `elk/kibana/nutech-dashboard.ndjson`.

> **Catatan Docker Desktop WSL2:** Filebeat autodiscover menggunakan sidecar ringan `elk/log-bridge/bridge.py` karena pada Docker Desktop Windows folder `/var/lib/docker/containers` di dalam distro WSL kosong (log asli berada di dalam VM Docker Desktop). Sidecar membaca container berlabel `co.elastic.logs/enabled=true` via `/var/run/docker.sock` ke volume bersama sehingga Filebeat tetap mengirim log ke Logstash port `5044`.

---

## Cara Men-trigger Pipeline & Simulasi Kegagalan

### GitHub Secrets Wajib
- `SONAR_TOKEN` — token project dari SonarQube lokal
- `SONAR_HOST_URL` — `http://localhost:9000`
- `SLACK_WEBHOOK_URL` — URL Slack Incoming Webhook
- `ANSIBLE_VAULT_PASSWORD` — isi password `.vault_pass`

### Trigger Pipeline
1. **CI Pipeline (`ci.yml`):** otomatis berjalan saat `push` ke `develop`/`main` atau `pull_request` ke `develop`/`main`.
2. **CD Staging (`cd.yml`):** otomatis deploy ke `:8081` + Health Check 3×30s saat PR di-merge ke `develop`.
3. **CD Production & Production Gate:** saat PR `develop` → `main` di-merge, pipeline berhenti di status **Waiting for review** (`environment: production`) hingga disetujui secara manual.
4. **Uji Auto-Rollback:** buka **Actions → CD Pipeline → Run workflow** → pilih branch `main` → centang **`simulate_prod_failure`**.

### Simulasi Alert Monitoring & Logging
- **Alert `ServiceDown` (Prometheus → Slack):**
  ```bash
  docker stop nutech-staging-app
  # Tunggu ~1.5 menit -> cek http://localhost:9090/alerts & Slack
  docker start nutech-staging-app
  ```
- **Alert Error Log `> 10` dalam 5 menit (Kibana):**
  ```bash
  for i in $(seq 1 12); do curl -s -o /dev/null http://localhost:8080/api/v1/simulate-error; done
  ```
