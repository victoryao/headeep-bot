"""
Bot 状态与控制 API
GET/POST /api/bot/*
"""
from __future__ import annotations

from fastapi import APIRouter
from loguru import logger

from api.server import get_bot_ctx

router = APIRouter(tags=["bot"])


@router.get("/bot/status")
def bot_status():
    """获取 bot 运行状态"""
    ctx = get_bot_ctx()
    wechat = ctx.get("wechat")
    client = ctx.get("client")
    scheduler = ctx.get("task_scheduler")

    return {
        "success": True,
        "data": {
            "wechat_connected": wechat.is_connected() if wechat else False,
            "server_authenticated": client.is_authenticated if client else False,
            "scheduler_running": scheduler._running if scheduler else False,
            "tasks_registered": len(scheduler.get_jobs()) if scheduler else 0,
        }
    }


@router.post("/bot/connect")
def connect_wechat():
    """连接微信客户端"""
    ctx = get_bot_ctx()
    wechat = ctx.get("wechat")
    if not wechat:
        return {"success": False, "message": "微信实例不存在"}

    if wechat.is_connected():
        return {"success": True, "message": "已连接", "data": {"label": wechat.label}}

    ok = wechat.connect()
    return {
        "success": ok,
        "message": "连接成功" if ok else "连接失败，请确保微信已登录",
        "data": {"label": wechat.label} if ok else None,
    }


@router.get("/bot/friends")
def get_friends():
    """获取好友列表"""
    ctx = get_bot_ctx()
    wechat = ctx.get("wechat")
    if not wechat or not wechat.is_connected():
        return {"success": False, "message": "微信未连接"}

    friends = wechat.get_friend_list()
    return {"success": True, "data": friends}


@router.get("/bot/sessions")
def get_sessions():
    """获取当前会话列表"""
    ctx = get_bot_ctx()
    wechat = ctx.get("wechat")
    if not wechat or not wechat.is_connected():
        return {"success": False, "message": "微信未连接"}

    sessions = wechat.get_session_list()
    return {"success": True, "data": sessions}


@router.get("/bot/unread")
def get_unread():
    """获取未读会话"""
    ctx = get_bot_ctx()
    wechat = ctx.get("wechat")
    if not wechat or not wechat.is_connected():
        return {"success": False, "message": "微信未连接"}

    unread = wechat.get_all_unread_sessions()
    return {"success": True, "data": unread}


@router.get("/bot/scheduler/jobs")
def get_scheduler_jobs():
    """获取调度器中的所有任务"""
    ctx = get_bot_ctx()
    scheduler = ctx.get("task_scheduler")
    if not scheduler:
        return {"success": False, "message": "调度器未启动"}

    jobs = scheduler.get_jobs()
    return {"success": True, "data": jobs}


@router.delete("/bot/scheduler/jobs/{job_id}")
def delete_scheduler_job(job_id: str):
    """删除调度器中的任务"""
    ctx = get_bot_ctx()
    scheduler = ctx.get("task_scheduler")
    if not scheduler:
        return {"success": False, "message": "调度器未启动"}

    ok = scheduler.remove_job(job_id)
    return {"success": ok, "message": "已删除" if ok else "任务不存在"}
