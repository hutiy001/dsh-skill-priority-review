"""Separate Article 5 and Article 6 request-ground catalogues."""
from __future__ import annotations

from typing import Any, Dict, List

ARTICLE5_GROUNDS = {
    "A5_1": "涉及新兴产业和未来产业，或者关键核心技术攻关",
    "A5_2": "涉及省级或者设区的市级人民政府重点鼓励的产业",
    "A5_3": "已经产业化实施、做好实施准备，或者有证据证明他人正在实施",
    "A5_4": "相同主题首次在中国申请后又向其他国家或者地区提出实质审查请求",
    "A5_5": "对国家利益或者公共利益具有重大意义的其他情形",
}

ARTICLE6_GROUNDS = {
    "A6_1": "涉及的专利发生侵权纠纷，已请求地方知识产权局处理或者向人民法院起诉",
    "A6_2": "涉及的专利发生相关纠纷，已请求国家知识产权局开展法定行政裁决或调解",
    "A6_3": "涉及的专利发生实施许可合同纠纷，已请求仲裁机构仲裁",
    "A6_4": "涉及的专利对国家利益或者公共利益具有重大意义",
}

# Evidence requirements are intentionally not hard-coded here. They must be
# supplied by the verified legal rule set after official source review.
def describe_ground(case_type: str, ground_id: str) -> Dict[str, Any]:
    catalogue = ARTICLE6_GROUNDS if case_type == "invalidation" else ARTICLE5_GROUNDS
    article = "第六条" if case_type == "invalidation" else "第五条"
    if ground_id not in catalogue:
        return {"ground_id": ground_id, "article": article,
                "description": None, "status": "UNKNOWN",
                "reason": "ground is not defined for this case pathway"}
    return {"ground_id": ground_id, "article": article,
            "description": catalogue[ground_id], "status": "HUMAN_REVIEW",
            "reason": "statutory scope and evidence requirements must be loaded from a verified rule set"}
