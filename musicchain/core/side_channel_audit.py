"""
Side-Channel Elimination Audit

Scans for direct DB writes and hidden mutation paths that could bypass the single mutation surface.

This identifies:
- Direct database writes outside journal
- State updates in helper functions
- Implicit ORM commits
- Cached state mutations
- Flask route side effects bypassing gateway

This is critical for ensuring 100% enforcement coverage.
"""

import ast
import os
import re
import time
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ViolationType(Enum):
    """Types of side-channel violations."""
    DIRECT_DB_WRITE = "direct_db_write"
    ORM_BYPASS = "orm_bypass"
    STATE_MUTATION = "state_mutation"
    CACHE_MUTATION = "cache_mutation"
    FLASK_SIDE_EFFECT = "flask_side_effect"
    IMPORT_BYPASS = "import_bypass"
    FUNCTION_BYPASS = "function_bypass"


class ViolationSeverity(Enum):
    """Severity levels for violations."""
    CRITICAL = "critical"    # Can bypass all invariants
    HIGH = "high"           # Can bypass some invariants
    MEDIUM = "medium"       # Potential bypass
    LOW = "low"            # Minor concern


@dataclass(frozen=True)
class SideChannelViolation:
    """Record of side-channel violation."""
    violation_type: ViolationType
    severity: ViolationSeverity
    file_path: str
    line_number: int
    code_snippet: str
    description: str
    function_name: Optional[str]
    module_name: Optional[str]
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            object.__setattr__(self, 'timestamp', time.time())


@dataclass(frozen=True)
class AuditReport:
    """Comprehensive side-channel audit report."""
    audit_id: str
    start_time: float
    end_time: float
    total_duration_ms: float
    files_scanned: int
    violations_found: List[SideChannelViolation]
    critical_violations: int
    high_violations: int
    medium_violations: int
    low_violations: int
    coverage_score: float
    
    def is_system_secure(self) -> bool:
        """Check if system is secure (no critical violations)."""
        return self.critical_violations == 0
    
    def get_security_score(self) -> float:
        """Get overall security score (0-100)."""
        if self.critical_violations > 0:
            return 0.0
        if self.high_violations > 0:
            return 50.0 - (self.high_violations * 5)
        if self.medium_violations > 0:
            return 80.0 - (self.medium_violations * 2)
        return 100.0 - self.low_violations


