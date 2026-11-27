"""提示词注册表（Prompt Registry）。

把提示词当「一等公民」管理：
- **版本化**：同一模板可注册多版本，注册表维护「当前生效版本」，可指定版本渲染，
  便于 A/B 与回滚；
- **元数据**：归属模块、角色、变量清单、标签、说明，可整体列出（供 /api/system/prompts 展示）；
- **安全渲染**：变量缺失不抛异常，缺失的占位符原样保留并在结果中回报 `missing`，
  离线环境、部分变量缺失时都能渲染出可用文本；
- **纯本地**：不依赖网络与大模型，注册与渲染都是纯计算。

渲染约定：模板文本使用 `{变量名}` 占位；如需输出字面花括号（如 JSON 结构），写成 `{{` / `}}`。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class _SafeDict(dict):
    """缺失变量时保留原始占位符并登记，而不是抛 KeyError。"""

    def __init__(self, mapping: Dict[str, Any], missing: set):
        super().__init__(mapping)
        self._missing = missing

    def __missing__(self, key: str) -> str:  # noqa: D105
        self._missing.add(key)
        return "{" + key + "}"


@dataclass(frozen=True)
class PromptTemplate:
    """一条提示词模板（某一版本的完整定义）。"""

    name: str
    version: str
    system: str = ""
    user: str = ""
    description: str = ""
    module: str = (
        ""  # 归属模块：shopping_assistant / review_analysis / promote / ad_center
    )
    role: str = ""  # 使用该提示词的角色定位
    tags: Tuple[str, ...] = ()
    variables: Tuple[str, ...] = ()
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None

    @property
    def kind(self) -> str:
        """system / user / pair。"""
        if self.system and self.user:
            return "pair"
        return "system" if self.system else "user"

    def declared_variables(self) -> Tuple[str, ...]:
        """显式声明的变量；未声明时从模板文本自动抽取。"""
        if self.variables:
            return self.variables
        found = set(_PLACEHOLDER_RE.findall(self.system or "")) | set(
            _PLACEHOLDER_RE.findall(self.user or "")
        )
        return tuple(sorted(found))

    def meta(self) -> Dict[str, Any]:
        """可对外展示的元数据（不含正文，避免列表接口过大）。"""
        return {
            "name": self.name,
            "version": self.version,
            "kind": self.kind,
            "module": self.module,
            "role": self.role,
            "description": self.description,
            "tags": list(self.tags),
            "variables": list(self.declared_variables()),
            "temperature": self.temperature,
            "maxTokens": self.max_tokens,
        }


def _version_key(version: str) -> Tuple:
    """版本号排序键：1.10.0 > 1.2.0（按数字段比较，非字符串）。"""
    parts = re.split(r"[.\-]", version or "")
    key: List[Any] = []
    for p in parts:
        key.append((0, int(p)) if p.isdigit() else (1, p))
    return tuple(key)


def render_text(text: str, variables: Dict[str, Any], missing: set) -> str:
    """渲染单段文本：缺失变量保留占位符并登记。"""
    if not text:
        return ""
    try:
        return text.format_map(_SafeDict(variables, missing))
    except (IndexError, ValueError, AttributeError):
        # 模板里出现非法格式串：降级为原样返回，不阻断调用方
        return text


class PromptRegistry:
    """提示词注册表：注册 / 取用 / 渲染 / 列举。"""

    def __init__(self) -> None:
        self._templates: Dict[str, Dict[str, PromptTemplate]] = {}
        self._current: Dict[str, str] = {}

    # ---------- 注册 ----------

    def register(
        self,
        template: PromptTemplate,
        *,
        make_current: bool = True,
        replace: bool = False,
    ) -> PromptTemplate:
        """注册模板；同名同版本重复注册时默认直接返回已存在的定义。"""
        versions = self._templates.setdefault(template.name, {})
        if template.version in versions and not replace:
            return versions[template.version]
        versions[template.version] = template
        if make_current or template.name not in self._current:
            # 当前版本取「最新注册」而非「版本号最大」，便于按需回滚
            self._current[template.name] = template.version
        return template

    def register_many(self, templates: Iterable[PromptTemplate]) -> None:
        for t in templates:
            self.register(t, make_current=True)

    def set_current(self, name: str, version: str) -> None:
        """切换当前生效版本（回滚 / A-B 切换）。"""
        if version not in self._templates.get(name, {}):
            raise KeyError(f"模板 {name} 不存在版本 {version}")
        self._current[name] = version

    # ---------- 取用 ----------

    def current_version(self, name: str) -> str:
        if name not in self._current:
            raise KeyError(f"未注册的提示词: {name}")
        return self._current[name]

    def get(self, name: str, version: Optional[str] = None) -> PromptTemplate:
        """按名取模板；version 为 None 时取当前生效版本。"""
        if name not in self._templates:
            raise KeyError(f"未注册的提示词: {name}")
        ver = version or self._current[name]
        template = self._templates[name].get(ver)
        if template is None:
            raise KeyError(f"提示词 {name} 不存在版本 {ver}")
        return template

    def list(self, module: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出全部模板元数据（含可用版本列表），可按模块过滤。"""
        items: List[Dict[str, Any]] = []
        for name in sorted(self._templates):
            tpl = self.get(name)
            if module and tpl.module != module:
                continue
            meta = tpl.meta()
            meta["versions"] = self.versions(name)
            meta["currentVersion"] = self.current_version(name)
            items.append(meta)
        return items

    def names(self) -> List[str]:
        return sorted(self._templates)

    def versions(self, name: str) -> List[str]:
        return sorted(self._templates.get(name, {}), key=_version_key, reverse=True)

    def modules(self) -> List[str]:
        return sorted({t.module for t in self._all_current() if t.module})

    def _all_current(self) -> List[PromptTemplate]:
        return [self.get(n) for n in self._templates]

    # ---------- 渲染 ----------

    def render(
        self, name: str, version: Optional[str] = None, **variables: Any
    ) -> Dict[str, Any]:
        """渲染模板，返回 {name, version, system, user, missing, ...}。"""
        tpl = self.get(name, version)
        missing: set = set()
        rendered = {
            "name": tpl.name,
            "version": tpl.version,
            "kind": tpl.kind,
            "module": tpl.module,
            "role": tpl.role,
            "system": render_text(tpl.system, variables, missing),
            "user": render_text(tpl.user, variables, missing),
            "missing": sorted(missing),
            "temperature": tpl.temperature,
            "maxTokens": tpl.max_tokens,
        }
        return rendered

    def stats(self) -> Dict[str, Any]:
        total_versions = sum(len(v) for v in self._templates.values())
        return {
            "templates": len(self._templates),
            "versions": total_versions,
            "modules": self.modules(),
        }
