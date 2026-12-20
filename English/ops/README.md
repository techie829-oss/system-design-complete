# Local operations lab

Run each block from the **ops** directory in a POSIX terminal. Keep **projects/01-wallet** beside **ops** under the same parent. The Python route is offline. Containers need Docker Engine or Desktop with Compose v2.24+ and network access for the first image pulls. No paid service is required. Use Python 3.10+ and fake data only.

These exercises are intended for a trusted personal computer. The wallet has no authentication. Host ports bind to loopback, but local users, other processes and containers on a shared network can still reach services. Do not expose them through tunnels, public hosts or a shared cluster.

## 1. Prove the wallet contract

Start the wallet once, choosing either Python or Compose. Run the check in another terminal from **ops**. Stop one method before starting another on port 18080.

### Python only

```sh
python3 ../projects/01-wallet/app.py --test
DB_PATH=wallet-training.db HOST=127.0.0.1 PORT=18080 python3 ../projects/01-wallet/app.py --serve
```

Use Ctrl+C to stop. The local file wallet-training.db preserves the exercise history.

### Compose

```sh
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 90
docker compose ps
```

Compose builds the standard-library API as a non-root user. Only app.py and schema.sql enter the image. The container has a read-only root filesystem with writable storage for SQLite under /data. A named volume survives container replacement.

### Verification

```sh
python3 check_wallet.py
python3 check_wallet.py
```

A fresh database returns 200 for health, 201 for the first transfer, 200 for the identical replay and 409 for changed input under the same key. The second run gets 200 on the first POST too. Both runs together debit Asha only 1 paisa. A 422 can indicate an exhausted practice balance. A 503 warrants checking database permissions and contention.

```sh
docker compose logs --tail=25 wallet
docker compose down
```

For a deliberate reset of **only the training volume**, run `docker compose down -v` in this directory. The Python-only database is separate.

## 2. Measure a steady arrival rate

Run against the live wallet using k6 installed on the host.

```sh
k6 run wallet.k6.js
k6 run -e MODE=replay wallet.k6.js
```

The first test reads health. The second seeds one transfer of 1 paisa under a different fixed key and repeatedly checks the saved result. It exercises the duplicate path. Neither measures the capacity for new transfers. At 10 scheduled iterations per second for 30 seconds expect roughly 300 iterations per run. Thresholds require p95 below 300 ms, HTTP failures below 1%, successful checks above 99%, positive completed work and zero dropped starts. If iterations drop, inspect generator resources and available VUs before blaming SQLite. Report actual measurements, machine details and test mode.

## 3. Try a disposable Kubernetes cluster

Use Docker, kind and kubectl on a personal machine. Stop the wallet above. Choose a fresh cluster name as shown and stop if it already exists. Creating a kind cluster can change your current kubectl context. Note your previous context before starting. All kubectl commands below explicitly select the local cluster.

```sh
docker compose build wallet
kind create cluster --name sd-wallet-demo
kind load docker-image wallet-training:1.0.0 --name sd-wallet-demo
kubectl --context kind-sd-wallet-demo create namespace sd-wallet-training
kubectl --context kind-sd-wallet-demo apply -f k8s/wallet.yaml
kubectl --context kind-sd-wallet-demo -n sd-wallet-training rollout status deployment/wallet --timeout=120s
kubectl --context kind-sd-wallet-demo -n sd-wallet-training port-forward --address 127.0.0.1 service/wallet 18080:80
```

Run `python3 check_wallet.py` in another terminal. Startup and readiness check HTTP /health, which reads SQLite. Liveness checks whether TCP accepts connections. It cannot detect every application deadlock. ClusterIP stays internal. A single replica with Recreate and emptyDir intentionally loses records when the Pod is replaced. A container restart in the same Pod can reuse that directory. Do not scale this database design across Pods.

If rollout stalls, inspect Pod events and logs. ErrImageNeverPull means the local image name or cluster load needs checking. Stop port forwarding with Ctrl+C. Delete only the disposable cluster you created.

