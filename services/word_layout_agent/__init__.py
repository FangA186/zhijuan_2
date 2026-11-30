"""Controlled AI Word typesetting agent and stdio MCP layout tool server."""
from .block_map import build_block_map, frozen_block_hashes
from .renderer import render_docx_pages

__all__ = ['build_block_map', 'frozen_block_hashes', 'render_docx_pages']
