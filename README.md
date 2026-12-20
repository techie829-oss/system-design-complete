# System Design Complete (English + हिन्दी) — 100 Chapters & 15 Runnable Projects

**Live Interactive Course Portal:** https://techie829-oss.github.io/system-design-complete/

- **English Study Desk:** [Open English Edition](https://techie829-oss.github.io/system-design-complete/English/Start.html)
- **Hindi Study Desk (हिन्दी):** [Open Hindi Edition](https://techie829-oss.github.io/system-design-complete/Hindi/Start.html)
- **Bilingual EN + HI Reader:** [Open Bilingual Foundations (Ch 1–30)](https://techie829-oss.github.io/system-design-complete/Bilingual/System-Design-EN-HI.html)
- **Video Walkthroughs & Tech Deep-Dives:** [@coolphpelearning on YouTube](https://www.youtube.com/@coolphpelearning)

---

## What Is Included

| Module / Resource | Details |
|---|---|
| **100 System Design Chapters (20 Weeks)** | Foundations, APIs, Databases, Caching, Sharding, CAP/Consensus, LLD/SOLID, Kafka/RabbitMQ/Redis/Elasticsearch, Cloud/K8s/Terraform, AI/LLM Serving & RAG, 30 Case Studies |
| **15 Runnable Coding Projects** | `projects/01-wallet` through `15-routing` in **Python 3.10+**, **Java 17+**, and **Node.js 18+** with built-in `--demo` and `--test` verification |
| **Infrastructure & Ops Labs** | Docker Compose, Kubernetes manifest (`ops/k8s/wallet.yaml`), `k6` load testing, plus Redis, Kafka, Elasticsearch & RabbitMQ labs (`ops/labs/`) |
| **Practice & Assessments** | **1,200** numerical calculation drills (`30` topics × `40` variants), **20** timed mock exams (`50` points each), **500** interview flashcards (`Interview.csv`), and **500** Moodle GIFT questions (`ExamBank.gift`) |
| **Printable Textbooks & Workbooks** | `Foundation.pdf` (112 pages), `Advanced.pdf` (154 pages), `Workbook.pdf` (30 pages), plus Bilingual `System-Design-EN-HI.pdf` |
| **Chapter Recap Videos** | `100` English (`English/Videos/`) + `100` Hindi (`Hindi/Videos/`) offline chapter recaps |

---

## Quick Start (Local Coding Projects)

Clone the repository and run any project locally without needing cloud accounts:

```bash
git clone https://github.com/techie829-oss/system-design-complete.git
cd system-design-complete/English/projects/01-wallet
python3 app.py --test
python3 app.py --demo
```

Run Java (`04-parking`, `05-matching`, `06-breaker`) or Node.js (`07-links`, `08-webhooks`, `09-feed`) projects the same way:

```bash
cd ../04-parking && java Main.java --test
cd ../07-links && node app.js --test
```

For Docker/Kubernetes/Messaging labs:

```bash
cd ../../ops
cat README.md
```

---

## Curriculum Overview

- **01–30 · Foundations & Core Interviews:** Capacity estimation, SLOs, Indexing, Concurrency, Replication, Sharding, Load Balancing, Caching, CDNs, Backpressure, Rate Limiting, CAP, Consensus, Idempotency & Sagas, Parking Lot, URL Shortener, Chat, Social Feed, VOD, Ride Matching
- **31–42 · LLD, Contracts & Runtimes:** Domain Boundaries, SOLID, Patterns, UML, State Machines, REST/GraphQL/gRPC, OAuth 2.0/OIDC, Webhooks, Async/Thread Pools
- **43–60 · Storage Internals & Messaging:** B+/LSM Trees, MVCC, Two-Phase Commit, Dynamo Quorums, Bloom Filters, Redis, Elasticsearch, Kafka, RabbitMQ, Stream Windowing
- **61–75 · Cloud, Infra & AI Systems:** Docker, Kubernetes, CI/CD, Terraform, k6, AWS/Azure/GCP, FinOps, Regional Failover, Embeddings/Vector Search, Serving LLMs Under Load, Grounded RAG
- **76–100 · Production Case Studies:** Checkout, Food Delivery, UPI Tracking, Cloud Drive, Live Traffic, Notifications, Order Book, Collaborative Editing, Live Video/Chat, Autocomplete, Distributed Scheduler & IDs, Feature Flags, Multi-Tenant Billing

---

## Licensing & Attribution

Please see [NOTICE.md](NOTICE.md) and each edition's `Guides/Credits.html`:

- **English Audio Recaps (`English/Videos/*.mp4`):** Synthesized locally with Piper (`en_US-ljspeech-medium`), trained on the public-domain LJ Speech dataset.
- **Hindi Audio Recaps (`Hindi/Videos/*.mp4`):** Synthesized with Piper (`hi_IN-pratham-medium`), whose training corpus (AI4Bharat IndicNLP) carries **CC BY-NC-SA 4.0 (Non-Commercial, ShareAlike)**. Hindi MP4 recaps are shared for **non-commercial educational use only** with attribution.
- **Fonts:** Bundled Noto Sans Devanagari (`Hindi/Guides/Font.css`) is licensed under the SIL Open Font License 1.1.
