# musicchaini3/blueprint_files/on_chain_bp.py
from flask import Blueprint, render_template, session, redirect, url_for

# Create the Blueprint
on_chain_bp = Blueprint('on_chain_bp', __name__, url_prefix='/on_chain')


@on_chain_bp.route('/')
def on_chain():
    """
    On-Chain Mode View
    Displays blockchain-related data, recent track-chain activity,
    and possibly a toggle to go back to off-chain (local) mode.
    """
    chain_status = "Active"  # This can later reflect real chain state
    latest_blocks = []       # Pull this from blockchain models later

    return render_template("onchain.html", chain_status=chain_status, latest_blocks=latest_blocks)                                                                

@on_chain_bp.route('/toggle')
def toggle_onchain():
    """
    Toggles the user's On-Chain mode session flag.
    """
    session['onchain_mode'] = not session.get('onchain_mode', False)
    return redirect(url_for('on_chain_bp.on_chain'))

@on_chain_bp.route('/chunks')
def on_chain_chunks():
    """
    On-Chain Chunks View
    Displays chunk-related blockchain data.
    """
    return render_template("onchain_chunks.html", title="On-Chain - Chunks")

@on_chain_bp.route('/contracts')
def on_chain_contracts():
    """
    On-Chain Contracts View
    Displays smart contract information.
    """
    return render_template("onchain_contracts.html", title="On-Chain - Contracts")

@on_chain_bp.route('/exchanges')
def on_chain_exchanges():
    """
    On-Chain Exchanges View
    Displays exchange and trading information.
    """
    return render_template("onchain_exchanges.html", title="On-Chain - Exchanges")

@on_chain_bp.route('/musicchain-trades')
def on_chain_musicchain_trades():
    """
    On-Chain MusicChain Trades View
    Displays MusicChain-specific trading data.
    """
    return render_template("onchain_trades.html", title="On-Chain - MusicChain Trades")

@on_chain_bp.route('/itc-impact')
def on_chain_itc_impact():
    """
    On-Chain ITC Impact View
    Displays ITC (Inter-Track Communication) impact data.
    """
    return render_template("onchain_itc.html", title="On-Chain - ITC Impact")

@on_chain_bp.route('/upgrades')
def on_chain_upgrades():
    """
    On-Chain Upgrades View
    Displays system upgrade information.
    """
    return render_template("onchain_upgrades.html", title="On-Chain - Upgrades")

@on_chain_bp.route('/governance')
def on_chain_governance():
    """
    On-Chain Governance View
    Displays governance and voting information.
    """
    return render_template("onchain_governance.html", title="On-Chain - Governance")

@on_chain_bp.route('/nodes')
def on_chain_nodes():
    """
    On-Chain Nodes View
    Displays node network information.
    """
    return render_template("onchain_nodes.html", title="On-Chain - Nodes")
