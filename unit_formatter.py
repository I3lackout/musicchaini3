"""
Universal Unit Display Formatter for MusicChain UI/UX
Provides consistent formatting for all resource units across the application
"""

def format_unit(amount, unit_type, show_symbol=True, precision=4):
    """
    Universal function to format resource units with proper capitalization and symbols
    
    Args:
        amount (float/int): The numerical amount
        unit_type (str): Type of resource ('fuel', 'gas', 'mccc', 'mc', 'itc')
        show_symbol (bool): Whether to show the unit symbol (default: True)
        precision (int): Decimal precision (default: 4)
    
    Returns:
        str: Formatted string with proper unit display
    """
    # Unit display mappings
    UNIT_DISPLAY = {
        'fuel': 'FUEL',
        'gas': 'GAS', 
        'mccc': 'McCC',
        'mc': 'Mc',
        'itc': 'ITC'
    }
    
    # Unit symbols (can be customized)
    UNIT_SYMBOLS = {
        'fuel': '⛽',
        'gas': '🛢️',
        'mccc': '💎',  # McCC gets diamond
        'mc': '🪙',    # mc gets coin
        'itc': '💠'   # ITC gets diamond shape
    }
    
    # Get the proper display name
    display_name = UNIT_DISPLAY.get(unit_type.lower(), unit_type.upper())
    
    # Format the amount with proper precision
    if isinstance(amount, (int, float)):
        formatted_amount = f"{amount:.{precision}f}".rstrip('0').rstrip('.')
    else:
        formatted_amount = str(amount)
    
    # Build the display string
    if show_symbol and unit_type.lower() in UNIT_SYMBOLS:
        return f"{UNIT_SYMBOLS[unit_type.lower()]} {formatted_amount} {display_name}"
    else:
        return f"{formatted_amount} {display_name}"

def format_balance(user, resource_type, show_symbol=True, precision=4):
    """
    Format a user's balance for a specific resource
    
    Args:
        user: User object
        resource_type (str): Type of resource ('fuel', 'gas', 'mccc', 'mc', 'itc')
        show_symbol (bool): Whether to show the unit symbol
        precision (int): Decimal precision
    
    Returns:
        str: Formatted balance string
    """
    balance_map = {
        'fuel': getattr(user, 'fuel_balance', 0),
        'gas': getattr(user, 'gas_balance', 0),
        'mccc': getattr(user, 'mccc_balance', 0),
        'mc': getattr(user, 'mc_balance', 0),
        'itc': getattr(user, 'itc_balance', 0)
    }
    
    amount = balance_map.get(resource_type.lower(), 0)
    return format_unit(amount, resource_type, show_symbol, precision)

def format_resource_dict(resources, show_symbols=True, precision=4):
    """
    Format a dictionary of resources
    
    Args:
        resources (dict): Dictionary with resource amounts
        show_symbols (bool): Whether to show unit symbols
        precision (int): Decimal precision
    
    Returns:
        dict: Dictionary with formatted resource strings
    """
    formatted = {}
    for resource_type, amount in resources.items():
        formatted[resource_type] = format_unit(amount, resource_type, show_symbols, precision)
    return formatted

def get_unit_display_name(unit_type):
    """
    Get just the display name for a unit type
    
    Args:
        unit_type (str): Type of resource
    
    Returns:
        str: Display name (e.g., 'FUEL', 'GAS', 'McCC', etc.)
    """
    UNIT_DISPLAY = {
        'fuel': 'FUEL',
        'gas': 'GAS',
        'mccc': 'McCC', 
        'mc': 'Mc',
        'itc': 'ITC'
    }
    
    return UNIT_DISPLAY.get(unit_type.lower(), unit_type.upper())

def get_unit_symbol(unit_type):
    """
    Get the symbol for a unit type
    
    Args:
        unit_type (str): Type of resource
    
    Returns:
        str: Symbol (e.g., '⛽', '🛢️', '💎', etc.)
    """
    UNIT_SYMBOLS = {
        'fuel': '⛽',
        'gas': '🛢️',
        'mccc': '💎',
        'mc': '🪙',
        'itc': '🎵'
    }
    
    return UNIT_SYMBOLS.get(unit_type.lower(), '')

# Example usage and test cases
if __name__ == "__main__":
    # Test the formatting functions
    print("Testing Universal Unit Formatter:")
    print(format_unit(12.3456, 'fuel'))      # ⛽ 12.3456 FUEL
    print(format_unit(8.9, 'gas'))          # 🛢️ 8.9 GAS
    print(format_unit(100, 'mccc'))         # 💎 100 McCC
    print(format_unit(50, 'mc'))             # 🪙 50 Mc
    print(format_unit(25.123, 'itc'))       # 💠 25.123 ITC
    
    print("\nWithout symbols:")
    print(format_unit(12.3456, 'fuel', show_symbol=False))  # 12.3456 FUEL
    
    print("\nWith different precision:")
    print(format_unit(12.3456789, 'fuel', precision=2))     # ⛽ 12.35 FUEL
