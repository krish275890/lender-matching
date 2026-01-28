from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, JSON, ForeignKey, Enum, Text, Table
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
import enum

Base = declarative_base()

class BusinessType(enum.Enum):
    SOLE_PROPRIETORSHIP = "sole_proprietorship"
    PARTNERSHIP = "partnership"
    LLC = "llc"
    CORPORATION = "corporation"
    NONPROFIT = "nonprofit"

class IndustrySector(enum.Enum):
    CONSTRUCTION = "construction"
    HEALTHCARE = "healthcare"
    MANUFACTURING = "manufacturing"
    TRANSPORTATION = "transportation"
    TRUCKING = "trucking"
    LOGGING = "logging"
    RETAIL = "retail"
    PROFESSIONAL_SERVICES = "professional_services"
    AGRICULTURE = "agriculture"
    TECHNOLOGY = "technology"
    RESTAURANT = "restaurant"
    AUTOMOTIVE_REPAIR = "automotive_repair"
    MEDICAL = "medical"
    DENTAL = "dental"
    VETERINARY = "veterinary"
    OTHER = "other"

class EquipmentType(enum.Enum):
    CONSTRUCTION = "construction"
    AGRICULTURAL = "agricultural"
    MEDICAL = "medical"
    MANUFACTURING = "manufacturing"
    TRUCKING = "trucking"
    TRAILER = "trailer"
    DUMP_TRUCK = "dump_truck"
    CLASS_8_TRUCK = "class_8_truck"
    MEDIUM_DUTY_TRUCK = "medium_duty_truck"
    OFFICE = "office"
    RESTAURANT = "restaurant"
    AUTOMOTIVE_REPAIR = "automotive_repair"
    MACHINE_TOOLS = "machine_tools"
    FARM = "farm"
    OTHER = "other"

class ProgramTier(enum.Enum):
    TIER_1 = "tier_1"
    TIER_2 = "tier_2"
    TIER_3 = "tier_3"
    TIER_A = "tier_a"
    TIER_B = "tier_b"
    TIER_C = "tier_c"
    TIER_D = "tier_d"
    TIER_E = "tier_e"
    STANDARD = "standard"
    STARTUP = "startup"
    NON_HOMEOWNER = "non_homeowner"
    CORP_ONLY = "corp_only"

