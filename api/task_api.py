"""
任务 CRUD API
GET/POST/PUT/DELETE /api/tasks
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from loguru import logger

from api.server import get_bot_ctx

router = APIRouter(tags=["tasks"])


# ========== 请求模型 ==========

class TaskCreate(BaseModel):
    name: str = Field(..., max_length=15)
    type: str  # long_term / specific / proactive
    config: dict = {}
    ai_analysis: bool = False


class TaskUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=15)
    config: Optional[dict] = None
    ai_analysis: Optional[bool] = None
    status: Optional[str] = None


class StrategyUpdate(BaseModel):
    blacklist_enabled: Optional[bool] = None
    blacklist_contacts: Optional[list[str]] = None
    whitelist_enabled: Optional[bool] = None
    whitelist_contacts: Optional[list[str]] = None
    group_reply_mode: Optional[bool] = None
    manual_intervention: Optional[bool] = None
    intervention_rules: Optional[dict] = None


# ========== 任务 CRUD ==========

@router.get("/tasks")
def list_tasks(type: str = ""):
    """获取任务列表"""
    store = get_bot_ctx()["task_store"]
    tasks = store.list_tasks(type)
    return {"success": True, "data": tasks}


@router.get("/tasks/{task_id}")
def get_task(task_id: str):
    """获取单个任务"""
    store = get_bot_ctx()["task_store"]
    task = store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "data": task}


@router.post("/tasks")
def create_task(body: TaskCreate):
    """创建任务"""
    store = get_bot_ctx()["task_store"]
    task = store.create_task(
        name=body.name,
        task_type=body.type,
        config=body.config,
        ai_analysis=body.ai_analysis,
    )
    logger.info("API: 创建任务 {} ({})", body.name, body.type)

    # 如果 scheduler 可用，注册到调度器
    _sync_task_to_scheduler(task)

    return {"success": True, "data": task}


@router.put("/tasks/{task_id}")
def update_task(task_id: str, body: TaskUpdate):
    """更新任务"""
    store = get_bot_ctx()["task_store"]
    updates = body.model_dump(exclude_none=True)
    task = store.update_task(task_id, **updates)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    _sync_task_to_scheduler(task)
    return {"success": True, "data": task}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: str):
    """删除任务"""
    store = get_bot_ctx()["task_store"]
    ok = store.delete_task(task_id)
    if not ok:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "已删除"}


@router.put("/tasks/{task_id}/toggle")
def toggle_task(task_id: str):
    """启用/禁用任务"""
    store = get_bot_ctx()["task_store"]
    task = store.toggle_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "data": task}


@router.post("/tasks/{task_id}/execute")
def execute_task(task_id: str):
    """立即执行一次任务"""
    store = get_bot_ctx()["task_store"]
    task = store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    executor = get_bot_ctx().get("task_executor")
    if executor:
        executor.execute_now(task)
        return {"success": True, "message": "已触发执行"}
    else:
        return {"success": False, "message": "执行器未就绪"}


# ========== 回复策略 ==========

@router.get("/strategy")
def get_strategy():
    """获取回复策略配置"""
    store = get_bot_ctx()["task_store"]
    strategy = store.get_reply_strategy()
    return {"success": True, "data": strategy}


@router.put("/strategy")
def update_strategy(body: StrategyUpdate):
    """更新回复策略"""
    store = get_bot_ctx()["task_store"]
    updates = body.model_dump(exclude_none=True)
    strategy = store.update_reply_strategy(updates)

    # 同步到 auto_reply
    _sync_strategy_to_bot(strategy)

    return {"success": True, "data": strategy}


# ========== 内部同步 ==========

def _sync_task_to_scheduler(task: dict):
    """将任务同步到 TaskScheduler"""
    scheduler = get_bot_ctx().get("task_scheduler")
    if not scheduler or not task:
        return

    config = task.get("config", {})
    task_type = task.get("type", "")

    if task_type == "specific" and task.get("status") == "active":
        # 特定任务 -> 注册到调度器
        cron = config.get("cron", "")
        once = config.get("once", "")
        contacts = config.get("contacts", [])
        message = config.get("message", "")

        if message and contacts and (cron or once):
            scheduler.add_send_task(
                name=task["name"],
                contacts=contacts,
                message=message,
                cron=cron,
                once=once,
                rewrite=config.get("rewrite", False),
            )


def _sync_strategy_to_bot(strategy: dict):
    """将回复策略同步到 AutoReplyTask"""
    # 策略通过 bot_ctx 传递给 auto_reply 模块
    # auto_reply 在每条消息处理时检查这些规则
    get_bot_ctx()["reply_strategy"] = strategy
    logger.debug("回复策略已同步到 bot")
