import os
from flask import Blueprint

# Define the function to register blueprints dynamically
def register_blueprints(app):
    # Get the directory where blueprint files are located
    blueprints_dir = os.path.join(os.path.dirname(__file__), 'blueprints')

    # Loop through each file in the directory
    for filename in os.listdir(blueprints_dir):
        # Check if it's a Python file and not starting with '__' (like __init__.py)
        if filename.endswith('.py') and not filename.startswith('__'):
            # Import the blueprint module dynamically
            module_name = filename[:-3]  # Remove the '.py' extension
            module = __import__(f'blueprints.{module_name}', fromlist=[module_name])
            # Get the blueprint object from the module
            blueprint = getattr(module, f'{module_name}_bp', None)
            # If the blueprint object exists, register it with the app
            if isinstance(blueprint, Blueprint):
                app.register_blueprint(blueprint)