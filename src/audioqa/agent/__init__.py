"""Structured tool registry for Agent/MCP callers. DSP works without a model."""

from audioqa.agent.registry import call_tool, get_tool, list_tools

__all__ = ["call_tool", "get_tool", "list_tools"]
