# ResolvIQ — Performance & Load Test Report

## 1. Benchmark Environment
- **Database**: PostgreSQL 16 (`resolviq_test_db` in Docker), SQLAlchemy 2 async (`pool_size=20`, `max_overflow=30`, `pool_pre_ping=True`).
- **Dataset**: 10,000 posted transactions + 10,000 open `SUBMITTED` disputes with active SLA deadlines.
- **Test**: `backend/tests/test_phase8_e2e_security_perf.py::test_performance_10k_open_disputes_queue_and_analytics`.

## 2. Measured Results (10,000 Open Disputes)

| Endpoint / Operation | Target | Measured Latency | Status |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/analyst/cases?page=1&page_size=25` | `< 2000 ms` | **344.2 ms** | **PASS** |
| `GET /api/v1/analyst/dashboard` | `< 2000 ms` | **134.9 ms** | **PASS** |
| `GET /api/v1/analytics/overview` | `< 2000 ms` | **79.8 ms** | **PASS** |
| `GET /api/v1/reports/DISPUTE_SUMMARY/export` (10,000 rows CSV) | Streaming | **197.7 ms** | **PASS** |

## 3. Observations
- Server-side pagination (`LIMIT 25 OFFSET 0`) combined with PostgreSQL indexes on `dispute_cases.status` and `dispute_cases.sla_due_at` keeps the SLA-sorted analyst queue well below the 2-second target.
- Bounded-batch CSV streaming (`batch_size=500`) exported all 10,001 lines (header + 10,000 rows) in 197.7 ms without loading unboundedORM objects into memory.