```sh
kubectl --context kind-sd-wallet-demo -n sd-wallet-training describe pods
kubectl --context kind-sd-wallet-demo -n sd-wallet-training logs deployment/wallet
kind delete cluster --name sd-wallet-demo
```

## 4. Optional service labs

Start one at a time. Each Python checker generates unique identifiers and prints the observed data. The final down command removes that lab's containers and volumes, including its practice data. Inspect logs before cleanup if a check fails. First pulls need extra disk space and time.

### Redis • cache invalidation

Budget 128 MiB for the container, with a 64 MB cache setting. The host port is 16379.

```sh
docker compose -f labs/redis.yaml up -d --wait --wait-timeout 60
python3 labs/check.py redis
docker compose -f labs/redis.yaml down -v
```

Expect a miss, SET of 125 with a 60-second expiry, a hit, a refused conditional overwrite of 150 and a miss after deletion. TTL measures remaining lifetime. It does not guarantee that the source has stayed unchanged. If a command fails, check that the container is healthy and that the host port was free.

### Kafka • one partition, two consumer groups

Allow 1.5 GiB for the container. The host listener uses 19092 and bundled CLI tools use kafka on 9092 inside Compose. This single KRaft broker has replication factor 1 and cannot demonstrate failover.

```sh
docker compose -f labs/kafka.yaml up -d --wait --wait-timeout 180
python3 labs/check.py kafka
docker compose -f labs/kafka.yaml down -v
```

The checker creates a topic, publishes P7 with stock=10 then stock=8, and reads from the beginning in two independent groups. Billing and audit should both print the ordered pair. A startup timeout can indicate insufficient memory or slow JVM startup. Check the advertised listener when testing outside Compose.

### Elasticsearch • analyzed text and exact filters

Budget 1.5 GiB for the container including a 512 MiB heap. HTTP on port 19200 uses no authentication or TLS in this local lab.

```sh
docker compose -f labs/elasticsearch.yaml up -d --wait --wait-timeout 210
python3 labs/check.py elasticsearch
docker compose -f labs/elasticsearch.yaml down -v
```

Three documents enter a fresh index. The text query kafka matches A and B. Filtering the keyword lang to hi leaves A. The lab explicitly refreshes once for predictable visibility. Frequent manual refreshes increase indexing cost. If startup fails, inspect memory and the log's virtual memory map requirement. Consult your runtime's guidance before changing host settings.

### RabbitMQ • exchange routing

Allow 768 MiB. The management API uses local port 15683 and AMQP uses 15684. Credentials in the Compose file are deliberately public exercise values.

```sh
docker compose -f labs/rabbitmq.yaml up -d --wait --wait-timeout 150
python3 labs/check.py rabbitmq
docker compose -f labs/rabbitmq.yaml down -v
```

Expect invoice.paid to reach two queues and invoice.void to match neither. Each matching queue returns invoice-7 once. The management API demonstrates routing. AMQP publisher confirms and crash recovery require a separate client exercise. For HTTP 401, check credentials and any existing lab volume.

For service logs substitute the relevant file name.

```sh
docker compose -f labs/kafka.yaml logs --tail=60
```

## 5. Inspect the CI example

The file `.github/workflows/ci.yml` is an optional template. To activate it in your own repository, place a copy under the repository root's .github/workflows directory with **ops** and **projects** as root-level siblings. The workflow runs the isolated tests, validates Compose, builds the image, exercises the local API and removes its own disposable stack. It has read-only repository permissions and no deployment step. Hosted runners may consume an account's allowance. All checks can be practiced locally.


## Lab verification

The wallet, Redis, Kafka and RabbitMQ checks passed in local Docker Compose runs. Both k6 modes passed against a local wallet. Results depend on the machine. The Elasticsearch checker passed against a local 8.19.0 server. The container image could not be extracted within the build machine’s disk quota. The Kubernetes and hosted CI examples were checked for syntax only. Use an isolated training environment.
