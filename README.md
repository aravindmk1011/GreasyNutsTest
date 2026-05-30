# GreasyNutsTest

End-to-end integration tests for the GreasyNuts ERP REST API.

## Prerequisites

- Python 3.9+
- The GreasyNuts backend running at `http://127.0.0.1:5000`

## Setup

```bash
./build.sh
```

This installs `requests`, `pytest`, and `pytest-html`.

## Running the tests

```bash
./btest.sh
```

Runs all tests marked `integration` and saves an HTML report to `report.html`.

To run a specific module:

```bash
pytest tests/test_auth.py -v -m integration
```

To run with extra output:

```bash
./btest.sh -v --tb=long
```

## Behaviour when the API is offline

If `http://127.0.0.1:5000/api/health` is not reachable at collection time, every
integration test is **skipped** — no false failures are reported.

## Test modules

| Module | Endpoints covered |
|---|---|
| `tests/test_auth.py` | POST /auth/login, POST /auth/register, GET /auth/me, POST /auth/refresh, POST /auth/logout |
| `tests/test_customers.py` | GET/POST /customers, GET/PUT /customers/:id |
| `tests/test_vehicles.py` | GET/POST /vehicles, GET/PUT /vehicles/:id, GET /vehicles/:id/history |
| `tests/test_work_orders.py` | GET/POST /work-orders, GET/PUT /work-orders/:id, status transitions |
| `tests/test_service_master.py` | All 12 service-master endpoints (services + kits) |
| `tests/test_dashboard.py` | GET /health, GET /dashboard/overview and all dashboard sub-endpoints |

## Credentials

Tests authenticate as `admin@greasynuts.com` / `Admin123!`.  Login is performed
once per session via a session-scoped pytest fixture.
