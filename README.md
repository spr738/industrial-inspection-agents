# InspectFlow

An offline industrial image inspection prototype with a bounded three-stage agent workflow, evidence retrieval, a review dashboard and persistent inspection history.

## Run

Requires Python 3.10 or newer. No third-party packages or API keys are required.

```bash
python -m inspection.server
```

Open http://127.0.0.1:8000 and select **Run sample**. Upload an 8-bit grayscale, RGB or RGBA non-interlaced PNG to try another image. The limit is 1,048,576 pixels and 8 MiB per request. Use `--port 8001` or `--db path/to/store.sqlite3` to change the defaults.

## Architecture

```text
PNG -> Vision agent -> Knowledge agent -> Report agent
            |               |                |
       candidate boxes  guide citations   review queue
                                             |
                                     SQLite + dashboard
```

The vision agent uses a median brightness threshold and connected components to find dark regions. The knowledge agent retrieves matching review guides by finding type. The report agent assembles findings, references and a trace for human review. These are deterministic agents with a fixed workflow. The included guides are illustrative and the system does not call an LLM.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Local process status |
| POST | /api/demo | Create a synthetic sample inspection |
| POST | /api/inspections | Submit raw PNG bytes |
| GET | /api/inspections | List up to 100 recent inspections |
| GET | /api/inspections/{id} | Retrieve report and trace |
| GET | /api/inspections/{id}/image | Retrieve original PNG |
| POST | /api/inspections/{id}/review | Submit JSON with decision and optional note |

Review decisions are `approved` or `rejected`. A pending report can be reviewed once.

## Test

```bash
python -m unittest discover -s tests -v
```

The tests cover PNG round trips, malformed input, synthetic defect detection, guide retrieval and persistent review decisions.

## Limitations

This local prototype is designed for uniform backgrounds with dark marks. It has no validated accuracy on real industrial imagery, no trained vision model and no production deployment controls. It binds to localhost. Human reviewers must independently verify all findings. Future work includes labelled public datasets, a learned detector, retrieval evaluation, asynchronous processing and production deployment design.
