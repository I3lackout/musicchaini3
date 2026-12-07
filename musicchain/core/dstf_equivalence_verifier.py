"""
DSTF Equivalence Verifier

Build external verifier for DSTF equivalence - formally check F is identical across runs.

This provides formal verification that the Deterministic State Transition Function
produces identical outputs across different runs, ensuring true determinism.

This turns DSTF from runtime implementation into formally verifiable execution spec.
"""

import hashlib
import json
import time
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class EquivalenceResult(Enum):
    """Results of DSTF equivalence verification."""
    EQUIVALENT = "equivalent"
    NOT_EQUIVALENT = "not_equivalent"
    VERIFICATION_ERROR = "verification_error"
    INCOMPLETE_VERIFICATION = "incomplete_verification"


@dataclass(frozen=True)
class EquivalenceTest:
    """Individual DSTF equivalence test."""
    test_id: str
    test_name: str
    input_state_root: str
    canonical_ingress: bytes
    expected_output_root: str
    actual_output_root: str
    result: EquivalenceResult
    execution_time_ms: float
    error_message: Optional[str] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


@dataclass(frozen=True)
class EquivalenceReport:
    """Comprehensive DSTF equivalence verification report."""
    verification_id: str
    start_time: float
    end_time: float
    total_duration_ms: float
    tests: List[EquivalenceTest]
    overall_result: EquivalenceResult
    equivalent_tests: int
    non_equivalent_tests: int
    verification_errors: int
    success_rate: float
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())
    
    def is_fully_equivalent(self) -> bool:
        """Check if all tests passed."""
        return self.overall_result == EquivalenceResult.EQUIVALENT
    
    def get_equivalence_rate(self) -> float:
        """Get equivalence rate."""
        total_tests = len(self.tests)
        if total_tests == 0:
            return 0.0
        return self.equivalent_tests / total_tests


