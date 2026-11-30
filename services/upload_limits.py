"""Shared attachment byte limits (UI labels use MB for binary MiB)."""
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_TOTAL_BYTES = 50 * 1024 * 1024
MAX_BASE64_CHARACTERS = ((MAX_FILE_BYTES + 2) // 3) * 4
