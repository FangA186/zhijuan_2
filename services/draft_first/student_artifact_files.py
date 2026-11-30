"""Read the teacher-reviewed artifacts or derive draft files from one Word."""
from .canonical_student_word import DOCX_MEDIA, PDF_MEDIA, read_candidate_asset, render_student_word
from .docx_helpers import pdf_from_docx
from .layout_adoption_guard import read_frozen_layout_source


class StudentArtifactFiles:
    def __init__(self, inputs, store):
        self.inputs = inputs
        self.store = store
        self.files = inputs.get('student_files')
        self.source = inputs.get('student_source')
        from .canonical_student_word import is_canonical
        prefs = inputs['spec'].get('layout_preferences') or {}
        reference_final = bool(inputs.get('confirmation_id')) and prefs.get('source') == 'reference_major_layout_v1'
        self.enabled = bool(self.source or self.files or reference_final
                            or is_canonical((inputs.get('layout_binding') or {}).get('compiled')))
        self.word = None

    def read(self, kind):
        media = DOCX_MEDIA if kind == 'student_docx' else PDF_MEDIA
        if self.files:
            return read_candidate_asset(self.files, media, self.store), media
        if not self.source:
            raise ValueError('参考卷学生文件缺少定稿候选，请重新准备预览')
        if self.word is None:
            source = read_frozen_layout_source(self.source, self.store)
            self.word = render_student_word(source, self.inputs['content'], self.inputs['spec'],
                                            self.inputs.get('scoring'), self.inputs['assets'], self.store,
                                            teacher_format=self.inputs.get('teacher_document_format'))
        raw = self.word if media == DOCX_MEDIA else pdf_from_docx(self.word, preserve_word_layout=True)
        return raw, media
