#!/usr/bin/env python3
"""
Fix syntax errors in app.py caused by duplicate _init_background_services functions
"""

import re

# Read the corrupted file
with open('app.py', 'r') as f:
    content = f.read()

# Find the first _init_background_services function and comment out the problematic metric aggregation job
lines = content.split('\n')
new_lines = []
in_first_init = False
in_second_init = False
brace_count = 0

for i, line in enumerate(lines):
    # Detect first _init_background_services function
    if 'def _init_background_services():' in line and i < 20000:
        in_first_init = True
        new_lines.append(line)
        continue
    
    # Detect second _init_background_services function  
    if 'def _init_background_services():' in line and i > 40000:
        in_first_init = False
        in_second_init = True
        new_lines.append(line)
        continue
    
    # If in first function and find the metric aggregation job, comment it out
    if in_first_init and 'Add metric aggregation job (every minute)' in line:
        new_lines.append('            # Add metric aggregation job (every minute)')
        new_lines.append('            # Commented out - aggregate_metrics_job is defined in the second function')
        continue
    elif in_first_init and 'if not scheduler.get_job("MetricAggregationJob"):' in line:
        new_lines.append('            # if not scheduler.get_job("MetricAggregationJob"):')
        continue
    elif in_first_init and 'scheduler.add_job(' in line and 'aggregate_metrics_job' in lines[i+1] if i+1 < len(lines) else False:
        # Comment out the entire scheduler.add_job block for metric aggregation
        new_lines.append('            #     scheduler.add_job(')
        continue
    elif in_first_init and 'func=aggregate_metrics_job,' in line:
        new_lines.append('            #         func=aggregate_metrics_job,')
        continue
    elif in_first_init and 'trigger="interval",' in line and i > 1600 and i < 1620:
        new_lines.append('            #         trigger="interval",')
        continue
    elif in_first_init and 'minutes=1,' in line and i > 1600 and i < 1620:
        new_lines.append('            #         minutes=1,')
        continue
    elif in_first_init and 'id="MetricAggregationJob",' in line:
        new_lines.append('            #         id="MetricAggregationJob",')
        continue
    elif in_first_init and 'replace_existing=True,' in line and i > 1600 and i < 1620:
        new_lines.append('            #         replace_existing=True,')
        continue
    elif in_first_init and 'max_instances=1,' in line and i > 1600 and i < 1620:
        new_lines.append('            #         max_instances=1,')
        continue
    elif in_first_init and 'coalesce=True,' in line and i > 1600 and i < 1620:
        new_lines.append('            #         coalesce=True,')
        continue
    elif in_first_init and 'misfire_grace_time=120,' in line:
        new_lines.append('            #         misfire_grace_time=120,')
        continue
    elif in_first_init and ')' in line and i > 1610 and i < 1620 and lines[i-1].strip().startswith('misfire_grace_time'):
        new_lines.append('            #     )')
        continue
    
    # Fix the orphaned lines around 43270-43279
    if 'app.logger.info("🧩 MotorX live log stream initialized!")' in line and line.strip().startswith('                '):
        # This line is orphaned, fix indentation
        new_lines.append('            try:')
        new_lines.append('                attach_log_stream()')
        new_lines.append('                app.logger.info("🧩 MotorX live log stream initialized!")')
        continue
    elif 'app.logger.exception(f"⚠️ Failed to initialize MotorX live log stream: {e}")' in line and line.strip().startswith('            except'):
        # This is correctly placed
        new_lines.append(line)
        continue
    elif 'app.logger.exception(f"[Init] Background services crashed: {e}")' in line and line.strip().startswith('    except'):
        # This is correctly placed
        new_lines.append(line)
        continue
    
    new_lines.append(line)

# Write the fixed content
with open('app.py', 'w') as f:
    f.write('\n'.join(new_lines))

print("Fixed syntax errors in app.py")
