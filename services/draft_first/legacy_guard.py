"""The six-step draft workflow has one explicit question-generation entry."""
def assert_legacy_generation(session):
    if session.get('state',{}).get('workflow_mode')=='draft_first_v1':
        raise ValueError('请先保存考试设置，再到AI出题页点击开始出题；旧命令不能直接生成初稿')
