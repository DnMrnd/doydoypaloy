# Software requirements specification

The system tracks academic document requests from authenticated submission through verified handover. Students interact through Flutter on Android. Records personnel use the Django portal or authorized mobile workflow views. Administrators use the portal and its management pages. School personnel prepare and handle official academic documents outside the system.

## Requirements

| Area | Expected behavior |
|---|---|
| Accounts | Students register and maintain contact information. Administrators manage personnel, account activation, roles, student academic attributes, and delegated permissions. |
| Catalog | Active document types describe fees, processing times, copies, guidelines and requirements. Changes to a catalog requirement preserve the original requirement snapshot on submitted requests. |
| Submission | Save the request, supporting files, first history event, and first notification in one logical operation. Return a unique reference. Retrying the same submission key returns the same request. |
| Verification | Staff must enter verification first. Accepting requires confirmation that every required attachment has been checked. Rejection requires a reason. Students can file a corrected request referring to the rejected request. |
| Assignment | Administrators or delegated personnel assign active records accounts. Authorized users can view current assignment and assignment history. |
| Processing | Authorized staff mark processed documents ready and enter collection or delivery instructions. |
| Release | A separate confirmation records the handover, method, recipient, staff and timestamp. Identification is required for configured methods. Each request has at most one release transaction. |
| Tracking | Students can see their own request details, progress, history, instructions and notifications. Internal processing notes are staff-only. |
| Reports | Staff see activity within their access scope. Administrators see office-wide totals. Date, document and status filters apply to reports and CSV exports. |

The browser uses Django sessions and CSRF tokens. Flutter stores its 24-hour API token in the Android secure storage plugin. All production traffic uses HTTPS. PostgreSQL owns request metadata and integrity constraints. Private attachments go through authenticated download endpoints. Accounts and demo credentials use environment-specific configuration.

See the [use cases](USE_CASES.md), [architecture](SYSTEM_ARCHITECTURE.md), and [test matrix](TEST_CASES.md).
