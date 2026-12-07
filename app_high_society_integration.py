"""
MusicChain High Society Dashboard Integration

This module integrates the Economic Cognition System with the existing MusicChain application.
Add these routes and configurations to your main app.py to enable the High Society Dashboard.
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

# Import the High Society blueprint
from routes.high_society_routes import high_society_bp

def register_high_society_routes(app):
    """
    Register High Society dashboard routes with the Flask app.
    Call this function in your main app.py after app initialization.
    """
    
    @app.route('/high-society')
    @login_required
    def high_society_dashboard():
        """Main High Society Dashboard route"""
        return render_template('high_society_dashboard.html', user_id=current_user.id)
    
    @app.route('/high-society/<int:user_id>')
    @login_required
    def high_society_user_dashboard(user_id):
        """High Society Dashboard for specific user (admin/viewer access)"""
        # Add permission check here if needed
        return render_template('high_society_dashboard.html', user_id=user_id)
    
    # Register the API blueprint
    app.register_blueprint(high_society_bp)
    
    return app


def create_migration_script():
    """
    SQL migration script to create the Economic Cognition System tables.
    Run this script to create the database schema for the chunk attribution system.
    """
    
    migration_sql = """
    -- Economic Cognition System Migration
    -- Create tables for the Tri-Origin Value System (TOVS)
    
    -- Extended User table for Economic Cognition
    CREATE TABLE IF NOT EXISTS chunk_users (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        user_id BIGINT NOT NULL UNIQUE,
        username VARCHAR(20) NOT NULL,
        itc_balance FLOAT DEFAULT 0.0,
        uis_score_cached DECIMAL(24,10) DEFAULT 0,
        uis_rank_percentile FLOAT DEFAULT 0.0,
        total_chunks_owned DECIMAL(24,10) DEFAULT 0,
        activist_dominance FLOAT DEFAULT 0.0,
        creator_dominance FLOAT DEFAULT 0.0,
        chain_dominance FLOAT DEFAULT 0.0,
        itc_influence_efficiency DECIMAL(24,10) DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES user(id),
        INDEX idx_user_id (user_id),
        INDEX idx_username (username)
    );
    
    -- IX3 Events table for raw interaction tracking
    CREATE TABLE IF NOT EXISTS ix3_events (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        user_id BIGINT NOT NULL,
        event_type VARCHAR(64) NOT NULL,
        mc_cc DECIMAL(24,10) DEFAULT 0,
        fuel DECIMAL(24,10) DEFAULT 0,
        gas DECIMAL(24,10) DEFAULT 0,
        track_id BIGINT,
        target_user_id BIGINT,
        weight_raw DECIMAL(24,10) DEFAULT 1.0,
        conversion_rate DECIMAL(24,10) DEFAULT 1.0,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        processed BOOLEAN DEFAULT FALSE,
        chunk_id BIGINT,
        FOREIGN KEY (user_id) REFERENCES chunk_users(id),
        FOREIGN KEY (chunk_id) REFERENCES chunks(id),
        INDEX idx_event_user_timestamp (user_id, timestamp),
        INDEX idx_event_type_processed (event_type, processed)
    );
    
    -- IX3 Blocks table for conversion layer tracking
    CREATE TABLE IF NOT EXISTS ix3_blocks (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        user_id BIGINT NOT NULL,
        block_type VARCHAR(20) NOT NULL,
        mc_cc_in DECIMAL(24,10) DEFAULT 0,
        fuel_cost DECIMAL(24,10) DEFAULT 0,
        gas_cost DECIMAL(24,10) DEFAULT 0,
        itc_out DECIMAL(24,10) DEFAULT 0,
        conversion_rate_snapshot DECIMAL(24,10) DEFAULT 103.0,
        block_hash VARCHAR(64),
        previous_block_id BIGINT,
        subblocks_count INT DEFAULT 0,
        i3_blocks_count INT DEFAULT 0,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        chunk_id BIGINT,
        FOREIGN KEY (user_id) REFERENCES chunk_users(id),
        FOREIGN KEY (chunk_id) REFERENCES chunks(id),
        INDEX idx_block_user (user_id),
        INDEX idx_block_type (block_type),
        INDEX idx_block_timestamp (timestamp)
    );
    
    -- Chunks table for semantic compression layer
    CREATE TABLE IF NOT EXISTS chunks (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        chunk_epoch_id VARCHAR(64) UNIQUE NOT NULL,
        total_itc_at_snapshot DECIMAL(24,10) DEFAULT 0,
        total_ix3_value DECIMAL(24,10) DEFAULT 0,
        total_mc_cc_generated DECIMAL(24,10) DEFAULT 0,
        total_interactions BIGINT DEFAULT 0,
        activation_window_start DATETIME NOT NULL,
        activation_window_end DATETIME NOT NULL,
        chunk_duration_hours INT DEFAULT 24,
        chunk_density_factor DECIMAL(24,10) DEFAULT 1.0,
        decay_applied BOOLEAN DEFAULT FALSE,
        finalization_hash VARCHAR(64),
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        finalized_at DATETIME,
        INDEX idx_chunk_epoch (chunk_epoch_id),
        INDEX idx_window_start (activation_window_start),
        INDEX idx_window_end (activation_window_end)
    );
    
    -- Chunk Attribution table for High Society ownership matrix
    CREATE TABLE IF NOT EXISTS chunk_attribution (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        chunk_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        role VARCHAR(20) NOT NULL,
        contribution_score DECIMAL(24,10) DEFAULT 0,
        share_percent DECIMAL(10,6) DEFAULT 0,
        itc_attributed DECIMAL(24,10) DEFAULT 0,
        events_count INT DEFAULT 0,
        activist_score DECIMAL(24,10) DEFAULT 0,
        creator_score DECIMAL(24,10) DEFAULT 0,
        chain_score DECIMAL(24,10) DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (chunk_id) REFERENCES chunks(id),
        FOREIGN KEY (user_id) REFERENCES chunk_users(id),
        UNIQUE KEY idx_chunk_user_role (chunk_id, user_id, role),
        INDEX idx_chunk_user (chunk_id, user_id),
        INDEX idx_user_role (user_id, role)
    );
    
    -- Governance Snapshots table for anti-circular recalculation prevention
    CREATE TABLE IF NOT EXISTS governance_snapshots (
        id BIGINT PRIMARY KEY AUTO_INCREMENT,
        chunk_id BIGINT UNIQUE NOT NULL,
        total_itc_locked DECIMAL(24,10) DEFAULT 0,
        total_chunks DECIMAL(24,10) DEFAULT 0,
        system_density_factor DECIMAL(24,10) DEFAULT 1.0,
        total_active_users INT DEFAULT 0,
        total_activist_attributions DECIMAL(24,10) DEFAULT 0,
        total_creator_attributions DECIMAL(24,10) DEFAULT 0,
        total_chain_attributions DECIMAL(24,10) DEFAULT 0,
        avg_uis_score DECIMAL(24,10) DEFAULT 0,
        median_itc_balance DECIMAL(24,10) DEFAULT 0,
        gini_coefficient DECIMAL(10,6) DEFAULT 0,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        final_hash VARCHAR(64),
        FOREIGN KEY (chunk_id) REFERENCES chunks(id),
        INDEX idx_chunk_id (chunk_id),
        INDEX idx_timestamp (timestamp)
    );
    
    -- Create initial chunk user profiles for existing users
    INSERT IGNORE INTO chunk_users (user_id, username, itc_balance)
    SELECT id, username, COALESCE(itc_balance, 0) FROM user;
    
    -- Create first chunk window for recent activity
    INSERT IGNORE INTO chunks (
        chunk_epoch_id,
        activation_window_start,
        activation_window_end,
        chunk_duration_hours
    ) VALUES (
        SHA1(CONCAT(NOW(), '-initial-chunk')),
        DATE_SUB(NOW(), INTERVAL 24 HOUR),
        NOW(),
        24
    );
    """
    
    return migration_sql


def setup_event_listeners():
    """
    Setup SQLAlchemy event listeners to automatically track economic activity.
    Call this function after database initialization.
    """
    
    def track_user_interaction(mapper, connection, target):
        """Track user interactions for IX3 events"""
        from chunk_attribution_models import IX3Event
        from economic_flow_engine import economic_engine
        
        # This would be called when user interactions occur
        # Implementation depends on your existing interaction tracking
        pass
    
    def track_itc_generation(mapper, connection, target):
        """Track ITC generation for IX3 blocks"""
        from chunk_attribution_models import IX3Block
        
        # This would be called when ITC is generated
        # Implementation depends on your existing ITC generation logic
        pass
    
    # Register event listeners (uncomment and customize as needed)
    # from sqlalchemy import event
    # event.listen(UserInteraction, 'after_insert', track_user_interaction)
    # event.listen(ITCTransaction, 'after_insert', track_itc_generation)
    
    pass


def create_background_jobs():
    """
    Create background jobs for the Economic Cognition System.
    These jobs should be integrated with your existing task scheduler.
    """
    
    def chunk_formation_job():
        """Background job to create chunks from processed events"""
        from chunk_attribution_models import create_chunk_from_window, IX3Event
        from datetime import datetime, timezone, timedelta
        
        # Get unprocessed events from the last 24 hours
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=24)
        
        unprocessed_count = IX3Event.query.filter(
            IX3Event.timestamp >= start_time,
            IX3Event.timestamp < end_time,
            IX3Event.processed == False
        ).count()
        
        if unprocessed_count >= 100:  # Minimum threshold for chunk creation
            # Create chunk from these events
            chunk = create_chunk_from_window(start_time, end_time)
            
            # Mark events as processed
            IX3Event.query.filter(
                IX3Event.timestamp >= start_time,
                IX3Event.timestamp < end_time,
                IX3Event.processed == False
            ).update({'processed': True, 'chunk_id': chunk.id})
            
            # Calculate attributions and create governance snapshot
            # (Implementation would go here)
            
            return f"Created chunk {chunk.id} with {unprocessed_count} events"
        
        return f"Insufficient events for chunk creation: {unprocessed_count}"
    
    def uis_recalculation_job():
        """Background job to recalculate UIS scores"""
        from chunk_attribution_models import update_user_uis_cache, ChunkUser
        
        # Update UIS scores for all users
        users_updated = 0
        for user in ChunkUser.query.all():
            update_user_uis_cache(user.user_id)
            users_updated += 1
        
        return f"Updated UIS scores for {users_updated} users"
    
    def system_metrics_job():
        """Background job to update system-wide metrics"""
        from chunk_attribution_models import GovernanceSnapshot, Chunk
        from economic_flow_engine import economic_engine
        
        # Create governance snapshot for latest finalized chunk
        latest_chunk = Chunk.query.filter(
            Chunk.finalized_at != None
        ).order_by(Chunk.finalized_at.desc()).first()
        
        if latest_chunk and not GovernanceSnapshot.query.filter_by(chunk_id=latest_chunk.id).first():
            snapshot = create_governance_snapshot(latest_chunk.id)
            return f"Created governance snapshot for chunk {latest_chunk.id}"
        
        return "No new chunks to snapshot"
    
    jobs = {
        'chunk_formation': chunk_formation_job,
        'uis_recalculation': uis_recalculation_job,
        'system_metrics': system_metrics_job
    }
    
    return jobs


# Integration instructions for app.py
INTEGRATION_INSTRUCTIONS = """
To integrate the High Society Dashboard with your existing MusicChain application:

