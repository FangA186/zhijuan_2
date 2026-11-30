"""Project worker errors without exposing SQL or storage diagnostics to users."""


def safe_layout_error(value):
    raw = str(value).lower()
    if any(token in raw for token in ("workbench_files", "check constraint", "insert into", "sqlstate", "psycopg")):
        return "版式预览暂时无法保存；原件与历史文件已保留，请重试或联系开发支持。"
    return "本地版式重建失败，未生成预览；原件与历史文件已保留。"
