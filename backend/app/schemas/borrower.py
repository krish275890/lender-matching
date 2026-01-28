from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from app.models.base import BusinessType, IndustrySector

class PersonalGuarantorBase(BaseModel):
    first_name: str
    last_name: str
    fico_score: int = Field(..., ge=300, le=850)
    has_bankruptcy: bool = False
    bankruptcy_years_ago: Optional[int] = None
    years_credit_history: Optional[float] = None
    years_at_current_residence: Optional[float] = None
    is_homeowner: bool = False
    has_cdl: bool = False
    cdl_years: Optional[int] = None

class PersonalGuarantorCreate(PersonalGuarantorBase):
    pass

class PersonalGuarantor(PersonalGuarantorBase):
    id: int
    borrower_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class BusinessCreditBase(BaseModel):
    paynet_score: Optional[int] = Field(None, ge=0, le=100)
    duns_number: Optional[str] = None
    trade_lines_count: Optional[int] = None
    average_trade_line_age: Optional[float] = None
    credit_utilization: Optional[float] = None
    revolving_available: Optional[float] = None
    comparable_debt_amount: Optional[float] = None

class BusinessCreditCreate(BusinessCreditBase):
    pass

class BusinessCredit(BusinessCreditBase):
    id: int
    borrower_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class BorrowerBase(BaseModel):
    business_name: str
    business_type: BusinessType
    industry: IndustrySector
    state: str
    years_in_business: float
    annual_revenue: float
    tax_id: str

class BorrowerCreate(BorrowerBase):
    guarantors: List[PersonalGuarantorCreate]
    credit_info: BusinessCreditCreate

class Borrower(BorrowerBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True