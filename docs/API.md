# Gateway API

Base URL: `http://<laptop>:8000`. Interactive documentation is served at `/docs`.

## Authentication

All telemetry, status, experiment, and command routes require the header:

```http
X-GridSentinel-Token: <GRID_SENTINEL_API_TOKEN>
```

Set `GRID_SENTINEL_API_TOKEN` on the gateway process to a random value of at least 32 characters. The same value must be compiled into each node's local `secrets.h` as `API_TOKEN`, and set in the dashboard and simulator terminal environments. Protected endpoints fail closed with HTTP 503 when the gateway token is missing or too short, and return HTTP 401 when the header is missing or incorrect.

`/health` remains public and reports whether token configuration is present. It does not expose telemetry or control state.

**Transport warning:** The project currently uses plain HTTP for its trusted local testbed. The token is therefore not encrypted in transit. Do not expose this gateway to the public internet or an untrusted network. Use HTTPS before remote access.

| Route | Method | Used by | Purpose |
|---|---|---|---|
| `/telemetry` | POST | nodes / simulator | one validated JSON message per sample |
| `/command/{node_id}` | GET | Node B / simulator | oldest pending command, or `{"id": 0, "command": "none"}` |
| `/command/{id}/ack` | POST | Node B / simulator | confirm a command was carried out |
| `/command` | POST | dashboard | queue `relay_on`, `relay_off`, `buzzer_on` or `buzzer_off` |
| `/status` | GET | dashboard | live state: nodes, decision, experiment, models |
| `/experiment/start` | POST | dashboard | start a run and, for digital scenarios, the injector |
| `/experiment/stop` | POST | dashboard | end the run |
| `/health` | GET | anyone | public liveness and token-configuration check |

## Telemetry message

| Field | Type | Notes |
|---|---|---|
| `node_id` | text | `A` or `B` |
| `seq` | integer | non-negative; increases by one per message |
| `uptime_ms` | integer | non-negative milliseconds since the node started |
| `bus_v`, `current_a`, `power_w` | decimal | finite values within broad physical sanity limits |
| `vsense_v` | decimal | Node A only, from the voltage sensor |
| `relay_on` | boolean | Node B only |
| `rssi`, `fw` | integer, text | link strength and firmware tag |

## Experiment request

```json
{"name": "fdi 1", "scenario": "fdi", "node": "A", "field": "current_a", "params": {"factor": 0.6}}
```

Scenarios: `normal`, `physical_fault`, `fdi`, `drift`, `replay`, `interruption`.
`fdi` takes `factor` and `offset`, `drift` takes `rate_per_min`, and `replay` takes `depth`.
