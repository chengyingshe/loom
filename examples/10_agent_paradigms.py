"""Deterministic demonstrations of LOOM's governed agent paradigms."""
import asyncio

from loom import ScriptedModel
from loom.harness import debate_agent, plan_execute_agent, react_agent, reflexion_agent


async def main():
    react = react_agent(model=ScriptedModel(["react answer"]), max_steps=2)
    react_result = await react.run("What is ReAct?")
    print("react:", react_result.output, [e["kind"] for e in react.journal.events])

    planner = lambda task: [{"id": "answer", "title": f"Answer {task}"}]
    planned = plan_execute_agent(
        model=ScriptedModel(["plan execution result", "plan execution fallback"]),
        planner=planner,
        approve_plan=lambda plan: True,
    )
    planned_result = await planned.run("Explain planning")
    print("plan:", planned.planning.plan.dump(), planned_result.output)

    verdicts = iter([False, True])
    reflexion = reflexion_agent(
        model=ScriptedModel(["first attempt", "second attempt"]),
        evaluator=lambda task, result: next(verdicts),
        max_retries=1,
    )
    reflexion_result = await reflexion.run("Improve this answer")
    print("reflexion:", reflexion_result.output,
          [e["kind"] for e in reflexion.journal.events if e["kind"] in {"reflection", "evaluation"}])

    debate = debate_agent(
        model=ScriptedModel(["pro view", "con view"]),
        perspectives=("pro", "con"), max_rounds=1,
        judge=lambda task, views: " / ".join(views),
    )
    debate_result = await debate.run("Should agents be governed?")
    print("debate:", debate_result.output,
          [e["kind"] for e in debate.journal.events if e["kind"] == "verdict"])


if __name__ == "__main__":
    asyncio.run(main())
