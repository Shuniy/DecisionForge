# Harborline Reservation API — Interface Specification

Version: 1.0

## Create a reservation

`POST /v1/reservations` accepts a JSON body containing `sku` and `quantity`. Clients must provide an `Idempotency-Key` header. The API returns HTTP 201 and a body containing `reservation_id`, `status`, and `expires_at` when a reservation is created. Repeating a request with the same key and identical payload returns the original response without creating another reservation. Reusing a key with a different payload returns HTTP 409. Idempotency keys are retained for 24 hours.

## Other operations and errors

- `GET /v1/reservations/{reservation_id}` returns the current reservation state or HTTP 404 for an unknown identifier.
- `POST /v1/reservations/{reservation_id}/confirm` confirms a pending reservation.
- `POST /v1/reservations/{reservation_id}/cancel` cancels a pending reservation.
- Invalid JSON fields or quantities return HTTP 422. Insufficient inventory returns HTTP 409 with error code `INSUFFICIENT_STOCK`.
