# ResolvIQ Analyst Workspace

## Overview
The Analyst & Supervisor Workspace (`/analyst/*`, `/supervisor/*`) enables `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, and `ADMINISTRATOR` users to triage SLA-prioritized dispute queues, claim/assign cases, review evidence, record internal-only notes, request additional cardholder information, and execute validated lifecycle transitions.

## Pages
| Route | Page | Access |
| :--- | :--- | :--- |
| `/analyst` | `AnalystDashboardPage` | `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/analyst/cases` | `AnalystCaseQueuePage` | `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/analyst/unassigned` | `UnassignedCasesPage` | `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/analyst/cases/:caseId` | `AnalystCaseDetailsPage` | `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/analyst/cases/:caseId/investigate` | `CaseInvestigationPage` | `DISPUTE_ANALYST`, `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/supervisor` | `AnalystDashboardPage` | `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
| `/supervisor/workload` | `TeamWorkloadPage` | `DISPUTE_SUPERVISOR`, `ADMINISTRATOR` |
