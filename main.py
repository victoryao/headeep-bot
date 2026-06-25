"""
headeep-bot - 微信智能自动化服务
主入口文件
"""
from __future__ import annotations

import sys
import os
import argparse
import yaml
from loguru import logger


def get_base_dir() -> str:
    """获取程序根目录（兼容 PyInstaller 打包和源码运行）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，EXE 所在目录
        return os.path.dirname(sys.executable)
    else:
        # 源码运行
        return os.path.dirname(os.path.abspath(__file__))


def get_resource_dir() -> str:
    """获取资源目录（PyInstaller 打包后的临时资源目录）"""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    else:
        return os.path.dirname(os.path.abspath(__file__))


# 确保项目根目录在 sys.path 中
sys.path.insert(0, get_resource_dir())

from log.logger import setup_logger
from ai.headeep_client import HeadeepClient
from ai.context_manager import ContextManager
from safety.rate_limiter import RateLimiter
from safety.text_splitter import TextSplitter
from core.wechat_win import WeChatWin
from core.multi_instance import MultiInstanceManager
from task.auto_reply import AutoReplyTask
from task.batch_push import BatchPushTask
from task.scheduled_task import TaskScheduler
from api.server import start_gui


def _create_wechat(config: dict, **kwargs) -> WeChatWin:
    """创建 WeChatWin 实例，自动传入 HID 配置"""
    hid_cfg = config.get("hid_input", {})
    if not hid_cfg.get("enabled", True):
        hid_cfg = None  # 配置禁用时不检测
    return WeChatWin(hid_config=hid_cfg, **kwargs)


def load_config(config_path: str | None = None) -> dict:
    """加载配置文件"""
    base_dir = get_base_dir()

    if config_path is None:
        config_path = os.path.join(base_dir, "config", "settings.yaml")

    if not os.path.exists(config_path):
        print(f"配置文件不存在: {config_path}")
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return config


def ensure_login(config: dict) -> HeadeepClient:
    """
    确保已登录 headeep-server，返回已认证的 HeadeepClient

    流程：
    1. 读取 settings.yaml 中的 auth 配置
    2. 调用 /api/auth/login 获取 JWT token
    3. 获取 storeId、storeName 等信息
    4. token 缓存到本地 data/auth_cache.json，下次启动自动复用
    """
    server_cfg = config["server"]
    auth_cfg = config.get("auth", {})

    client = HeadeepClient(
        host=server_cfg["host"],
        port=server_cfg.get("port", 80),
        timeout=server_cfg.get("timeout", 60),
    )

    store_id = str(auth_cfg.get("store_id", ""))
    username = auth_cfg.get("username", "")
    password = auth_cfg.get("password", "")

    if not store_id or not username or not password:
        logger.error("请先在 config/settings.yaml 中配置 auth 节（store_id / username / password）")
        logger.error("登录后可获取该商户的知识库、行业人设、商品数据")
        sys.exit(1)

    if client.login(store_id, username, password):
        logger.info("headeep-server 登录成功 - storeId: {}, 商户: {}",
                     client.store_id,
                     client.user_info.get("storeName", "") if client.user_info else "")
        return client
    else:
        logger.error("headeep-server 登录失败，请检查 config/settings.yaml 中的 auth 配置")
        sys.exit(1)


def run_auto_reply(config: dict):
    """启动自动回复模式（同时启动定时任务调度器）"""
    # 尝试登录（失败时不退出，显示 GUI 登录页）
    client = None
    try:
        client = ensure_login(config)
    except SystemExit:
        logger.warning("自动登录失败，将在 GUI 中显示登录页")
        client = None

    ctx_cfg = config["context"]
    context_mgr = ContextManager(
        db_path=ctx_cfg["db_path"],
        max_rounds=ctx_cfg.get("max_rounds", 10),
        expire_seconds=ctx_cfg.get("expire_seconds", 7200),
    )

    safety_cfg = config["safety"]
    rate_limiter = RateLimiter(safety_cfg)
    text_splitter = TextSplitter(
        typing_speed_min=safety_cfg.get("typing_speed_min", 2.5),
        typing_speed_max=safety_cfg.get("typing_speed_max", 4.5),
    )

    # 连接微信（失败时不退出，仍然启动 GUI，让用户看到状态）
    wechat = _create_wechat(config)
    wechat_connected = wechat.connect()
    if not wechat_connected:
        logger.warning("无法连接微信客户端，请确保微信已登录（GUI 仍将启动）")

    # 初始化任务存储
    from core.task_store import TaskStore
    task_store = TaskStore(config.get("task_store_path", "data/tasks.db"))

    # 启动定时任务调度器（后台线程，不阻塞自动回复）
    scheduler = None
    if wechat_connected and client is not None:
        scheduler_cfg = config.get("scheduler", {})
        if scheduler_cfg.get("enabled", False):
            try:
                scheduler = TaskScheduler(
                    wechat=wechat,
                    headeep_client=client,
                    text_splitter=text_splitter,
                    config=config,
                )
                scheduler.start()
                jobs = scheduler.get_jobs()
                if jobs:
                    logger.info("定时任务已启动，注册了 {} 个任务", len(jobs))
                    for job in jobs:
                        logger.info("  - {} (下次执行: {})", job["name"], job["next_run"])
            except Exception as e:
                logger.warning("定时任务启动失败（不影响自动回复）: {}", e)

    # 启动自动回复（后台线程，仅微信连接成功且已登录时）
    import threading
    task = AutoReplyTask(
        wechat=wechat,
        headeep_client=client,
        context_mgr=context_mgr,
        rate_limiter=rate_limiter,
        text_splitter=text_splitter,
        config=config,
    )

    if wechat_connected and client is not None:
        task_thread = threading.Thread(target=task.start, name="auto-reply", daemon=True)
        task_thread.start()
        task.resume()  # ★ 默认开启监控
        logger.info("自动回复已在后台启动")
    elif client is None:
        logger.info("未登录，自动回复未启动（登录后可在 GUI 中开启）")
    else:
        logger.info("微信未连接，自动回复未启动（连接微信后可在 GUI 中开启）")

    # 启动 PyQt6 GUI（主线程阻塞）
    try:
        start_gui({
            "wechat": wechat,
            "client": client,
            "task_scheduler": scheduler,
            "task_store": task_store,
            "auto_reply_task": task,
            "config": config,
            "wechat_connected": wechat_connected,
        })
    except KeyboardInterrupt:
        logger.info("用户中断，退出")
    finally:
        task._running = False
        if scheduler:
            scheduler.stop()
        if client:
            client.close()


def run_batch_push(config: dict, text: str, friends: list[str] | None = None, rewrite: bool = True):
    """启动批量推送模式"""
    # 登录并获取已认证的客户端
    client = ensure_login(config)

    safety_cfg = config["safety"]
    rate_limiter = RateLimiter(safety_cfg)
    text_splitter = TextSplitter(
        typing_speed_min=safety_cfg.get("typing_speed_min", 2.5),
        typing_speed_max=safety_cfg.get("typing_speed_max", 4.5),
    )

    wechat = _create_wechat(config)
    if not wechat.connect():
        logger.error("无法连接微信客户端，请确保微信已登录")
        sys.exit(1)

    task = BatchPushTask(
        wechat=wechat,
        headeep_client=client,
        rate_limiter=rate_limiter,
        text_splitter=text_splitter,
        config=config,
    )

    try:
        task.run(base_text=text, friend_list=friends, enable_rewrite=rewrite)
    finally:
        client.close()


def resolve_paths(config: dict) -> dict:
    """将配置中的相对路径转换为绝对路径"""
    base_dir = get_base_dir()

    # 对话数据库路径
    ctx_cfg = config.get("context", {})
    db_path = ctx_cfg.get("db_path", "./data/conversations.db")
    if not os.path.isabs(db_path):
        ctx_cfg["db_path"] = os.path.join(base_dir, db_path.lstrip("./"))
        os.makedirs(os.path.dirname(ctx_cfg["db_path"]), exist_ok=True)

    # 日志文件路径
    log_cfg = config.get("logging", {})
    log_file = log_cfg.get("file", "./logs/headeep_bot.log")
    if not os.path.isabs(log_file):
        log_cfg["file"] = os.path.join(base_dir, log_file.lstrip("./"))
        os.makedirs(os.path.dirname(log_cfg["file"]), exist_ok=True)

    return config


def main():
    # PyInstaller 打包后双击启动时，无命令行参数，默认进入 GUI 模式
    is_frozen = getattr(sys, 'frozen', False)
    has_mode_arg = any(a in ('reply', 'push', 'send', 'schedule', 'test', 'multi') for a in sys.argv[1:])

    if is_frozen and not has_mode_arg:
        # GUI 模式：直接启动自动回复 + GUI 窗口
        config = load_config(None)
        config = resolve_paths(config)
        setup_logger(config.get("logging", {}))
        logger.info("headeep-bot GUI 模式启动")
        run_auto_reply(config)
        return

    parser = argparse.ArgumentParser(description="headeep-bot 微信智能自动化服务")
    parser.add_argument("-c", "--config", default=None, help="配置文件路径")
    parser.add_argument(
        "mode",
        choices=["reply", "push", "send", "schedule", "test", "multi"],
        help="运行模式: reply(自动回复) / multi(多微信) / push(群发) / send(发给指定人) / schedule(定时任务) / test(测试)"
    )
    parser.add_argument("-t", "--text", default="", help="推送/发送的基础文案")
    parser.add_argument("-f", "--friends", nargs="*", help="指定好友列表（空格分隔）")
    parser.add_argument("--no-rewrite", action="store_true", help="禁用 AI 文案改写")
    parser.add_argument("--cron", default="", help="定时任务的 cron 表达式")
    parser.add_argument("--once", default="", help="一次性任务时间 (YYYY-MM-DD HH:MM:SS)")
    parser.add_argument("--name", default="", help="定时任务名称")

    args = parser.parse_args()

    # 加载配置 + 解析路径
    config = load_config(args.config)
    config = resolve_paths(config)
    setup_logger(config.get("logging", {}))

    logger.info("headeep-bot 启动, 模式: {}", args.mode)

    if args.mode == "test":
        # 测试模式：验证各组件连接
        _run_test(config)
    elif args.mode == "reply":
        run_auto_reply(config)
    elif args.mode == "multi":
        run_multi_instance(config)
    elif args.mode == "push":
        if not args.text:
            logger.error("批量推送必须指定 --text 参数")
            sys.exit(1)
        run_batch_push(config, args.text, args.friends, not args.no_rewrite)
    elif args.mode == "send":
        if not args.text:
            logger.error("发送消息必须指定 --text 参数")
            sys.exit(1)
        if not args.friends:
            logger.error("发送消息必须指定 --friends 参数")
            sys.exit(1)
        run_send_to_contacts(config, args.text, args.friends, not args.no_rewrite)
    elif args.mode == "schedule":
        run_scheduler(config, args)


def run_send_to_contacts(config: dict, text: str, contacts: list[str], rewrite: bool = True):
    """
    精确找到指定联系人并发送消息

    用法示例：
        python main.py send -t "你好呀" -f "张三" "李四"
        python main.py send -t "活动通知" -f "张三" --no-rewrite
    """
    client = ensure_login(config)

    safety_cfg = config["safety"]
    text_splitter = TextSplitter(
        typing_speed_min=safety_cfg.get("typing_speed_min", 2.5),
        typing_speed_max=safety_cfg.get("typing_speed_max", 4.5),
    )

    wechat = _create_wechat(config)
    if not wechat.connect():
        logger.error("无法连接微信客户端，请确保微信已登录")
        sys.exit(1)

    logger.info("准备发送消息给 {} 人: {}", len(contacts), contacts)

    success = 0
    fail = 0

    for i, contact in enumerate(contacts):
        logger.info("[{}/{}] 发送: {}", i + 1, len(contacts), contact)

        message = text
        if rewrite:
            message = client.rewrite(text, friend_name=contact)
            if not message:
                message = text

        ok = wechat.search_and_send_message(contact, message)
        if ok:
            success += 1
        else:
            fail += 1

        # 发送间隔
        if i < len(contacts) - 1:
            import time
            time.sleep(3)

    logger.info("发送完成: 成功={}, 失败={}", success, fail)
    client.close()


def run_scheduler(config: dict, args=None):
    """
    启动定时任务调度器

    用法示例：
        # 1. 启动配置文件中定义的所有定时任务
        python main.py schedule

        # 2. 快速创建一次性定时任务
        python main.py schedule --name "下午提醒" --once "2025-06-01 15:00:00" -f "张三" "李四" -t "该开会了"

        # 3. 快速创建周期任务
        python main.py schedule --name "早安" --cron "0 8 * * *" -f "张三" -t "早上好呀~"
    """
    client = ensure_login(config)

    safety_cfg = config["safety"]
    text_splitter = TextSplitter(
        typing_speed_min=safety_cfg.get("typing_speed_min", 2.5),
        typing_speed_max=safety_cfg.get("typing_speed_max", 4.5),
    )

    wechat = _create_wechat(config)
    if not wechat.connect():
        logger.error("无法连接微信客户端，请确保微信已登录")
        sys.exit(1)

    scheduler = TaskScheduler(
        wechat=wechat,
        headeep_client=client,
        text_splitter=text_splitter,
        config=config,
    )

    # 如果通过命令行快速创建任务
    if args and args.text and args.friends:
        task_name = args.name or "快速任务"
        if args.once:
            scheduler.add_send_task(
                name=task_name,
                contacts=args.friends,
                message=args.text,
                once=args.once,
                rewrite=not args.no_rewrite,
            )
        elif args.cron:
            scheduler.add_send_task(
                name=task_name,
                contacts=args.friends,
                message=args.text,
                cron=args.cron,
                rewrite=not args.no_rewrite,
            )
        else:
            logger.error("定时任务必须指定 --cron 或 --once 参数")
            sys.exit(1)

    # 启动调度器（加载配置文件中的任务 + 命令行创建的任务）
    scheduler.start()

    # 显示任务列表
    jobs = scheduler.get_jobs()
    if jobs:
        logger.info("=== 已注册 {} 个定时任务 ===", len(jobs))
        for job in jobs:
            logger.info("  - {} (下次执行: {})", job["name"], job["next_run"])
    else:
        logger.info("无定时任务（配置文件中 scheduler.tasks 为空）")

    # 保持运行
    try:
        logger.info("定时任务调度器运行中，按 Ctrl+C 退出...")
        import time
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("收到退出信号")
    finally:
        scheduler.stop()
        client.close()


def _login_func(auth_cfg: dict) -> HeadeepClient:
    """登录函数，供多实例管理器调用"""
    server_cfg = config_global["server"]
    client = HeadeepClient(
        host=server_cfg["host"],
        port=server_cfg.get("port", 80),
        timeout=server_cfg.get("timeout", 60),
    )
    store_id = str(auth_cfg.get("store_id", ""))
    username = auth_cfg.get("username", "")
    password = auth_cfg.get("password", "")
    if client.login(store_id, username, password):
        return client
    else:
        raise RuntimeError(f"登录失败: store_id={store_id}, username={username}")


# 全局配置引用（供 _login_func 使用）
config_global: dict = {}


def run_multi_instance(config: dict):
    """启动多微信实例并发监控"""
    global config_global
    config_global = config

    manager = MultiInstanceManager(config, _login_func)

    try:
        manager.start()
    except KeyboardInterrupt:
        logger.info("用户中断，停止所有实例")
        manager.stop()


def _run_test(config: dict):
    """测试各组件连接状态"""
    logger.info("=== 组件连接测试 ===")

    # 1. 测试微信连接
    try:
        wechat = _create_wechat(config)
        if wechat.connect():
            logger.info("[OK] 微信客户端连接成功")
            sessions = wechat.get_session_list()
            logger.info("[OK] 会话列表: {} 个", len(sessions))
            # HID 状态
            if wechat.hid_active():
                logger.info("[OK] HID 硬件键鼠: {}", wechat._hid.device_info)
            else:
                logger.info("[--] HID 硬件键鼠: 未检测到（使用软件操作）")
        else:
            logger.error("[FAIL] 微信客户端连接失败")
    except Exception as e:
        logger.error("[FAIL] 微信连接异常: {}", e)

    # 2. 测试 headeep-server 连接（含登录认证）
    try:
        server_cfg = config["server"]
        auth_cfg = config.get("auth", {})
        store_id = str(auth_cfg.get("store_id", ""))
        username = auth_cfg.get("username", "")
        password = auth_cfg.get("password", "")

        if store_id and username and password:
            client = HeadeepClient(
                host=server_cfg["host"],
                port=server_cfg.get("port", 80),
                timeout=10,
            )
            if client.login(store_id, username, password):
                logger.info("[OK] 登录成功 - storeId: {}, 商户: {}",
                             client.store_id,
                             client.user_info.get("storeName", "") if client.user_info else "")
                reply = client.chat("测试消息", system_prompt="回复OK即可")
                if reply:
                    logger.info("[OK] AI 对话成功, 回复: {}", reply[:50])
                else:
                    logger.warning("[WARN] AI 返回空回复")
            else:
                logger.error("[FAIL] 登录失败，请检查 auth 配置")
            client.close()
        else:
            logger.warning("[SKIP] 未配置 auth，跳过登录和 AI 对话测试")
    except Exception as e:
        logger.error("[FAIL] headeep-server 连接异常: {}", e)

    logger.info("=== 测试完成 ===")


if __name__ == "__main__":
    main()
