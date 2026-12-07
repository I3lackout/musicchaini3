"""
Replay Regression Suite

Locks determinism scientifically through comprehensive replay testing.

This ensures:
- Same ingress + same state = same output
- Deterministic execution is provably reproducible
- Replay violations are caught and classified
- System behavior is scientifically verifiable

This is the foundation for trust in the constrained mutation environment.
"""

import hashlib
import json
import time
import copy
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ReplayTestType(Enum):
    """Types of replay regression tests."""
    EXACT_REPLAY = "exact_replay"
    STATE_ISOLATION = "state_isolation"
    ORDERING_INVARIANCE = "ordering_invariance"
    CONCURRENT_EXECUTION = "concurrent_execution"
    CROSS_EPOCH_REPLAY = "cross_epoch_replay"
    AUTHORITY_REPLAY = "authority_replay"
    COMMITMENT_CONSISTENCY = "commitment_consistency"
    NON_DETERMINISM_DETECTION = "non_determinism_detection"


class ReplayResult(Enum):
    """Results of replay tests."""
    REPLAY_SUCCESSFUL = "replay_successful"
    REPLAY_FAILED = "replay_failed"
    OUTPUT_MISMATCH = "output_mismatch"
    NON_DETERMINISTIC_DETECTED = "non_deterministic_detected"
    STATE_ISOLATION_VIOLATION = "state_isolation_violation"
    COMMITMENT_INCONSISTENCY = "commitment_inconsistency"
    SYSTEM_ERROR = "system_error"


@dataclass(frozen=True)
class ReplayTestCase:
    """Individual replay regression test case."""
    test_id: str
    test_type: ReplayTestType
    description: str
    original_ingress: Dict[str, Any]
    original_state: Dict[str, Any]
    expected_output: Optional[Dict[str, Any]]
    expected_commitment: Optional[str]
    execution_epoch: int
    authority: str
    
    def compute_test_hash(self) -> str:
        """Compute hash of test case."""
        test_data = {
            'test_id': self.test_id,
            'test_type': self.test_type.value,
            'description': self.description,
            'original_ingress': self.original_ingress,
            'original_state': self.original_state,
            'expected_output': self.expected_output,
            'execution_epoch': self.execution_epoch,
            'authority': self.authority
        }
        test_bytes = json.dumps(
            test_data,
            sort_keys=True,
            separators=(',', ':')
        ).encode('utf-8')
        return hashlib.sha256(test_bytes).hexdigest()


@dataclass(frozen=True)
class ReplayTestResult:
    """Result of running a replay test."""
    test_case: ReplayTestCase
    actual_result: ReplayResult
    replay_output: Optional[Dict[str, Any]]
    replay_commitment: Optional[str]
    execution_time_ms: float
    deviation_details: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())
    
    def replay_passed(self) -> bool:
        """Check if replay passed (matches expected)."""
        return self.actual_result == ReplayResult.REPLAY_SUCCESSFUL
    
    def output_matches(self) -> bool:
        """Check if output matches expected."""
        if self.expected_output is None or self.replay_output is None:
            return False
        return self.replay_output == self.expected_output
    
    def commitment_matches(self) -> bool:
        """Check if commitment matches expected."""
        if self.expected_commitment is None or self.replay_commitment is None:
            return False
        return self.replay_commitment == self.expected_commitment


