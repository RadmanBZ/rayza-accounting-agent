"""Assistant chat, approvals queue, traces and evals."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.agent.llm import Msg
from app.agent.runner import execute_approval, reject_approval, run_agent
from app.api.core import _approval
from app.api.deps import Scope, scope
from app.models import AgentRun, Approval, Conversation, EvalResult, Message

router = APIRouter()


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None


def _msg(m: Message) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "payload": m.payload, "run_id": m.run_id,
            "created_at": m.created_at.isoformat()}


@router.get("/agent/conversations")
def conversations(s: Scope = Depends(scope)):
    rows = s.db.scalars(select(Conversation).where(Conversation.org_id == s.org.id, Conversation.user_id == s.user.id)
                        .order_by(Conversation.id.desc()).limit(30))
    return {"conversations": [{"id": c.id, "title": c.title, "created_at": c.created_at.isoformat()} for c in rows]}


@router.get("/agent/conversations/{cid}")
def conversation(cid: int, s: Scope = Depends(scope)):
    c = s.db.get(Conversation, cid)
    if not c or c.org_id != s.org.id or c.user_id != s.user.id:
        raise HTTPException(404)
    msgs = s.db.scalars(select(Message).where(Message.conversation_id == cid).order_by(Message.id))
    return {"id": c.id, "title": c.title, "messages": [_msg(m) for m in msgs]}


@router.post("/agent/chat")
def chat(body: ChatIn, s: Scope = Depends(scope)):
    s.require_write()
    if body.conversation_id:
        conv = s.db.get(Conversation, body.conversation_id)
        if not conv or conv.org_id != s.org.id or conv.user_id != s.user.id:
            raise HTTPException(404)
    else:
        conv = Conversation(org_id=s.org.id, user_id=s.user.id, title=body.message[:80])
        s.db.add(conv)
        s.db.flush()
    prior = s.db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.desc()).limit(6)).all()
    history = [Msg(m.role, m.content) for m in reversed(prior)]
    s.db.add(Message(conversation_id=conv.id, role="user", content=body.message))
    run, payload = run_agent(s.db, s.org, body.message, user_id=s.user.id, history=history, today=s.today)
    reply = Message(conversation_id=conv.id, role="assistant", content=run.answer, run_id=run.id, payload=payload)
    s.db.add(reply)
    s.db.commit()
    return {"conversation_id": conv.id, "message": _msg(reply)}


@router.get("/approvals")
def approvals(status: str = "pending", s: Scope = Depends(scope)):
    q = select(Approval).where(Approval.org_id == s.org.id)
    if status != "all":
        q = q.where(Approval.status == status)
    rows = s.db.scalars(q.order_by(Approval.id.desc()).limit(100))
    counts = dict(s.db.execute(select(Approval.status, func.count()).where(Approval.org_id == s.org.id).group_by(Approval.status)).all())
    return {"approvals": [_approval(a) for a in rows], "counts": counts}


class DecisionIn(BaseModel):
    reason: str = ""


@router.post("/approvals/{aid}/approve")
def approve(aid: int, s: Scope = Depends(scope)):
    s.require_approver()
    a = s.db.get(Approval, aid)
    if not a or a.org_id != s.org.id:
        raise HTTPException(404)
    execute_approval(s.db, a, s.actor, s.today)
    s.db.commit()
    return _approval(a)


@router.post("/approvals/{aid}/reject")
def reject(aid: int, body: DecisionIn, s: Scope = Depends(scope)):
    s.require_approver()
    a = s.db.get(Approval, aid)
    if not a or a.org_id != s.org.id:
        raise HTTPException(404)
    reject_approval(s.db, a, s.actor, body.reason)
    s.db.commit()
    return _approval(a)


@router.get("/agent/runs")
def runs(s: Scope = Depends(scope)):
    rows = s.db.scalars(select(AgentRun).where(AgentRun.org_id == s.org.id).order_by(AgentRun.id.desc()).limit(50)).all()
    stats = s.db.execute(select(func.count(), func.coalesce(func.sum(AgentRun.cost_usd), 0), func.coalesce(func.avg(AgentRun.latency_ms), 0),
                                func.coalesce(func.sum(AgentRun.tokens_in + AgentRun.tokens_out), 0))
                         .where(AgentRun.org_id == s.org.id)).one()
    return {"runs": [{"id": r.id, "trigger": r.trigger, "prompt": r.prompt, "status": r.status, "model": r.model,
                      "tokens": r.tokens_in + r.tokens_out, "cost_usd": float(r.cost_usd), "latency_ms": r.latency_ms,
                      "steps": len(r.steps), "created_at": r.created_at.isoformat()} for r in rows],
            "stats": {"runs": stats[0], "cost_usd": float(stats[1]), "avg_latency_ms": round(float(stats[2])), "tokens": int(stats[3])}}


@router.get("/agent/runs/{rid}")
def run_detail(rid: int, s: Scope = Depends(scope)):
    r = s.db.get(AgentRun, rid)
    if not r or r.org_id != s.org.id:
        raise HTTPException(404)
    return {"id": r.id, "prompt": r.prompt, "answer": r.answer, "status": r.status, "model": r.model, "plan": r.plan,
            "tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "cost_usd": float(r.cost_usd), "latency_ms": r.latency_ms,
            "steps": [{"idx": st.idx, "kind": st.kind, "name": st.name, "status": st.status, "latency_ms": st.latency_ms,
                       "tokens": st.tokens, "input": st.input, "output": st.output} for st in r.steps]}


@router.get("/evals")
def evals(s: Scope = Depends(scope)):
    latest = {}
    for e in s.db.scalars(select(EvalResult).order_by(EvalResult.id.desc())):
        latest.setdefault((e.suite, e.provider), e)
    return {"results": [{"suite": e.suite, "provider": e.provider, "cases": e.cases, "passed": e.passed, "score": e.score,
                         "details": e.details, "created_at": e.created_at.isoformat()} for e in latest.values()]}