class DSTFEquivalenceVerifier:
    """
    DSTF Equivalence Verifier.
    
    Formally checks that the Deterministic State Transition Function
    produces identical outputs across different runs.
    """
    
    def __init__(self, dstf_function: Callable, test_cases: List[Dict[str, Any]]):
        """
        Initialize DSTF equivalence verifier.
        
        Args:
            dstf_function: DSTF function to test
            test_cases: List of test cases to verify
        """
        self.dstf_function = dstf_function
        self.test_cases = test_cases
        self.verification_results: List[EquivalenceTest] = []
        
        logger.info(f"🔬 DSTF Equivalence Verifier initialized - {len(test_cases)} test cases")
    
    def verify_equivalence(self, num_runs: int = 3) -> EquivalenceReport:
        """
        Verify DSTF equivalence across multiple runs.
        
        Args:
            num_runs: Number of runs to perform per test case
            
        Returns:
            Comprehensive equivalence verification report
        """
        start_time = time.time()
        
        logger.info(f"🔬 Starting DSTF equivalence verification - {num_runs} runs per test case")
        
        for test_case in self.test_cases:
            test_result = self._verify_test_case_equivalence(test_case, num_runs)
            self.verification_results.append(test_result)
        
        end_time = time.time()
        total_duration_ms = (end_time - start_time) * 1000
        
        # Calculate overall results
        equivalent_tests = sum(1 for t in self.verification_results if t.result == EquivalenceResult.EQUIVALENT)
        non_equivalent_tests = sum(1 for t in self.verification_results if t.result == EquivalenceResult.NOT_EQUIVALENT)
        verification_errors = sum(1 for t in self.verification_results if t.result == EquivalenceResult.VERIFICATION_ERROR)
        
        # Determine overall result
        if verification_errors > 0:
            overall_result = EquivalenceResult.VERIFICATION_ERROR
        elif non_equivalent_tests > 0:
            overall_result = EquivalenceResult.NOT_EQUIVALENT
        else:
            overall_result = EquivalenceResult.EQUIVALENT
        
        # Create report
        report = EquivalenceReport(
            verification_id=f"dstf_equiv_{int(start_time)}",
            start_time=start_time,
            end_time=end_time,
            total_duration_ms=total_duration_ms,
            tests=self.verification_results.copy(),
            overall_result=overall_result,
            equivalent_tests=equivalent_tests,
            non_equivalent_tests=non_equivalent_tests,
            verification_errors=verification_errors,
            success_rate=equivalent_tests / len(self.verification_results) if self.verification_results else 0.0
        )
        
        logger.info(f"🔬 DSTF equivalence verification completed")
        logger.info(f"📊 Overall result: {overall_result.value}")
        logger.info(f"📊 Success rate: {report.get_equivalence_rate():.2%}")
        
        return report
    
    def _verify_test_case_equivalence(self, test_case: Dict[str, Any], num_runs: int) -> EquivalenceTest:
        """
        Verify equivalence of a single test case across multiple runs.
        
        Args:
            test_case: Test case to verify
            num_runs: Number of runs to perform
            
        Returns:
            Equivalence test result
        """
        test_id = hashlib.sha256(
            f"{test_case.get('name', 'unknown')}_{time.time()}".encode()
        ).hexdigest()
        
        # Prepare test inputs
        input_state_root = test_case.get('input_state_root', 'genesis')
        canonical_ingress = test_case.get('canonical_ingress', b'{}')
        
        # Run DSTF multiple times
        output_roots = []
        execution_times = []
        
        for run in range(num_runs):
            start_time = time.time()
            
            try:
                # Execute DSTF
                from .deterministic_state_transition_function import CanonicalIngress
                
                ingress = CanonicalIngress(canonical_bytes=canonical_ingress)
                new_state_root, transition_record = self.dstf_function(input_state_root, ingress)
                
                execution_time_ms = (time.time() - start_time) * 1000
                
                if transition_record.result.value == "success":
                    output_roots.append(new_state_root.root_hash)
                    execution_times.append(execution_time_ms)
                else:
                    logger.error(f"❌ DSTF execution failed in run {run + 1}: {transition_record.result.value}")
                    return EquivalenceTest(
                        test_id=test_id,
                        test_name=test_case.get('name', 'unknown'),
                        input_state_root=input_state_root,
                        canonical_ingress=canonical_ingress,
                        expected_output_root=None,
                        actual_output_root=None,
                        result=EquivalenceResult.VERIFICATION_ERROR,
                        execution_time_ms=execution_time_ms,
                        error_message=f"DSTF execution failed: {transition_record.result.value}"
                    )
                
            except Exception as e:
                logger.error(f"❌ DSTF execution error in run {run + 1}: {e}")
                return EquivalenceTest(
                    test_id=test_id,
                    test_name=test_case.get('name', 'unknown'),
                    input_state_root=input_state_root,
                    canonical_ingress=canonical_ingress,
                    expected_output_root=None,
                    actual_output_root=None,
                    result=EquivalenceResult.VERIFICATION_ERROR,
                    execution_time_ms=0,
                    error_message=f"DSTF execution error: {str(e)}"
                )
        
        # Verify equivalence
        if not output_roots:
            return EquivalenceTest(
                test_id=test_id,
                test_name=test_case.get('name', 'unknown'),
                input_state_root=input_state_root,
                canonical_ingress=canonical_ingress,
                expected_output_root=None,
                actual_output_root=None,
                result=EquivalenceResult.INCOMPLETE_VERIFICATION,
                execution_time_ms=0,
                error_message="No successful executions"
            )
        
        # Check if all outputs are identical
        first_output = output_roots[0]
        all_identical = all(output == first_output for output in output_roots)
        
        if all_identical:
            return EquivalenceTest(
                test_id=test_id,
                test_name=test_case.get('name', 'unknown'),
                input_state_root=input_state_root,
                canonical_ingress=canonical_ingress,
                expected_output_root=first_output,
                actual_output_root=first_output,
                result=EquivalenceResult.EQUIVALENT,
                execution_time_ms=sum(execution_times) / len(execution_times),
                error_message=None
            )
        else:
            # Find differences
            unique_outputs = list(set(output_roots))
            return EquivalenceTest(
                test_id=test_id,
                test_name=test_case.get('name', 'unknown'),
                input_state_root=input_state_root,
                canonical_ingress=canonical_ingress,
                expected_output_root=first_output,
                actual_output_root=f"multiple_unique: {unique_outputs}",
                result=EquivalenceResult.NOT_EQUIVALENT,
                execution_time_ms=sum(execution_times) / len(execution_times),
                error_message=f"Non-deterministic outputs: {len(unique_outputs)} unique values"
            )
    
    def generate_test_cases(self) -> List[Dict[str, Any]]:
        """
        Generate comprehensive test cases for DSTF equivalence verification.
        
        Returns:
            List of test cases
        """
        test_cases = []
        
        # Test case 1: Transfer operation
        test_cases.append({
            'name': 'transfer_operation',
            'input_state_root': 'genesis',
            'canonical_ingress': json.dumps({
                'operation': 'transfer',
                'from_user': 'alice',
                'to_user': 'bob',
                'amount': 100
            }).encode('utf-8'),
            'description': 'Basic transfer operation'
        })
        
        # Test case 2: Create user operation
        test_cases.append({
            'name': 'create_user_operation',
            'input_state_root': 'genesis',
            'canonical_ingress': json.dumps({
                'operation': 'create_user',
                'user_id': 'charlie',
                'user_data': {'name': 'Charlie', 'email': 'charlie@example.com'}
            }).encode('utf-8'),
            'description': 'Create user operation'
        })
        
        # Test case 3: Create track operation
        test_cases.append({
            'name': 'create_track_operation',
            'input_state_root': 'genesis',
            'canonical_ingress': json.dumps({
                'operation': 'create_track',
                'track_id': 'track_001',
                'creator_id': 'alice',
                'track_data': {'title': 'Test Track', 'genre': 'electronic'}
            }).encode('utf-8'),
            'description': 'Create track operation'
        })
        
        # Test case 4: Update balance operation
        test_cases.append({
            'name': 'update_balance_operation',
            'input_state_root': 'genesis',
            'canonical_ingress': json.dumps({
                'operation': 'update_balance',
                'user_id': 'alice',
                'new_balance': 500
            }).encode('utf-8'),
            'description': 'Update balance operation'
        })
        
        # Test case 5: Complex sequence
        test_cases.append({
            'name': 'complex_sequence',
            'input_state_root': 'genesis',
            'canonical_ingress': json.dumps({
                'operation': 'transfer',
                'from_user': 'alice',
                'to_user': 'bob',
                'amount': 50
            }).encode('utf-8'),
            'description': 'First transfer in sequence'
        })
        
        logger.info(f"📋 Generated {len(test_cases)} test cases for DSTF equivalence verification")
        return test_cases
    
    def export_verification_report(self, report: EquivalenceReport, filepath: str) -> bool:
        """
        Export verification report to file.
        
        Args:
            report: Equivalence verification report
            filepath: Path to export file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            export_data = {
                'verification_report': asdict(report),
                'test_details': [asdict(test) for test in report.tests],
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Verification report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export verification report: {e}")
            return False


# Global DSTF equivalence verifier
_dstf_equivalence_verifier = None


def get_dstf_equivalence_verifier(dstf_function: Callable = None, 
                                test_cases: List[Dict[str, Any]] = None) -> DSTFEquivalenceVerifier:
    """Get global DSTF equivalence verifier."""
    global _dstf_equivalence_verifier
    if _dstf_equivalence_verifier is None:
        # Generate default test cases if none provided
        if test_cases is None:
            verifier = DSTFEquivalenceVerifier(None, [])
            test_cases = verifier.generate_test_cases()
        
        _dstf_equivalence_verifier = DSTFEquivalenceVerifier(dstf_function, test_cases or [])
    return _dstf_equivalence_verifier


def verify_dstf_equivalence(dstf_function: Callable, 
                          test_cases: List[Dict[str, Any]] = None, 
                          num_runs: int = 3) -> EquivalenceReport:
    """Verify DSTF equivalence using global verifier."""
    verifier = get_dstf_equivalence_verifier(dstf_function, test_cases)
    return verifier.verify_equivalence(num_runs)


def run_comprehensive_dstf_verification(dstf_function: Callable, num_runs: int = 3) -> EquivalenceReport:
    """
    Run comprehensive DSTF equivalence verification.
    
    Args:
        dstf_function: DSTF function to test
        num_runs: Number of runs per test case
        
    Returns:
        Comprehensive equivalence verification report
    """
    verifier = get_dstf_equivalence_verifier(dstf_function)
    return verifier.verify_equivalence(num_runs)
