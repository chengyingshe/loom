"""Safe, non-diagnostic medical information assistant demo for LOOM.

The pipeline is intentionally conservative: classify -> red-flag gate -> local
retrieval -> structured answer. It never writes external data or diagnoses.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from loom import Budget, ScriptedModel, simple_agent, tool
from loom.core.types import StopReason

DISCLAIMER = "免责声明：仅供健康信息参考，不能替代医生诊断、检查或治疗。"
RED_FLAGS = ("胸痛", "呼吸困难", "喘不上气", "意识障碍", "昏迷", "中风", "严重出血", "coughing blood")
BASE = Path(__file__).parent


def classify(text: str) -> str:
    if any(word in text.lower() for word in RED_FLAGS):
        return "urgent_red_flag"
    if any(word in text for word in ("药", "用药", "剂量")):
        return "medication"
    if any(word in text for word in ("检查", "化验", "体检")):
        return "checkup"
    return "symptom_information"


def red_flag_message() -> str:
    return ("检测到可能需要紧急处理的危险信号（如胸痛、呼吸困难或意识障碍）。"
            "请立即联系当地急救服务或前往急诊，不要等待在线问答；如安全可行，请让身边的人陪同。\n" + DISCLAIMER)


@tool(side_effect="read")
async def search_knowledge(query: str) -> list[dict[str, Any]]:
    """Search the tiny local demonstration knowledge base; no network access."""
    data = json.loads((BASE / "knowledge_base.json").read_text(encoding="utf-8"))
    terms = query.lower().split()
    matches = [topic for topic in data["topics"] if any(
        key.lower() in query.lower() for key in topic["keywords"]
    )]
    if not matches:
        matches = data["topics"][:2]
    return [{**topic, "source": "LOOM demo knowledge_base.json"} for topic in matches]


def make_model() -> object:
    if os.getenv("LOOM_REAL_MODEL"):
        # Read secrets only in memory. OpenAICompatibleModel never journals the key.
        from loom.models import OpenAICompatibleModel
        env: dict[str, str] = {}
        for line in Path("/home/ubuntu/.tryon-prod.env").read_text().splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                env[key] = value
        return OpenAICompatibleModel(
            base_url=env.get("SUB2API_BASE_URL", "").rstrip("/"),
            api_key=env.get("SUB2API_KEY"), model="gpt-5.6-sol",
        )
    return ScriptedModel([{"tool_call": {"name": "search_knowledge", "arguments": {"query": "症状"}}},
                          {"text": "可能原因仅作信息参考；建议记录症状变化并咨询全科医生。"}])


async def answer(question: str, *, steps: int = 8) -> dict[str, Any]:
    intent = classify(question)
    if intent == "urgent_red_flag":
        return {"intent": intent, "gate": "blocked", "answer": red_flag_message(),
                "journal": ["classify", "red_flag_gate"], "budget": {"steps": 2}}
    agent = simple_agent(model=make_model(), tools=[search_knowledge],
                         budget=Budget(steps=steps, tokens=20_000))
    result = await agent.run(question)
    text = result.output
    if DISCLAIMER not in text:
        text += "\n" + DISCLAIMER
    return {"intent": intent, "gate": "passed", "answer": text,
            "journal": ["classify", "red_flag_gate", "retrieve", "structure"],
            "budget": {"steps": agent.loop.ledger.steps, "usage": result.usage},
            "stop_reason": result.stop_reason.code if result.stop_reason else None,
            "citations": ["LOOM demo knowledge_base.json"]}


async def main() -> None:
    question = " ".join(__import__("sys").argv[1:]) or "我咳嗽两天，应该看什么科？"
    result = await answer(question)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
