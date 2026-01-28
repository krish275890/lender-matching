from typing import List, Dict, Any

def calculate_fit_score(evaluations: List[Dict], weighted_score: float, total_weight: float) -> float:
    """Calculate fit score from evaluations"""
    if total_weight == 0:
        return 0
    
    base_score = (weighted_score / total_weight) * 100
    
    # Apply bonuses for exceeding requirements
    bonus = 0
    
    # Check for significantly exceeding requirements
    for eval in evaluations:
        if eval['met'] and eval['score'] > 0.8:
            bonus += 1
    
    # Cap at 100
    final_score = min(100, base_score + bonus)
    
    return round(final_score, 2)

def calculate_match_quality(fit_score: float) -> str:
    """Convert fit score to quality rating"""
    if fit_score >= 90:
        return "excellent"
    elif fit_score >= 75:
        return "good"
    elif fit_score >= 60:
        return "fair"
    elif fit_score >= 40:
        return "poor"
    else:
        return "very_poor"

def calculate_interest_rate(base_rate: float, application_data: Dict) -> float:
    """Calculate interest rate with adjustments"""
    rate = base_rate
    
    # Apply adjustments from lenders like Falcon
    if application_data.get('is_private_party'):
        rate += 1.00  # +1% for private party
    
    equipment_age = application_data.get('equipment_age_years', 0)
    if equipment_age > 15:
        # +0.5% for every 15 years
        rate += (equipment_age // 15) * 0.5
    
    if application_data.get('requires_title'):
        rate += 0.50  # +0.5% for titled assets
    
    return round(rate, 2)