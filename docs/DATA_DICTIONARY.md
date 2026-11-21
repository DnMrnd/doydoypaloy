# Database data dictionary

Application models use a positive bigint primary key. Foreign keys marked optional allow null values. Timestamps are timezone-aware. Most school records use protected foreign keys so records with dependent history cannot be deleted through management.

| Table | Main fields | Integrity and indexes |
|---|---|---|
| accounts_user | username, password hash, email, first/last names, role, is_active, auth flags | Unique username. Student registration fixes the role. |
| accounts_studentprofile | user, student_id, middle_name, contact_number, program, year_level, department | One-to-one user and unique student ID. |
| accounts_staffprofile | user, can_assign, can_review_queue | One-to-one user. Flags grant scope to records personnel. |
| accounts_auditlog | actor, action, target, created_at | Actor may be cleared if the account is removed. Timestamp indexed. |
| documents_documenttype | name, description, guidelines, processing_days, fee, max_copies, active | Unique name, positive days and copies, nonnegative optional fee. |
| documents_documentrequirement | document, name, instructions, attachment_required | Unique document/name pair. |
| documents_releasemethod | name, instructions, identification_required, active | Unique name. |
| records_documentrequest | student, document, request_number, copies, purpose, remarks, status, assignee, release_instructions, requirements, idempotency_key, submission_fingerprint, corrected_from, submitted_at, updated_at, processing_at, ready_at | Unique request number and student/submission key. Enforced status and copy constraints. Indexed status, submission date, assignee/status and student/date. JSON requirements preserve the submission snapshot. |
| records_requestattachment | request, requirement_id_snapshot, file, filename, content_type, size, uploaded_at | File is a private generated storage key. Requirement identifier refers to an entry in the snapshot. |
| records_requestassignment | request, assignee, actor, created_at | Preserves each assignment change. |
| records_requeststatushistory | request, previous, current, actor, remarks, created_at | Append-only through application operations. Initial previous status is empty. |
| records_requestverification | request, reviewer, accepted, remarks, created_at | One final verification outcome per request. |
| records_processingnote | request, actor, text, created_at | Available to authorized staff. |
| records_releasetransaction | request, recipient, recipient_identification, method, actor, remarks, released_at | One-to-one request, indexed release time. |
| records_notification | student, request, title, message, created_at, read_at | Composite student/read timestamp index. Null read timestamp means unread. |

Request numbers use the submission year in Asia/Manila and a zero-padded PostgreSQL-generated request ID. Django fills the number before the submission transaction commits.
