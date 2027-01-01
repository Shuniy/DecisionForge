# Harborline Reservation Service — Architecture and Reliability Specification

## Architecture decision

Harborline starts with a modular monolith backed by PostgreSQL 17. Reservation and inventory updates execute in the same database transaction, using row-level locking to prevent overselling. The transaction also inserts a record into a transactional outbox. A separate worker polls the outbox every 5 seconds and publishes reservation events to the message broker. Consumers deduplicate events using the event ID. Redis is optional for read caching; PostgreSQL remains the authoritative inventory store.

## Operational targets

The recovery point objective (RPO) is 5 minutes, and the recovery time objective (RTO) is 30 minutes. The reservation creation endpoint has a p95 latency target of 250 milliseconds under the defined load test. Database backups and point-in-time recovery must be tested quarterly. Alert when the oldest unpublished outbox event exceeds 60 seconds. The worker retries transient publication failures with exponential backoff and sends permanently failed events to a dead-letter queue.
