# API documentation

Live Swagger UI is at `/api/docs/`. The schema is at `/api/schema/` and in [openapi.yaml](openapi.yaml). Import the [Postman collection](../postman/University%20Records.postman_collection.json) and set its environment-specific base URL. Send `Authorization: Token <token>` after sign-in. Use the API host configured for the current environment.

| Endpoint | Methods | Purpose |
|---|---|---|
| /api/auth/register/ | POST | Register student credentials and profile |
| /api/auth/login/, /logout/, /change-password/ | POST | Start, end or rotate credentials |
| /api/auth/me/ | GET | Current account and role |
| /api/students/profile/ | GET, PATCH | Read or update own eligible student fields |
| /api/documents/, /api/documents/{id}/ | GET | Active catalog and document detail |
| /api/documents/{id}/requirements/ | GET | Document requirement list |
| /api/requests/ | GET, POST | Scoped requests and new submission |
| /api/requests/{id}/ | GET, PATCH | Detail and owner edits before verification |
| /api/requests/{id}/history/ | GET | Chronological history |
| /api/requests/{id}/attachments/ | GET, POST | List or add through permitted request |
| /api/attachments/{id}/ | GET, DELETE | Authorized download or deletion before verification |
| /api/requests/{id}/verify/, /process/, /reject/ | POST | Start, accept or reject verification |
| /api/requests/{id}/assign/, /notes/ | POST, GET for notes | Assignment and private notes |
| /api/requests/{id}/ready-for-release/, /release/ | POST | Mark ready or confirm actual release |
| /api/assignments/, /api/releases/, /api/release-methods/ | GET | Staff lists and active release methods |
| /api/notifications/ | GET | Student notifications |
| /api/notifications/{id}/read/ | PATCH | Mark a notification read |
| /api/notifications/read-all/, /api/notifications/unread-count/ | POST, GET | Mark all read or return the unread count |
| /api/dashboard/admin/, /api/dashboard/records/ | GET | Role-scoped dashboard statistics |
| /api/reports/requests/, /processing-time/, /document-types/, /staff-workload/ | GET | Scoped reports |

## Example submission

Use `multipart/form-data`. Set `document`, `copies`, `purpose`, and a client-generated UUID in `idempotency_key`. Add one `files` part per attachment. Send `requirement_ids` as a JSON array in the same order. Use `null` for an extra file that does not fulfill a named requirement. Optional fields are `remarks` and `corrected_from`.

A successful response returns `201 Created` and includes the request ID, request number, current status, attachments, and history. A retry with the same payload and UUID returns `200 OK`. Changing the payload for a used UUID returns `409 Conflict`. Mobile credentials expire after 24 hours and rotate on sign-in. Unauthorized requests return `401` or `403` depending on the action. Inaccessible objects return `404`. Conflicting transitions return `409`, and invalid form fields return `400` with field messages.

Paginated lists contain `count`, `next`, `previous` and `results`. Filter requests by `q`, `status`, `document`, `start` and `end` (YYYY-MM-DD). Staff can add `mine=1`. Search the catalog with `search`.
