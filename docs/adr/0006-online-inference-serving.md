# ADR 0006: Online-first inference serving

- Status: Accepted
- Date: 2026-12-26

## Context

The original design snapshots define batch-first serving: an hourly champion
inference job (MP-039) materializes forecasts into a forecast store (MP-038),
and FastAPI (MP-041) serves cached forecasts with a P95 < 500 ms target for
cached queries. Under that model a forecast waits for the scheduled job, the
precomputed store is the source of truth, and the API cannot compute a
prediction for an arbitrary cutoff.

The product needs the latest point-in-time forecast as soon as new market data
is available, reproducible lineage per prediction, shadow/challenger
evaluation and rollback, and an operational footprint compatible with the
project's OCI VM deployment target (single-host K3S contract in ADR-0005).
Forecasts are probabilistic 24-hour realized-volatility predictions over
hourly closed candles for BTCUSDT, ETHUSDT, and QQQUSDT.

## Decision

1. **Online inference on the request path.** The serving service computes the
   champion prediction per request (for example `POST /v1/predict` and
   `GET /v1/forecasts/{asset}?as_of=...`): it fixes an explicit cutoff,
   resolves the champion alias from the model registry, assembles or reads
   point-in-time features and materialized target history, executes the
   packaged predictor, and returns the forecast envelope (`instrument`,
   `target`, `generated_at`, `horizon_hours`, `model_version`, `alias`,
   `data_cutoff`, `feature_set_version`, `p10`, `p50`, `p90`).
2. **Point-in-time correctness is non-negotiable.** Only closed candles and
   targets with `availability_time`/`target_computed_at <= cutoff` may be
   used. `market_v1` needs the last 25 closed hourly candles; baseline and
   EWMA quantiles need up to 168 materialized targets (about 200 hourly
   candles). The online path reuses the existing feature builder and target
   contracts; parity with offline datasets is covered by tests.
3. **Freshness cadence is defined by the data, not the request rate.** Current
   models change their input when a new hourly candle closes. Repeated
   requests for the same cutoff are deterministic and return the same
   prediction. Sub-hour updates require a different granularity, feature set,
   and target, and are explicitly out of scope for this decision. (Amended by
   ADR-0007 for the parallel 1-minute short-horizon track.)
4. **Deterministic prediction cache and prediction ledger.** Predictions are
   keyed by `(instrument, target, cutoff, feature_set_version, model_version)`.
   The first request for a key computes and persists the prediction; later
   requests reuse it. Persistence is an append-only prediction ledger
   (reshaping MP-038) used for audit, monitoring, shadow comparisons, and the
   24-hour ground-truth join (MP-040). The ledger is the system of record; it
   is not a precomputed read cache.
5. **Serving snapshot for inputs.** A serving snapshot holds the latest closed
   candles and materialized targets per instrument (and optionally the latest
   features per cutoff), maintained by the ingestion and materialization
   jobs. The inference path reads this snapshot; raw immutable storage stays
   in MinIO/Parquet. A low-latency cache (in-process or Redis) is optional and
   never the system of record.
6. **Scheduled jobs remain for data and lifecycle work.** Ingestion, quality,
   target materialization, dataset building, training, evaluation, and
   optional warm-up of the latest prediction after a candle closes stay
   scheduled. MP-039 (hourly champion job) is reshaped into an optional
   warm/precompute step, not a prerequisite for serving.
7. **Registry alias, shadow, and rollback.** Champion resolution uses a cached
   registry alias and supports reload without redeploy. A challenger runs in
   shadow on the same request path (logged, never returned to the caller
   unless promoted). Rollback is an alias switch; promotion gates use the
   online latency SLO.
8. **Latency SLO is restated for inference.** The serving target is P95
   < 500 ms for a warm online prediction (feature assembly plus predictor), to
   be validated by the load test (MP-051). The old "cached query" wording is
   superseded.
9. **Deployment target is the OCI VM via the K3S contract.** The service runs
   as an immutable image from GHCR under the existing two-repository K3S
   deployment contract (namespace `marketpulse`, Traefik IngressRoute only at
   the C3 public gate). EKS/Terraform/Helm/ArgoCD tickets (MP-044–MP-046) are
   superseded by this deployment path for the current milestone.

## Interfaces

- `POST /v1/predict` or `GET /v1/forecasts/{asset}?as_of=...` returns a
  quantile forecast with lineage fields; errors are explicit: `404` unknown
  instrument, `409` no closed data or no fresh data for the cutoff, `503`
  champion model not loaded.
- `GET /v1/forecasts/{asset}` returns the latest persisted prediction from the
  ledger when available.
- `/health`, `/ready`, and `/metrics` include model-loaded and data-freshness
  state; readiness fails when the champion artifact or serving snapshot is
  unusable.

## Consequences

- A new forecast is available as soon as the latest hourly candle is ingested
  and the serving snapshot is updated; no wait for an hourly batch
  materialization window.
- Serving availability now depends on data freshness and model availability;
  the API returns explicit stale/model errors and records them in metrics.
- C3 scope is reshaped: MP-038 becomes prediction ledger plus serving snapshot
  tables; MP-039 becomes optional warm/precompute; MP-041 becomes online
  predict plus latest read; MP-044–MP-046 are superseded; MP-048, MP-049,
  MP-050, and MP-051 target online inference.
- MP-030 (serializable model/predict contract) and MP-032 (registry aliases)
  become earlier prerequisites.
- Redis or any other low-latency cache is an optional optimization evaluated
  after OCI VM profiling; the default baseline uses the existing PostgreSQL
  serving snapshot and ledger plus an in-process cache.
- Sub-hour prediction refresh (for example reacting to intraday Binance moves)
  is a later model and data-granularity change, not an API trigger change.

## Validation (2026-12-26)

Profiled the OCI VM `gabo-vm-arm`: single-node K3S v1.34.3 with Traefik on
Oracle Linux 9.6, aarch64 (Neoverse-N1), 4 vCPU, 22 GiB RAM (about 12 GiB
available), and a 30 GiB root disk with 14 GiB free. No Redis, Postgres,
MinIO, or MLflow host binaries are installed, and the cluster already runs
other application namespaces. This reinforces the baseline choice: do not add
Redis initially; build images for `linux/arm64` (multi-arch with the existing
contract); and size the serving snapshot, prediction ledger, and artifact
storage within the available disk budget. Redis remains a candidate only for
a future event-driven or sub-hour design.

All MarketPulse data on the VM (raw/derived data, artifacts, caches, model
storage, PostgreSQL/MinIO volumes, and PV backing paths) MUST live under
`/mnt/tesis_data`; the 30 GiB root disk and the default K3S `local-path`
under `/var/lib/rancher` are not valid storage targets for this project.

## Superseded statements

The following statements in the original design snapshots are superseded by
this ADR:

- `docs/design/technical-design.md` §2 row 8 ("Batch forecast + FastAPI
  cacheada"), §3 serving row, §9 API/storage description, and §13 ("el
  dashboard ... no ejecuta ... inferencia pesada bajo demanda").
- `docs/design/business-design.md` §5 serving row ("Último forecast por API y
  batch horario") and §8 serving SLO ("P95 < 500 ms para forecast cacheado").
