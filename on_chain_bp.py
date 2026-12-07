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


@on_chain_bp.route('/musicchain-trades')
def musicchain_trades():
    """
    MusicChain Trades View
    Displays blockchain trades and transactions.
    """
    return render_template("on_chain/musicchain_trades.html")


@on_chain_bp.route('/nodes')
def nodes():
    """
    Nodes View
    Displays blockchain nodes and network information.
    """
    return render_template("on_chain/nodes.html")


@on_chain_bp.route('/itc-impact')
def itc_impact():
    """
    ITC Impact View
    Displays ITC (Intellectual Token Chain) impact metrics and data.
    """
    return render_template("on_chain/itc_impact.html")


@on_chain_bp.route('/governance')
def governance():
    """
    Governance View
    Displays blockchain governance information and proposals.
    """
    return render_template("on_chain/governance.html")

@on_chain_bp.route('/contracts')
def on_chain_contracts():
    """
    Smart Contracts View
    Displays blockchain smart contracts information.
    """
    return render_template("on_chain/contracts.html")

@on_chain_bp.route('/exchanges')
def on_chain_exchanges():
    """
    Exchanges View
    Displays blockchain exchange information.
    """
    return render_template("on_chain/exchanges.html")

@on_chain_bp.route('/chunks')
def on_chain_chunks():
    """
    Chunks View
    Displays blockchain chunk information.
    """
    return render_template("on_chain/chunks.html")

@on_chain_bp.route('/upgrades')
def on_chain_upgrades():
    """
    Upgrades View
    Displays blockchain upgrade information.
    """
    return render_template("on_chain/upgrades.html")
