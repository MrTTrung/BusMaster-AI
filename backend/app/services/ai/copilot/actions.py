"""Pending WRITE actions and their confirmation (TASK 24 phase 7)."""

from __future__ import annotations

from typing import Any

from app.services.ai.copilot.tools import Tool, ToolContext, ToolError


def prepare_action(tool: Tool, args: Any, ctx: ToolContext):
    raise ToolError("Thao tác ghi chưa được bật.", 501)
