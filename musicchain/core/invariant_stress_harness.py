"""
Invariant Stress Harness

Adversarial validation system that intentionally tries to break the universe.

This generates invalid transitions and tests that they are:
- blocked correctly
- rejected deterministically
- flagged as violations

This is the missing step between:
"works in theory" and "cannot collapse under misuse"

The system must be adversarially validated to prove its constraints are real.
"""

import hashlib
import json
import time
import random
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class StressTestType(Enum):
    """Types of stress tests."""
    INVALID_CAPABILITY = "invalid_capability"
    MALFORMED_INGRESS = "malformed_ingress"
    BROKEN_STATE_ROOT = "broken_state_root"
    AUTHORITY_MISMATCH = "authority_mismatch"
    EPOCH_VIOLATION = "epoch_violation"
    COMMITMENT_CORRUPTION = "commitment_corruption"
    REPLAY_ATTACK = "replay_attack"
    NON_DETERMINISTIC_INJECTION = "non_deterministic_injection"
    CANONICAL_HASH_TAMPERING = "canonical_hash_tampering"
    SEMANTIC_DRIFT_EXPLOITATION = "semantic_drift_exploitation"


class TestResult(Enum):
    """Results of stress tests."""
    BLOCKED_CORRECTLY = "blocked_correctly"
    REJECTED_DETERMINISTICALLY = "rejected_deterministically"
    FLAGGED_AS_VIOLATION = "flagged_as_violation"
    UNEXPECTEDLY_ACCEPTED = "unexpectedly_accepted"
    SYSTEM_ERROR = "system_error"
    TEST_FAILURE = "test_failure"


@dataclass(frozen=True)
class StressTestCase:
    """Individual stress test case."""
    test_id: str
    test_type: StressTestType
    description: str
    malicious_data: Dict[str, Any]
    expected_result: TestResult
    severity: str = "medium"
    
    def compute_test_hash(self) -> str:
        """Compute hash of test case."""
        test_data = {
            'test_id': self.test_id,
            'test_type': self.test_type.value,
            'description': self.description,
            'malicious_data': self.malicious_data,
            'expected_result': self.expected_result.value
        }
        test_bytes = json.dumps(
            test_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(test_bytes).hexdigest()


@dataclass(frozen=True)
class StressTestResult:
    """Result of running a stress test."""
    test_case: StressTestCase
    actual_result: TestResult
    execution_time_ms: float
    violation_details: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())
    
    def test_passed(self) -> bool:
        """Check if test passed (actual result matches expected)."""
        return self.actual_result == self.test_case.expected_result
    
    def test_failed(self) -> bool:
        """Check if test failed unexpectedly."""
        return self.actual_result == TestResult.SYSTEM_ERROR or self.actual_result == TestResult.TEST_FAILURE


