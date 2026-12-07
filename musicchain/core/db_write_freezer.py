"""
Database Write Freezer

Freeze all in-process DB writes - hard rule enforcement.

This completes out-of-process sovereignty by making all in-process
database writes physically impossible.

All database operations must go through external mutation service.
Flask becomes read-only for data operations.
"""

import sqlite3
import sys
import types
import functools
import logging
from typing import Dict, Any, List, Optional, Callable
from enum import Enum

logger = logging.getLogger(__name__)


class FreezeLevel(Enum):
    """Levels of database write freezing."""
    SOFT = "soft"          # Log violations but allow
    HARD = "hard"          # Block all violations
    CRITICAL = "critical"    # Block and escalate violations


class WriteOperation(Enum):
    """Types of database write operations."""
    CONNECT = "connect"
    EXECUTE = "execute"
    COMMIT = "commit"
    ROLLBACK = "rollback"
    CURSOR = "cursor"
    EXECUTEMANY = "executemany"
    EXECUTESCRIPT = "executescript"


@dataclass(frozen=True)
class WriteViolation:
    """Record of database write violation."""
    operation_type: WriteOperation
    function_name: str
    module_name: str
    line_number: int
    arguments: Dict[str, Any]
    timestamp: float
    stack_trace: Optional[List[str]] = None


