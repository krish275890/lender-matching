from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.schemas import (
    LoanApplicationCreate, LoanApplication, 
    UnderwritingRequest, UnderwritingResult
)
from app.crud import application as application_crud
from app.services.matching_engine import AdvancedMatchingEngine
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/applications", response_model=LoanApplication)
def create_application(
    application: LoanApplicationCreate,
    db: Session = Depends(get_db),
    background_tasks: BackgroundTasks = None
):
    """Create a new loan application"""
    try:
        # Create application
        db_application = application_crud.create_application(db, application)
        
        # Start underwriting in background
        if background_tasks:
            background_tasks.add_task(
                run_underwriting,
                db_application.id,
                db
            )
        
        return db_application
    except Exception as e:
        logger.error(f"Error creating application: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/applications/{application_id}", response_model=LoanApplication)
def get_application(application_id: int, db: Session = Depends(get_db)):
    """Get application by ID"""
    db_application = application_crud.get_application(db, application_id)
    if not db_application:
        raise HTTPException(status_code=404, detail="Application not found")
    return db_application

@router.post("/applications/{application_id}/underwrite")
def underwrite_application(
    application_id: int,
    request: UnderwritingRequest,
    db: Session = Depends(get_db)
):
    """Run underwriting for an application"""
    # Run matching engine
    matching_engine = AdvancedMatchingEngine(db)
    db_application = application_crud.get_application(db, application_id)
    
    if not db_application:
        raise HTTPException(status_code=404, detail="Application not found")
    
    results = matching_engine.evaluate_application(db_application)
    
    # Store results
    for result in results:
        application_crud.create_underwriting_result(db, application_id, result)
    
    # Rank matches
    ranked_matches = application_crud.rank_matches(db, application_id)
    
    return {
        "application_id": application_id,
        "total_lenders_evaluated": len(results),
        "eligible_lenders": len([r for r in results if r.get('is_eligible', False)]),
        "best_match": ranked_matches[0] if ranked_matches else None,
        "all_matches": ranked_matches[:10]  # Return top 10
    }

@router.get("/applications/{application_id}/matches", response_model=List[dict])
def get_application_matches(
    application_id: int,
    include_details: bool = Query(False, description="Include detailed evaluation results"),
    db: Session = Depends(get_db)
):
    """Get match results for an application"""
    matches = application_crud.get_application_matches(db, application_id)
    underwriting_results = application_crud.get_underwriting_results(db, application_id)
    
    response = {
        "matches": matches,
        "summary": {
            "total_matches": len([m for m in matches if m.get('is_eligible', False)]),
            "top_match": matches[0] if matches else None
        }
    }
    
    if include_details:
        response["underwriting_details"] = underwriting_results
    
    return response

@router.get("/applications", response_model=List[LoanApplication])
def list_applications(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all applications with optional filtering"""
    return application_crud.get_applications(db, skip=skip, limit=limit, status=status)

def run_underwriting(application_id: int, db: Session):
    """Background task for underwriting"""
    try:
        matching_engine = AdvancedMatchingEngine(db)
        application = application_crud.get_application(db, application_id)
        
        if application:
            results = matching_engine.evaluate_application(application)
            for result in results:
                application_crud.create_underwriting_result(db, application_id, result)
            
            application_crud.rank_matches(db, application_id)
            logger.info(f"Underwriting completed for application {application_id}")
    except Exception as e:
        logger.error(f"Error in underwriting task for application {application_id}: {e}")