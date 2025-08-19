import random
from config import BLIND_AMOUNT, MIN_RAISE_MULTIPLIER, CALL_THRESHOLD, RAISE_THRESHOLD, FOLD_THRESHOLD

def get_player_current_bet(game):
    player = game.players[game.current_player]
    return player.current_bet

def get_player_chips(game):
    player = game.players[game.current_player]
    return player.chips

def decide_move(hand, board, game):
    """
    Enhanced heuristic AI for poker betting - now using centralized constants.
    
    Parameters:
    - hand: list of player's hole cards (e.g. ['Ah', 'Kd', 'Qs', 'Jc'])
    - board: list of community cards
    - game: GameState object to access current state
    
    Returns:
    - action: one of ['fold', 'call', 'raise', 'check']
    - bet_amount: integer for raise amount (meaningful only if action == 'raise')
    """
    to_call = game.current_bet - get_player_current_bet(game)
    chips = get_player_chips(game)
    
    # UPDATED: Use centralized constants instead of hardcoded values
    min_raise = max(BLIND_AMOUNT * MIN_RAISE_MULTIPLIER, to_call * 2)
    
    ranks = [card[0] for card in hand]
    high_cards = sum(r >= 'T' for r in ranks)  # 'T'=10, J, Q, K, A
    bluff = False  # Flag for possible bluffing (optional for tracking logic)
    
    # --- Pre-flop logic ---
    if game.betting_round == 'pre-flop':
        # Bluff chance is a little higher pre-flop if no bet to call
        bluff_odds = 0.08 if to_call == 0 else 0.02
        
        # Strong hand: raise or call
        if high_cards >= 2:
            if chips > min_raise and random.random() < 0.80:
                return 'raise', min_raise
            elif chips > to_call:
                return 'call', 0
            else:
                return 'fold', 0
        
        # Weak hand: consider a bluff or fold/call based on to_call
        else:
            if to_call == 0:
                if chips > min_raise and random.random() < bluff_odds:
                    bluff = True
                    return 'raise', min_raise
                return 'check', 0
            # UPDATED: Use CALL_THRESHOLD constant instead of hardcoded 0.1
            elif to_call <= chips * CALL_THRESHOLD:
                if chips > min_raise and random.random() < bluff_odds:
                    bluff = True
                    return 'raise', min_raise
                return 'call', 0
            else:
                return 'fold', 0
    
    # --- Post-flop logic (flop, turn, river) ---
    elif game.betting_round in ['flop', 'turn', 'river']:
        has_high_card = high_cards > 0
        bluff_odds = 0.06  # Lowered, but present
        
        if to_call == 0:
            # Consider bluff raise when everyone checks
            if chips > min_raise and random.random() < bluff_odds:
                bluff = True
                return 'raise', min_raise
            else:
                return 'check', 0
        else:
            # Bet to call; act based on strength and bet size
            # UPDATED: Use RAISE_THRESHOLD constant instead of hardcoded 0.25
            if to_call <= chips * RAISE_THRESHOLD and has_high_card:
                # Value raise rarely with high cards
                if chips > min_raise and random.random() < 0.12:
                    return 'raise', min_raise
                return 'call', 0
            elif not has_high_card:
                # No high card: fold against aggression, but rarely bluff/call small bets
                # UPDATED: Use CALL_THRESHOLD constant instead of hardcoded 0.1
                if to_call < chips * CALL_THRESHOLD and chips > min_raise and random.random() < bluff_odds:
                    bluff = True
                    return 'raise', min_raise
                if random.random() < 0.6:
                    return 'fold', 0
                else:
                    return 'call', 0
            else:
                # High cards, large bet: fold or call, not raising
                # UPDATED: Use FOLD_THRESHOLD constant instead of hardcoded 0.3
                if to_call > chips * FOLD_THRESHOLD:
                    return 'fold', 0
                else:
                    return 'call', 0
    
    # Fallback to check
    return 'check', 0
