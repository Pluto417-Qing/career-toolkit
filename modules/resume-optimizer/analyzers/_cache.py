"""API 响应缓存。

缓存策略：
- 仓库元信息：7 天
- commit 列表：1 天
- commit detail：永久（不变）
- 论文元数据：30 天
"""

import hashlib
import json
import os
import time
from pathlib import Path


class APICache:
    """简单的文件缓存。"""

    def __init__(self, cache_dir: str = None):
        """初始化缓存。

        参数：
            cache_dir: 缓存目录，默认为系统临时目录
        """
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path(os.environ.get(
                "RESUME_CACHE_DIR",
                str(Path.home() / ".resume-skill" / "cache")
            ))
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except (PermissionError, OSError):
            # 降级到项目本地 .cache 目录
            self.cache_dir = Path(".cache")
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.cache_dir = None  # 完全禁用缓存

    def _make_key(self, url: str, params: dict = None) -> str:
        """生成缓存键。"""
        raw = url
        if params:
            raw += "?" + json.dumps(params, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def get(self, url: str, params: dict = None,
            ttl: int = 86400) -> dict | None:
        """获取缓存数据。

        参数：
            url: 请求 URL
            params: 请求参数
            ttl: 缓存有效期（秒），0 = 永久

        返回：
            缓存数据，或 None 如果未命中/过期
        """
        if self.cache_dir is None:
            return None
        key = self._make_key(url, params)
        path = self.cache_dir / f"{key}.json"

        if not path.exists():
            return None

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if ttl > 0:
                cached_time = data.get("_cached_at", 0)
                if time.time() - cached_time > ttl:
                    return None
            return data.get("response")
        except (json.JSONDecodeError, KeyError):
            return None

    def set(self, url: str, params: dict, response: dict):
        """写入缓存。"""
        if self.cache_dir is None:
            return
        key = self._make_key(url, params)
        path = self.cache_dir / f"{key}.json"
        data = {
            "_cached_at": time.time(),
            "_url": url,
            "response": response,
        }
        try:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        except OSError:
            pass  # 缓存写入失败不影响主流程

    def clear(self):
        """清空缓存。"""
        if self.cache_dir is None:
            return
        for f in self.cache_dir.glob("*.json"):
            f.unlink()
