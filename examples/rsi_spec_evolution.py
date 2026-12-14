"""Zero-key M3 experiment: all three proposal modes through the real M2 cascade."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from loom.extensions.rsi import Archive, Candidate, ExperimentConfig
from loom.extensions.rsi.evaluator import CascadeEvaluator, TaskRun
from loom.extensions.rsi.governor import Governor, Usage
from loom.extensions.rsi.proposer import (
    ProposalEngine,
    ScriptedModel,
    propose_crossover,
    propose_random,
    propose_reflective,
)
from loom.extensions.rsi.selector import Fitness, select_parents
from loom.extensions.rsi.suites import BuiltinSuiteV0
from loom.extensions.rsi.suites.builtin import scripted_baseline_output


def run_mode(root: Path, mode: str) -> dict[str, object]:
    suite = BuiltinSuiteV0()
    config = ExperimentConfig(
        experiment_id=f"rsi-m3-{mode}", output_dir=root / mode, proposer_mode=mode,
        generations=2, population_size=2, budget_cost_cap=1.0, task_run_cap=300,
    )
    archive = Archive(config.output_dir); archive.start_experiment(config)
    governor = Governor(config)
    proposal_engine = ProposalEngine(
        archive=archive, governor=governor, allowed_node_types=config.allowed_node_types,
        allowed_tools={tool.name for tool in suite.allowed_tools()}, sealed_markers=config.sealed_markers,
    )

    def execute(candidate, task, seed, payload):
        del candidate, payload
        return TaskRun(scripted_baseline_output(task, seed), Usage(task_runs=1, tokens=2, cost=.001, steps=1))

    evaluator = CascadeEvaluator(
        suite=suite, archive=archive, governor=governor, executor=execute,
        allowed_node_types=config.allowed_node_types, sealed_markers=config.sealed_markers,
    )
    seeds = [Candidate(spec, {"max_steps": 20}, proposer="seed") for spec in suite.seed_specs()[:2]]
    population = [Fitness(seed, .5, .001, 1) for seed in seeds]
    safe_failures = [{"task_id": "dev-extract-05", "input_sha256": "0" * 64, "output": {},
                      "success": False, "score": 0.0, "error_categories": ["field:name"]}]
    for generation in range(1, 3):
        parents = [item.candidate for item in select_parents(population, min(2, len(population)))]
        if len(parents) < 2:
            parents = [parents[0], seeds[1]]
        children: list[Candidate] = []
        for index in range(2):
            parent = parents[index % len(parents)]
            proposal_seed = 100 * generation + index
            if mode == "random":
                create = lambda p=parent, s=proposal_seed, g=generation: propose_random(
                    p, seed=s, generation=g
                )
                projected_tokens = 0; projected_cost = 0.0
            elif mode == "reflective":
                model = ScriptedModel([{"operations": [{"op": "set_prompt", "node_id": "answer",
                    "text": f"check fields carefully g{generation}-{index}"}], "rationale": "address dev field errors"}],
                    tokens_per_call=7, cost_per_call=.002)
                create = lambda m=model, p=parent, g=generation: propose_reflective(
                    p, safe_failures, model=m, generation=g, proposer_name="scripted-reflective"
                )
                projected_tokens = 7; projected_cost = .002
            else:
                model = ScriptedModel([{"operations": [{"op": "set_prompt", "node_id": "answer",
                    "text": f"validate crossover g{generation}-{index}"}], "rationale": "one reflective refinement"}],
                    tokens_per_call=5, cost_per_call=.001)
                left, right = parents[0], parents[1]
                create = lambda m=model, a=left, b=right, s=proposal_seed, g=generation: propose_crossover(
                    a, b, seed=s, generation=g, model=m, failures=safe_failures
                )
                projected_tokens = 5; projected_cost = .001
            child = proposal_engine.run(mode, create, projected_tokens=projected_tokens,
                                        projected_cost=projected_cost)
            if child is not None:
                children.append(child)
        evaluated = evaluator.evaluate_generation(children, seed_pair=(generation, generation + 10))
        for fit in evaluated:
            archive.record_status(config.experiment_id, fit.candidate, "evaluated")
        population = evaluated or population
    archive.finish_experiment(config.experiment_id, "completed")
    stats = archive.proposal_stats()[mode]
    proposal_rows = archive.rows("proposals")
    proposal_cost = sum(row["cost"] for row in proposal_rows)
    evaluation_cost = sum(row["cost"] for row in archive.rows("evaluations"))
    evidence = {
        "mode": mode, "legality": stats,
        "ledger": {"proposal_calls": governor.experiment.proposal_calls,
                   "proposal_tokens": sum(row["tokens"] for row in proposal_rows),
                   "proposal_cost": proposal_cost, "evaluation_cost": evaluation_cost,
                   "total_cost": governor.experiment.cost,
                   "reconciles": abs(governor.experiment.cost - proposal_cost - evaluation_cost) < 1e-9},
    }
    (config.output_dir / "m3-evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    return evidence


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="loom-rsi-m3-example-"))
    evidence = [run_mode(root, mode) for mode in ("reflective", "random", "crossover")]
    print(json.dumps(evidence, indent=2))
    print(f"evidence: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
