"""Scheduled batch runner for n8n or another job scheduler."""

from agents import DOMAINS, coordinate, run_agent
from db import init_db, save_activity, save_report

TOPICS = ["AI regulation", "Global oil prices", "US-China relations"]


def main() -> None:
    init_db()
    for topic in TOPICS:
        outputs = []
        next_source = 1
        for domain in DOMAINS:
            output = run_agent(domain, topic, start=next_source)
            outputs.append(output)
            next_source += output["n_sources"]
        report = coordinate(topic, outputs)
        sources = [
            {"domain": output["domain"], **source}
            for output in outputs
            for source in output["sources"]
        ]
        save_report(topic, list(DOMAINS), report, sources)
        for output in outputs:
            save_activity(output["domain"], topic, output["n_sources"])
        print(f"Saved report for: {topic}")


if __name__ == "__main__":
    main()
