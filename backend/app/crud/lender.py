from sqlalchemy.orm import Session
from typing import List, Optional
from app.models import Lender, LenderProgram, LenderPolicy
from app.schemas import LenderCreate, LenderProgramCreate, LenderPolicyCreate
import logging

logger = logging.getLogger(__name__)

class LenderCRUD:
    def __init__(self, db: Session):
        self.db = db
    
    def create_lender(self, lender_data: LenderCreate) -> Lender:
        """Create a new lender with programs and policies"""
        db_lender = Lender(
            name=lender_data.name,
            description=lender_data.description,
            contact_info=lender_data.contact_info,
            is_active=lender_data.is_active
        )
        
        self.db.add(db_lender)
        self.db.flush()  # Get the ID without committing
        
        # Create programs
        for program_data in lender_data.programs:
            self.create_program(db_lender.id, program_data)
        
        self.db.commit()
        self.db.refresh(db_lender)
        return db_lender
    
    def create_program(self, lender_id: int, program_data: LenderProgramCreate) -> LenderProgram:
        """Create a lender program"""
        db_program = LenderProgram(
            lender_id=lender_id,
            name=program_data.name,
            description=program_data.description,
            tier=program_data.tier,
            min_loan_amount=program_data.min_loan_amount,
            max_loan_amount=program_data.max_loan_amount,
            min_term_months=program_data.min_term_months,
            max_term_months=program_data.max_term_months,
            interest_rate=program_data.interest_rate,
            is_active=program_data.is_active
        )
        
        self.db.add(db_program)
        self.db.flush()
        
        # Create policies
        for policy_data in program_data.policies:
            self.create_policy(lender_id, db_program.id, policy_data)
        
        return db_program
    
    def create_policy(self, lender_id: int, program_id: Optional[int], policy_data: LenderPolicyCreate) -> LenderPolicy:
        """Create a lender policy"""
        db_policy = LenderPolicy(
            lender_id=lender_id,
            program_id=program_id,
            policy_type=policy_data.policy_type,
            operator=policy_data.operator,
            value=policy_data.value,
            weight=policy_data.weight,
            is_required=policy_data.is_required,
            rejection_reason=policy_data.rejection_reason
        )
        
        self.db.add(db_policy)
        return db_policy
    
    def get_lender(self, lender_id: int) -> Optional[Lender]:
        """Get lender by ID with programs and policies"""
        return self.db.query(Lender).filter(Lender.id == lender_id).first()
    
    def get_all_lenders(self) -> List[Lender]:
        """Get all active lenders"""
        return self.db.query(Lender).filter(Lender.is_active == True).all()
    
    def update_lender(self, lender_id: int, update_data: dict) -> Optional[Lender]:
        """Update lender information"""
        db_lender = self.get_lender(lender_id)
        if not db_lender:
            return None
        
        for key, value in update_data.items():
            setattr(db_lender, key, value)
        
        self.db.commit()
        self.db.refresh(db_lender)
        return db_lender
    
    def deactivate_lender(self, lender_id: int) -> bool:
        """Deactivate a lender"""
        db_lender = self.get_lender(lender_id)
        if not db_lender:
            return False
        
        db_lender.is_active = False
        self.db.commit()
        return True

def seed_lenders(db: Session):
    """Seed database with lenders from PDFs"""
    from app.services.pdf_parser import PDFPolicyParser
    
    parser = PDFPolicyParser()
    
    # Parse all lenders
    lenders_data = [
        parser.parse_citizens_bank(""),
        parser.parse_falcon_equipment(""),
        parser.parse_apex_commercial(""),
        parser.parse_stearns_bank(""),
        parser.parse_advantage_plus(""),
    ]
    
    crud = LenderCRUD(db)
    
    for lender_data in lenders_data:
        # Check if lender already exists
        existing = db.query(Lender).filter(Lender.name == lender_data['name']).first()
        if not existing:
            # Convert to schema
            lender_create = LenderCreate(
                name=lender_data['name'],
                description=lender_data.get('description', ''),
                contact_info=lender_data.get('contact_info'),
                programs=lender_data.get('programs', [])
            )
            crud.create_lender(lender_create)
            logger.info(f"Seeded lender: {lender_data['name']}")