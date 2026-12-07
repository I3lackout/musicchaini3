"""
Backfill script to create missing ActionBlock and BlockModel for Track #6 (RYZED).
"""
import sys
from datetime import datetime, timezone
from app import app
from extensions import db
from blockchain_models import Track, ActionBlock, BlockModel
from action_block_factory import create_track_upload
from action_block_transactions import enrich_action_block_with_transactions

def backfill():
    with app.app_context():
        # Check if already exists
        existing = ActionBlock.query.filter_by(action_type="UPLOAD_TRACK").all()
        for ab in existing:
            payload = ab.payload_json or {}
            if payload.get("track_id") == 6:
                print(f"ActionBlock for Track 6 already exists: ID={ab.id}, BlockNumber={ab.block_number}")
                track = db.session.get(Track, 6)
                track_data = {
                    'track_id': 6,
                    'track_title': track.title if track else 'RYZED',
                    'track_type': getattr(track, 'type', 'song') if track else 'song'
                }
                success = enrich_action_block_with_transactions(ab, track_data, commit=True)
                print(f"Enrichment success: {success}")
                return

        track = db.session.get(Track, 6)
        if not track:
            print("Track #6 not found!")
            return

        print(f"Creating ActionBlock for Track 6: '{track.title}' (User ID: {track.user_id})...")
        action_block = create_track_upload(
            user_id=track.user_id,
            track_id=track.id,
            track_title=track.title,
            cost_breakdown={
                'pia_paid': 3.0,
                'tia_paid': 3.0,
                'fuel_consumed': 0.5,
                'gas_received': 2.25,
                'chain_fee': 0.0,
                'tier': 'Iron'
            },
            resource_deltas={
                'pinteraction': -3.0,
                'tinteraction': -3.0,
                'fuel': -0.5,
                'gas': 2.25
            },
            effects={
                'track_minted': True,
                'track_id': track.id,
                'track_title': track.title,
                'track_type': getattr(track, 'type', 'song'),
                'chain_entry_created': True,
                'genesis_stats_snapshot': True,
                'tier_applied': 'Iron'
            },
            confirmation_data=f"upload_track_{track.id}"
        )
        action_block.created_at = track.uploaded_at or datetime.now(timezone.utc)
        action_block.block_hash = action_block._generate_block_hash()

        db.session.add(action_block)
        db.session.flush()

        print(f"ActionBlock created with ID: {action_block.id}, block_number: {action_block.block_number}")

        # Enrich with transactions
        track_data = {
            'track_id': track.id,
            'track_title': track.title,
            'track_type': getattr(track, 'type', 'song')
        }
        success = enrich_action_block_with_transactions(action_block, track_data, commit=True)
        print(f"Enrichment success: {success}")

        # Verify BlockModel was created by after_insert hook
        bm = BlockModel.query.filter_by(hash=action_block.block_hash).first()
        if bm:
            print(f"✅ BlockModel exists: ID={bm.id}, index={bm.index}, block_type={bm.block_type}")
        else:
            print("⚠️ BlockModel not created by listener, creating manually...")
            last_bm = BlockModel.query.order_by(BlockModel.index.desc()).first()
            next_index = (last_bm.index + 1) if last_bm else 1
            import json
            bm = BlockModel(
                index=next_index,
                timestamp=action_block.created_at,
                data=json.dumps({
                    'action_type': action_block.action_type,
                    'actor_user_id': action_block.actor_user_id,
                    'target_user_id': action_block.target_user_id,
                    'payload': action_block.payload_json,
                    'chain_effects': action_block.chain_effects_json,
                    'actionblock_id': action_block.id,
                    'actionblock_hash': action_block.block_hash,
                    'confirmation_hash': action_block.confirmation_hash,
                    'previous_confirmation_hash': action_block.previous_confirmation_hash
                }),
                previous_hash=action_block.prev_hash,
                hash=action_block.block_hash,
                nonce=action_block.block_number,
                block_type=f'action_{action_block.action_type.lower()}',
                user_id=action_block.actor_user_id
            )
            db.session.add(bm)
            db.session.commit()
            print(f"✅ BlockModel created manually: ID={bm.id}, index={bm.index}")

if __name__ == '__main__':
    backfill()
