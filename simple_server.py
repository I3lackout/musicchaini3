#!/usr/bin/env python3
"""
Simple test server for MusicChain mobile app connection
"""
from flask import Flask, jsonify, request, redirect
from flask_cors import CORS
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Mock blockchain data for testing
def get_mock_blockchain_data():
    return {
        "overview": {
            "total_itcs_display": "42 ITC [With 31-GenesisITC's]",
            "total_itcs": "42",
            "musicchain_balance_itc": "0.000000"
        },
        "blocks": [
            {
                "index": 0,
                "block_type": "genesis-pentablock",
                "hash": "0000genesis123456789abcdef",
                "timestamp": datetime.now().isoformat(),
                "nonce": 12345,
                "previous_hash": "00000000000000000000000000000000",
                "transactions_rel": [
                    {
                        "tx_type": "genesis",
                        "amount": "31",
                        "from_user": "genesis",
                        "to_user": "system",
                        "note": "Genesis ITC creation"
                    }
                ],
                "subblocks": [
                    {
                        "id": "sub_001",
                        "mc_used": 100,
                        "fuel_used": 50,
                        "gas_used": 25
                    }
                ],
                "is_phantom": False,
                "interaction_type": "genesis",
                "username": "genesis"
            },
            {
                "index": 1,
                "block_type": "i3-block",
                "hash": "0000i3block987654321fedcba",
                "timestamp": datetime.now().isoformat(),
                "nonce": 54321,
                "previous_hash": "0000genesis123456789abcdef",
                "transactions_rel": [
                    {
                        "tx_type": "minting",
                        "amount": "1",
                        "from_user": "system",
                        "to_user": "user123",
                        "note": "I3 block mining reward"
                    }
                ],
                "subblocks": [
                    {
                        "id": "sub_002",
                        "mc_used": 150,
                        "fuel_used": 75,
                        "gas_used": 35
                    }
                ],
                "is_phantom": False,
                "interaction_type": "mining",
                "username": "miner456"
            },
            {
                "index": 2,
                "block_type": "itc-subblock",
                "hash": "0000itcsub55555555555555555",
                "timestamp": datetime.now().isoformat(),
                "nonce": 98765,
                "previous_hash": "0000i3block987654321fedcba",
                "transactions_rel": [
                    {
                        "tx_type": "transfer",
                        "amount": "0.5",
                        "from_user": "user123",
                        "to_user": "user789",
                        "note": "ITC transfer"
                    }
                ],
                "subblocks": [
                    {
                        "id": "sub_003",
                        "mc_used": 80,
                        "fuel_used": 40,
                        "gas_used": 20
                    }
                ],
                "is_phantom": False,
                "interaction_type": "transfer",
                "username": "user123"
            }
        ]
    }

@app.route('/', methods=['GET', 'POST'])
def root():
    """Root route - handle both GET and POST requests"""
    if request.method == 'POST':
        # Handle POST requests - return appropriate response
        return jsonify({
            'message': 'POST request received at root',
            'status': 'success',
            'redirect_to': '/api/I3lockchain'
        })
    # GET requests - redirect to blockchain API
    return redirect('/api/I3lockchain')

@app.route('/api/I3lockchain', methods=['GET'])
def I3lockchain_api():
    """
    JSON API endpoint for mobile app to consume blockchain data
    """
    print("=== I3lockchain_api called ===")
    
    try:
        # Return mock data for now
        response_data = get_mock_blockchain_data()
        print(f"Returning {len(response_data['blocks'])} blocks")
        return jsonify(response_data)
        
    except Exception as e:
        print(f"Error in I3lockchain_api: {str(e)}")
        return jsonify({
            'error': str(e),
            'overview': {'total_itcs_display': '0 ITC', 'total_itcs': '0', 'musicchain_balance_itc': '0.000000'},
            'blocks': []
        }), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'server': 'MusicChain Test Server'
    })

if __name__ == '__main__':
    print("🚀 Starting MusicChain Test Server on http://localhost:5000")
    print("📱 Mobile app should connect to: http://localhost:5000/api/I3lockchain")
    print("🔍 Health check available at: http://localhost:5000/health")
    
    app.run(host='0.0.0.0', port=5000, debug=True)
