"""Render only public scenario names and scores. Never echo solution contents."""
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def score(scenario, variant):
    values = [run.get("score") for solution in scenario.get("solutions", [])
              if solution["variant"] == variant for run in solution.get("runs", [])]
    if not values or any(type(v) not in (int, float) or not 0 <= v <= 100 for v in values):
        return None
    return sum(values) / len(values)


def render(result, plugin, paths):
    meta = result["metadata"]
    version = plugin["version"]
    context = result.get("evalRunFixtures", {}).get("context", {}) or {}
    if (meta.get("tileVersion") != version or
            plugin["name"] not in (meta.get("tileName"), context.get("name"))):
        raise ValueError("Expected the current published plugin and version")
    cases = {s["path"]: s for s in result["scenarios"]}
    if len(cases) != len(result["scenarios"]) or set(cases) != set(paths):
        raise ValueError("Scenario paths differ from the published suite")

    rows = []
    graded = 0
    for path in sorted(cases):
        case = cases[path]
        state = case.get("qualityFilterStatus")
        status = {"included": "Included", "rejected": "Excluded"}.get(state, "Pending")
        scores = [score(case, v) if state == "included" else None for v in ("baseline", "usage-spec")]
        if scores[1] is not None:
            graded += 1
        values = ["—" if s is None else f"{s:g}" for s in scores]
        rows.append(f"| [{path[6:]}](https://github.com/ElxMaj/app-store-review-skill/tree/main/{path}) | "
                    f"{status} | {values[0]} | {values[1]} |")
    status = "Completed" if result.get("status") == "completed" else "Incomplete"
    return "\n".join([
        f"## App Store Review {version}", "",
        f"**{status} · {graded}/{len(cases)} scenarios scored with the skill**", "",
        "| Scenario | Quality filter | Baseline | With skill |", "| --- | --- | ---: | ---: |",
        *rows, "", "Scores are out of 100. A dash means no score was available.",
    ])


if __name__ == "__main__":
    plugin = json.loads((ROOT / ".tessl-plugin/plugin.json").read_text())
    paths = [p.parent.relative_to(ROOT).as_posix() for p in ROOT.glob("evals/*/criteria.json")]
    print(render(json.load(sys.stdin)["data"]["attributes"], plugin, paths))
