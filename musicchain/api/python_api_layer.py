"""Python API Layer - FastAPI/Flask, REST/WebSocket.

This is the untrusted orchestration interface that:
- Receives transactions and queries
- Delegates critical operations to Rust core
- Handles non-critical business logic
- Provides REST/WebSocket/GraphQL endpoints

CRITICAL: Python should NEVER do hashing, signing, state transitions,
or consensus logic. All critical operations delegated to Rust.
"""

import logging
import asyncio
import json
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import time

# Try to import orchestration layer
ORCHESTRATION_AVAILABLE = False

try:
    from orchestration.python_orchestration import create_python_orchestration_engine, Transaction
    ORCHESTRATION_AVAILABLE = True
except ImportError:
    logging.warning("Orchestration layer not available")

# Try to import web frameworks
FASTAPI_AVAILABLE = False
WEBSOCKET_AVAILABLE = False

try:
    from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
    from fastapi.responses import JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel
    FASTAPI_AVAILABLE = True
except ImportError:
    logging.warning("FastAPI not available, falling back to Flask")

try:
    import websockets
    WEBSOCKET_AVAILABLE = True
except ImportError:
    logging.warning("WebSockets not available")

try:
    from flask import Flask, request, jsonify
    from flask_cors import CORS
except ImportError:
    logging.warning("Flask not available")

logger = logging.getLogger(__name__)


@dataclass
class APIResponse:
    """Standard API response."""
    __slots__ = ('success', 'data', 'error', 'timestamp', 'request_id')
    
    success: bool
    data: Any
    error: Optional[str]
    timestamp: datetime
    request_id: str


@dataclass
class APIMetrics:
    """API layer metrics."""
    __slots__ = ('total_requests', 'successful_requests', 'failed_requests', 'avg_response_time', 'active_connections')
    
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    avg_response_time: float = 0.0
    active_connections: int = 0


# Pydantic models for FastAPI
if FASTAPI_AVAILABLE:
    class TransactionRequest(BaseModel):
        sender: str
        receiver: str
        amount: float
        data: Dict[str, Any] = {}
    
    class StateQuery(BaseModel):
        key: str
        include_proof: bool = False
    
    class ProofVerification(BaseModel):
        proof_data: Dict[str, Any]


