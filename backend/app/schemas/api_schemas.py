from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)
    chaos_mode: bool | None = None


class EligibilityRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=50)


class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=50)
    amount_paise: int = Field(gt=0)
    approval_confirmed: bool
    idempotency_key: str = Field(min_length=1, max_length=120)
    approval_id: str | None = None
    reason: str = "Approved customer refund"


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    decided_by: str = Field(default="ops-reviewer@opsledger.io", max_length=100)
    decision_note: str = Field(default="", max_length=500)


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Support Conversation", max_length=200)


class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    is_saved: bool | None = None


class CustomerNoteUpdateRequest(BaseModel):
    customer_notes: str = Field(max_length=2000)


class EvalRunRequest(BaseModel):
    suite: str = Field(default="mandatory_15", pattern="^(mandatory_15|extended_35)$")


class SettingsUpdateRequest(BaseModel):
    chaos_mode_enabled: bool | None = None
    max_retry_attempts: int | None = Field(default=None, ge=1, le=5)
    retry_base_delay_ms: int | None = Field(default=None, ge=50, le=2000)
    auto_escalate_fraud: bool | None = None
    theme_default: str | None = Field(default=None, pattern="^(light|dark)$")
    eval_suite_default: str | None = Field(default=None, pattern="^(mandatory_15|extended_35)$")


class ChaosRunRequest(BaseModel):
    scenario: str = Field(pattern="^(503|partial)$")
