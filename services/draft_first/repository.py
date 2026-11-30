from .repository_setup import DraftSetupMixin
from .repository_style_advice import DraftStyleAdviceMixin
"""Stable repository entry for the draft-first aggregate."""
from .repository_standard_layout import DraftStandardLayoutMixin
from .repository_layout import DraftLayoutMixin
from .repository_layout_continue import DraftLayoutContinueMixin
from .repository_base import DraftRepositoryBase
from .repository_paper_header import DraftPaperHeaderMixin
from .repository_read import DraftReadMixin
from .repository_jobs import DraftJobMixin
from .repository_operations import DraftOperationMixin
from .repository_content import DraftContentMixin
from .repository_scoring import DraftScoringMixin
from .repository_review import DraftReviewMixin
from .repository_artifacts import DraftArtifactMixin
from .repository_confirmation import DraftConfirmationMixin


class DraftRepository(DraftPaperHeaderMixin, DraftSetupMixin, DraftStyleAdviceMixin, DraftStandardLayoutMixin, DraftLayoutMixin, DraftLayoutContinueMixin, DraftConfirmationMixin, DraftArtifactMixin, DraftReviewMixin, DraftScoringMixin, DraftContentMixin,
                      DraftOperationMixin, DraftJobMixin, DraftReadMixin, DraftRepositoryBase):
    pass
