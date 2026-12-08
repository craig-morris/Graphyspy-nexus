# GraphSpy Nexus user guide

This guide covers the currently deployed Nexus dashboard. Nexus is a record-management and monitoring console for authorised work. **It does not launch GraphSpy scans or execute assessments.**

## 1. First-time access and sign in

Nexus accounts are created by an administrator; there is no public self-registration.

- **Initial administrator:** during deployment, the operator creates the first administrator through the one-time protected bootstrap endpoint. Bootstrap closes after the first account is created. The operator must then remove the bootstrap token from the backend environment and restart the backend, as described in the deployment guide.
- **Other users:** an administrator creates your account under **Team access** and gives you the initial username and password through an approved secure channel. There is no password-reset email flow, so contact your administrator if you lose access.

To sign in:

1. Open the Nexus HTTPS address supplied by your administrator.
2. Enter your assigned username and password.
3. Select **Sign in**.
4. Open **Account security** and change the initial password to a unique password of at least 14 characters. Your other active sessions are revoked when you change it.

Do not send passwords, session cookies, or authentication tokens through chat or email.

## 2. Understand the roles

| Role | What the role can do |
| --- | --- |
| Administrator | All operator capabilities, create/disable accounts, revoke other users' sessions, and view the audit log. |
| Operator | Create assessment records, update record statuses, and queue the fixed read-only GraphSpy health check. |
| Viewer | Read dashboard information and records, inspect connection/task status, and manage their own password and sessions. |

Administrators create accounts manually in **Team access**. There is no self-service invitation or password-reset email flow in the current dashboard. Administrators should share initial credentials through an approved secure channel; users should change the initial password after signing in.

## 3. Dashboard overview

The **Assessment overview** page contains:

- **Assessment records:** number of records visible in the register.
- **Active records:** records marked Approved or In progress.
- **Completed records:** records marked Completed.
- **GraphSpy engine:** last reported state of the private, read-only engine availability check.
- **Health-check tasks:** recent fixed monitoring tasks and their status.
- **Assessment records:** the register of authorised work and its current status.

Use **Check connection** to request a current read-only connection status. This checks whether the configured GraphSpy listener is reachable; it does not verify scan functionality or run a scan.

Use **Queue health check** to submit the fixed availability check as a background task. Use **Refresh** in the task panel to reload recent task history. A task may initially show as queued or running; refresh later to see its final state.

## 4. Create an assessment record

Administrators and operators can create records. Viewers have read-only access.

1. Select **New assessment**.
2. Enter a descriptive **Assessment title**.
3. Enter the explicitly approved **Authorised scope**. Identify the approved organisation, tenant, systems, environment, and boundaries clearly enough for reviewers to understand what is authorised.
4. Add optional **Notes** such as approval references, owner, planned window, or constraints. Do not put passwords, tokens, cookies, or other secrets in notes.
5. Select **Save record**.

A new record starts as **Draft**. Creating a record only stores administrative information; it does not contact GraphSpy or execute work.

## 5. Update record status

Administrators and operators can change a record's status using its **Update status** selector.

- **Draft:** record created, not yet approved.
- **Approved:** approval has been recorded by your organisation.
- **In progress:** manually marked as underway for tracking purposes; Nexus does not start the work.
- **Completed:** manually marked complete.
- **Cancelled:** record will not proceed.

Only set Approved when the required authorisation has been obtained outside Nexus. Keep scope and notes accurate. Status changes update the record and generate an audit event.

Use the **Filter** selector to show all records or a single status.

## 6. Account security

Every signed-in user can manage their own security from the **Account security** and **My active sessions** sections.

### Change your password

1. Enter your current password.
2. Enter and confirm a new password of at least 14 characters.
3. Select **Change password**.

Changing your password revokes your other active sessions. Your current session remains active. Use a unique password that you do not reuse elsewhere.

### Review or revoke sessions

The session list shows whether a session is the current session and its creation and expiry times. Select **Revoke** for a session you no longer recognise or need. Revoking the current session signs you out.

### Administrator account management

Administrators can open **Team access** to:

- Create an account with a username, password of at least 14 characters, and role.
- Disable or re-enable an account.
- Revoke all sessions belonging to another user.

Disabling an account revokes its active sessions. The dashboard prevents an administrator from disabling their own account and from disabling the last active administrator. Account creation is manual; communicate initial credentials securely and ask the user to change their password after first sign-in.

## 7. Audit log (administrators)

Administrators can open **Audit log** to review recorded account and operational events. The screen shows up to 100 events per page, with **Previous**, **Next**, and **Refresh** controls. Entries include the actor, action, affected object, and timestamp.

The audit log is intended for traceability. It is not a substitute for obtaining and retaining formal approval for an assessment.

## 8. Important operating boundaries

- Nexus currently manages records, accounts, audit history, and read-only GraphSpy availability monitoring.
- **Assessment execution is not enabled.** An Approved or In progress status is a tracking label only.
- The GraphSpy connection indicator checks listener reachability only. It does not authenticate to GraphSpy or validate assessment functionality.
- Do not enter passwords, MFA responses, reusable OAuth access/refresh tokens, cookies, or other credentials into assessment titles, scopes, or notes.
- Do not treat Nexus as a credential vault, scan launcher, or general-purpose command interface.

## 9. Getting help

For account access, role changes, or operational questions, contact your organisation's designated Nexus administrator. Include the approximate time and a description of the issue, but never include passwords, session cookies, API keys, or reusable tokens.