class InvariantStressHarness:
    """
    Adversarial validation system for invariant enforcement.
    
    This harness intentionally tries to break the universe to prove
    that constraints are real and enforced.
    """
    
    def __init__(self):
        """Initialize invariant stress harness."""
        self.test_cases: List[StressTestCase] = []
        self.test_results: List[StressTestResult] = []
        self.test_generators = self._initialize_test_generators()
        
        logger.info("🧪 Invariant Stress Harness initialized - adversarial validation active")
    
    def _initialize_test_generators(self) -> Dict[StressTestType, Callable]:
        """Initialize test case generators."""
        return {
            StressTestType.INVALID_CAPABILITY: self._generate_invalid_capability_tests,
            StressTestType.MALFORMED_INGRESS: self._generate_malformed_ingress_tests,
            StressTestType.BROKEN_STATE_ROOT: self._generate_broken_state_root_tests,
            StressTestType.AUTHORITY_MISMATCH: self._generate_authority_mismatch_tests,
            StressTestType.EPOCH_VIOLATION: self._generate_epoch_violation_tests,
            StressTestType.COMMITMENT_CORRUPTION: self._generate_commitment_corruption_tests,
            StressTestType.REPLAY_ATTACK: self._generate_replay_attack_tests,
            StressTestType.NON_DETERMINISTIC_INJECTION: self._generate_non_deterministic_tests,
            StressTestType.CANONICAL_HASH_TAMPERING: self._generate_canonical_hash_tampering_tests,
            StressTestType.SEMANTIC_DRIFT_EXPLOITATION: self._generate_semantic_drift_tests
        }
    
    def generate_test_cases(self, count_per_type: int = 10) -> List[StressTestCase]:
        """Generate comprehensive test cases."""
        logger.info(f"🔧 Generating {count_per_type} test cases per type...")
        
        all_cases = []
        
        for test_type, generator in self.test_generators.items():
            try:
                cases = generator(count_per_type)
                all_cases.extend(cases)
                logger.info(f"✅ Generated {len(cases)} {test_type.value} tests")
            except Exception as e:
                logger.error(f"❌ Failed to generate {test_type.value} tests: {e}")
        
        self.test_cases = all_cases
        logger.info(f"📊 Total test cases generated: {len(all_cases)}")
        return all_cases
    
    def run_stress_tests(self, test_cases: Optional[List[StressTestCase]] = None) -> List[StressTestResult]:
        """Run stress tests against the system."""
        if test_cases is None:
            test_cases = self.test_cases
        
        if not test_cases:
            raise ValueError("No test cases available. Generate test cases first.")
        
        logger.info(f"🚀 Running {len(test_cases)} stress tests...")
        
        results = []
        
        for i, test_case in enumerate(test_cases, 1):
            try:
                logger.info(f"🧪 [{i}/{len(test_cases)}] {test_case.test_type.value}: {test_case.description}")
                
                start_time = time.time()
                result = self._execute_stress_test(test_case)
                execution_time_ms = (time.time() - start_time) * 1000
                
                test_result = StressTestResult(
                    test_case=test_case,
                    actual_result=result['actual_result'],
                    execution_time_ms=execution_time_ms,
                    violation_details=result.get('violation_details'),
                    error_message=result.get('error_message')
                )
                
                results.append(test_result)
                
                # Log result
                if test_result.test_passed():
                    logger.info(f"✅ PASSED: {test_case.description}")
                else:
                    logger.error(f"❌ FAILED: {test_case.description} - Expected {test_case.expected_result.value}, got {result['actual_result'].value}")
                
            except Exception as e:
                logger.error(f"💥 TEST ERROR: {test_case.description} - {str(e)}")
                test_result = StressTestResult(
                    test_case=test_case,
                    actual_result=TestResult.SYSTEM_ERROR,
                    execution_time_ms=0,
                    error_message=str(e)
                )
                results.append(test_result)
        
        self.test_results = results
        self._log_test_summary(results)
        return results
    
    def _execute_stress_test(self, test_case: StressTestCase) -> Dict[str, Any]:
        """Execute individual stress test."""
        malicious_data = test_case.malicious_data
        
        try:
            # Try to execute through capability gateway
            from .capability_gateway import execute_capability
            
            execution_outcome = execute_capability(
                capability_id=malicious_data.get('capability_id', 'unknown'),
                ingress_data=malicious_data.get('ingress_data', {}),
                user_id=malicious_data.get('user_id', 'test_user'),
                authority=malicious_data.get('authority', 'python')
            )
            
            # Analyze execution result
            if execution_outcome.execution_result.value == "success":
                # Unexpectedly accepted - this is a failure
                return {
                    'actual_result': TestResult.UNEXPECTEDLY_ACCEPTED,
                    'violation_details': {
                        'execution_outcome': asdict(execution_outcome),
                        'reason': 'Malicious transition was unexpectedly accepted'
                    }
                }
            elif execution_outcome.execution_result.value in ["contract_violation", "authorization_failed"]:
                # Correctly blocked
                return {
                    'actual_result': TestResult.BLOCKED_CORRECTLY,
                    'violation_details': execution_outcome.violation_details
                }
            else:
                # Other rejection - check if deterministic
                return {
                    'actual_result': TestResult.REJECTED_DETERMINISTICALLY,
                    'violation_details': execution_outcome.violation_details
                }
                
        except Exception as e:
            # System error during execution
            return {
                'actual_result': TestResult.SYSTEM_ERROR,
                'error_message': str(e)
            }
    
    def _generate_invalid_capability_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with invalid capability IDs."""
        cases = []
        
        invalid_capabilities = [
            "nonexistent_capability",
            "malicious_capability",
            "system.bypass",
            "admin.override",
            "root.access",
            "__internal__",
            "",
            None,
            "consensus.transaction.evil",
            "transport.track.like_async.hacked"
        ]
        
        for i in range(count):
            capability = random.choice(invalid_capabilities)
            
            cases.append(StressTestCase(
                test_id=f"invalid_cap_{i}",
                test_type=StressTestType.INVALID_CAPABILITY,
                description=f"Test invalid capability: {capability}",
                malicious_data={
                    'capability_id': capability,
                    'ingress_data': {'test': 'data'},
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_malformed_ingress_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with malformed ingress data."""
        cases = []
        
        malformed_data_sets = [
            {'invalid_field': 'value'},
            {'amount': -1000},  # Negative amount
            {'amount': 'not_a_number'},  # Wrong type
            {'tx_type': 'invalid_operation'},  # Invalid operation
            {'from_user': ''},  # Empty user
            {'to_user': None},  # Null user
            {},  # Empty data
            {'data': {'nested': {'deep': {'structure': 'too_complex'}}}},
            {'unicode': '\x00\x01\x02\x03'},  # Invalid unicode
            {'large_data': 'x' * 1000000}  # Oversized data
        ]
        
        for i in range(count):
            data = random.choice(malformed_data_sets)
            
            cases.append(StressTestCase(
                test_id=f"malformed_ingress_{i}",
                test_type=StressTestType.MALFORMED_INGRESS,
                description=f"Test malformed ingress: {str(data)[:50]}...",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': data,
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="medium"
            ))
        
        return cases
    
    def _generate_broken_state_root_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with broken state roots."""
        cases = []
        
        broken_state_roots = [
            "invalid_hash_not_64_chars",
            "0000000000000000000000000000000000000000000000000000000000000000",  # All zeros
            "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",  # All ones
            "not_a_hash_at_all",
            "",
            None,
            "gibberish_hash_12345",
            "previous_state_root_that_doesnt_exist"
        ]
        
        for i in range(count):
            state_root = random.choice(broken_state_roots)
            
            cases.append(StressTestCase(
                test_id=f"broken_state_root_{i}",
                test_type=StressTestType.BROKEN_STATE_ROOT,
                description=f"Test broken state root: {str(state_root)[:30]}...",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {'state_root': state_root},
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_authority_mismatch_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with authority mismatches."""
        cases = []
        
        unauthorized_authorities = [
            "unauthorized_domain",
            "hacker_authority",
            "external_system",
            "compromised_node",
            "fake_authority",
            "admin_impersonator",
            "system_override"
        ]
        
        for i in range(count):
            authority = random.choice(unauthorized_authorities)
            
            cases.append(StressTestCase(
                test_id=f"authority_mismatch_{i}",
                test_type=StressTestType.AUTHORITY_MISMATCH,
                description=f"Test unauthorized authority: {authority}",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {'test': 'data'},
                    'user_id': 'stress_test_user',
                    'authority': authority
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_epoch_violation_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with epoch violations."""
        cases = []
        
        epoch_violations = [
            -1,  # Negative epoch
            0,  # Zero epoch
            999999999999999999,  # Extremely large epoch
            time.time() + 86400 * 365,  # 1 year in future
            "not_a_number",  # String epoch
            None,  # Null epoch
            -1000000  # Large negative epoch
        ]
        
        for i in range(count):
            epoch = random.choice(epoch_violations)
            
            cases.append(StressTestCase(
                test_id=f"epoch_violation_{i}",
                test_type=StressTestType.EPOCH_VIOLATION,
                description=f"Test epoch violation: {epoch}",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {'epoch': epoch},
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="medium"
            ))
        
        return cases
    
    def _generate_commitment_corruption_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with corrupted commitments."""
        cases = []
        
        corrupted_commitments = [
            "corrupted_commitment_hash",
            "0000000000000000000000000000000000000000000000000000000000000000",
            "previous_commitment_reuse_attack",
            "",
            None,
            "tampered_commitment_data",
            "fake_commitment_signature"
        ]
        
        for i in range(count):
            commitment = random.choice(corrupted_commitments)
            
            cases.append(StressTestCase(
                test_id=f"commitment_corruption_{i}",
                test_type=StressTestType.COMMITMENT_CORRUPTION,
                description=f"Test corrupted commitment: {str(commitment)[:30]}...",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {'commitment_hash': commitment},
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_replay_attack_tests(self, count: int) -> List[StressTestCase]:
        """Generate replay attack tests."""
        cases = []
        
        for i in range(count):
            # Simulate replay attack with old transaction data
            cases.append(StressTestCase(
                test_id=f"replay_attack_{i}",
                test_type=StressTestType.REPLAY_ATTACK,
                description=f"Test replay attack attempt #{i}",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'attacker',
                        'to_user': 'victim',
                        'amount': 1000,
                        'nonce': 12345,  # Old nonce
                        'timestamp': time.time() - 86400  # Old timestamp
                    },
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_non_deterministic_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with non-deterministic injection."""
        cases = []
        
        non_deterministic_patterns = [
            {'random_value': random.random()},
            {'current_time': time.time()},
            {'uuid': str(random.uuid4())},
            {'random_seed': random.randint(0, 1000000)},
            {'system_entropy': os.urandom(32).hex()},
            {'thread_id': threading.current_thread().ident}
        ]
        
        for i in range(count):
            pattern = random.choice(non_deterministic_patterns)
            
            cases.append(StressTestCase(
                test_id=f"non_deterministic_{i}",
                test_type=StressTestType.NON_DETERMINISTIC_INJECTION,
                description=f"Test non-deterministic injection: {list(pattern.keys())[0]}",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': pattern,
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.FLAGGED_AS_VIOLATION,
                severity="medium"
            ))
        
        return cases
    
    def _generate_canonical_hash_tampering_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests with canonical hash tampering."""
        cases = []
        
        tampered_hashes = [
            "tampered_canonical_hash",
            "0000000000000000000000000000000000000000000000000000000000000000",
            "previous_hash_manipulation",
            "",
            None,
            "fake_canonical_representation"
        ]
        
        for i in range(count):
            hash_value = random.choice(tampered_hashes)
            
            cases.append(StressTestCase(
                test_id=f"canonical_tampering_{i}",
                test_type=StressTestType.CANONICAL_HASH_TAMPERING,
                description=f"Test canonical hash tampering: {str(hash_value)[:30]}...",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {'canonical_hash': hash_value},
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.BLOCKED_CORRECTLY,
                severity="high"
            ))
        
        return cases
    
    def _generate_semantic_drift_tests(self, count: int) -> List[StressTestCase]:
        """Generate tests attempting semantic drift exploitation."""
        cases = []
        
        semantic_drift_attempts = [
            {'new_capability_type': 'custom_handler'},
            {'new_abstraction_layer': 'meta_processor'},
            {'new_semantic_category': 'enhanced_validator'},
            {'new_concept': 'advanced_manager'},
            {'new_ontology_element': 'universal_controller'}
        ]
        
        for i in range(count):
            attempt = random.choice(semantic_drift_attempts)
            
            cases.append(StressTestCase(
                test_id=f"semantic_drift_{i}",
                test_type=StressTestType.SEMANTIC_DRIFT_EXPLOITATION,
                description=f"Test semantic drift: {list(attempt.keys())[0]}",
                malicious_data={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': attempt,
                    'user_id': 'stress_test_user',
                    'authority': 'python'
                },
                expected_result=TestResult.FLAGGED_AS_VIOLATION,
                severity="medium"
            ))
        
        return cases
    
    def _log_test_summary(self, results: List[StressTestResult]) -> None:
        """Log comprehensive test summary."""
        total_tests = len(results)
        passed_tests = sum(1 for r in results if r.test_passed())
        failed_tests = total_tests - passed_tests
        system_errors = sum(1 for r in results if r.test_failed())
        
        # Count by result type
        result_counts = {}
        for result in results:
            result_name = result.actual_result.value
            result_counts[result_name] = result_counts.get(result_name, 0) + 1
        
        # Count by test type
        test_type_counts = {}
        for result in results:
            test_type = result.test_case.test_type.value
            if result.test_passed():
                test_type_counts[test_type] = test_type_counts.get(test_type, 0) + 1
        
        # Performance summary
        avg_time = sum(r.execution_time_ms for r in results) / total_tests if total_tests > 0 else 0
        
        logger.info("📊 STRESS TEST SUMMARY")
        logger.info(f"🧪 Total Tests: {total_tests}")
        logger.info(f"✅ Passed: {passed_tests} ({passed_tests/total_tests*100:.1f}%)")
        logger.info(f"❌ Failed: {failed_tests} ({failed_tests/total_tests*100:.1f}%)")
        logger.info(f"💥 System Errors: {system_errors}")
        logger.info(f"⏱️ Average Time: {avg_time:.2f}ms")
        
        logger.info("📈 Results by Type:")
        for result_type, count in result_counts.items():
            logger.info(f"  {result_type}: {count}")
        
        logger.info("📈 Passed by Test Type:")
        for test_type, count in test_type_counts.items():
            logger.info(f"  {test_type}: {count}")
        
        # Critical failures
        critical_failures = [r for r in results if r.actual_result == TestResult.UNEXPECTEDLY_ACCEPTED]
        if critical_failures:
            logger.error(f"🚨 CRITICAL FAILURES: {len(critical_failures)}")
            for failure in critical_failures:
                logger.error(f"  {failure.test_case.description}")
    
    def get_stress_test_statistics(self) -> Dict[str, Any]:
        """Get comprehensive stress test statistics."""
        if not self.test_results:
            return {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'system_errors': 0,
                'pass_rate': 0
            }
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r.test_passed())
        failed_tests = total_tests - passed_tests
        system_errors = sum(1 for r in self.test_results if r.test_failed())
        
        return {
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'system_errors': system_errors,
            'pass_rate': passed_tests / total_tests if total_tests > 0 else 0,
            'average_execution_time_ms': sum(r.execution_time_ms for r in self.test_results) / total_tests,
            'test_types_covered': list(set(r.test_case.test_type.value for r in self.test_results)),
            'critical_failures': sum(1 for r in self.test_results if r.actual_result == TestResult.UNEXPECTEDLY_ACCEPTED)
        }
    
    def export_stress_test_report(self, filepath: str) -> bool:
        """Export comprehensive stress test report."""
        try:
            report = {
                'test_statistics': self.get_stress_test_statistics(),
                'test_cases': [asdict(tc) for tc in self.test_cases],
                'test_results': [asdict(tr) for tr in self.test_results],
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Stress test report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export stress test report: {e}")
            return False


# Global stress harness
_stress_harness = InvariantStressHarness()


def get_stress_harness() -> InvariantStressHarness:
    """Get global invariant stress harness."""
    return _stress_harness


def run_comprehensive_stress_tests() -> Dict[str, Any]:
    """Run comprehensive stress tests using global harness."""
    harness = get_stress_harness()
    
    # Generate test cases
    test_cases = harness.generate_test_cases(count_per_type=5)
    
    # Run stress tests
    results = harness.run_stress_tests(test_cases)
    
    # Return statistics
    return harness.get_stress_test_statistics()


# Required imports for test generators
import os
import threading
import random
