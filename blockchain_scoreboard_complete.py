
def get_blockchain_scoreboard_data(start_block_id=None, end_block_id=None, start_time=None, end_time=None):
    """
    Get scoreboard data directly from blockchain sources instead of daily aggregation.
    This function can handle:
    - Specific block ID ranges (like #584-#588)
    - Time-based ranges
    - Dynamic block generation from transactions
    """
    from datetime import datetime, timezone
    from sqlalchemy import text
    import json
    
    # Initialize aggregates
    totals = {
        "logins": 0,
        "tracks": 0,
        "interactions": 0,
        "playtime": 0.0,
        "playtime_tracks": 0.0,
        "playtime_ads": 0.0,
        "playtime_live": 0.0,
        "session_playtime": 0.0,
        "listens": 0,
        "listens_music": 0,
        "session_listens": 0,
        "listens_sessions": 0,
        "trades": 0,
        "claims": 0,
        "fuel": 0.0,
        "gas": 0.0,
        "mccc": 0.0,
        "itc": 0.0,
        "live_sessions": 0,
        "live_interactions": 0,
        "live_points": 0.0,
        "live_watch_seconds": 0.0,
        "live_watch_viewers": 0,
        "live_watchers": 0,
        "aia_exchanges": 0,
        "aia_views": 0,
        "aia_mccc": 0.0,
        "aia_fuel": 0.0,
        "aia_gas": 0.0,
    }
    
    # Method 1: Try to get blocks from BlockModel table
    if start_block_id and end_block_id:
        blocks = BlockModel.query.filter(BlockModel.id.between(start_block_id, end_block_id)).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel")
    elif start_time and end_time:
        blocks = BlockModel.query.filter(BlockModel.timestamp >= start_time, BlockModel.timestamp < end_time).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel by time")
    else:
        # Default to today's blocks
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        blocks = BlockModel.query.filter(BlockModel.timestamp >= today_start, BlockModel.timestamp < today_end).order_by(BlockModel.id).all()
        print(f"📊 Found {len(blocks)} blocks from BlockModel for today")
    
    # Method 1b: Also get blocks from LiveSessionBlockModel (watchtime/SIA blocks)
    from blockchain_models import LiveSessionBlockModel
    if start_block_id and end_block_id:
        live_blocks = LiveSessionBlockModel.query.filter(LiveSessionBlockModel.id.between(start_block_id, end_block_id)).order_by(LiveSessionBlockModel.id).all()
        print(f"📊 Found {len(live_blocks)} blocks from LiveSessionBlockModel")
    elif start_time and end_time:
        live_blocks = LiveSessionBlockModel.query.filter(LiveSessionBlockModel.timestamp >= start_time, LiveSessionBlockModel.timestamp < end_time).order_by(LiveSessionBlockModel.id).all()
        print(f"📊 Found {len(live_blocks)} blocks from LiveSessionBlockModel by time")
    else:
        # Default to today's blocks
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start + timedelta(days=1)
        live_blocks = LiveSessionBlockModel.query.filter(LiveSessionBlockModel.timestamp >= today_start, LiveSessionBlockModel.timestamp < today_end).order_by(LiveSessionBlockModel.id).all()
        print(f"📊 Found {len(live_blocks)} blocks from LiveSessionBlockModel for today")
    
    # Combine both block lists
    all_blocks = list(blocks) + list(live_blocks)
    print(f"📊 Total blocks to process: {len(all_blocks)}")
    
    # Process blocks from both tables
    for block in all_blocks:
        try:
            if block.data:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                
                if isinstance(data, dict):
                    # Listen summary blocks
                    if 'listen_summary' in data:
                        summary = data['listen_summary']
                        totals['mccc'] += float(summary.get('mccc', 0))
                        totals['fuel'] += float(summary.get('fuel', 0))
                        totals['gas'] += float(summary.get('gas', 0))
                        totals['playtime'] += float(summary.get('playtime', 0))
                        totals['listens'] += 1
                        totals['listens_music'] += 1
                        print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                    
                    # Generation blocks
                    elif 'rewards' in data:
                        rewards = data['rewards']
                        totals['mccc'] += float(rewards.get('mccc', 0))
                        totals['fuel'] += float(rewards.get('fuel', 0))
                        totals['gas'] += float(rewards.get('gas', 0))
                        totals['itc'] += float(rewards.get('itc', 0))
                        if block.block_type in ['daily', 'generation', 'daily_and_generation']:
                            totals['claims'] += 1
                    
                    # Interaction blocks
                    elif 'transactions' in data:
                        transactions = data['transactions']
                        if isinstance(transactions, list):
                            totals['interactions'] += len(transactions)
                            # Process individual transactions for resource deltas
                            for tx in transactions:
                                if isinstance(tx, dict):
                                    totals['mccc'] += float(tx.get('McCC', tx.get('mccc', 0)))
                                    totals['fuel'] += float(tx.get('FUEL', tx.get('fuel', 0)))
                                    totals['gas'] += float(tx.get('GAS', tx.get('gas', 0)))
                        else:
                            totals['interactions'] += 1
                    
                    # Track block types and process live session data
                    if block.block_type == 'tracks':
                        totals['tracks'] += 1
                    elif block.block_type == 'trades':
                        totals['trades'] += 1
                    elif block.block_type == 'interactions':
                        totals['interactions'] += 1
                    elif block.block_type == 'watchtime':
                        # Process watchtime blocks for playtime
                        totals['live_sessions'] += 1
                        # Try transactions_rel first (for BlockModel)
                        if hasattr(block, 'transactions_rel') and block.transactions_rel:
                            for tx in block.transactions_rel:
                                if tx.data:
                                    tx_data = json.loads(tx.data) if isinstance(tx.data, str) else tx.data
                                    if isinstance(tx_data, dict):
                                        # Extract watch_time_seconds for playtime
                                        watch_seconds = tx_data.get('watch_time_seconds', 0)
                                        totals['playtime_live'] += float(watch_seconds)
                                        totals['live_watch_seconds'] += float(watch_seconds)
                                        # Count viewers
                                        totals['live_watch_viewers'] += 1
                                        # Extract resources
                                        totals['mccc'] += float(tx_data.get('viewer_mccc', 0))
                                        totals['fuel'] += float(tx_data.get('viewer_fuel', 0))
                                        totals['gas'] += float(tx_data.get('viewer_gas', 0))
                                        print(f"   🎥 Watchtime Block #{block.id}: {watch_seconds}s playtime")
                        # Also check block.data directly (for LiveSessionBlockModel)
                        elif block.data:
                            block_data = json.loads(block.data) if isinstance(block.data, str) else block.data
                            if isinstance(block_data, list):
                                for tx_data in block_data:
                                    if isinstance(tx_data, dict):
                                        watch_seconds = tx_data.get('data', {}).get('watch_time_seconds', 0)
                                        totals['playtime_live'] += float(watch_seconds)
                                        totals['live_watch_seconds'] += float(watch_seconds)
                                        totals['live_watch_viewers'] += 1
                                        # Extract resources
                                        totals['mccc'] += float(tx_data.get('data', {}).get('viewer_mccc', 0))
                                        totals['fuel'] += float(tx_data.get('data', {}).get('viewer_fuel', 0))
                                        totals['gas'] += float(tx_data.get('data', {}).get('viewer_gas', 0))
                                        print(f"   🎥 Watchtime Block #{block.id} (from data): {watch_seconds}s playtime")
                    elif block.block_type == 'sia_interaction':
                        # Process SIA blocks for interactions
                        totals['live_interactions'] += 1
                        if hasattr(block, 'transactions_rel') and block.transactions_rel:
                            for tx in block.transactions_rel:
                                if tx.tx_type in ['love', 'boost', 'tip']:
                                    totals['live_points'] += 1
                                    if tx.data:
                                        tx_data = json.loads(tx.data) if isinstance(tx.data, str) else tx.data
                                        if isinstance(tx_data, dict):
                                            totals['mccc'] += float(tx_data.get('viewer_mccc', 0))
                                            totals['fuel'] += float(tx_data.get('viewer_fuel', 0))
                                            totals['gas'] += float(tx_data.get('viewer_gas', 0))
                    elif block.block_type == 'LIVE_SESSION_SUMMARY':
                        # Process summary blocks for aggregated watchtime
                        totals['live_sessions'] += 1
                        if 'watchtime_breakdown' in data:
                            watchtime_breakdown = data['watchtime_breakdown']
                            totals['playtime_live'] += float(watchtime_breakdown.get('total_seconds', 0))
                            totals['live_watch_seconds'] += float(watchtime_breakdown.get('total_seconds', 0))
                            totals['live_watch_viewers'] += int(watchtime_breakdown.get('blocks_count', 0))
                        if 'sia_breakdown' in data:
                            sia_breakdown = data['sia_breakdown']
                            totals['live_interactions'] += int(sia_breakdown.get('total_interactions', 0))
                            totals['live_points'] += float(sia_breakdown.get('total_interactions', 0))
                        if 'session_metrics' in data:
                            session_metrics = data['session_metrics']
                            totals['live_watchers'] += int(session_metrics.get('total_viewers', 0))
                        print(f"   📊 Summary Block #{block.id}: Session completed")
                    elif block.block_type == 'LIVE_SESSION_WATCHTIME':
                        # Legacy support for old watchtime block type
                        totals['live_sessions'] += 1
                        if 'transactions' in data:
                            transactions = data['transactions']
                            for tx in transactions:
                                if isinstance(tx, dict) and tx.get('type') == 'watchtime_update':
                                    # Extract watchtime seconds
                                    watchtime_seconds = tx.get('seconds', 0)
                                    totals['playtime_live'] += float(watchtime_seconds)
                                    totals['live_watch_seconds'] += float(watchtime_seconds)
                                    
                                    # Extract resources from watchtime
                                    totals['mccc'] += float(tx.get('mccc', 0))
                                    totals['fuel'] += float(tx.get('fuel', 0))
                                    totals['gas'] += float(tx.get('gas', 0))
                                    
                                    # Count viewers (each watchtime transaction represents a viewer)
                                    totals['live_watch_viewers'] += 1
                                    
                                    print(f"   🎥 Watchtime Block #{block.id}: {watchtime_seconds}s, McCC={tx.get('mccc', 0):.6f}")
                    
                    elif block.block_type == 'LIVE_SESSION_SIA':
                        # Process SIA blocks
                        if 'transactions' in data:
                            transactions = data['transactions']
                            for tx in transactions:
                                if isinstance(tx, dict) and tx.get('type') in ['love', 'boost', 'tip']:
                                    totals['live_interactions'] += 1
                                    totals['live_points'] += 1
                                    
                                    # Extract resources from SIA
                                    totals['mccc'] += float(tx.get('mccc', 0))
                                    totals['fuel'] += float(tx.get('fuel', 0))
                                    totals['gas'] += float(tx.get('gas', 0))
                                    
                                    print(f"   💝 SIA Block #{block.id}: {tx.get('type')}, McCC={tx.get('mccc', 0):.6f}")
                    
                    elif block.block_type == 'LIVE_SESSION_SUMMARY':
                        # Process summary blocks for additional metrics
                        totals['live_sessions'] += 1
                        if 'watchtime_breakdown' in data:
                            watchtime_breakdown = data['watchtime_breakdown']
                            totals['live_watch_seconds'] += float(watchtime_breakdown.get('total_seconds', 0))
                            totals['live_watch_viewers'] += int(watchtime_breakdown.get('blocks_count', 0))
                            
                        if 'sia_breakdown' in data:
                            sia_breakdown = data['sia_breakdown']
                            totals['live_interactions'] += int(sia_breakdown.get('total_interactions', 0))
                            totals['live_points'] += float(sia_breakdown.get('total_interactions', 0))
                            
                        if 'session_metrics' in data:
                            session_metrics = data['session_metrics']
                            totals['live_watchers'] += int(session_metrics.get('total_viewers', 0))
                            
                        print(f"   📊 Summary Block #{block.id}: Session completed")
                        
        except Exception as e:
            print(f"Error processing block {block.id}: {e}")
            continue
    
    # Method 2: If no blocks found, try to generate from blockchain transactions
    if len(blocks) == 0 and start_block_id and end_block_id:
        print(f"🔄 No blocks found, trying to generate from transactions...")
        
        # Get blockchain transactions in the range
        try:
            # Try to get transactions by ID range if they exist
            tx_query = text("SELECT * FROM blockchain_transaction WHERE id BETWEEN :start_id AND :end_id ORDER BY id")
            transactions = db.session.execute(tx_query, {"start_id": start_block_id, "end_id": end_block_id}).fetchall()
            
            print(f"📊 Found {len(transactions)} transactions in range {start_block_id}-{end_block_id}")
            
            for tx in transactions:
                try:
                    if tx.data:
                        tx_data = json.loads(tx.data) if isinstance(tx.data, str) else tx.data
                        
                        if isinstance(tx_data, dict):
                            # Extract resource deltas from transaction data
                            totals['mccc'] += float(tx_data.get('McCC', tx_data.get('mccc', 0)))
                            totals['fuel'] += float(tx_data.get('FUEL', tx_data.get('fuel', 0)))
                            totals['gas'] += float(tx_data.get('GAS', tx_data.get('gas', 0)))
                            
                            # Check if it's a listen transaction
                            if tx.tx_type and 'listen' in tx.tx_type.lower():
                                totals['listens'] += 1
                                totals['listens_music'] += 1
                                if 'playtime' in tx_data:
                                    totals['playtime'] += float(tx_data.get('playtime', 0))
                        
                        # Count interaction types
                        if tx.tx_type:
                            if 'interaction' in tx.tx_type.lower():
                                totals['interactions'] += 1
                            elif tx.tx_type.lower() in ['daily', 'generation', 'claim']:
                                totals['claims'] += 1
                
                except Exception as e:
                    print(f"Error processing transaction {tx.id}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error getting transactions: {e}")
    
    # Method 3: Try the 'blocks' table as fallback
    if len(blocks) == 0:
        try:
            if start_block_id and end_block_id:
                blocks_query = text("SELECT * FROM blocks WHERE id BETWEEN :start_id AND :end_id ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_id": start_block_id, "end_id": end_block_id}).fetchall()
            elif start_time and end_time:
                blocks_query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_time": start_time, "end_time": end_time}).fetchall()
            else:
                today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
                today_end = today_start + timedelta(days=1)
                blocks_query = text("SELECT * FROM blocks WHERE timestamp >= :start_time AND timestamp < :end_time ORDER BY id")
                raw_blocks = db.session.execute(blocks_query, {"start_time": today_start, "end_time": today_end}).fetchall()
            
            print(f"📊 Found {len(raw_blocks)} blocks from 'blocks' table")
            
            for block in raw_blocks:
                try:
                    if block.data:
                        data = json.loads(block.data) if isinstance(block.data, str) else block.data
                        
                        if isinstance(data, dict):
                            # Listen summary blocks
                            if 'listen_summary' in data:
                                summary = data['listen_summary']
                                totals['mccc'] += float(summary.get('mccc', 0))
                                totals['fuel'] += float(summary.get('fuel', 0))
                                totals['gas'] += float(summary.get('gas', 0))
                                totals['playtime'] += float(summary.get('playtime', 0))
                                totals['listens'] += 1
                                totals['listens_music'] += 1
                                print(f"   🎵 Block #{block.id} listen_summary: McCC={summary.get('mccc', 0):.6f}")
                            
                            # Generation blocks
                            elif 'rewards' in data:
                                rewards = data['rewards']
                                totals['mccc'] += float(rewards.get('mccc', 0))
                                totals['fuel'] += float(rewards.get('fuel', 0))
                                totals['gas'] += float(rewards.get('gas', 0))
                                totals['itc'] += float(rewards.get('itc', 0))
                                if block.block_type in ['daily', 'generation', 'daily_and_generation']:
                                    totals['claims'] += 1
                            
                            # Interaction blocks
                            elif 'transactions' in data:
                                transactions = data['transactions']
                                if isinstance(transactions, list):
                                    totals['interactions'] += len(transactions)
                                    for tx in transactions:
                                        if isinstance(tx, dict):
                                            totals['mccc'] += float(tx.get('McCC', tx.get('mccc', 0)))
                                            totals['fuel'] += float(tx.get('FUEL', tx.get('fuel', 0)))
                                            totals['gas'] += float(tx.get('GAS', tx.get('gas', 0)))
                                else:
                                    totals['interactions'] += 1
                            
                            # Track block types and process live session data
                            if block.block_type == 'tracks':
                                totals['tracks'] += 1
                            elif block.block_type == 'trades':
                                totals['trades'] += 1
                            elif block.block_type == 'interactions':
                                totals['interactions'] += 1
                            elif block.block_type == 'LIVE_SESSION_WATCHTIME':
                                # Process watchtime blocks
                                totals['live_sessions'] += 1
                                if 'transactions' in data:
                                    transactions = data['transactions']
                                    for tx in transactions:
                                        if isinstance(tx, dict) and tx.get('type') == 'watchtime_update':
                                            # Extract watchtime seconds
                                            watchtime_seconds = tx.get('seconds', 0)
                                            totals['live_watch_seconds'] += float(watchtime_seconds)
                                            
                                            # Extract resources from watchtime
                                            totals['mccc'] += float(tx.get('mccc', 0))
                                            totals['fuel'] += float(tx.get('fuel', 0))
                                            totals['gas'] += float(tx.get('gas', 0))
                                            
                                            # Count viewers (each watchtime transaction represents a viewer)
                                            totals['live_watch_viewers'] += 1
                                            
                                            print(f"   🎥 Watchtime Block #{block.id}: {watchtime_seconds}s, McCC={tx.get('mccc', 0):.6f}")
                            
                            elif block.block_type == 'LIVE_SESSION_SIA':
                                # Process SIA blocks
                                if 'transactions' in data:
                                    transactions = data['transactions']
                                    for tx in transactions:
                                        if isinstance(tx, dict) and tx.get('type') in ['love', 'boost', 'tip']:
                                            totals['live_interactions'] += 1
                                            totals['live_points'] += 1
                                            
                                            # Extract resources from SIA
                                            totals['mccc'] += float(tx.get('mccc', 0))
                                            totals['fuel'] += float(tx.get('fuel', 0))
                                            totals['gas'] += float(tx.get('gas', 0))
                                            
                                            print(f"   💝 SIA Block #{block.id}: {tx.get('type')}, McCC={tx.get('mccc', 0):.6f}")
                            
                            elif block.block_type == 'LIVE_SESSION_SUMMARY':
                                # Process summary blocks for additional metrics
                                totals['live_sessions'] += 1
                                if 'watchtime_breakdown' in data:
                                    watchtime_breakdown = data['watchtime_breakdown']
                                    totals['live_watch_seconds'] += float(watchtime_breakdown.get('total_seconds', 0))
                                    totals['live_watch_viewers'] += int(watchtime_breakdown.get('blocks_count', 0))
                                    
                                if 'sia_breakdown' in data:
                                    sia_breakdown = data['sia_breakdown']
                                    totals['live_interactions'] += int(sia_breakdown.get('total_interactions', 0))
                                    totals['live_points'] += float(sia_breakdown.get('total_interactions', 0))
                                    
                                if 'session_metrics' in data:
                                    session_metrics = data['session_metrics']
                                    totals['live_watchers'] += int(session_metrics.get('total_viewers', 0))
                                    
                                print(f"   📊 Summary Block #{block.id}: Session completed")
                                
                except Exception as e:
                    print(f"Error processing block {block.id}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error accessing 'blocks' table: {e}")
    
    print(f"📈 FINAL TOTALS:")
    print(f"   McCC: {totals['mccc']:.10f}")
    print(f"   FUEL: {totals['fuel']:.10f}")
    print(f"   GAS:  {totals['gas']:.10f}")
    print(f"   Listens: {totals['listens']}")
    print(f"   Playtime: {totals['playtime']:.2f} seconds")
    print(f"   🎥 Live Sessions: {totals['live_sessions']}")
    print(f"   🎥 Live Watch Seconds: {totals['live_watch_seconds']:.2f}")
    print(f"   🎥 Live Watch Viewers: {totals['live_watch_viewers']}")
    print(f"   🎥 Live Watchers: {totals['live_watchers']}")
    print(f"   💝 Live Interactions: {totals['live_interactions']}")
    print(f"   💝 Live Points: {totals['live_points']:.2f}")
    
    return totals

# UPDATE THE SCOREBOARD ROUTE:
# In the in_depth_score_board function, replace:
# today_data = aggregate_daily_data(today_start, today_end)
# With:
# today_data = get_blockchain_scoreboard_data(start_time=today_start, end_time=today_end)
#
# For specific block ranges like #584-#588, you can call:
# specific_data = get_blockchain_scoreboard_data(start_block_id=584, end_block_id=588)
