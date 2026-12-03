"""Оценка важности по измеримым критериям."""

from pydantic import BaseModel, Field


class ImportanceDimensions(BaseModel):
    """Семь оценок LLM, сумма которых даёт итоговый score 0–100."""

    legal_force: int = Field(ge=0, le=20)
    impact_scope: int = Field(ge=0, le=20)
    subject_significance: int = Field(ge=0, le=20)
    consequences: int = Field(ge=0, le=15)
    urgency: int = Field(ge=0, le=10)
    novelty: int = Field(ge=0, le=10)
    obligations: int = Field(ge=0, le=5)

    def total(self) -> int:
        return (
            self.legal_force
            + self.impact_scope
            + self.subject_significance
            + self.consequences
            + self.urgency
            + self.novelty
            + self.obligations
        )

    def as_reason(self) -> str:
        return (
            f"legal_force={self.legal_force}/20; "
            f"impact_scope={self.impact_scope}/20; "
            f"subject_significance={self.subject_significance}/20; "
            f"consequences={self.consequences}/15; "
            f"urgency={self.urgency}/10; "
            f"novelty={self.novelty}/10; "
            f"obligations={self.obligations}/5"
        )
