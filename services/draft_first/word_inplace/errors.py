"""Typed failure for structures the first in-place slice cannot convert safely."""


class InplaceUnsupported(ValueError):
    def __init__(self, reasons):
        self.reasons = reasons if isinstance(reasons, list) else [{'reason': str(reasons)}]
        super().__init__('；'.join(item.get('reason', '') for item in self.reasons))