1. Add these imports to your app.py:
   from app_high_society_integration import register_high_society_routes

2. After app initialization, register the routes:
   app = register_high_society_routes(app)

3. Run the database migration:
   - Execute the SQL from create_migration_script()
   - Or use the migration script with your preferred migration tool

4. Add the background jobs to your scheduler:
   from app_high_society_integration import create_background_jobs
   jobs = create_background_jobs()
   # Schedule jobs to run periodically (e.g., every hour for chunk formation)

5. Update your navigation to include the High Society Dashboard:
   Add a link to '/high-society' in your main navigation menu

6. Optional: Setup event listeners for automatic tracking:
   from app_high_society_integration import setup_event_listeners
   setup_event_listeners()

The dashboard will be available at:
- /high-society (for current user)
- /high-society/<user_id> (for specific users, with proper permissions)

API endpoints will be available at:
- /api/high-society/dashboard
- /api/high-society/simulate
- /api/high-society/chunks
- /api/high-society/user/<user_id>/attributions
- /api/high-society/system/metrics
"""

if __name__ == "__main__":
    print("MusicChain High Society Dashboard Integration")
    print("=" * 50)
    print("\nMigration SQL:")
    print(create_migration_script())
    print("\nIntegration Instructions:")
    print(INTEGRATION_INSTRUCTIONS)