class Borrower(Base):
    __tablename__ = "borrowers"
    
    id = Column(Integer, primary_key=True, index=True)
    business_name = Column(String, nullable=False)
    business_type = Column(Enum(BusinessType), nullable=False)
    industry = Column(Enum(IndustrySector), nullable=False)
    state = Column(String(2), nullable=False)
    years_in_business = Column(Float, nullable=False)
    annual_revenue = Column(Float, nullable=False)
    tax_id = Column(String, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    guarantors = relationship("PersonalGuarantor", back_populates="borrower")
    credit_info = relationship("BusinessCredit", back_populates="borrower")
    applications = relationship("LoanApplication", back_populates="borrower")

class PersonalGuarantor(Base):
    __tablename__ = "personal_guarantors"
    
    id = Column(Integer, primary_key=True, index=True)
    borrower_id = Column(Integer, ForeignKey("borrowers.id"), nullable=False)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    fico_score = Column(Integer, nullable=False)
    has_bankruptcy = Column(Boolean, default=False)
    bankruptcy_years_ago = Column(Integer)
    years_credit_history = Column(Float)
    years_at_current_residence = Column(Float)
    is_homeowner = Column(Boolean, default=False)
    has_cdl = Column(Boolean, default=False)
    cdl_years = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    borrower = relationship("Borrower", back_populates="guarantors")

class BusinessCredit(Base):
    __tablename__ = "business_credit"
    
    id = Column(Integer, primary_key=True, index=True)
    borrower_id = Column(Integer, ForeignKey("borrowers.id"), nullable=False)
    paynet_score = Column(Integer)
    duns_number = Column(String, unique=True)
    trade_lines_count = Column(Integer, default=0)
    average_trade_line_age = Column(Float)
    credit_utilization = Column(Float)
    revolving_available = Column(Float)  # Percentage
    comparable_debt_amount = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    borrower = relationship("Borrower", back_populates="credit_info")

class LoanApplication(Base):
    __tablename__ = "loan_applications"
    
    id = Column(Integer, primary_key=True, index=True)
    borrower_id = Column(Integer, ForeignKey("borrowers.id"), nullable=False)
    loan_amount = Column(Float, nullable=False)
    loan_term_months = Column(Integer, nullable=False)
    equipment_type = Column(Enum(EquipmentType), nullable=False)
    equipment_age_years = Column(Float)
    equipment_value = Column(Float)
    equipment_mileage = Column(Integer)
    down_payment_percent = Column(Float, default=0.0)
    purpose = Column(Text)
    is_private_party = Column(Boolean, default=False)
    requires_title = Column(Boolean, default=True)
    status = Column(String, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    borrower = relationship("Borrower", back_populates="applications")
    matches = relationship("LenderMatch", back_populates="application")
    underwriting_results = relationship("UnderwritingResult", back_populates="application")

class Lender(Base):
    __tablename__ = "lenders"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    description = Column(Text)
    contact_info = Column(JSON)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    programs = relationship("LenderProgram", back_populates="lender")
    policies = relationship("LenderPolicy", back_populates="lender")

class LenderProgram(Base):
    __tablename__ = "lender_programs"
    
    id = Column(Integer, primary_key=True, index=True)
    lender_id = Column(Integer, ForeignKey("lenders.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    tier = Column(Enum(ProgramTier))
    min_loan_amount = Column(Float, default=0.0)
    max_loan_amount = Column(Float)
    min_term_months = Column(Integer, default=24)
    max_term_months = Column(Integer, default=60)
    interest_rate = Column(Float)
    is_active = Column(Boolean, default=True)
    
    lender = relationship("Lender", back_populates="programs")
    policies = relationship("LenderPolicy", back_populates="program")

class PolicyType(enum.Enum):
    FICO_SCORE = "fico_score"
    PAYNET_SCORE = "paynet_score"
    TIME_IN_BUSINESS = "time_in_business"
    LOAN_AMOUNT = "loan_amount"
    EQUIPMENT_TYPE = "equipment_type"
    INDUSTRY = "industry"
    GEOGRAPHY = "geography"
    REVENUE = "revenue"
    GUARANTOR = "guarantor"
    CREDIT_HISTORY = "credit_history"
    DOWN_PAYMENT = "down_payment"
    EQUIPMENT_AGE = "equipment_age"
    EQUIPMENT_MILEAGE = "equipment_mileage"
    BANKRUPTCY = "bankruptcy"
    HOMEOWNERSHIP = "homeownership"
    CDL_REQUIRED = "cdl_required"
    BUSINESS_CREDIT = "business_credit"
    INSURANCE = "insurance"
    DOCUMENTATION = "documentation"
    OTHER = "other"

class Operator(enum.Enum):
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    EQ = "eq"
    NEQ = "neq"
    IN = "in"
    NOT_IN = "not_in"
    BETWEEN = "between"
    REQUIRED = "required"
    NOT_REQUIRED = "not_required"
    EXCLUDED = "excluded"

class LenderPolicy(Base):
    __tablename__ = "lender_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    lender_id = Column(Integer, ForeignKey("lenders.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("lender_programs.id"))
    policy_type = Column(Enum(PolicyType), nullable=False)
    operator = Column(Enum(Operator), nullable=False)
    value = Column(JSON, nullable=False)
    weight = Column(Float, default=1.0)
    is_required = Column(Boolean, default=True)
    rejection_reason = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    lender = relationship("Lender", back_populates="policies")
    program = relationship("LenderProgram", back_populates="policies")

class UnderwritingResult(Base):
    __tablename__ = "underwriting_results"
    
    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("loan_applications.id"), nullable=False)
    lender_id = Column(Integer, ForeignKey("lenders.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("lender_programs.id"))
    is_eligible = Column(Boolean, nullable=False)
    fit_score = Column(Float)
    tier = Column(String)
    interest_rate = Column(Float)
    reasons = Column(JSON)
    calculated_features = Column(JSON)
    processed_at = Column(DateTime(timezone=True), server_default=func.now())
    
    application = relationship("LoanApplication", back_populates="underwriting_results")
    lender = relationship("Lender")
    program = relationship("LenderProgram")

class LenderMatch(Base):
    __tablename__ = "lender_matches"
    
    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("loan_applications.id"), nullable=False)
    lender_id = Column(Integer, ForeignKey("lenders.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("lender_programs.id"))
    rank = Column(Integer)
    match_quality = Column(String)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    application = relationship("LoanApplication", back_populates="matches")
    lender = relationship("Lender")
    program = relationship("LenderProgram")