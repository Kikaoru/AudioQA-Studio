"""Structured tool registry for Agent/MCP callers. DSP works without a model."""

from audioqa.agent.loop import AgentLoop
from audioqa.agent.registry import call_tool, get_tool, list_tools

__all__ = ["AgentLoop", "call_tool", "get_tool", "list_tools"]
