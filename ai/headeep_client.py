"""
headeep-server HTTP 客户端
负责与 headeep-server 大模型服务通信，获取 AI 回复
支持商户登录（JWT认证），登录后所有请求自动带上 storeId
"""
from __future__ import annotations

import os
import json
import httpx
from loguru import logger


class HeadeepClient:
    """headeep-server 大模型服务客户端"""

    # 本地 token 缓存文件
    TOKEN_CACHE_FILE = "data/auth_cache.json"

    def __init__(self, host: str, port: int = 0, timeout: int = 30, auth_token: str = ""):
        if port and port != 80:
            self.base_url = f"{host}:{port}"
        else:
            self.base_url = host
        self.timeout = timeout
        self.auth_token = auth_token
        self.store_id: str | None = None
        self.user_info: dict | None = None
        self._client = httpx.Client(timeout=timeout)
        # 保存登录凭据，用于 token 过期后自动重新登录
        self._login_store_id: str | None = None
        self._login_username: str | None = None
        self._login_password: str | None = None
        logger.info("HeadeepClient 初始化: {}", self.base_url)

    def _headers(self) -> dict:
        """构建请求头（自动附带 JWT token）"""
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        return headers

    # ========== 登录认证 ==========

    def login(self, store_id: str, username: str, password: str) -> bool:
        """
        商户登录，获取 JWT token 和 storeId

        Args:
            store_id: 租户ID
            username: 用户名
            password: 密码

        Returns:
            是否登录成功
        """
        # 先尝试从缓存加载
        if self._load_cached_token(store_id, username):
            # 验证 token 是否仍有效
            if self._verify_token():
                logger.info("使用缓存 token 登录成功 - storeId: {}", self.store_id)
                return True
            else:
                logger.info("缓存 token 已过期，重新登录")

        url = f"{self.base_url}/api/auth/login"
        payload = {
            "storeId": str(store_id),
            "username": username,
            "password": password,
        }

        try:
            resp = self._client.post(url, json=payload, headers={"Content-Type": "application/json"})
            resp.raise_for_status()
            data = resp.json()

            if data.get("success"):
                self.auth_token = data["data"]["token"]
                self.user_info = data["data"]["user"]
                self.store_id = str(self.user_info.get("storeId", ""))

                store_name = self.user_info.get("storeName", "")
                logger.info("登录成功! storeId: {}, storeName: {}, 用户: {}",
                            self.store_id, store_name, username)

                # 缓存 token 到本地
                self._save_token_cache(store_id, username)

                # 保存登录凭据，用于自动重新登录
                self._login_store_id = str(store_id)
                self._login_username = username
                self._login_password = password

                # 更新 server 配置中的 auth_token
                return True
            else:
                logger.error("登录失败: {}", data.get("message", "未知错误"))
                return False

        except httpx.TimeoutException:
            logger.error("登录请求超时 ({}s)", self.timeout)
            return False
        except httpx.HTTPStatusError as e:
            logger.error("登录 HTTP 错误: {} {}", e.response.status_code, e.response.text)
            return False
        except Exception as e:
            logger.error("登录异常: {}", e)
            return False

    def _verify_token(self) -> bool:
        """验证当前 token 是否有效"""
        if not self.auth_token:
            return False
        url = f"{self.base_url}/api/auth/verify"
        try:
            resp = self._client.get(url, headers=self._headers())
            resp.raise_for_status()
            data = resp.json()
            if data.get("success"):
                self.user_info = data["data"].get("user", self.user_info)
                self.store_id = str(data["data"].get("storeId", self.store_id or ""))
                return True
            return False
        except Exception as e:
            logger.debug("Token 验证失败: {}", e)
            return False

    def _save_token_cache(self, store_id: str, username: str):
        """将 token 缓存到本地文件"""
        try:
            cache_dir = os.path.dirname(self.TOKEN_CACHE_FILE)
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)

            cache = {
                "store_id": store_id,
                "username": username,
                "token": self.auth_token,
                "store_id_from_server": self.store_id,
            }
            with open(self.TOKEN_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            logger.debug("Token 已缓存到: {}", self.TOKEN_CACHE_FILE)
        except Exception as e:
            logger.warning("缓存 token 失败: {}", e)

    def _load_cached_token(self, store_id: str, username: str) -> bool:
        """从本地缓存加载 token"""
        try:
            if not os.path.exists(self.TOKEN_CACHE_FILE):
                return False
            with open(self.TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                cache = json.load(f)
            if cache.get("store_id") == store_id and cache.get("username") == username:
                self.auth_token = cache.get("token", "")
                self.store_id = cache.get("store_id_from_server", store_id)
                return bool(self.auth_token)
        except Exception:
            pass
        return False

    @property
    def is_authenticated(self) -> bool:
        """是否已登录"""
        return bool(self.auth_token and self.store_id)

    # ========== AI 对话 ==========

    def chat_with_images(
        self,
        message: str,
        image_paths: list[str],
        context: list[dict] | None = None,
        system_prompt: str = "",
    ) -> str:
        """
        发送图片+文本消息到 headeep-server，获取 AI 多模态回复
        使用 qwen-vl-plus 视觉模型，支持以图搜图+图片理解

        Args:
            message: 用户消息（可与图片同时发送）
            image_paths: 图片文件路径列表
            context: 历史上下文
            system_prompt: 系统提示词

        Returns:
            AI 回复文本，失败返回空字符串
        """
        url = f"{self.base_url}/api/ai/chat/sync-with-images"

        if not image_paths:
            # 没有图片，走普通文本接口
            return self.chat(message, context, system_prompt)

        try:
            # 构建 multipart 请求
            headers = {}
            if self.auth_token:
                headers["Authorization"] = f"Bearer {self.auth_token}"

            files = []
            for path in image_paths:
                if os.path.isfile(path):
                    ext = os.path.splitext(path)[1].lower()
                    mime = {
                        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                        '.png': 'image/png', '.gif': 'image/gif',
                        '.webp': 'image/webp',
                    }.get(ext, 'image/jpeg')
                    files.append(("images", (os.path.basename(path), open(path, 'rb'), mime)))

            if not files:
                logger.warning("所有图片路径无效，降级为纯文本")
                return self.chat(message, context, system_prompt)

            data = {
                "message": message or "请描述这张图片",
            }
            if system_prompt:
                data["systemPrompt"] = system_prompt
            if context:
                import json as _json
                data["context"] = _json.dumps(context, ensure_ascii=False)

            logger.info("发送图片对话: {} 张图片, 消息: {}", len(files), message[:50])

            resp = self._client.post(url, data=data, files=files, headers=headers)
            resp.raise_for_status()

            # 关闭文件句柄
            for _, (_, fh, _) in files:
                fh.close()

            result = resp.json()
            if result.get("success"):
                reply = result.get("data", {}).get("reply", "")
                logger.info("图片对话回复成功，长度: {}", len(reply))
                return reply
            else:
                logger.warning("图片对话失败: {}", result.get("message"))
                return ""

        except httpx.TimeoutException:
            logger.error("图片对话超时 ({}s)", self.timeout)
            return ""
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                logger.warning("Token 已过期（图片对话），尝试自动重新登录...")
                if self._try_relogin():
                    try:
                        resp = self._client.post(url, data=data, files=files, headers=headers)
                        resp.raise_for_status()
                        result = resp.json()
                        if result.get("success"):
                            reply = result.get("data", {}).get("reply", "")
                            return reply
                    except Exception:
                        pass
                else:
                    logger.error("自动重新登录失败")
            logger.error("图片对话 HTTP 错误: {} {}", e.response.status_code, e.response.text[:200])
            return ""
        except Exception as e:
            logger.error("图片对话异常: {}", e)
            return ""

    def chat(
        self,
        message: str,
        context: list[dict] | None = None,
        system_prompt: str = "",
    ) -> str:
        """
        发送聊天消息到 headeep-server，获取 AI 回复

        登录后会自动带上 storeId，服务端根据 storeId 加载：
        - 行业专属系统提示词
        - 知识库 RAG 检索
        - 商品数据
        - 活动/优惠信息

        Args:
            message: 用户最新消息
            context: 历史对话上下文 [{"role": "user/assistant", "content": "..."}]
            system_prompt: 系统提示词（人设，服务端会用行业提示词覆盖）

        Returns:
            AI 回复文本，失败返回空字符串
        """
        url = f"{self.base_url}/api/ai/chat/sync"

        payload = {
            "message": message,
            "context": context or [],
            "systemPrompt": system_prompt,
        }

        try:
            logger.debug("请求 headeep-server: {} (storeId={})", url, self.store_id)
            resp = self._client.post(url, json=payload, headers=self._headers())
            resp.raise_for_status()

            data = resp.json()
            if data.get("success"):
                reply = data.get("data", {}).get("reply", "")
                logger.info("AI 回复成功，长度: {}", len(reply))
                return reply
            else:
                logger.warning("headeep-server 返回失败: {}", data.get("message"))
                return ""

        except httpx.TimeoutException:
            logger.error("请求 headeep-server 超时 ({}s)", self.timeout)
            return ""
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                logger.warning("Token 已过期，尝试自动重新登录...")
                if self._try_relogin():
                    # 重新登录成功，重试一次
                    try:
                        resp = self._client.post(url, json=payload, headers=self._headers())
                        resp.raise_for_status()
                        data = resp.json()
                        if data.get("success"):
                            reply = data.get("data", {}).get("reply", "")
                            logger.info("AI 回复成功（重新登录后），长度: {}", len(reply))
                            return reply
                    except Exception:
                        pass
                else:
                    logger.error("自动重新登录失败，请检查凭据")
            logger.error("headeep-server HTTP 错误: {} {}", e.response.status_code, e.response.text)
            return ""
        except Exception as e:
            logger.error("请求 headeep-server 异常: {}", e)
            return ""

    def rewrite(self, base_text: str, friend_name: str = "", tags: list[str] | None = None) -> str:
        """
        请求 headeep-server 对基础文案做个性化改写（用于批量推送）

        Args:
            base_text: 基础推送文案
            friend_name: 好友昵称
            tags: 好友标签列表

        Returns:
            改写后的文案，失败返回原文
        """
        url = f"{self.base_url}/api/ai/rewrite"

        payload = {
            "text": base_text,
            "friendName": friend_name,
            "tags": tags or [],
        }

        try:
            resp = self._client.post(url, json=payload, headers=self._headers())
            resp.raise_for_status()
            data = resp.json()
            if data.get("success"):
                return data.get("data", {}).get("rewritten", base_text)
            return base_text
        except Exception as e:
            logger.error("文案改写失败: {}", e)
            return base_text

    def _try_relogin(self) -> bool:
        """尝试使用保存的凭据重新登录"""
        if self._login_store_id and self._login_username and self._login_password:
            logger.info("使用保存的凭据重新登录 - storeId: {}", self._login_store_id)
            return self.login(self._login_store_id, self._login_username, self._login_password)
        # 尝试从缓存加载凭据
        if self._load_cached_token(self._login_store_id or "", self._login_username or ""):
            if self._verify_token():
                return True
        return False

    def close(self):
        """关闭 HTTP 客户端"""
        self._client.close()
        logger.info("HeadeepClient 已关闭")
