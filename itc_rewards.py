# itc_rewards.py

# === PENTABLOCK TYPES ===
block_type_listenings = "listenings"
block_type_interactions = "interactions"
block_type_generations = "generations"
block_type_trades = "trades"
block_type_shop = "shop"
DEFAULT_MINER_ADDRESS = '0x000000SYSTEMI3i'

# === VALUE WEIGHTS ===
VALUE_WEIGHTS = {
    'listenings': {
        'listener_reward': 0.00031,
        'artist_reward': 0.00013,
        'musicchain_fee': 0.000076,
    },
    'interactions': {
        'tia_value': 0.0035,
        'pia_value': 0.0017,
    },
    'generations': {
        'mccc_per_user': 0.00031,
        'pia_per_user': 0.00015,
        'tia_per_user': 0.00018,
        'fuel_per_user': 0.00019,
        'gas_per_user': 0.00016,
    },
    'trades': {
        'energy_per_trade_unit': 0.0066,
        'money_per_trade_unit': 0.0067,
    },
    'shop': {
        'mccc_per_purchase': 0.0081,
        'pia_per_purchase': 0.0052,
        'tia_per_purchase': 0.0057,
        'fuel_per_purchase': 0.0081,
        'gas_per_purchase': 0.0081,
    }
}

# === PENTABLOCK MINING THRESHOLDS ===
PENTABLOCK_THRESHOLDS = {
    'listenings': 1.0,
    'interactions': 1.2,
    'generations': 0.8,
    'trades': 1.5,
    'shop': 1.3
}

# === REWARD CALCULATIONS ===

def calculate_listenings_itc(listenings, weights):
    listener_total = artist_total = musicchain_total = 0
    for listen in listenings:
        duration = listen.get('listen_duration', 0)
        listener_total += duration * weights['listener_reward']
        artist_total += duration * weights['artist_reward']
        musicchain_total += duration * weights['musicchain_fee']
    return {
        'listener_itc': listener_total,
        'artist_itc': artist_total,
        'musicchain_itc': musicchain_total
    }

def calculate_interactions_itc(interactions, weights):
    tia_total = pia_total = 0
    for inter in interactions:
        if inter.get('type') == 'tia':
            tia_total += weights['tia_value']
        elif inter.get('type') == 'pia':
            pia_total += weights['pia_value']
    return {
        'tia_itc': tia_total,
        'pia_itc': pia_total
    }

def calculate_generations_itc(generation_data, weights):
    user_count = generation_data.get('online_users', 0)
    return {
        'mccc': user_count * weights['mccc_per_user'],
        'pia': user_count * weights['pia_per_user'],
        'tia': user_count * weights['tia_per_user'],
        'fuel': user_count * weights['fuel_per_user'],
        'gas': user_count * weights['gas_per_user']
    }

def calculate_trades_itc(trades, weights):
    energy_total = money_total = 0
    for trade in trades:
        amount = trade.get('amount', 0)
        energy_total += amount * weights['energy_per_trade_unit']
        money_total += amount * weights['money_per_trade_unit']
    return {
        'energy_itc': energy_total,
        'money_itc': money_total
    }

def calculate_shop_itc(shop_purchases, weights):
    pia_total = sum(weights['pia_per_purchase'] for _ in shop_purchases)
    return {'pia_itc': pia_total}

def calculate_total_itc(pentablock, weights=VALUE_WEIGHTS):
    listenings = pentablock.listenings_block.data if pentablock.listenings_block else []
    interactions = pentablock.interactions_block.data if pentablock.interactions_block else []
    generations = pentablock.generations_block.data if pentablock.generations_block else {}
    trades = pentablock.trades_block.data if pentablock.trades_block else []
    shop = pentablock.shop.data if pentablock.shop else []

    listening_itc = calculate_listenings_itc(listenings, weights['listenings'])
    interaction_itc = calculate_interactions_itc(interactions, weights['interactions'])
    generation_itc = calculate_generations_itc(generations, weights['generations'])
    trades_itc = calculate_trades_itc(trades, weights['trades'])
    shop_itc = calculate_shop_itc(shop, weights['shop'])

    total_itc = {
        'listener': listening_itc['listener_itc'],
        'artist': listening_itc['artist_itc'],
        'musicchain': listening_itc['musicchain_itc'],
        'tia': interaction_itc['tia_itc'] + generation_itc['tia'],
        'pia': interaction_itc['pia_itc'] + generation_itc['pia'] + shop_itc['pia_itc'],
        'mccc': generation_itc['mccc'],
        'fuel': generation_itc['fuel'],
        'gas': generation_itc['gas'],
        'energy': trades_itc['energy_itc'],
        'money': trades_itc['money_itc']
    }

    user_count = generations.get('online_users', 1)
    multiplier = 1 + (user_count / 10000)
    for k in total_itc:
        total_itc[k] *= multiplier

    return total_itc
