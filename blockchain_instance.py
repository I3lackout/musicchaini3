# Lazy initialization to avoid circular import
blockchain = None

def get_blockchain():
    global blockchain
    if blockchain is None:
        from blockchain_base import Blockchaini3
        blockchain = Blockchaini3()
    return blockchain
