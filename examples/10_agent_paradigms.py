"""Deterministic demonstrations of LOOM's governed agent paradigms."""
import asyncio

try:
    from examples.model_config import make_model
except ModuleNotFoundError:
    from model_config import make_model
from loom.core.model import ModelEvent
from loom.core.tools import Tool
from loom.harness import debate_agent, plan_execute_agent, react_agent, reflexion_agent

try:
    from examples.model_config import print_model_mode
except ModuleNotFoundError:
    from model_config import print_model_mode


async def main():
    mode_model = make_model(["mode probe"])
    print_model_mode(mode_model)
    react = react_agent(model=make_model(["react answer"]), max_steps=2)
    react_result = await react.run("What is ReAct?")
    print("react:", react_result.output, [e["kind"] for e in react.journal.events])

    planner = lambda task: [{"id": "answer", "title": f"Answer {task}"}]
    plan_update = Tool(
        "update_step", "Update plan step", lambda step_id, status, detail="": {
            "step_id": step_id, "status": status, "detail": detail,
        },
        side_effect="write",
        schema={"type": "object", "properties": {
            "step_id": {"type": "string"}, "status": {"type": "string"},
            "detail": {"type": "string"},
        }, "required": ["step_id", "status"]},
    )
    planned = plan_execute_agent(
        model=make_model([
            ModelEvent(kind="tool_call", tool_name="update_step",
                       tool_args={"step_id": "answer", "status": "completed"}),
            "plan execution result",
        ]),
        tools=[plan_update],
        planner=planner,
        approve_plan=lambda plan: True,
    )
    planned_result = await planned.run("Explain planning")
    print("plan:", planned.planning.plan.dump(), planned_result.output,
          planned_result.stop_reason.code if planned_result.stop_reason else "completed")

    verdicts = iter([False, True])
    reflexion = reflexion_agent(
        model=make_model(["first attempt", "second attempt"]),
        evaluator=lambda task, result: next(verdicts),
        max_retries=1,
    )
    reflexion_result = await reflexion.run("Improve this answer")
    print("reflexion:", reflexion_result.output,
          [e["kind"] for e in reflexion.journal.events if e["kind"] in {"reflection", "evaluation"}])

    debate = debate_agent(
        model=make_model(["pro view", "con view", "pro reply", "con reply"]),
        perspectives=("pro", "con"), max_rounds=2,
        judge=lambda task, views: " / ".join(views),
    )
    debate_result = await debate.run("Should agents be governed?")
    print("debate:", debate_result.output,
          [e["kind"] for e in debate.journal.events if e["kind"] == "verdict"])


if __name__ == "__main__":
    asyncio.run(main())
