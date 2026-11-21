# Use cases and screen layout

```mermaid
flowchart LR
    S((Student)) --> A[Register and sign in]
    S --> B[Browse catalog and attach requirements]
    S --> C[Track requests and read notifications]
    S --> E[Submit a correction]
    R((Records personnel)) --> F[Review and verify]
    R --> G[Accept or reject]
    R --> H[Process and mark ready]
    R --> I[Record confirmed handover]
    R --> J[Review workload and export reports]
    D((Administrator)) --> K[Manage accounts, catalog and release methods]
    D --> L[Assign personnel and review audits]
    D --> J
```

## Main path

1. A student signs in, opens a document, enters copies and purpose, and attaches the listed supporting items.
2. The app confirms the request number. The student can see Submitted in My requests.
3. Authorized staff open the same number, inspect the files, start verification, assign a reviewer if needed, and confirm completeness.
4. Staff add release instructions after the document is prepared. The student can read the update in Notifications and Request details.
5. Staff record the actual handover using a configured release method. The student sees Released and the completed timeline.

If verification fails, staff enter a rejection reason. The student can open the rejected request and submit a new version linked to the original. The original history stays visible.

## Interface layout

| Screen group | Layout |
|---|---|
| Mobile sign-in/register | Single-column forms with field errors and server feedback. |
| Mobile student home | Bottom navigation for Home, Catalog, My requests, Notifications and Profile. |
| Catalog and submission | Document detail lists the actual requirements, fees and guidelines. A separate attachment picker maps each file to its requirement. |
| Request detail | Summary, attachment viewer, release instructions and a chronological timeline. Staff credentials enable verification controls. |
| Mobile staff | Dashboard, assigned requests, permitted queue and settings. |
| Web dashboard and reports | Sidebar, recent records, status counts, monthly/yearly report tables and CSV export. |
| Web request detail | Student details, attachments, workflow controls, assignment, timeline and internal notes. |
| Management | Administrator-only Django lists and forms for accounts, academic profiles, catalog, requirements, methods, notifications and audits. |
