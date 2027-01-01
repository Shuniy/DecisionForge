# Harborline Inventory Reservations — Product Specification

Status: Draft for MVP

## Scope and business rules

Harborline allows customers to reserve available inventory during checkout. A reservation holds stock for 12 minutes and may contain at most 8 units of a single SKU. Customers may confirm or cancel a reservation before it expires. Expiration or cancellation releases the reserved units immediately. A confirmed reservation reduces the available stock permanently and cannot be cancelled through this workflow.

Reservation states are pending, confirmed, cancelled and expired. When the requested quantity exceeds available stock, the operation must be rejected; overselling is prohibited.

## Acceptance criteria

- Two concurrent requests for the last available unit result in only one successful reservation.
- A pending reservation expires exactly 12 minutes after creation, even if the customer closes the browser.
- Confirming an expired reservation fails without consuming stock.
- Staff can inspect reservation status and expiry time for customer support.
