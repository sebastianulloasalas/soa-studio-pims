from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..agents import orchestrator, skills
from ..agents.registry import AGENTS, ORCHESTRATOR
from ..agents.tools import TOOLS
from ..project import project_ctx
from ..security import current_user, rate_limit

router = APIRouter(tags=["agent"], dependencies=[Depends(current_user), Depends(project_ctx)])


class AgentRun(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    goal: str = Field(min_length=3, max_length=500)
    skill: str | None = Field(default=None, max_length=60)
    params: dict[str, str | int | None] = Field(default_factory=dict)


@router.get("/agent/catalog")
def catalog():
    return {"orchestrator": ORCHESTRATOR,
            "agents": [{"id": k, **{a: v for a, v in d.items()}} for k, d in AGENTS.items()],
            "tools": [{"name": k, "description": t["desc"], "write": t["write"]} for k, t in TOOLS.items()],
            "skills": skills.catalog()}


@router.post("/agent/run", dependencies=[Depends(rate_limit("agent", 12))])
async def run(body: AgentRun, user: dict = Depends(current_user)):
    try:
        return await orchestrator.run(body.goal, user, body.skill, body.params)
    except KeyError:
        raise HTTPException(404, "Skill no encontrado")
