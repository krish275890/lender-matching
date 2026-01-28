from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime
from app.models.base import PolicyType, Operator, ProgramTier

class LenderPolicyBase(BaseModel):
    policy_type: PolicyType
    operator: Operator
    value: Any
    weight: float = Field(1.0, ge=0, le=10)
    is_required: bool = True
    rejection_reason: Optional[str] = None

class LenderPolicyCreate(LenderPolicyBase):
    program_id: Optional[int] = None

class LenderPolicy(LenderPolicyBase):
    id: int
    lender_id: int
    program_id: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class LenderProgramBase(BaseModel):
    name: str
    description: Optional[str] = None
    tier: Optional[ProgramTier] = None
    min_loan_amount: float = Field(0.0, ge=0)
    max_loan_amount: Optional[float] = None
    min_term_months: int = Field(24, ge=12)
    max_term_months: int = Field(60, le=84)
    interest_rate: Optional[float] = None
    is_active: bool = True

class LenderProgramCreate(LenderProgramBase):
    policies: Optional[List[LenderPolicyCreate]] = []

class LenderProgram(LenderProgramBase):
    id: int
    lender_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class LenderBase(BaseModel):
    name: str
    description: Optional[str] = None
    contact_info: Optional[dict] = None
    is_active: bool = True

class LenderCreate(LenderBase):
    programs: Optional[List[LenderProgramCreate]] = []

class Lender(LenderBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True