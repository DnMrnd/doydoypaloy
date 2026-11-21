# Entity relationship diagram

```mermaid
erDiagram
    USER ||--o| STUDENT_PROFILE : has
    USER ||--o| STAFF_PROFILE : has
    USER ||--o{ AUDIT_LOG : acts
    STUDENT_PROFILE ||--o{ DOCUMENT_REQUEST : submits
    STUDENT_PROFILE ||--o{ NOTIFICATION : receives
    DOCUMENT_TYPE ||--o{ DOCUMENT_REQUIREMENT : defines
    DOCUMENT_TYPE ||--o{ DOCUMENT_REQUEST : requested_as
    USER |o--o{ DOCUMENT_REQUEST : assigned_currently
    DOCUMENT_REQUEST |o--o{ DOCUMENT_REQUEST : corrects
    DOCUMENT_REQUEST ||--o{ REQUEST_ATTACHMENT : contains
    DOCUMENT_REQUEST ||--o{ REQUEST_ASSIGNMENT : has
    USER ||--o{ REQUEST_ASSIGNMENT : assigns_or_receives
    DOCUMENT_REQUEST ||--o{ REQUEST_STATUS_HISTORY : records
    USER ||--o{ REQUEST_STATUS_HISTORY : acts
    DOCUMENT_REQUEST ||--o| REQUEST_VERIFICATION : reviewed_as
    USER ||--o{ REQUEST_VERIFICATION : reviews
    DOCUMENT_REQUEST ||--o{ PROCESSING_NOTE : contains
    USER ||--o{ PROCESSING_NOTE : writes
    DOCUMENT_REQUEST ||--o| RELEASE_TRANSACTION : released_as
    RELEASE_METHOD ||--o{ RELEASE_TRANSACTION : uses
    USER ||--o{ RELEASE_TRANSACTION : records
    DOCUMENT_REQUEST ||--o{ NOTIFICATION : triggers
```

Django also creates standard authentication, token, session, admin history, and migration tables.
