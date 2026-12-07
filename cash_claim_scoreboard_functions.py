
def aggregate_cash_claim_data(start_time, end_time):
    """
    Aggregate cash claim data from blockchain blocks for a given time period
    Returns totals for each claim type
    """
    from sqlalchemy import text
    import json
    
    totals = {
        'claims_daily': 0,
        'claims_generation': 0,
        'claims_combined': 0,
        'claims_mccc_daily': 0.0,
        'claims_mccc_generation': 0.0,
        'claims_mccc_combined': 0.0,
        'claims_fuel_daily': 0.0,
        'claims_fuel_generation': 0.0,
        'claims_fuel_combined': 0.0,
        'claims_gas_daily': 0.0,
        'claims_gas_generation': 0.0,
        'claims_gas_combined': 0.0,
    }
    
    # Get all cash claim blocks in the time period
    query = text("""
        SELECT id, block_type, data, timestamp 
        FROM blocks 
        WHERE timestamp >= :start_time AND timestamp < :end_time
        AND block_type IN ('daily', 'generation', 'daily_and_generation')
        ORDER BY timestamp
    """)
    
    blocks = db.session.execute(query, {
        'start_time': start_time,
        'end_time': end_time
    }).fetchall()
    
    for block in blocks:
        try:
            data = json.loads(block.data) if isinstance(block.data, str) else block.data
            
            if isinstance(data, dict) and 'rewards' in data:
                rewards = data.get('rewards', {})
                daily_rewards = rewards.get('daily', {})
                generation_rewards = rewards.get('generation', {})
                total_rewards = rewards.get('total', {})
                
                if block.block_type == 'daily':
                    totals['claims_daily'] += 1
                    totals['claims_mccc_daily'] += float(daily_rewards.get('McCC', 0))
                    totals['claims_fuel_daily'] += float(daily_rewards.get('FUEL', 0))
                    totals['claims_gas_daily'] += float(daily_rewards.get('GAS', 0))
                    
                elif block.block_type == 'generation':
                    totals['claims_generation'] += 1
                    totals['claims_mccc_generation'] += float(generation_rewards.get('McCC', 0))
                    totals['claims_fuel_generation'] += float(generation_rewards.get('FUEL', 0))
                    totals['claims_gas_generation'] += float(generation_rewards.get('GAS', 0))
                    
                elif block.block_type == 'daily_and_generation':
                    totals['claims_combined'] += 1
                    totals['claims_mccc_combined'] += float(total_rewards.get('McCC', 0))
                    totals['claims_fuel_combined'] += float(total_rewards.get('FUEL', 0))
                    totals['claims_gas_combined'] += float(total_rewards.get('GAS', 0))
                    
        except Exception as e:
            print(f"Error processing cash claim block {block.id}: {e}")
            continue
    
    return totals

def update_scoreboard_with_cash_claims(target_date):
    """
    Update scoreboard history entry with cash claim data
    """
    from app import _upsert_scoreboard_history_entry
    
    start_time = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_time = start_time + timedelta(days=1)
    
    # Get cash claim totals
    cash_totals = aggregate_cash_claim_data(start_time, end_time)
    
    # Get existing totals from other sources
    existing_totals = aggregate_daily_data(start_time, end_time)
    
    # Merge cash claim totals
    existing_totals.update(cash_totals)
    
    # Update scoreboard history
    entry, created = _upsert_scoreboard_history_entry(target_date, existing_totals)
    
    print(f"Updated scoreboard for {target_date}:")
    print(f"  Daily claims: {cash_totals['claims_daily']} ({cash_totals['claims_mccc_daily']:.6f} McCC)")
    print(f"  Generation claims: {cash_totals['claims_generation']} ({cash_totals['claims_mccc_generation']:.6f} McCC)")
    print(f"  Combined claims: {cash_totals['claims_combined']} ({cash_totals['claims_mccc_combined']:.6f} McCC)")
    
    return entry, created
