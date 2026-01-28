from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.models import (
    Lender, LenderPolicy, LenderProgram, LoanApplication, 
    Borrower, PersonalGuarantor, BusinessCredit,
    PolicyType, Operator, ProgramTier
)
from app.services.scoring import calculate_fit_score
import logging

logger = logging.getLogger(__name__)

class AdvancedMatchingEngine:
    def __init__(self, db: Session):
        self.db = db
        self.policy_evaluators = self._initialize_evaluators()
    
    def _initialize_evaluators(self) -> Dict:
        """Initialize all policy evaluators"""
        return {
            PolicyType.FICO_SCORE: self._evaluate_fico_score,
            PolicyType.PAYNET_SCORE: self._evaluate_paynet_score,
            PolicyType.TIME_IN_BUSINESS: self._evaluate_time_in_business,
            PolicyType.LOAN_AMOUNT: self._evaluate_loan_amount,
            PolicyType.EQUIPMENT_TYPE: self._evaluate_equipment_type,
            PolicyType.INDUSTRY: self._evaluate_industry,
            PolicyType.GEOGRAPHY: self._evaluate_geography,
            PolicyType.REVENUE: self._evaluate_revenue,
            PolicyType.GUARANTOR: self._evaluate_guarantor,
            PolicyType.BANKRUPTCY: self._evaluate_bankruptcy,
            PolicyType.HOMEOWNERSHIP: self._evaluate_homeownership,
            PolicyType.CDL_REQUIRED: self._evaluate_cdl_required,
            PolicyType.EQUIPMENT_AGE: self._evaluate_equipment_age,
            PolicyType.EQUIPMENT_MILEAGE: self._evaluate_equipment_mileage,
            PolicyType.BUSINESS_CREDIT: self._evaluate_business_credit,
            PolicyType.CREDIT_HISTORY: self._evaluate_credit_history,
            PolicyType.DOWN_PAYMENT: self._evaluate_down_payment,
        }
    
    def evaluate_application(self, application: LoanApplication) -> List[Dict]:
        """Evaluate application against all active lenders"""
        results = []
        
        # Extract features from application
        features = self._extract_features(application)
        
        # Get all active lenders with their programs
        lenders = self.db.query(Lender).filter(Lender.is_active == True).all()
        
        for lender in lenders:
            try:
                lender_result = self._evaluate_lender(lender, application, features)
                results.append(lender_result)
            except Exception as e:
                logger.error(f"Error evaluating lender {lender.name}: {e}")
                results.append({
                    'lender_id': lender.id,
                    'lender_name': lender.name,
                    'is_eligible': False,
                    'error': str(e)
                })
        
        # Sort by fit score
        eligible_results = [r for r in results if r.get('is_eligible', False)]
        eligible_results.sort(key=lambda x: x.get('best_program', {}).get('fit_score', 0), reverse=True)
        
        # Add rank
        for i, result in enumerate(eligible_results, 1):
            result['rank'] = i
        
        return results
    
    def _extract_features(self, application: LoanApplication) -> Dict:
        """Extract all features needed for evaluation"""
        features = {
            'loan_amount': application.loan_amount,
            'loan_term_months': application.loan_term_months,
            'equipment_type': application.equipment_type.value if application.equipment_type else None,
            'equipment_age_years': application.equipment_age_years,
            'equipment_mileage': application.equipment_mileage,
            'down_payment_percent': application.down_payment_percent,
            'is_private_party': application.is_private_party,
            'requires_title': application.requires_title,
        }
        
        # Add borrower information
        if application.borrower:
            features.update({
                'business_type': application.borrower.business_type.value,
                'industry': application.borrower.industry.value,
                'state': application.borrower.state,
                'years_in_business': application.borrower.years_in_business,
                'annual_revenue': application.borrower.annual_revenue,
            })
            
            # Add guarantor information
            if application.borrower.guarantors:
                guarantor = application.borrower.guarantors[0]  # Take first guarantor
                features.update({
                    'fico_score': guarantor.fico_score,
                    'has_bankruptcy': guarantor.has_bankruptcy,
                    'bankruptcy_years_ago': guarantor.bankruptcy_years_ago,
                    'years_credit_history': guarantor.years_credit_history,
                    'years_at_current_residence': guarantor.years_at_current_residence,
                    'is_homeowner': guarantor.is_homeowner,
                    'has_cdl': guarantor.has_cdl,
                    'cdl_years': guarantor.cdl_years,
                })
            
            # Add business credit information
            if application.borrower.credit_info:
                credit_info = application.borrower.credit_info[0]
                features.update({
                    'paynet_score': credit_info.paynet_score,
                    'trade_lines_count': credit_info.trade_lines_count,
                    'average_trade_line_age': credit_info.average_trade_line_age,
                    'credit_utilization': credit_info.credit_utilization,
                    'revolving_available': credit_info.revolving_available,
                    'comparable_debt_amount': credit_info.comparable_debt_amount,
                })
        
        return features
    
    def _evaluate_lender(self, lender: Lender, application: LoanApplication, features: Dict) -> Dict:
        """Evaluate application against a specific lender"""
        result = {
            'lender_id': lender.id,
            'lender_name': lender.name,
            'programs': [],
            'best_program': None,
            'is_eligible': False,
            'fit_score': 0,
            'rejection_reasons': [],
            'suggested_programs': []
        }
        
        # Check each program
        eligible_programs = []
        for program in lender.programs:
            if not program.is_active:
                continue
                
            program_result = self._evaluate_program(program, features)
            result['programs'].append(program_result)
            
            if program_result['is_eligible']:
                eligible_programs.append(program_result)
        
        # Find best program
        if eligible_programs:
            eligible_programs.sort(key=lambda x: x['fit_score'], reverse=True)
            result['best_program'] = eligible_programs[0]
            result['is_eligible'] = True
            result['fit_score'] = eligible_programs[0]['fit_score']
            result['suggested_programs'] = eligible_programs[:3]  # Top 3 suggestions
        else:
            result['rejection_reasons'] = self._compile_rejection_reasons(result['programs'])
        
        return result
    
    def _evaluate_program(self, program: LenderProgram, features: Dict) -> Dict:
        """Evaluate application against a specific program"""
        evaluation_results = []
        all_required_met = True
        weighted_score = 0
        total_weight = 0
        
        # Get program-specific policies
        program_policies = self.db.query(LenderPolicy).filter(
            LenderPolicy.program_id == program.id
        ).all()
        
        # Also get lender-wide policies that apply to all programs
        lender_policies = self.db.query(LenderPolicy).filter(
            LenderPolicy.lender_id == program.lender_id,
            LenderPolicy.program_id.is_(None)
        ).all()
        
        all_policies = program_policies + lender_policies
        
        for policy in all_policies:
            try:
                is_met, message, score = self._evaluate_policy(policy, features)
                
                evaluation_results.append({
                    'policy_id': policy.id,
                    'policy_type': policy.policy_type.value,
                    'met': is_met,
                    'message': message,
                    'score': score,
                    'weight': policy.weight,
                    'is_required': policy.is_required
                })
                
                if policy.is_required and not is_met:
                    all_required_met = False
                
                # Calculate weighted score
                weighted_score += score * policy.weight
                total_weight += policy.weight
                
            except Exception as e:
                logger.error(f"Error evaluating policy {policy.policy_type}: {e}")
                evaluation_results.append({
                    'policy_id': policy.id,
                    'policy_type': policy.policy_type.value,
                    'met': False,
                    'message': f"Error evaluating policy: {str(e)}",
                    'score': 0,
                    'weight': policy.weight,
                    'is_required': policy.is_required
                })
                if policy.is_required:
                    all_required_met = False
        
        # Calculate fit score
        fit_score = 0
        if total_weight > 0:
            fit_score = (weighted_score / total_weight) * 100
        
        # Apply program-specific filters
        if all_required_met:
            # Check loan amount against program limits
            loan_amount = features.get('loan_amount', 0)
            if program.min_loan_amount and loan_amount < program.min_loan_amount:
                all_required_met = False
                evaluation_results.append({
                    'policy_type': 'program_min_amount',
                    'met': False,
                    'message': f"Loan amount ${loan_amount:,.2f} is below program minimum of ${program.min_loan_amount:,.2f}",
                    'score': 0,
                    'weight': 1.0,
                    'is_required': True
                })
            
            if program.max_loan_amount and loan_amount > program.max_loan_amount:
                all_required_met = False
                evaluation_results.append({
                    'policy_type': 'program_max_amount',
                    'met': False,
                    'message': f"Loan amount ${loan_amount:,.2f} exceeds program maximum of ${program.max_loan_amount:,.2f}",
                    'score': 0,
                    'weight': 1.0,
                    'is_required': True
                })
            
            # Check term against program limits
            loan_term = features.get('loan_term_months', 0)
            if program.min_term_months and loan_term < program.min_term_months:
                all_required_met = False
                evaluation_results.append({
                    'policy_type': 'program_min_term',
                    'met': False,
                    'message': f"Loan term {loan_term} months is below program minimum of {program.min_term_months} months",
                    'score': 0,
                    'weight': 1.0,
                    'is_required': True
                })
            
            if program.max_term_months and loan_term > program.max_term_months:
                all_required_met = False
                evaluation_results.append({
                    'policy_type': 'program_max_term',
                    'met': False,
                    'message': f"Loan term {loan_term} months exceeds program maximum of {program.max_term_months} months",
                    'score': 0,
                    'weight': 1.0,
                    'is_required': True
                })
        
        return {
            'program_id': program.id,
            'program_name': program.name,
            'tier': program.tier.value if program.tier else None,
            'is_eligible': all_required_met,
            'fit_score': round(fit_score, 2),
            'interest_rate': program.interest_rate,
            'min_loan_amount': program.min_loan_amount,
            'max_loan_amount': program.max_loan_amount,
            'min_term_months': program.min_term_months,
            'max_term_months': program.max_term_months,
            'evaluations': evaluation_results
        }
    
    def _evaluate_policy(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        """Evaluate a single policy against features"""
        evaluator = self.policy_evaluators.get(policy.policy_type)
        if not evaluator:
            logger.warning(f"No evaluator for policy type: {policy.policy_type}")
            return False, f"Policy type {policy.policy_type} not supported", 0
        
        return evaluator(policy, features)
    
    def _evaluate_fico_score(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        fico_score = features.get('fico_score')
        if fico_score is None:
            return False, "FICO score not available", 0
        
        threshold = policy.value
        is_met = fico_score >= threshold
        
        if is_met:
            # Calculate score based on how much above threshold
            score = min(1.0, 0.5 + (fico_score - threshold) / 100)
            message = f"FICO score {fico_score} ≥ {threshold}"
        else:
            score = 0
            message = f"FICO score {fico_score} < {threshold}"
        
        return is_met, message, score
    
    def _evaluate_paynet_score(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        paynet_score = features.get('paynet_score')
        if paynet_score is None:
            return False, "PayNet score not available", 0
        
        threshold = policy.value
        is_met = paynet_score >= threshold
        
        if is_met:
            score = min(1.0, 0.5 + (paynet_score - threshold) / 50)
            message = f"PayNet score {paynet_score} ≥ {threshold}"
        else:
            score = 0
            message = f"PayNet score {paynet_score} < {threshold}"
        
        return is_met, message, score
    
    def _evaluate_time_in_business(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        years = features.get('years_in_business')
        if years is None:
            return False, "Time in business not available", 0
        
        # Handle both simple threshold and complex requirements
        if isinstance(policy.value, dict):
            # Complex requirement like {"licensed_years": 5}
            requirement = next(iter(policy.value.values()))
            is_met = years >= requirement
            requirement_type = next(iter(policy.value.keys()))
            message = f"{years} years {requirement_type} ≥ {requirement}"
        else:
            # Simple threshold
            is_met = years >= policy.value
            message = f"{years} years in business ≥ {policy.value}"
        
        if is_met:
            score = min(1.0, 0.5 + (years - policy.value) / 10)
        else:
            score = 0
        
        return is_met, message, score
    
    def _evaluate_loan_amount(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        loan_amount = features.get('loan_amount')
        if loan_amount is None:
            return False, "Loan amount not available", 0
        
        # Handle industry-specific limits
        if isinstance(policy.value, dict) and 'industry' in policy.value:
            industry = features.get('industry')
            if industry == policy.value['industry']:
                is_met = loan_amount <= policy.value['max_amount']
                message = f"Loan amount ${loan_amount:,.2f} for {industry} ≤ ${policy.value['max_amount']:,.2f}"
            else:
                # Doesn't apply to this industry
                return True, f"Industry {industry} not subject to this limit", 1.0
        else:
            # Simple amount check
            is_met = self._apply_operator_simple(policy.operator, policy.value, loan_amount)
            message = f"Loan amount ${loan_amount:,.2f} "
            if policy.operator == Operator.LTE:
                message += f"≤ ${policy.value:,.2f}"
            elif policy.operator == Operator.GTE:
                message += f"≥ ${policy.value:,.2f}"
            elif policy.operator == Operator.BETWEEN:
                message += f"∈ [${policy.value[0]:,.2f}, ${policy.value[1]:,.2f}]"
        
        score = 1.0 if is_met else 0
        return is_met, message, score
    
    def _evaluate_equipment_type(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        equipment_type = features.get('equipment_type')
        if equipment_type is None:
            return False, "Equipment type not available", 0
        
        if policy.operator == Operator.IN:
            is_met = equipment_type in policy.value
            message = f"Equipment type '{equipment_type}' is allowed"
        elif policy.operator == Operator.NOT_IN:
            is_met = equipment_type not in policy.value
            message = f"Equipment type '{equipment_type}' is not excluded"
        else:
            return False, f"Invalid operator for equipment type", 0
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_industry(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        industry = features.get('industry')
        if industry is None:
            return False, "Industry not available", 0
        
        if policy.operator == Operator.IN:
            is_met = industry in policy.value
            message = f"Industry '{industry}' is allowed"
        elif policy.operator == Operator.NOT_IN:
            is_met = industry not in policy.value
            message = f"Industry '{industry}' is not excluded"
        else:
            return False, f"Invalid operator for industry", 0
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_geography(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        state = features.get('state')
        if state is None:
            return False, "State not available", 0
        
        if policy.operator == Operator.IN:
            is_met = state in policy.value
            message = f"State '{state}' is in service area"
        elif policy.operator == Operator.NOT_IN:
            is_met = state not in policy.value
            message = f"State '{state}' is not excluded"
        else:
            return False, f"Invalid operator for geography", 0
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_bankruptcy(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        has_bankruptcy = features.get('has_bankruptcy', False)
        bankruptcy_years = features.get('bankruptcy_years_ago')
        
        if isinstance(policy.value, dict) and 'years_since_discharge' in policy.value:
            if has_bankruptcy:
                if bankruptcy_years is None:
                    return False, "Bankruptcy discharge date not available", 0
                
                is_met = bankruptcy_years >= policy.value['years_since_discharge']
                message = f"Bankruptcy discharged {bankruptcy_years} years ago ≥ {policy.value['years_since_discharge']} years"
            else:
                is_met = True
                message = "No bankruptcy"
        else:
            # Simple no bankruptcy policy
            is_met = not has_bankruptcy
            message = "No bankruptcy" if is_met else "Has bankruptcy"
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_homeownership(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        is_homeowner = features.get('is_homeowner', False)
        
        if policy.operator == Operator.REQUIRED:
            is_met = is_homeowner
            message = "Homeownership is required" + (" ✓" if is_met else " ✗")
        elif policy.operator == Operator.NOT_REQUIRED:
            is_met = True
            message = "Homeownership is not required"
        else:
            return False, f"Invalid operator for homeownership", 0
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_cdl_required(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        has_cdl = features.get('has_cdl', False)
        cdl_years = features.get('cdl_years', 0)
        industry = features.get('industry')
        
        if isinstance(policy.value, dict):
            if policy.value.get('for_trucking', False) and industry != 'trucking':
                # CDL only required for trucking
                return True, "CDL not required for non-trucking industry", 1.0
            
            is_met = has_cdl and cdl_years >= policy.value.get('years', 0)
            message = f"CDL held for {cdl_years} years ≥ {policy.value.get('years', 0)} years"
        else:
            is_met = has_cdl
            message = "CDL is required" + (" ✓" if is_met else " ✗")
        
        return is_met, message, 1.0 if is_met else 0
    
    def _evaluate_equipment_age(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        equipment_age = features.get('equipment_age_years')
        if equipment_age is None:
            return True, "Equipment age not specified", 0.5
        
        is_met = self._apply_operator_simple(policy.operator, policy.value, equipment_age)
        
        message = f"Equipment age {equipment_age} years "
        if policy.operator == Operator.LTE:
            message += f"≤ {policy.value} years"
        elif policy.operator == Operator.GTE:
            message += f"≥ {policy.value} years"
        
        # Calculate score based on how close to limit
        if is_met:
            if policy.operator == Operator.LTE:
                # Lower is better
                score = max(0.5, 1.0 - (equipment_age / (policy.value * 2)))
            else:
                # Higher is better
                score = min(1.0, 0.5 + (equipment_age - policy.value) / 10)
        else:
            score = 0
        
        return is_met, message, score
    
    def _evaluate_equipment_mileage(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        mileage = features.get('equipment_mileage')
        if mileage is None:
            return True, "Equipment mileage not specified", 0.5
        
        is_met = self._apply_operator_simple(policy.operator, policy.value, mileage)
        
        message = f"Equipment mileage {mileage:,} "
        if policy.operator == Operator.LTE:
            message += f"≤ {policy.value:,}"
        elif policy.operator == Operator.BETWEEN:
            message += f"∈ [{policy.value[0]:,}, {policy.value[1]:,}]"
        
        # Calculate score
        if is_met:
            if policy.operator == Operator.LTE:
                score = max(0.5, 1.0 - (mileage / (policy.value * 2)))
            elif policy.operator == Operator.BETWEEN:
                # Best if in middle of range
                mid = (policy.value[0] + policy.value[1]) / 2
                diff = abs(mileage - mid) / (policy.value[1] - policy.value[0])
                score = max(0.5, 1.0 - diff)
            else:
                score = 1.0
        else:
            score = 0
        
        return is_met, message, score
    
    def _evaluate_business_credit(self, policy: LenderPolicy, features: Dict) -> Tuple[bool, str, float]:
        # Handle various business credit requirements
        if isinstance(policy.value, dict):
            if 'revolving_available_percent' in policy.value:
                revolving = features.get('revolving_available')
                if revolving is None:
                    return False, "Revolving credit availability not available", 0
                
                is_met = revolving >= policy.value['revolving_available_percent']
                message = f"Revolving available {revolving}% ≥ {policy.value['revolving_available_percent']}%"
                score = 1.0 if is_met else 0
            
            elif 'operating_trucks' in policy.value:
                # This would need to be in application data
                is_met = True  # Placeholder
                message = "Operating trucks requirement"
                score = 1.0
            
            else:
                return False, f"Unknown business credit requirement: {policy.value}", 0
        else:
            return False, f"Invalid business credit policy value", 0
        
        return is_met, message, score
    
    def _apply_operator_simple(self, operator: Operator, policy_value: Any, actual_value: Any) -> bool:
        """Apply comparison operator to check if policy is met"""
        try:
            if operator == Operator.GT:
                return actual_value > policy_value
            elif operator == Operator.GTE:
                return actual_value >= policy_value
            elif operator == Operator.LT:
                return actual_value < policy_value
            elif operator == Operator.LTE:
                return actual_value <= policy_value
            elif operator == Operator.EQ:
                return actual_value == policy_value
            elif operator == Operator.NEQ:
                return actual_value != policy_value
            elif operator == Operator.BETWEEN:
                min_val, max_val = policy_value
                return min_val <= actual_value <= max_val
            else:
                return False
        except Exception as e:
            logger.error(f"Error applying operator {operator}: {e}")
            return False
    
    def _compile_rejection_reasons(self, programs: List[Dict]) -> List[str]:
        """Compile rejection reasons from all programs"""
        reasons = []
        for program in programs:
            if not program['is_eligible']:
                for evaluation in program['evaluations']:
                    if evaluation['is_required'] and not evaluation['met']:
                        reasons.append(evaluation['message'])
        return list(set(reasons))[:10]  # Return top 10 unique reasons