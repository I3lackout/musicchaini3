#!/usr/bin/env python3
"""
Add Cash Claim API Endpoints to app.py
These endpoints provide access to cash claim data for the scoreboard
"""

def add_cash_claim_api_endpoints():
    """
    Add API endpoints for cash claim data to app.py
    """
    
    api_code = '''
# Add these API endpoints to app.py

@app.route("/api/cash-claims/daily", methods=["GET"])
@login_required
def get_daily_cash_claims():
    """Get daily cash claim statistics"""
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import text
    
    try:
        # Get date from query parameter or default to today
        date_str = request.args.get('date')
        if date_str:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        else:
            target_date = datetime.now(timezone.utc).date()
        
        start_time = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        end_time = start_time + timedelta(days=1)
        
        # Get cash claim data
        cash_totals = aggregate_cash_claim_data(start_time, end_time)
        
        return jsonify({
            "date": target_date.isoformat(),
            "cash_claims": {
                "daily": {
                    "count": cash_totals["claims_daily"],
                    "mccc": cash_totals["claims_mccc_daily"],
                    "fuel": cash_totals["claims_fuel_daily"],
                    "gas": cash_totals["claims_gas_daily"]
                },
                "generation": {
                    "count": cash_totals["claims_generation"],
                    "mccc": cash_totals["claims_mccc_generation"],
                    "fuel": cash_totals["claims_fuel_generation"],
                    "gas": cash_totals["claims_gas_generation"]
                },
                "combined": {
                    "count": cash_totals["claims_combined"],
                    "mccc": cash_totals["claims_mccc_combined"],
                    "fuel": cash_totals["claims_fuel_combined"],
                    "gas": cash_totals["claims_gas_combined"]
                },
                "totals": {
                    "total_claims": cash_totals["claims_daily"] + cash_totals["claims_generation"] + cash_totals["claims_combined"],
                    "total_mccc": cash_totals["claims_mccc_daily"] + cash_totals["claims_mccc_generation"] + cash_totals["claims_mccc_combined"],
                    "total_fuel": cash_totals["claims_fuel_daily"] + cash_totals["claims_fuel_generation"] + cash_totals["claims_fuel_combined"],
                    "total_gas": cash_totals["claims_gas_daily"] + cash_totals["claims_gas_generation"] + cash_totals["claims_gas_combined"]
                }
            }
        })
        
    except Exception as e:
        app.logger.error(f"Error in get_daily_cash_claims: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/cash-claims/weekly", methods=["GET"])
@login_required
def get_weekly_cash_claims():
    """Get weekly cash claim statistics"""
    from datetime import datetime, timezone, timedelta
    
    try:
        # Get week number from query parameter or default to current week
        week_str = request.args.get('week')
        if week_str:
            year, week = map(int, week_str.split('-W'))
            target_date = datetime.strptime(f'{year} {week} 1', "%Y %W %w")
        else:
            target_date = datetime.now(timezone.utc).date()
        
        # Calculate week start and end
        week_start = target_date - timedelta(days=target_date.weekday())
        week_end = week_start + timedelta(days=7)
        
        # Get data for each day of the week
        weekly_data = []
        daily_totals = {
            "daily": {"count": 0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0},
            "generation": {"count": 0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0},
            "combined": {"count": 0, "mccc": 0.0, "fuel": 0.0, "gas": 0.0}
        }
        
        for i in range(7):
            day = week_start + timedelta(days=i)
            start_time = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc)
            end_time = start_time + timedelta(days=1)
            
            cash_totals = aggregate_cash_claim_data(start_time, end_time)
            
            daily_data = {
                "date": day.isoformat(),
                "daily": {
                    "count": cash_totals["claims_daily"],
                    "mccc": cash_totals["claims_mccc_daily"],
                    "fuel": cash_totals["claims_fuel_daily"],
                    "gas": cash_totals["claims_gas_daily"]
                },
                "generation": {
                    "count": cash_totals["claims_generation"],
                    "mccc": cash_totals["claims_mccc_generation"],
                    "fuel": cash_totals["claims_fuel_generation"],
                    "gas": cash_totals["claims_gas_generation"]
                },
                "combined": {
                    "count": cash_totals["claims_combined"],
                    "mccc": cash_totals["claims_mccc_combined"],
                    "fuel": cash_totals["claims_fuel_combined"],
                    "gas": cash_totals["claims_gas_combined"]
                }
            }
            
            weekly_data.append(daily_data)
            
            # Add to weekly totals
            for claim_type in daily_totals:
                daily_totals[claim_type]["count"] += cash_totals[f"claims_{claim_type}"]
                daily_totals[claim_type]["mccc"] += cash_totals[f"claims_mccc_{claim_type}"]
                daily_totals[claim_type]["fuel"] += cash_totals[f"claims_fuel_{claim_type}"]
                daily_totals[claim_type]["gas"] += cash_totals[f"claims_gas_{claim_type}"]
        
        return jsonify({
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "daily_data": weekly_data,
            "weekly_totals": daily_totals
        })
        
    except Exception as e:
        app.logger.error(f"Error in get_weekly_cash_claims: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/cash-claims/scoreboard", methods=["GET"])
@login_required
def get_cash_claim_scoreboard():
    """Get cash claim data for scoreboard integration"""
    from datetime import datetime, timezone, timedelta
    
    try:
        # Get time range from query parameters
        days = int(request.args.get('days', 7))
        end_date = datetime.now(timezone.utc).date()
        start_date = end_date - timedelta(days=days-1)
        
        scoreboard_data = []
        
        for i in range(days):
            date = start_date + timedelta(days=i)
            start_time = datetime.combine(date, datetime.min.time()).replace(tzinfo=timezone.utc)
            end_time = start_time + timedelta(days=1)
            
            cash_totals = aggregate_cash_claim_data(start_time, end_time)
            
            day_data = {
                "date": date.isoformat(),
                "claims_daily": cash_totals["claims_daily"],
                "claims_generation": cash_totals["claims_generation"],
                "claims_combined": cash_totals["claims_combined"],
                "claims_mccc_daily": cash_totals["claims_mccc_daily"],
                "claims_mccc_generation": cash_totals["claims_mccc_generation"],
                "claims_mccc_combined": cash_totals["claims_mccc_combined"],
                "claims_fuel_daily": cash_totals["claims_fuel_daily"],
                "claims_fuel_generation": cash_totals["claims_fuel_generation"],
                "claims_fuel_combined": cash_totals["claims_fuel_combined"],
                "claims_gas_daily": cash_totals["claims_gas_daily"],
                "claims_gas_generation": cash_totals["claims_gas_generation"],
                "claims_gas_combined": cash_totals["claims_gas_combined"],
                "total_claims": cash_totals["claims_daily"] + cash_totals["claims_generation"] + cash_totals["claims_combined"],
                "total_mccc": cash_totals["claims_mccc_daily"] + cash_totals["claims_mccc_generation"] + cash_totals["claims_mccc_combined"],
                "total_fuel": cash_totals["claims_fuel_daily"] + cash_totals["claims_fuel_generation"] + cash_totals["claims_fuel_combined"],
                "total_gas": cash_totals["claims_gas_daily"] + cash_totals["claims_gas_generation"] + cash_totals["claims_gas_combined"]
            }
            
            scoreboard_data.append(day_data)
        
        return jsonify({
            "period": f"{days} days",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "data": scoreboard_data
        })
        
    except Exception as e:
        app.logger.error(f"Error in get_cash_claim_scoreboard: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/cash-claims/user/<int:user_id>", methods=["GET"])
@login_required
def get_user_cash_claims(user_id):
    """Get cash claim history for a specific user"""
    from sqlalchemy import text
    
    try:
        # Get time range from query parameters
        days = int(request.args.get('days', 30))
        start_time = datetime.now(timezone.utc) - timedelta(days=days)
        
        query = text("""
            SELECT id, block_type, data, timestamp 
            FROM blocks 
            WHERE timestamp >= :start_time
            AND block_type IN ('daily', 'generation', 'daily_and_generation')
            AND creator_id = :user_id
            ORDER BY timestamp DESC
        """)
        
        blocks = db.session.execute(query, {
            'start_time': start_time,
            'user_id': user_id
        }).fetchall()
        
        user_claims = []
        for block in blocks:
            try:
                data = json.loads(block.data) if isinstance(block.data, str) else block.data
                
                if isinstance(data, dict) and 'rewards' in data:
                    rewards = data.get('rewards', {})
                    daily_rewards = rewards.get('daily', {})
                    generation_rewards = rewards.get('generation', {})
                    total_rewards = rewards.get('total', {})
                    
                    claim_data = {
                        "block_id": block.id,
                        "timestamp": block.timestamp.isoformat(),
                        "block_type": block.block_type,
                        "tier": data.get('tier', 'Unknown'),
                        "rewards": {
                            "daily": daily_rewards,
                            "generation": generation_rewards,
                            "total": total_rewards
                        }
                    }
                    
                    user_claims.append(claim_data)
                    
            except Exception as e:
                print(f"Error processing user claim block {block.id}: {e}")
                continue
        
        return jsonify({
            "user_id": user_id,
            "period_days": days,
            "claims": user_claims,
            "total_claims": len(user_claims)
        })
        
    except Exception as e:
        app.logger.error(f"Error in get_user_cash_claims: {e}")
        return jsonify({"error": str(e)}), 500
'''
    
    with open('cash_claim_api_endpoints_code.py', 'w') as f:
        f.write(api_code)
    
    print("Created cash claim API endpoints code")
    return api_code

def main():
    """Main function to generate API endpoints"""
    
    print("Creating Cash Claim API Endpoints...")
    print("=" * 40)
    
    add_cash_claim_api_endpoints()
    
    print("\nAPI Endpoints Created:")
    print("1. GET /api/cash-claims/daily - Daily cash claim statistics")
    print("2. GET /api/cash-claims/weekly - Weekly cash claim statistics") 
    print("3. GET /api/cash-claims/scoreboard - Scoreboard cash claim data")
    print("4. GET /api/cash-claims/user/<id> - User cash claim history")
    print("\nNext step: Add these endpoints to app.py")

if __name__ == "__main__":
    main()
