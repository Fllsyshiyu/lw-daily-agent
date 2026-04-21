from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class VendorSummary:
      vendor: str
      people: int
      collect_h: float
      qc_h: float
      qc_rate: float


@dataclass
class DailySummary:
      date: str
      total_persons: int
      senior_persons: int
      junior_persons: int
      total_vendors: int
      total_collect_h: float
      total_qc_h: float
      overall_qc_rate: float
      top_vendors: List[VendorSummary] = field(default_factory=list)
      yesterday_total_collect_h: Optional[float] = None
      yesterday_total_persons: Optional[int] = None
      delta_collect_h_vs_yesterday: Optional[float] = None
      delta_persons_vs_yesterday: Optional[int] = None


@dataclass
class BatchStatus:
      batch_date: str
      vendor: Optional[str]
      total_collect_h: float
      qc_decided_h: float
      qc_passed_h: float
      qc_progress: float
      qc_pass_rate: float
      settlement_ready: bool
      settlement_status: str
      focus_metric: str
      explanation: str
      advice: str