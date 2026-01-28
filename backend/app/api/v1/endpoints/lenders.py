from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.schemas import Lender, LenderCreate, LenderProgram, LenderPolicy
from app.crud import lender as lender_crud
from app.services.pdf_parser import PDFPolicyParser
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/lenders", response_model=Lender)
def create_lender(lender: LenderCreate, db: Session = Depends(get_db)):
    """Create a new lender"""
    try:
        return lender_crud.create_lender(db, lender)
    except Exception as e:
        logger.error(f"Error creating lender: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/lenders", response_model=List[Lender])
def list_lenders(
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    """List all lenders"""
    if active_only:
        return lender_crud.get_all_active_lenders(db)
    return lender_crud.get_all_lenders(db)

@router.get("/lenders/{lender_id}", response_model=Lender)
def get_lender(lender_id: int, db: Session = Depends(get_db)):
    """Get lender by ID"""
    lender = lender_crud.get_lender(db, lender_id)
    if not lender:
        raise HTTPException(status_code=404, detail="Lender not found")
    return lender

@router.post("/lenders/upload-pdf")
def upload_lender_pdf(
    file: UploadFile = File(...),
    lender_name: str = None,
    db: Session = Depends(get_db)
):
    """Upload and parse a lender PDF"""
    try:
        # Read PDF content
        content = file.file.read()
        
        # Parse PDF
        parser = PDFPolicyParser()
        
        # Determine which parser to use based on lender name
        if "citizens" in lender_name.lower():
            parsed_data = parser.parse_citizens_bank("")
        elif "falcon" in lender_name.lower():
            parsed_data = parser.parse_falcon_equipment("")
        elif "apex" in lender_name.lower():
            parsed_data = parser.parse_apex_commercial("")
        elif "stearns" in lender_name.lower():
            parsed_data = parser.parse_stearns_bank("")
        elif "advantage" in lender_name.lower():
            parsed_data = parser.parse_advantage_plus("")
        else:
            # Try to auto-detect
            parsed_data = parser.parse_generic("")
        
        # Create lender from parsed data
        lender_create = LenderCreate(
            name=parsed_data['name'],
            description=parsed_data.get('description', ''),
            contact_info=parsed_data.get('contact_info'),
            programs=parsed_data.get('programs', [])
        )
        
        lender = lender_crud.create_lender(db, lender_create)
        
        return {
            "message": "PDF parsed successfully",
            "lender_id": lender.id,
            "programs_created": len(lender.programs)
        }
        
    except Exception as e:
        logger.error(f"Error parsing PDF: {e}")
        raise HTTPException(status_code=400, detail=f"Error parsing PDF: {str(e)}")

@router.put("/lenders/{lender_id}/policies/{policy_id}")
def update_policy(
    lender_id: int,
    policy_id: int,
    policy_update: dict,
    db: Session = Depends(get_db)
):
    """Update a lender policy"""
    policy = lender_crud.get_policy(db, policy_id)
    if not policy or policy.lender_id != lender_id:
        raise HTTPException(status_code=404, detail="Policy not found")
    
    for key, value in policy_update.items():
        setattr(policy, key, value)
    
    db.commit()
    return {"message": "Policy updated successfully"}