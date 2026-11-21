# System architecture

```mermaid
flowchart LR
    Student[Student Android app] -->|HTTPS and token| API[DRF API]
    Staff[Staff Android views] -->|HTTPS and token| API
    Browser[Records Office browser] -->|HTTPS session and CSRF| Portal[Django staff portal]
    API --> Workflow[Authorization and workflow services]
    Portal --> Workflow
    Portal --> Admin[Administrator management pages]
    Workflow --> DB[(PostgreSQL)]
    Workflow --> Files[(Private attachment volume)]
    Admin --> DB
```

The `accounts` app defines users, student and staff profiles, and audits. `documents` owns the catalog, requirement definitions and release methods. `records` owns request operations, notifications, assignment, verification, release, reports, and the staff portal. `config` owns URL routing, environments, database settings and OpenAPI entry points.

Web and API workflow operations share the same permission and transaction functions. Staff access is limited to assigned requests and the unassigned queue when delegated. Administrators can access the entire queue. The student owns the request and its related notifications and attachments. A user row lock serializes sign-in token rotation. A student profile lock serializes submission retries, and a request lock serializes workflow and attachment mutations. Database transactions commit request state, history, notices, verification, assignments and releases together where applicable.

Flutter uses Provider for session state. The API client owns token headers, multipart encoding, error mapping and expiration handling. A change in signed-in identity recreates navigation. The app refreshes data from the API when a screen opens or the user pulls to refresh.

Deployment places a TLS reverse proxy before Gunicorn. The proxy serves collected static assets. The app alone can open private uploaded files and only after checking access.
