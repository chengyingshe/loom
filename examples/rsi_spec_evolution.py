"""Zero-credential two-generation RSI scaffold experiment."""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from loom.core import ModelRequest
from loom.extensions.rsi import Candidate, EvolutionExperiment, ExperimentConfig
from loom.extensions.rsi.genotype import SetPrompt, apply_patch
from loom.extensions.rsi.selector import Fitness
from loom.models import ScriptedModel
from loom.workflow import NodeBase, WorkflowSpec


async def main() -> int:
    output_dir = Path(tempfile.mkdtemp(prefix="loom-rsi-example-"))
    model = ScriptedModel(["pass"] * 16)
    seed_spec = WorkflowSpec(
        name="rsi_example",
        nodes=[NodeBase(id="answer", type="llm", config={
            "model": {"name": "scripted"}, "prompt": {"user": "answer concisely"}
        })],
        entry="answer",
    )
    seed = Candidate(seed_spec, {"max_steps": 20}, proposer="scripted")

    async def evaluate(value: Candidate, generation: int) -> Fitness:
        events = [event async for event in model.complete(
            ModelRequest([{"role": "user", "content": f"evaluate generation {generation}"}])
        )]
        success = bool(events and events[0].text == "pass")
        return Fitness(value, float(success), 0.0, 1.0)

    def mutate(parent: Candidate, generation: int, index: int) -> Candidate:
        changed, harness = apply_patch(parent.spec, parent.harness, [
            SetPrompt(node_id="answer", text=f"answer concisely; variant {generation}-{index}")
        ])
        return Candidate(changed, harness, (parent.candidate_id,), generation=generation,
                         rationale="scripted CI mutation", proposer="scripted")

    experiment = EvolutionExperiment(
        ExperimentConfig(
            experiment_id="rsi-scripted-example", output_dir=output_dir,
            generations=2, population_size=2, budget_cost_cap=1.0,
        ),
        seeds=[seed], evaluator=evaluate, mutator=mutate,
    )
    report = await experiment.run()
    print(report.summary())
    print(f"evidence: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