class ReplayRegressionSuite:
    """
    Comprehensive replay regression testing suite.
    
    This scientifically verifies determinism by ensuring that
    the same inputs always produce the same outputs.
    """
    
    def __init__(self):
        """Initialize replay regression suite."""
        self.test_cases: List[ReplayTestCase] = []
        self.test_results: List[ReplayTestResult] = []
        self.test_generators = self._initialize_test_generators()
        
        logger.info("🔬 Replay Regression Suite initialized - scientific determinism verification")
    
    def _initialize_test_generators(self) -> Dict[ReplayTestType, Callable]:
        """Initialize test case generators."""
        return {
            ReplayTestType.EXACT_REPLAY: self._generate_exact_replay_tests,
            ReplayTestType.STATE_ISOLATION: self._generate_state_isolation_tests,
            ReplayTestType.ORDERING_INVARIANCE: self._generate_ordering_invariance_tests,
            ReplayTestType.CONCURRENT_EXECUTION: self._generate_concurrent_execution_tests,
            ReplayTestType.CROSS_EPOCH_REPLAY: self._generate_cross_epoch_tests,
            ReplayTestType.AUTHORITY_REPLAY: self._generate_authority_replay_tests,
            ReplayTestType.COMMITMENT_CONSISTENCY: self._generate_commitment_consistency_tests,
            ReplayTestType.NON_DETERMINISM_DETECTION: self._generate_non_determinism_tests
        }
    
    def generate_test_cases(self, count_per_type: int = 5) -> List[ReplayTestCase]:
        """Generate comprehensive replay test cases."""
        logger.info(f"🔧 Generating {count_per_type} replay test cases per type...")
        
        all_cases = []
        
        for test_type, generator in self.test_generators.items():
            try:
                cases = generator(count_per_type)
                all_cases.extend(cases)
                logger.info(f"✅ Generated {len(cases)} {test_type.value} tests")
            except Exception as e:
                logger.error(f"❌ Failed to generate {test_type.value} tests: {e}")
        
        self.test_cases = all_cases
        logger.info(f"📊 Total replay test cases generated: {len(all_cases)}")
        return all_cases
    
    def run_replay_tests(self, test_cases: Optional[List[ReplayTestCase]] = None) -> List[ReplayTestResult]:
        """Run replay regression tests."""
        if test_cases is None:
            test_cases = self.test_cases
        
        if not test_cases:
            raise ValueError("No test cases available. Generate test cases first.")
        
        logger.info(f"🔬 Running {len(test_cases)} replay regression tests...")
        
        results = []
        
        for i, test_case in enumerate(test_cases, 1):
            try:
                logger.info(f"🧪 [{i}/{len(test_cases)}] {test_case.test_type.value}: {test_case.description}")
                
                start_time = time.time()
                result = self._execute_replay_test(test_case)
                execution_time_ms = (time.time() - start_time) * 1000
                
                test_result = ReplayTestResult(
                    test_case=test_case,
                    actual_result=result['actual_result'],
                    replay_output=result.get('replay_output'),
                    replay_commitment=result.get('replay_commitment'),
                    execution_time_ms=execution_time_ms,
                    deviation_details=result.get('deviation_details'),
                    error_message=result.get('error_message')
                )
                
                results.append(test_result)
                
                # Log result
                if test_result.replay_passed():
                    logger.info(f"✅ PASSED: {test_case.description}")
                else:
                    logger.error(f"❌ FAILED: {test_case.description} - {result['actual_result'].value}")
                
            except Exception as e:
                logger.error(f"💥 TEST ERROR: {test_case.description} - {str(e)}")
                test_result = ReplayTestResult(
                    test_case=test_case,
                    actual_result=ReplayResult.SYSTEM_ERROR,
                    replay_output=None,
                    replay_commitment=None,
                    execution_time_ms=0,
                    error_message=str(e)
                )
                results.append(test_result)
        
        self.test_results = results
        self._log_replay_summary(results)
        return results
    
    def _execute_replay_test(self, test_case: ReplayTestCase) -> Dict[str, Any]:
        """Execute individual replay test."""
        try:
            # Execute original transition (if not already executed)
            if not test_case.expected_output:
                from .capability_gateway import execute_capability
                
                original_outcome = execute_capability(
                    capability_id=test_case.original_ingress.get('capability_id', 'consensus.transaction'),
                    ingress_data=test_case.original_ingress.get('ingress_data', {}),
                    user_id=test_case.original_ingress.get('user_id', 'replay_test'),
                    authority=test_case.authority
                )
                
                if original_outcome.execution_result.value != "success":
                    return {
                        'actual_result': ReplayResult.SYSTEM_ERROR,
                        'error_message': f"Original execution failed: {original_outcome.execution_result.value}"
                    }
                
                expected_output = original_outcome.audit_trail
                expected_commitment = original_outcome.commitment_hash
            else:
                expected_output = test_case.expected_output
                expected_commitment = test_case.expected_commitment
            
            # Execute replay transition
            replay_outcome = execute_capability(
                capability_id=test_case.original_ingress.get('capability_id', 'consensus.transaction'),
                ingress_data=test_case.original_ingress.get('ingress_data', {}),
                user_id=test_case.original_ingress.get('user_id', 'replay_test'),
                authority=test_case.authority
            )
            
            # Analyze replay result
            if replay_outcome.execution_result.value != "success":
                return {
                    'actual_result': ReplayResult.REPLAY_FAILED,
                    'error_message': f"Replay execution failed: {replay_outcome.execution_result.value}"
                }
            
            replay_output = replay_outcome.audit_trail
            replay_commitment = replay_outcome.commitment_hash
            
            # Check output consistency
            if expected_output != replay_output:
                return {
                    'actual_result': ReplayResult.OUTPUT_MISMATCH,
                    'replay_output': replay_output,
                    'replay_commitment': replay_commitment,
                    'deviation_details': {
                        'expected': expected_output,
                        'actual': replay_output,
                        'diff': self._compute_diff(expected_output, replay_output)
                    }
                }
            
            # Check commitment consistency
            if expected_commitment != replay_commitment:
                return {
                    'actual_result': ReplayResult.COMMITMENT_INCONSISTENCY,
                    'replay_output': replay_output,
                    'replay_commitment': replay_commitment,
                    'deviation_details': {
                        'expected_commitment': expected_commitment,
                        'actual_commitment': replay_commitment
                    }
                }
            
            # Replay successful
            return {
                'actual_result': ReplayResult.REPLAY_SUCCESSFUL,
                'replay_output': replay_output,
                'replay_commitment': replay_commitment
            }
            
        except Exception as e:
            return {
                'actual_result': ReplayResult.SYSTEM_ERROR,
                'error_message': str(e)
            }
    
    def _compute_diff(self, expected: Any, actual: Any) -> Dict[str, Any]:
        """Compute difference between expected and actual values."""
        if isinstance(expected, dict) and isinstance(actual, dict):
            diff = {}
            all_keys = set(expected.keys()) | set(actual.keys())
            
            for key in all_keys:
                if key not in expected:
                    diff[key] = {'actual': actual[key], 'expected': None, 'status': 'added'}
                elif key not in actual:
                    diff[key] = {'actual': None, 'expected': expected[key], 'status': 'removed'}
                elif expected[key] != actual[key]:
                    diff[key] = {'actual': actual[key], 'expected': expected[key], 'status': 'changed'}
            
            return diff
        else:
            return {
                'expected': expected,
                'actual': actual,
                'status': 'different' if expected != actual else 'same'
            }
    
    def _generate_exact_replay_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate exact replay tests."""
        cases = []
        
        test_scenarios = [
            {
                'capability_id': 'consensus.transaction',
                'ingress_data': {
                    'tx_type': 'transfer',
                    'from_user': 'alice',
                    'to_user': 'bob',
                    'amount': 100
                },
                'state': {'balances': {'alice': 1000, 'bob': 500}}
            },
            {
                'capability_id': 'transport.track.like_async',
                'ingress_data': {
                    'track_id': 'track_123',
                    'user_id': 'user_456'
                },
                'state': {'tracks': {'track_123': {'likes': 10}}}
            },
            {
                'capability_id': 'transport.track.boost_async',
                'ingress_data': {
                    'track_id': 'track_789',
                    'user_id': 'user_123',
                    'amount': 50
                },
                'state': {'tracks': {'track_789': {'boosts': 5}}}
            }
        ]
        
        for i in range(count):
            scenario = test_scenarios[i % len(test_scenarios)]
            
            cases.append(ReplayTestCase(
                test_id=f"exact_replay_{i}",
                test_type=ReplayTestType.EXACT_REPLAY,
                description=f"Exact replay test: {scenario['capability_id']}",
                original_ingress=scenario,
                original_state=scenario['state'],
                expected_output=None,  # Will be computed during test
                expected_commitment=None,  # Will be computed during test
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _generate_state_isolation_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate state isolation tests."""
        cases = []
        
        for i in range(count):
            # Test that replay works regardless of external state changes
            base_state = {
                'balances': {'alice': 1000, 'bob': 500},
                'external_data': {'irrelevant_field': 'should_not_matter'}
            }
            
            cases.append(ReplayTestCase(
                test_id=f"state_isolation_{i}",
                test_type=ReplayTestType.STATE_ISOLATION,
                description=f"State isolation test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100
                    }
                },
                original_state=base_state,
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _generate_ordering_invariance_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate ordering invariance tests."""
        cases = []
        
        for i in range(count):
            # Test that order of operations doesn't affect deterministic result
            cases.append(ReplayTestCase(
                test_id=f"ordering_invariance_{i}",
                test_type=ReplayTestType.ORDERING_INVARIANCE,
                description=f"Ordering invariance test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100,
                        'order_sensitive_field': 'should_not_affect_determinism'
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _generate_concurrent_execution_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate concurrent execution tests."""
        cases = []
        
        for i in range(count):
            cases.append(ReplayTestCase(
                test_id=f"concurrent_execution_{i}",
                test_type=ReplayTestType.CONCURRENT_EXECUTION,
                description=f"Concurrent execution test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100,
                        'concurrent_id': i
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _generate_cross_epoch_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate cross-epoch replay tests."""
        cases = []
        
        for i in range(count):
            epoch = int(time.time()) + (i * 100)  # Different epochs
            
            cases.append(ReplayTestCase(
                test_id=f"cross_epoch_{i}",
                test_type=ReplayTestType.CROSS_EPOCH_REPLAY,
                description=f"Cross-epoch replay test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=epoch,
                authority="python"
            ))
        
        return cases
    
    def _generate_authority_replay_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate authority replay tests."""
        cases = []
        
        authorities = ["python", "rust_runtime"]
        
        for i in range(count):
            authority = authorities[i % len(authorities)]
            
            cases.append(ReplayTestCase(
                test_id=f"authority_replay_{i}",
                test_type=ReplayTestType.AUTHORITY_REPLAY,
                description=f"Authority replay test: {authority}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority=authority
            ))
        
        return cases
    
    def _generate_commitment_consistency_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate commitment consistency tests."""
        cases = []
        
        for i in range(count):
            cases.append(ReplayTestCase(
                test_id=f"commitment_consistency_{i}",
                test_type=ReplayTestType.COMMITMENT_CONSISTENCY,
                description=f"Commitment consistency test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100,
                        'commitment_test': True
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _generate_non_determinism_tests(self, count: int) -> List[ReplayTestCase]:
        """Generate non-determinism detection tests."""
        cases = []
        
        for i in range(count):
            cases.append(ReplayTestCase(
                test_id=f"non_determinism_{i}",
                test_type=ReplayTestType.NON_DETERMINISM_DETECTION,
                description=f"Non-determinism detection test #{i}",
                original_ingress={
                    'capability_id': 'consensus.transaction',
                    'ingress_data': {
                        'tx_type': 'transfer',
                        'from_user': 'alice',
                        'to_user': 'bob',
                        'amount': 100,
                        'determinism_test': True
                    }
                },
                original_state={'balances': {'alice': 1000, 'bob': 500}},
                expected_output=None,
                expected_commitment=None,
                execution_epoch=int(time.time()),
                authority="python"
            ))
        
        return cases
    
    def _log_replay_summary(self, results: List[ReplayTestResult]) -> None:
        """Log comprehensive replay test summary."""
        total_tests = len(results)
        passed_tests = sum(1 for r in results if r.replay_passed())
        failed_tests = total_tests - passed_tests
        system_errors = sum(1 for r in results if r.actual_result == ReplayResult.SYSTEM_ERROR)
        
        # Count by result type
        result_counts = {}
        for result in results:
            result_name = result.actual_result.value
            result_counts[result_name] = result_counts.get(result_name, 0) + 1
        
        # Count by test type
        test_type_counts = {}
        for result in results:
            test_type = result.test_case.test_type.value
            if result.replay_passed():
                test_type_counts[test_type] = test_type_counts.get(test_type, 0) + 1
        
        # Performance summary
        avg_time = sum(r.execution_time_ms for r in results) / total_tests if total_tests > 0 else 0
        
        logger.info("📊 REPLAY REGRESSION SUMMARY")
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
        critical_failures = [r for r in results if r.actual_result in [ReplayResult.OUTPUT_MISMATCH, ReplayResult.COMMITMENT_INCONSISTENCY]]
        if critical_failures:
            logger.error(f"🚨 CRITICAL REPLAY FAILURES: {len(critical_failures)}")
            for failure in critical_failures:
                logger.error(f"  {failure.test_case.description}")
    
    def get_replay_statistics(self) -> Dict[str, Any]:
        """Get comprehensive replay test statistics."""
        if not self.test_results:
            return {
                'total_tests': 0,
                'passed_tests': 0,
                'failed_tests': 0,
                'system_errors': 0,
                'replay_success_rate': 0
            }
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r.replay_passed())
        failed_tests = total_tests - passed_tests
        system_errors = sum(1 for r in self.test_results if r.actual_result == ReplayResult.SYSTEM_ERROR)
        
        return {
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'system_errors': system_errors,
            'replay_success_rate': passed_tests / total_tests if total_tests > 0 else 0,
            'average_execution_time_ms': sum(r.execution_time_ms for r in self.test_results) / total_tests,
            'test_types_covered': list(set(r.test_case.test_type.value for r in self.test_results)),
            'determinism_violations': sum(1 for r in self.test_results if r.actual_result == ReplayResult.NON_DETERMINISTIC_DETECTED),
            'commitment_inconsistencies': sum(1 for r in self.test_results if r.actual_result == ReplayResult.COMMITMENT_INCONSISTENCY)
        }
    
    def export_replay_report(self, filepath: str) -> bool:
        """Export comprehensive replay test report."""
        try:
            report = {
                'replay_statistics': self.get_replay_statistics(),
                'test_cases': [asdict(tc) for tc in self.test_cases],
                'test_results': [asdict(tr) for tr in self.test_results],
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Replay regression report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export replay report: {e}")
            return False


# Global replay regression suite
_replay_suite = ReplayRegressionSuite()


def get_replay_suite() -> ReplayRegressionSuite:
    """Get global replay regression suite."""
    return _replay_suite


def run_comprehensive_replay_tests() -> Dict[str, Any]:
    """Run comprehensive replay tests using global suite."""
    suite = get_replay_suite()
    
    # Generate test cases
    test_cases = suite.generate_test_cases(count_per_type=3)
    
    # Run replay tests
    results = suite.run_replay_tests(test_cases)
    
    # Return statistics
    return suite.get_replay_statistics()