class SideChannelAuditor:
    """
    Auditor for side-channel violations that could bypass the single mutation surface.
    
    This scans the entire codebase for patterns that could allow
    unauthorized state mutations.
    """
    
    def __init__(self):
        """Initialize side-channel auditor."""
        self.violations: List[SideChannelViolation] = []
        
        # Define dangerous patterns
        self.db_write_patterns = [
            r'\.execute\(',           # Direct SQL execution
            r'\.commit\(',           # Direct commit
            r'\.save\(',            # Model save
            r'\.add\(',             # Session add
            r'\.delete\(',          # Direct delete
            r'\.update\(',          # Direct update
            r'\.insert\(',          # Direct insert
            r'INSERT\s+INTO',       # SQL INSERT
            r'UPDATE\s+SET',        # SQL UPDATE
            r'DELETE\s+FROM',       # SQL DELETE
        ]
        
        self.orm_bypass_patterns = [
            r'session\.commit\(',   # ORM session commit
            r'session\.flush\(',    # ORM session flush
            r'session\.add_all\(',  # ORM bulk add
            r'session\.delete\(',   # ORM delete
            r'\.query\(',           # Direct query
        ]
        
        self.state_mutation_patterns = [
            r'state\[',             # State dictionary mutation
            r'state\.',             # State attribute mutation
            r'globals\(',           # Global variable access
            r'__dict__',            # Direct dict modification
            r'setattr\(',           # Dynamic attribute setting
        ]
        
        self.cache_mutation_patterns = [
            r'cache\[',             # Cache mutation
            r'redis\.set\(',       # Redis direct write
            r'memcache\.set\(',     # Memcache direct write
            r'session\[',           # Session mutation
        ]
        
        self.flask_side_effect_patterns = [
            r'redirect\(',          # Flask redirect
            r'abort\(',             # Flask abort
            r'flash\(',             # Flask flash message
            r'session\[',           # Flask session mutation
            r'g\.',                 # Flask global context mutation
        ]
        
        logger.info("🔍 Side Channel Auditor initialized")
    
    def audit_codebase(self, root_path: str = "/home/i3lackout/Documents/musicchaini3_backup_extracted") -> AuditReport:
        """
        Audit entire codebase for side-channel violations.
        
        Args:
            root_path: Root path of codebase to audit
            
        Returns:
            Comprehensive audit report
        """
        logger.info(f"🔍 Starting side-channel audit of: {root_path}")
        start_time = time.time()
        
        self.violations.clear()
        files_scanned = 0
        
        # Scan all Python files
        for root, dirs, files in os.walk(root_path):
            # Skip certain directories
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['__pycache__', 'node_modules', 'venv']]
            
            for file in files:
                if file.endswith('.py'):
                    file_path = os.path.join(root, file)
                    try:
                        self._audit_file(file_path)
                        files_scanned += 1
                    except Exception as e:
                        logger.error(f"❌ Failed to audit file {file_path}: {e}")
        
        end_time = time.time()
        duration_ms = (end_time - start_time) * 1000
        
        # Categorize violations by severity
        critical_violations = len([v for v in self.violations if v.severity == ViolationSeverity.CRITICAL])
        high_violations = len([v for v in self.violations if v.severity == ViolationSeverity.HIGH])
        medium_violations = len([v for v in self.violations if v.severity == ViolationSeverity.MEDIUM])
        low_violations = len([v for v in self.violations if v.severity == ViolationSeverity.LOW])
        
        # Calculate coverage score
        total_possible_violations = files_scanned * 10  # Estimated
        coverage_score = max(0, 100 - (len(self.violations) / max(1, total_possible_violations)) * 100)
        
        report = AuditReport(
            audit_id=f"audit_{int(start_time)}",
            start_time=start_time,
            end_time=end_time,
            total_duration_ms=duration_ms,
            files_scanned=files_scanned,
            violations_found=self.violations.copy(),
            critical_violations=critical_violations,
            high_violations=high_violations,
            medium_violations=medium_violations,
            low_violations=low_violations,
            coverage_score=coverage_score
        )
        
        logger.info(f"✅ Audit completed: {files_scanned} files scanned, {len(self.violations)} violations found")
        logger.info(f"🚨 Critical: {critical_violations}, High: {high_violations}, Medium: {medium_violations}, Low: {low_violations}")
        
        return report
    
    def _audit_file(self, file_path: str) -> None:
        """Audit individual file for violations."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')
            
            # Parse AST for deeper analysis
            try:
                tree = ast.parse(content)
                self._analyze_ast(tree, file_path, lines)
            except SyntaxError:
                logger.warning(f"⚠️ Could not parse AST for {file_path}")
            
            # Check text patterns
            self._check_text_patterns(content, file_path, lines)
            
        except Exception as e:
            logger.error(f"❌ Error auditing file {file_path}: {e}")
    
    def _analyze_ast(self, tree: ast.AST, file_path: str, lines: List[str]) -> None:
        """Analyze AST for deeper violations."""
        class ViolationVisitor(ast.NodeVisitor):
            def __init__(self, auditor, file_path, lines):
                self.auditor = auditor
                self.file_path = file_path
                self.lines = lines
            
            def visit_Call(self, node):
                # Check function calls
                if isinstance(node.func, ast.Attribute):
                    attr_name = node.func.attr
                    
                    # Check for dangerous method calls
                    if attr_name in ['execute', 'commit', 'save', 'add', 'delete', 'update', 'insert']:
                        self.auditor._record_violation(
                            ViolationType.DIRECT_DB_WRITE,
                            ViolationSeverity.HIGH,
                            self.file_path,
                            node.lineno,
                            self._get_code_snippet(node.lineno),
                            f"Dangerous method call: {attr_name}",
                            self._get_function_name(node)
                        )
                
                self.generic_visit(node)
            
            def visit_Assign(self, node):
                # Check assignments that might bypass mutation surface
                if isinstance(node.targets[0], ast.Subscript):
                    # Dictionary or list assignment
                    if isinstance(node.targets[0].value, ast.Name):
                        var_name = node.targets[0].value.id
                        if var_name in ['state', 'cache', 'session', 'globals']:
                            self.auditor._record_violation(
                                ViolationType.STATE_MUTATION,
                                ViolationSeverity.MEDIUM,
                                self.file_path,
                                node.lineno,
                                self._get_code_snippet(node.lineno),
                                f"Direct mutation of {var_name}",
                                self._get_function_name(node)
                            )
                
                self.generic_visit(node)
            
            def _get_code_snippet(self, line_num):
                if 0 <= line_num - 1 < len(self.lines):
                    return self.lines[line_num - 1].strip()
                return ""
            
            def _get_function_name(self, node):
                # Try to find containing function
                current = node
                while hasattr(current, 'parent'):
                    current = getattr(current, 'parent')
                    if isinstance(current, ast.FunctionDef):
                        return current.name
                return None
        
        # Set parent references for AST traversal
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                child.parent = node
        
        visitor = ViolationVisitor(self, file_path, lines)
        visitor.visit(tree)
    
    def _check_text_patterns(self, content: str, file_path: str, lines: List[str]) -> None:
        """Check text patterns for violations."""
        # Check DB write patterns
        for pattern in self.db_write_patterns:
            self._check_pattern(content, pattern, file_path, lines, ViolationType.DIRECT_DB_WRITE, ViolationSeverity.HIGH)
        
        # Check ORM bypass patterns
        for pattern in self.orm_bypass_patterns:
            self._check_pattern(content, pattern, file_path, lines, ViolationType.ORM_BYPASS, ViolationSeverity.HIGH)
        
        # Check state mutation patterns
        for pattern in self.state_mutation_patterns:
            self._check_pattern(content, pattern, file_path, lines, ViolationType.STATE_MUTATION, ViolationSeverity.MEDIUM)
        
        # Check cache mutation patterns
        for pattern in self.cache_mutation_patterns:
            self._check_pattern(content, pattern, file_path, lines, ViolationType.CACHE_MUTATION, ViolationSeverity.MEDIUM)
        
        # Check Flask side effect patterns
        for pattern in self.flask_side_effect_patterns:
            self._check_pattern(content, pattern, file_path, lines, ViolationType.FLASK_SIDE_EFFECT, ViolationSeverity.LOW)
    
    def _check_pattern(self, content: str, pattern: str, file_path: str, lines: List[str], 
                      violation_type: ViolationType, severity: ViolationSeverity) -> None:
        """Check specific pattern in content."""
        matches = re.finditer(pattern, content, re.IGNORECASE)
        
        for match in matches:
            # Find line number
            line_start = content[:match.start()].count('\n')
            line_num = line_start + 1
            
            # Get code snippet
            if 0 <= line_num - 1 < len(lines):
                code_snippet = lines[line_num - 1].strip()
            else:
                code_snippet = match.group(0)
            
            self._record_violation(
                violation_type,
                severity,
                file_path,
                line_num,
                code_snippet,
                f"Pattern detected: {pattern}",
                None
            )
    
    def _record_violation(self, violation_type: ViolationType, severity: ViolationSeverity,
                         file_path: str, line_number: int, code_snippet: str, description: str,
                         function_name: Optional[str]) -> None:
        """Record a violation."""
        violation = SideChannelViolation(
            violation_type=violation_type,
            severity=severity,
            file_path=file_path,
            line_number=line_number,
            code_snippet=code_snippet,
            description=description,
            function_name=function_name,
            module_name=os.path.basename(file_path)
        )
        
        self.violations.append(violation)
        
        # Log violation
        log_level = logger.error if severity == ViolationSeverity.CRITICAL else logger.warning
        log_level(f"🚨 {severity.value.upper()} {violation_type.value}: {file_path}:{line_number} - {description}")
    
    def get_violations_by_type(self, violation_type: ViolationType) -> List[SideChannelViolation]:
        """Get violations by type."""
        return [v for v in self.violations if v.violation_type == violation_type]
    
    def get_violations_by_severity(self, severity: ViolationSeverity) -> List[SideChannelViolation]:
        """Get violations by severity."""
        return [v for v in self.violations if v.severity == severity]
    
    def get_violations_by_file(self, file_path: str) -> List[SideChannelViolation]:
        """Get violations by file."""
        return [v for v in self.violations if v.file_path == file_path]
    
    def export_audit_report(self, report: AuditReport, filepath: str) -> bool:
        """Export audit report to file."""
        try:
            export_data = {
                'audit_report': asdict(report),
                'violations': [asdict(v) for v in report.violations_found],
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            import json
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Audit report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export audit report: {e}")
            return False


# Global auditor
_auditor = SideChannelAuditor()


def get_auditor() -> SideChannelAuditor:
    """Get global side-channel auditor."""
    return _auditor


def audit_codebase(root_path: str = "/home/i3lackout/Documents/musicchaini3_backup_extracted") -> AuditReport:
    """Audit codebase using global auditor."""
    auditor = get_auditor()
    return auditor.audit_codebase(root_path)


def get_violation_summary() -> Dict[str, Any]:
    """Get summary of current violations."""
    auditor = get_auditor()
    
    if not auditor.violations:
        return {
            'total_violations': 0,
            'critical_violations': 0,
            'high_violations': 0,
            'medium_violations': 0,
            'low_violations': 0,
            'security_score': 100.0
        }
    
    critical_violations = len(auditor.get_violations_by_severity(ViolationSeverity.CRITICAL))
    high_violations = len(auditor.get_violations_by_severity(ViolationSeverity.HIGH))
    medium_violations = len(auditor.get_violations_by_severity(ViolationSeverity.MEDIUM))
    low_violations = len(auditor.get_violations_by_severity(ViolationSeverity.LOW))
    
    security_score = 100.0
    if critical_violations > 0:
        security_score = 0.0
    elif high_violations > 0:
        security_score = max(0.0, 50.0 - (high_violations * 5))
    elif medium_violations > 0:
        security_score = max(0.0, 80.0 - (medium_violations * 2))
    else:
        security_score = max(0.0, 100.0 - low_violations)
    
    return {
        'total_violations': len(auditor.violations),
        'critical_violations': critical_violations,
        'high_violations': high_violations,
        'medium_violations': medium_violations,
        'low_violations': low_violations,
        'security_score': security_score
    }