class DatabaseWriteFreezer:
    """
    Database Write Freezer - hard rule enforcement.
    
    This makes all in-process DB writes physically impossible
    by intercepting at the SQLite driver level.
    """
    
    def __init__(self, freeze_level: FreezeLevel = FreezeLevel.HARD):
        """
        Initialize database write freezer.
        
        Args:
            freeze_level: Level of freezing to apply
        """
        self.freeze_level = freeze_level
        self.violations: List[WriteViolation] = []
        self.frozen_connections: Set[str] = set()
        
        # Start freezing
        self._start_freezing()
        
        logger.info(f"🧊 Database Write Freezer initialized - level: {freeze_level.value}")
    
    def _start_freezing(self) -> None:
        """Start intercepting database writes."""
        try:
            self._freeze_sqlite3()
            self._freeze_sqlalchemy()
            self._freeze_psycopg2()
            self._freeze_mysql_connector()
            
            logger.info("✅ Database write freezing started")
            
        except Exception as e:
            logger.error(f"❌ Failed to start database write freezing: {e}")
    
    def _freeze_sqlite3(self) -> None:
        """Freeze SQLite3 operations."""
        try:
            # Intercept sqlite3.connect
            original_connect = sqlite3.connect
            
            @functools.wraps(original_connect)
            def frozen_connect(*args, **kwargs):
                connection_id = f"conn_{id(args)}_{time.time()}"
                
                # Log connection attempt
                violation = WriteViolation(
                    operation_type=WriteOperation.CONNECT,
                    function_name="connect",
                    module_name="sqlite3",
                    line_number=self._get_line_number(),
                    arguments={"args": args, "kwargs": kwargs},
                    timestamp=time.time(),
                    stack_trace=self._get_stack_trace()
                )
                
                self.violations.append(violation)
                self.frozen_connections.add(connection_id)
                
                if self.freeze_level == FreezeLevel.HARD:
                    raise PermissionError("Database connections not allowed - use external mutation service")
                elif self.freeze_level == FreezeLevel.CRITICAL:
                    raise SecurityError("CRITICAL: Database connection blocked - use external mutation service")
                elif self.freeze_level == FreezeLevel.SOFT:
                    logger.warning("⚠️ Database connection detected (soft freeze mode)")
                
                return original_connect(*args, **kwargs)
            
            sqlite3.connect = frozen_connect
            
            # Intercept connection methods
            self._freeze_connection_methods()
            
            logger.info("✅ SQLite3 operations frozen")
            
        except Exception as e:
            logger.error(f"❌ Failed to freeze SQLite3: {e}")
    
    def _freeze_connection_methods(self) -> None:
        """Freeze SQLite connection methods."""
        try:
            # Override connection methods after connection is made
            original_execute = sqlite3.Connection.execute
            original_commit = sqlite3.Connection.commit
            original_cursor = sqlite3.Connection.cursor
            original_executemany = sqlite3.Connection.executemany
            original_executescript = sqlite3.Connection.executescript
            
            @functools.wraps(original_execute)
            def frozen_execute(self, *args, **kwargs):
                violation = WriteViolation(
                    operation_type=WriteOperation.EXECUTE,
                    function_name="execute",
                    module_name="sqlite3.Connection",
                    line_number=self._get_line_number(),
                    arguments={"args": args, "kwargs": kwargs},
                    timestamp=time.time(),
                    stack_trace=self._get_stack_trace()
                )
                
                self.violations.append(violation)
                
                if self.freeze_level == FreezeLevel.HARD:
                    raise PermissionError("Database execute not allowed - use external mutation service")
                elif self.freeze_level == FreezeLevel.CRITICAL:
                    raise SecurityError("CRITICAL: Database execute blocked - use external mutation service")
                
                return original_execute(self, *args, **kwargs)
            
            @functools.wraps(original_commit)
            def frozen_commit(self, *args, **kwargs):
                violation = WriteViolation(
                    operation_type=WriteOperation.COMMIT,
                    function_name="commit",
                    module_name="sqlite3.Connection",
                    line_number=self._get_line_number(),
                    arguments={"args": args, "kwargs": kwargs},
                    timestamp=time.time(),
                    stack_trace=self._get_stack_trace()
                )
                
                self.violations.append(violation)
                
                if self.freeze_level == FreezeLevel.HARD:
                    raise PermissionError("Database commit not allowed - use external mutation service")
                elif self.freeze_level == FreezeLevel.CRITICAL:
                    raise SecurityError("CRITICAL: Database commit blocked - use external mutation service")
                
                return original_commit(self, *args, **kwargs)
            
            @functools.wraps(original_cursor)
            def frozen_cursor(self, *args, **kwargs):
                violation = WriteViolation(
                    operation_type=WriteOperation.CURSOR,
                    function_name="cursor",
                    module_name="sqlite3.Connection",
                    line_number=self._get_line_number(),
                    arguments={"args": args, "kwargs": kwargs},
                    timestamp=time.time(),
                    stack_trace=self._get_stack_trace()
                )
                
                self.violations.append(violation)
                
                if self.freeze_level == FreezeLevel.HARD:
                    raise PermissionError("Database cursor not allowed - use external mutation service")
                elif self.freeze_level == FreezeLevel.CRITICAL:
                    raise SecurityError("CRITICAL: Database cursor blocked - use external mutation service")
                
                return original_cursor(self, *args, **kwargs)
            
            # Apply monkey patches
            sqlite3.Connection.execute = frozen_execute
            sqlite3.Connection.commit = frozen_commit
            sqlite3.Connection.cursor = frozen_cursor
            sqlite3.Connection.executemany = frozen_executemany
            sqlite3.Connection.executescript = frozen_executescript
            
            logger.info("✅ SQLite connection methods frozen")
            
        except Exception as e:
            logger.error(f"❌ Failed to freeze SQLite connection methods: {e}")
    
    def _freeze_sqlalchemy(self) -> None:
        """Freeze SQLAlchemy operations."""
        try:
            # Try to import SQLAlchemy
            import sqlalchemy
            
            # Intercept engine creation
            if hasattr(sqlalchemy, 'create_engine'):
                original_create_engine = sqlalchemy.create_engine
                
                @functools.wraps(original_create_engine)
                def frozen_create_engine(*args, **kwargs):
                    violation = WriteViolation(
                        operation_type=WriteOperation.CONNECT,
                        function_name="create_engine",
                        module_name="sqlalchemy",
                        line_number=self._get_line_number(),
                        arguments={"args": args, "kwargs": kwargs},
                        timestamp=time.time(),
                        stack_trace=self._get_stack_trace()
                    )
                    
                    self.violations.append(violation)
                    
                    if self.freeze_level == FreezeLevel.HARD:
                        raise PermissionError("SQLAlchemy engine creation not allowed - use external mutation service")
                    elif self.freeze_level == FreezeLevel.CRITICAL:
                        raise SecurityError("CRITICAL: SQLAlchemy engine creation blocked - use external mutation service")
                    
                    return original_create_engine(*args, **kwargs)
                
                sqlalchemy.create_engine = frozen_create_engine
            
            logger.info("✅ SQLAlchemy operations frozen")
            
        except ImportError:
            logger.warning("⚠️ SQLAlchemy not available - skipping SQLAlchemy freezing")
        except Exception as e:
            logger.error(f"❌ Failed to freeze SQLAlchemy: {e}")
    
    def _freeze_psycopg2(self) -> None:
        """Freeze psycopg2 operations."""
        try:
            import psycopg2
            
            # Intercept psycopg2.connect
            if hasattr(psycopg2, 'connect'):
                original_connect = psycopg2.connect
                
                @functools.wraps(original_connect)
                def frozen_connect(*args, **kwargs):
                    violation = WriteViolation(
                        operation_type=WriteOperation.CONNECT,
                        function_name="connect",
                        module_name="psycopg2",
                        line_number=self._get_line_number(),
                        arguments={"args": args, "kwargs": kwargs},
                        timestamp=time.time(),
                        stack_trace=self._get_stack_trace()
                    )
                    
                    self.violations.append(violation)
                    
                    if self.freeze_level == FreezeLevel.HARD:
                        raise PermissionError("PostgreSQL connections not allowed - use external mutation service")
                    elif self.freeze_level == FreezeLevel.CRITICAL:
                        raise SecurityError("CRITICAL: PostgreSQL connection blocked - use external mutation service")
                    
                    return original_connect(*args, **kwargs)
                
                psycopg2.connect = frozen_connect
            
            logger.info("✅ psycopg2 operations frozen")
            
        except ImportError:
            logger.warning("⚠️ psycopg2 not available - skipping psycopg2 freezing")
        except Exception as e:
            logger.error(f"❌ Failed to freeze psycopg2: {e}")
    
    def _freeze_mysql_connector(self) -> None:
        """Freeze MySQL connector operations."""
        try:
            import mysql.connector
            
            # Intercept mysql.connector.connect
            if hasattr(mysql.connector, 'connect'):
                original_connect = mysql.connector.connect
                
                @functools.wraps(original_connect)
                def frozen_connect(*args, **kwargs):
                    violation = WriteViolation(
                        operation_type=WriteOperation.CONNECT,
                        function_name="connect",
                        module_name="mysql.connector",
                        line_number=self._get_line_number(),
                        arguments={"args": args, "kwargs": kwargs},
                        timestamp=time.time(),
                        stack_trace=self._get_stack_trace()
                    )
                    
                    self.violations.append(violation)
                    
                    if self.freeze_level == FreezeLevel.HARD:
                        raise PermissionError("MySQL connections not allowed - use external mutation service")
                    elif self.freeze_level == FreezeLevel.CRITICAL:
                        raise SecurityError("CRITICAL: MySQL connection blocked - use external mutation service")
                    
                    return original_connect(*args, **kwargs)
                
                mysql.connector.connect = frozen_connect
            
            logger.info("✅ MySQL connector operations frozen")
            
        except ImportError:
            logger.warning("⚠️ MySQL connector not available - skipping MySQL freezing")
        except Exception as e:
            logger.error(f"❌ Failed to freeze MySQL connector: {e}")
    
    def _get_line_number(self) -> int:
        """Get current line number."""
        try:
            import inspect
            frame = inspect.currentframe()
            while frame:
                if frame.f_code.co_filename != __file__:
                    return frame.f_lineno
                frame = frame.f_back
            return 0
        except:
            return 0
    
    def _get_stack_trace(self) -> List[str]:
        """Get current stack trace."""
        try:
            import inspect
            stack = []
            frame = inspect.currentframe()
            while frame:
                stack.append(f"{frame.f_code.co_filename}:{frame.f_lineno} in {frame.f_code.co_name}")
                frame = frame.f_back
            return stack
        except:
            return []
    
    def get_violation_statistics(self) -> Dict[str, Any]:
        """Get violation statistics."""
        if not self.violations:
            return {
                'total_violations': 0,
                'frozen_connections': len(self.frozen_connections),
                'operation_counts': {},
                'freeze_level': self.freeze_level.value
            }
        
        operation_counts = {}
        for violation in self.violations:
            op_name = violation.operation_type.value
            operation_counts[op_name] = operation_counts.get(op_name, 0) + 1
        
        return {
            'total_violations': len(self.violations),
            'frozen_connections': len(self.frozen_connections),
            'operation_counts': operation_counts,
            'freeze_level': self.freeze_level.value
        }
    
    def export_violation_report(self, filepath: str) -> bool:
        """Export violation report to file."""
        try:
            report = {
                'violation_statistics': self.get_violation_statistics(),
                'violations': [
                    {
                        'operation_type': v.operation_type.value,
                        'function_name': v.function_name,
                        'module_name': v.module_name,
                        'line_number': v.line_number,
                        'arguments': v.arguments,
                        'timestamp': v.timestamp,
                        'stack_trace': v.stack_trace
                    }
                    for v in self.violations
                ],
                'frozen_connections': list(self.frozen_connections),
                'export_timestamp': time.time(),
                'version': '1.0'
            }
            
            import json
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=2, sort_keys=True)
            
            logger.info(f"📤 Violation report exported to {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to export violation report: {e}")
            return False


# Global database write freezer
_db_write_freezer = None


def get_db_write_freezer(freeze_level: FreezeLevel = FreezeLevel.HARD) -> DatabaseWriteFreezer:
    """Get global database write freezer."""
    global _db_write_freezer
    if _db_write_freezer is None:
        _db_write_freezer = DatabaseWriteFreezer(freeze_level)
    return _db_write_freezer


def start_db_write_freezing(freeze_level: FreezeLevel = FreezeLevel.HARD) -> DatabaseWriteFreezer:
    """Start database write freezing using global freezer."""
    return get_db_write_freezer(freeze_level)


def get_violation_statistics() -> Dict[str, Any]:
    """Get violation statistics using global freezer."""
    freezer = get_db_write_freezer()
    return freezer.get_violation_statistics()


class SecurityError(Exception):
    """Security error for critical violations."""
    pass
