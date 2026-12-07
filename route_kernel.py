"""
Centralized Route Kernel for MusicChain Flask Application

This kernel provides common functionality to reduce code duplication across routes and blueprints.
"""

from flask import render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import current_user, login_required
from functools import wraps
from typing import Dict, Any, Optional, Callable
import logging

logger = logging.getLogger(__name__)

class RouteKernel:
    """Centralized kernel for common route operations and patterns."""
    
    def __init__(self, db=None):
        self.db = db
        
    def get_common_context(self, title: str = None, additional_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate common context data for all routes.
        
        Args:
            title: Page title
            additional_context: Additional context data to merge
            
        Returns:
            Dictionary with common context variables
        """
        context = {
            'user': current_user if current_user.is_authenticated else None,
            'user_status': session.get('user_status'),
        }
        
        if title:
            context['title'] = title
            
        if additional_context:
            context.update(additional_context)
            
        return context
    
    def render_page(self, template_name: str, title: str = None, **kwargs) -> str:
        """
        Standardized page rendering with common context.
        
        Args:
            template_name: Template file name
            title: Page title
            **kwargs: Additional template variables
            
        Returns:
            Rendered template
        """
        context = self.get_common_context(title, kwargs)
        return render_template(template_name, **context)
    
    def api_response(self, data: Any = None, error: str = None, status_code: int = 200) -> tuple:
        """
        Standardized API response format.
        
        Args:
            data: Response data
            error: Error message
            status_code: HTTP status code
            
        Returns:
            JSON response tuple
        """
        if error:
            response = {'error': error}
        else:
            response = data if data is not None else {}
            
        return jsonify(response), status_code
    
    def handle_auth_required(self, func: Callable) -> Callable:
        """
        Decorator for routes that require authentication with standardized error handling.
        """
        @wraps(func)
        @login_required
        def decorated_view(*args, **kwargs):
            if not current_user.is_authenticated:
                return self.api_response(error='Authentication required', status_code=401)
            return func(*args, **kwargs)
        return decorated_view
    
    def validate_form_data(self, required_fields: list, request_data: dict = None) -> tuple:
        """
        Validate required form fields.
        
        Args:
            required_fields: List of required field names
            request_data: Form data dictionary (defaults to request.form)
            
        Returns:
            Tuple of (is_valid, error_message, validated_data)
        """
        if request_data is None:
            request_data = request.form.to_dict()
            
        missing_fields = [field for field in required_fields if field not in request_data]
        
        if missing_fields:
            return False, f"Missing required fields: {', '.join(missing_fields)}", {}
            
        return True, None, request_data
    
    def get_user_or_redirect(self, redirect_url: str = 'login') -> Optional[Any]:
        """
        Get current user or redirect to login.
        
        Args:
            redirect_url: URL to redirect to if not authenticated
            
        Returns:
            User object or None (redirects if not authenticated)
        """
        if not current_user.is_authenticated:
            return None
        return current_user
    
    def handle_database_operation(self, operation: Callable, error_message: str = "Database operation failed") -> tuple:
        """
        Safely execute database operations with error handling.
        
        Args:
            operation: Database operation function
            error_message: Custom error message
            
        Returns:
            Tuple of (success, result_or_error)
        """
        try:
            result = operation()
            if self.db:
                self.db.session.commit()
            return True, result
        except Exception as e:
            if self.db:
                self.db.session.rollback()
            logger.error(f"{error_message}: {str(e)}")
            return False, str(e)
    
    def paginate_query(self, query, page: int = 1, per_page: int = 20, max_per_page: int = 100) -> tuple:
        """
        Standardized query pagination.
        
        Args:
            query: SQLAlchemy query object
            page: Page number
            per_page: Items per page
            max_per_page: Maximum items per page
            
        Returns:
            Tuple of (paginated_items, pagination_info)
        """
        per_page = min(per_page, max_per_page)
        paginated = query.paginate(page=page, per_page=per_page, error_out=False)
        
        pagination_info = {
            'page': page,
            'per_page': per_page,
            'total': paginated.total,
            'pages': paginated.pages,
            'has_prev': paginated.has_prev,
            'has_next': paginated.has_next,
            'prev_num': paginated.prev_num,
            'next_num': paginated.next_num
        }
        
        return paginated.items, pagination_info
    
    def create_simple_route(self, template_name: str, title: str, route_path: str = None, require_auth: bool = False):
        """
        Factory function to create simple page routes.
        
        Args:
            template_name: Template to render
            title: Page title
            route_path: Custom route path (optional)
            require_auth: Whether authentication is required
            
        Returns:
            Flask route function
        """
        def route_func():
            if require_auth and not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            return self.render_page(template_name, title)
        
        return route_func
    
    def handle_ajax_request(self, operation: Callable) -> tuple:
        """
        Handle AJAX requests with standardized error handling.
        
        Args:
            operation: Function to execute for the request
            
        Returns:
            JSON response
        """
        if not request.is_json:
            return self.api_response(error='Expected JSON request', status_code=400)
        
        try:
            result = operation()
            return self.api_response(data=result)
        except Exception as e:
            logger.error(f"AJAX request failed: {str(e)}")
            return self.api_response(error=str(e), status_code=500)
    
    def get_query_params(self, valid_params: list = None) -> Dict[str, Any]:
        """
        Safely extract and validate query parameters.
        
        Args:
            valid_params: List of allowed parameter names (optional)
            
        Returns:
            Dictionary of query parameters
        """
        params = {}
        
        if valid_params:
            for param in valid_params:
                if param in request.args:
                    params[param] = request.args.get(param)
        else:
            params = request.args.to_dict()
            
        return params
    
    def flash_and_redirect(self, message: str, category: str = 'info', redirect_url: str = None) -> redirect:
        """
        Flash message and redirect with standardized handling.
        
        Args:
            message: Flash message
            category: Flash category (info, success, warning, error)
            redirect_url: URL to redirect to
            
        Returns:
            Flask redirect response
        """
        flash(message, category)
        
        if redirect_url:
            return redirect(redirect_url)
        elif request.referrer:
            return redirect(request.referrer)
        else:
            return redirect(url_for('index'))

# Global kernel instance
kernel = RouteKernel()

# Convenience decorators
def auth_required(func):
    """Shortcut decorator for authentication required routes."""
    return kernel.handle_auth_required(func)

def simple_page(template_name: str, title: str, require_auth: bool = False):
    """Shortcut decorator for simple page routes."""
    def decorator(func):
        @wraps(func)
        def decorated_view(*args, **kwargs):
            if require_auth and not current_user.is_authenticated:
                return redirect(url_for('login'))
            return kernel.render_page(template_name, title)
        return decorated_view
    return decorator
