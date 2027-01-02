"""Independent case/evaluation/report version identifiers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class VersionManager:
    case_version: int = 0
    evaluation_version: int = 0
    report_version: int = 0

    def new_case_version(self) -> int:
        self.case_version += 1
        return self.case_version

    def new_evaluation_version(self) -> int:
        if self.case_version < 1:
            raise ValueError("a case version must exist before evaluation")
        self.evaluation_version += 1
        return self.evaluation_version

    def new_report_version(self) -> int:
        if self.evaluation_version < 1:
            raise ValueError("an evaluation must exist before report generation")
        self.report_version += 1
        return self.report_version

    def snapshot(self) -> Dict[str, int]:
        return {"case_version": self.case_version,
                "evaluation_version": self.evaluation_version,
                "report_version": self.report_version}