class PythonAPILayer:
    """
    Python API layer for the economic graph system.
    
    Provides REST/WebSocket/GraphQL endpoints while delegating
    all critical operations to the Rust core engine.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Python API layer.
        
        Args:
            config: Configuration for API layer
        """
        self.config = config or {}
        
        # API configuration
        self.api_type = self.config.get("api_type", "fastapi")  # "fastapi", "flask"
        self.enable_websocket = self.config.get("enable_websocket", True)
        self.enable_graphql = self.config.get("enable_graphql", False)
        self.rate_limiting = self.config.get("rate_limiting", True)
        self.rate_limit_per_minute = self.config.get("rate_limit_per_minute", 60)
        self.cors_origins = self.config.get("cors_origins", ["*"])
        
        # Orchestration layer
        self.orchestration = None
        if ORCHESTRATION_AVAILABLE:
            self.orchestration = create_python_orchestration_engine(config)
        
        # Performance tracking
        self.metrics = APIMetrics()
        
        # Rate limiting
        self.request_timestamps: List[datetime] = []
        
        # Initialize API framework
        self.app = None
        self._initialize_api_framework()
        
        logger.info(f"Initialized Python API layer with {self.api_type}")
    
    def _initialize_api_framework(self) -> None:
        """Initialize the appropriate API framework."""
        try:
            if self.api_type == "fastapi" and FASTAPI_AVAILABLE:
                self._initialize_fastapi()
            elif self.api_type == "flask":
                self._initialize_flask()
            else:
                raise ValueError(f"Unsupported API type: {self.api_type}")
                
        except Exception as e:
            logger.error(f"Failed to initialize API framework: {e}")
            raise
    
    def _initialize_fastapi(self) -> None:
        """Initialize FastAPI application."""
        try:
            app = FastAPI(
                title="MusicChain Economic Graph API",
                description="Production-grade economic graph with Rust core",
                version="1.0.0"
            )
            
            # Add CORS middleware
            app.add_middleware(
                CORSMiddleware,
                allow_origins=self.cors_origins,
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
            
            # Add routes
            self._add_fastapi_routes(app)

            db_session_factory = self.config.get("db_session_factory")
            if db_session_factory:
                from musicchain.adapters.economic_vm_routes import register_economic_vm_routes

                register_economic_vm_routes(app, db_session_factory, api_type="fastapi")
            
            # Add WebSocket if enabled
            if self.enable_websocket and WEBSOCKET_AVAILABLE:
                self._add_fastapi_websocket(app)
            
            self.app = app
            
        except Exception as e:
            logger.error(f"Failed to initialize FastAPI: {e}")
            raise
    
    def _initialize_flask(self) -> None:
        """Initialize Flask application."""
        try:
            app = Flask(__name__)
            
            # Add CORS
            CORS(app, origins=self.cors_origins)
            
            # Add routes
            self._add_flask_routes(app)

            db_session_factory = self.config.get("db_session_factory")
            if db_session_factory:
                from musicchain.adapters.economic_vm_routes import register_economic_vm_routes

                register_economic_vm_routes(app, db_session_factory, api_type="flask")
            
            # Add WebSocket if enabled
            if self.enable_websocket and WEBSOCKET_AVAILABLE:
                self._add_flask_websocket(app)
            
            self.app = app
            
        except Exception as e:
            logger.error(f"Failed to initialize Flask: {e}")
            raise
    
    def _add_fastapi_routes(self, app) -> None:
        """Add FastAPI routes."""
        try:
            @app.post("/api/v1/transaction")
            async def submit_transaction(tx_request: TransactionRequest):
                """Submit transaction to the economic graph."""
                start_time = time.time()
                
                try:
                    # Rate limiting check
                    if not self._check_rate_limit():
                        return JSONResponse(
                            status_code=429,
                            content=APIResponse(
                                success=False,
                                data=None,
                                error="Rate limit exceeded",
                                timestamp=datetime.utcnow(),
                                request_id=str(int(time.time()))
                            ).__dict__
                        )
                    
                    # Create transaction object
                    transaction = Transaction(
                        tx_id=f"tx_{int(time.time())}",
                        sender=tx_request.sender,
                        receiver=tx_request.receiver,
                        amount=tx_request.amount,
                        data=tx_request.data,
                        timestamp=datetime.utcnow()
                    )
                    
                    # Delegate to orchestration layer
                    result = await self.orchestration.process_transaction(transaction)
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return JSONResponse(
                        content=APIResponse(
                            success=result.get('success', False),
                            data=result,
                            error=result.get('error'),
                            timestamp=datetime.utcnow(),
                            request_id=transaction.tx_id
                        ).__dict__
                        )
                
                except Exception as e:
                    logger.error(f"Failed to process transaction: {e}")
                    return JSONResponse(
                        status_code=500,
                        content=APIResponse(
                            success=False,
                            data=None,
                            error=str(e),
                            timestamp=datetime.utcnow(),
                            request_id=str(int(time.time()))
                        ).__dict__
                        )
            
            @app.get("/api/v1/state/{key}")
            async def get_state(key: str, include_proof: bool = False):
                """Get state value from the economic graph."""
                start_time = time.time()
                
                try:
                    # Delegate to orchestration layer
                    result = await self.orchestration.query_state(key, include_proof)
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return JSONResponse(
                        content=APIResponse(
                            success=result.get('success', False),
                            data=result,
                            error=result.get('error'),
                            timestamp=datetime.utcnow(),
                            request_id=f"query_{int(time.time())}"
                        ).__dict__
                        )
                
                except Exception as e:
                    logger.error(f"Failed to get state: {e}")
                    return JSONResponse(
                        status_code=500,
                        content=APIResponse(
                            success=False,
                            data=None,
                            error=str(e),
                            timestamp=datetime.utcnow(),
                            request_id=f"query_{int(time.time())}"
                        ).__dict__
                        )
            
            @app.post("/api/v1/verify-proof")
            async def verify_proof(proof_request: ProofVerification):
                """Verify Merkle proof."""
                start_time = time.time()
                
                try:
                    # Delegate to orchestration layer
                    result = await self.orchestration.verify_proof(proof_request.proof_data)
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return JSONResponse(
                        content=APIResponse(
                            success=result.get('success', False),
                            data=result,
                            error=result.get('error'),
                            timestamp=datetime.utcnow(),
                            request_id=f"verify_{int(time.time())}"
                        ).__dict__
                        )
                
                except Exception as e:
                    logger.error(f"Failed to verify proof: {e}")
                    return JSONResponse(
                        status_code=500,
                        content=APIResponse(
                            success=False,
                            data=None,
                            error=str(e),
                            timestamp=datetime.utcnow(),
                            request_id=f"verify_{int(time.time())}"
                        ).__dict__
                        )
            
            @app.get("/api/v1/chain/state")
            async def get_chain_state():
                """Get overall chain state."""
                start_time = time.time()
                
                try:
                    # Delegate to orchestration layer
                    result = await self.orchestration.get_chain_state()
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return JSONResponse(
                        content=APIResponse(
                            success=result.get('success', False),
                            data=result,
                            error=result.get('error'),
                            timestamp=datetime.utcnow(),
                            request_id=f"chain_{int(time.time())}"
                        ).__dict__
                        )
                
                except Exception as e:
                    logger.error(f"Failed to get chain state: {e}")
                    return JSONResponse(
                        status_code=500,
                        content=APIResponse(
                            success=False,
                            data=None,
                            error=str(e),
                            timestamp=datetime.utcnow(),
                            request_id=f"chain_{int(time.time())}"
                        ).__dict__
                        )
            
            @app.get("/api/v1/stats")
            async def get_api_stats():
                """Get API statistics."""
                return JSONResponse(
                    content=APIResponse(
                        success=True,
                        data=self._get_api_statistics(),
                        error=None,
                        timestamp=datetime.utcnow(),
                        request_id=f"stats_{int(time.time())}"
                    ).__dict__
                )
            
        except Exception as e:
            logger.error(f"Failed to add FastAPI routes: {e}")
            raise
    
    def _add_flask_routes(self, app) -> None:
        """Add Flask routes."""
        try:
            @app.route('/api/v1/transaction', methods=['POST'])
            def submit_transaction():
                """Submit transaction to the economic graph."""
                start_time = time.time()
                
                try:
                    # Rate limiting check
                    if not self._check_rate_limit():
                        return jsonify(APIResponse(
                            success=False,
                            data=None,
                            error="Rate limit exceeded",
                            timestamp=datetime.utcnow(),
                            request_id=str(int(time.time()))
                        ).__dict__), 429
                    
                    # Parse request
                    tx_data = request.get_json()
                    
                    # Create transaction object
                    transaction = Transaction(
                        tx_id=f"tx_{int(time.time())}",
                        sender=tx_data.get('sender', ''),
                        receiver=tx_data.get('receiver', ''),
                        amount=tx_data.get('amount', 0.0),
                        data=tx_data.get('data', {}),
                        timestamp=datetime.utcnow()
                    )
                    
                    # Delegate to orchestration layer
                    loop = asyncio.new_event_loop()
                    result = loop.run_until_complete(
                        self.orchestration.process_transaction(transaction)
                    )
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return jsonify(APIResponse(
                        success=result.get('success', False),
                        data=result,
                        error=result.get('error'),
                        timestamp=datetime.utcnow(),
                        request_id=transaction.tx_id
                    ).__dict__)
                
                except Exception as e:
                    logger.error(f"Failed to process transaction: {e}")
                    return jsonify(APIResponse(
                        success=False,
                        data=None,
                        error=str(e),
                        timestamp=datetime.utcnow(),
                        request_id=str(int(time.time()))
                    ).__dict__), 500
            
            @app.route('/api/v1/state/<key>')
            def get_state(key):
                """Get state value from the economic graph."""
                start_time = time.time()
                
                try:
                    include_proof = request.args.get('include_proof', 'false').lower() == 'true'
                    
                    # Delegate to orchestration layer
                    loop = asyncio.new_event_loop()
                    result = loop.run_until_complete(
                        self.orchestration.query_state(key, include_proof)
                    )
                    
                    # Update metrics
                    end_time = time.time()
                    self._update_metrics(end_time - start_time, result.get('success', False))
                    
                    return jsonify(APIResponse(
                        success=result.get('success', False),
                        data=result,
                        error=result.get('error'),
                        timestamp=datetime.utcnow(),
                        request_id=f"query_{int(time.time())}"
                    ).__dict__)
                
                except Exception as e:
                    logger.error(f"Failed to get state: {e}")
                    return jsonify(APIResponse(
                        success=False,
                        data=None,
                        error=str(e),
                        timestamp=datetime.utcnow(),
                        request_id=f"query_{int(time.time())}"
                    ).__dict__), 500
            
            @app.route('/api/v1/stats')
            def get_api_stats():
                """Get API statistics."""
                return jsonify(APIResponse(
                    success=True,
                    data=self._get_api_statistics(),
                    error=None,
                    timestamp=datetime.utcnow(),
                    request_id=f"stats_{int(time.time())}"
                ).__dict__)
            
        except Exception as e:
            logger.error(f"Failed to add Flask routes: {e}")
            raise
    
    def _add_fastapi_websocket(self, app) -> None:
        """Add WebSocket support to FastAPI."""
        try:
            @app.websocket("/ws/transactions")
            async def websocket_endpoint(websocket: WebSocket):
                """WebSocket endpoint for real-time transaction updates."""
                await websocket.accept()
                self.metrics.active_connections += 1
                
                try:
                    while True:
                        # Receive transaction data
                        data = await websocket.receive_text()
                        tx_data = json.loads(data)
                        
                        # Create transaction
                        transaction = Transaction(
                            tx_id=f"tx_{int(time.time())}",
                            sender=tx_data.get('sender', ''),
                            receiver=tx_data.get('receiver', ''),
                            amount=tx_data.get('amount', 0.0),
                            data=tx_data.get('data', {}),
                            timestamp=datetime.utcnow()
                        )
                        
                        # Process transaction
                        result = await self.orchestration.process_transaction(transaction)
                        
                        # Send result back
                        response = APIResponse(
                            success=result.get('success', False),
                            data=result,
                            error=result.get('error'),
                            timestamp=datetime.utcnow(),
                            request_id=transaction.tx_id
                        ).__dict__
                        
                        await websocket.send_text(json.dumps(response))
                
                except WebSocketDisconnect:
                    logger.info("WebSocket client disconnected")
                finally:
                    self.metrics.active_connections -= 1
            
        except Exception as e:
            logger.error(f"Failed to add FastAPI WebSocket: {e}")
    
    def _add_flask_websocket(self, app) -> None:
        """Add WebSocket support to Flask."""
        # Note: Flask WebSocket implementation would require additional libraries
        # This is a placeholder for the concept
        logger.info("WebSocket support not implemented for Flask")
    
    def _check_rate_limit(self) -> bool:
        """Check if request is within rate limits."""
        if not self.rate_limiting:
            return True
        
        now = datetime.utcnow()
        cutoff = now - timedelta(minutes=1)
        
        # Clean old timestamps
        self.request_timestamps = [
            ts for ts in self.request_timestamps if ts > cutoff
        ]
        
        # Check current rate
        if len(self.request_timestamps) >= self.rate_limit_per_minute:
            return False
        
        # Add current request
        self.request_timestamps.append(now)
        return True
    
    def _update_metrics(self, response_time: float, success: bool) -> None:
        """Update API metrics."""
        self.metrics.total_requests += 1
        
        if success:
            self.metrics.successful_requests += 1
        else:
            self.metrics.failed_requests += 1
        
        self.metrics.avg_response_time = (
            (self.metrics.avg_response_time * (self.metrics.total_requests - 1) + response_time) / 
            self.metrics.total_requests
        )
    
    def _get_api_statistics(self) -> Dict[str, Any]:
        """Get API layer statistics."""
        return {
            'total_requests': self.metrics.total_requests,
            'successful_requests': self.metrics.successful_requests,
            'failed_requests': self.metrics.failed_requests,
            'success_rate_percent': (
                (self.metrics.successful_requests / max(self.metrics.total_requests, 1)) * 100
            ),
            'avg_response_time_ms': self.metrics.avg_response_time * 1000,
            'active_connections': self.metrics.active_connections,
            'rate_limiting_enabled': self.rate_limiting,
            'rate_limit_per_minute': self.rate_limit_per_minute,
            'api_type': self.api_type,
            'websocket_enabled': self.enable_websocket,
            'graphql_enabled': self.enable_graphql,
            'orchestration_available': ORCHESTRATION_AVAILABLE,
            'statistics_timestamp': datetime.utcnow().isoformat()
        }
    
    def get_app(self):
        """Get the configured application."""
        return self.app
    
    def run(self, host: str = "0.0.0.0", port: int = 8000) -> None:
        """Run the API server."""
        try:
            if self.api_type == "fastapi" and FASTAPI_AVAILABLE:
                import uvicorn
                logger.info(f"Starting FastAPI server on {host}:{port}")
                uvicorn.run(self.app, host=host, port=port)
            elif self.api_type == "flask":
                logger.info(f"Starting Flask server on {host}:{port}")
                self.app.run(host=host, port=port)
            else:
                raise ValueError(f"Unsupported API type: {self.api_type}")
                
        except Exception as e:
            logger.error(f"Failed to run API server: {e}")
            raise


def create_python_api_layer(config: Optional[Dict[str, Any]] = None) -> PythonAPILayer:
    """
    Convenience function to create Python API layer.
    
    Args:
        config: Configuration for API layer
        
    Returns:
        Initialized Python API layer
    """
    return PythonAPILayer(config)


if __name__ == "__main__":
    # Example usage
    api_config = {
        "api_type": "fastapi",
        "enable_websocket": True,
        "enable_graphql": False,
        "rate_limiting": True,
        "rate_limit_per_minute": 60,
        "cors_origins": ["*"],
        "rust_config": {
            "max_state_size": 1024 * 1024,
            "max_transition_size": 1024 * 64,
            "max_validators": 100,
            "quorum_ratio": 0.67,
            "snapshot_interval": 1000,
            "enable_simd": True,
            "enable_compression": True,
            "storage_backend": "rocksdb",
            "hash_algorithm": "blake3"
        }
    }
    
    api = create_python_api_layer(api_config)
    api.run()
