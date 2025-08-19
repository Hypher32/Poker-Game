"""
Streamlined Configuration Module - Complete Rewrite for Clean Architecture

Provides centralized constants, utilities, and clean integration points
Eliminates deprecated functionality and provides a single source of truth
"""

import poker_engine
import logging
from typing import Dict, List, Any, Optional, Tuple

logger = logging.getLogger(__name__)

# === CORE GAME CONSTANTS ===
# All game configuration in one place for easy maintenance

# Basic Game Settings
STARTING_CHIPS = 1000
BLIND_AMOUNT = 10
MIN_RAISE_MULTIPLIER = 2

# AI and Timer Settings
MAX_AI_ITERATIONS = 100
AI_THINKING_TIME = 2
SHOWDOWN_TIMER = 3
SINGLE_WINNER_TIMER = 3
DEFAULT_PAUSE_DURATION = 2
DRAMATIC_PAUSE_THRESHOLD = 1

# Game Type Settings
CARDS_PER_HAND = {
    'texas': 2, 
    'omaha': 4
}

# AI Decision Thresholds
CALL_THRESHOLD = 0.1      # Max percentage of chips for auto-call decisions
RAISE_THRESHOLD = 0.25    # Bet size threshold for raise decisions
FOLD_THRESHOLD = 0.3      # Bet size threshold for fold decisions

# === SERIALIZATION UTILITIES ===

def serialize(game) -> Dict[str, Any]:
    """
    Enhanced serialization with proper handling of complex data types
    
    Args:
        game: GameState object
        
    Returns:
        Dict representation suitable for JSON serialization
    """
    # Handle side pots - convert sets to lists for JSON compatibility
    side_pots_serializable = []
    for pot_amount, player_set in getattr(game, 'side_pots', []):
        player_list = list(player_set) if isinstance(player_set, set) else player_set
        side_pots_serializable.append((pot_amount, player_list))
    
    return {
        'players': [{
            'id': p.id,
            'chips': p.chips,
            'folded': p.folded,
            'hand': p.hand,
            'current_bet': p.current_bet,
            'is_ai': p.is_ai,
            'all_in': getattr(p, 'all_in', False)
        } for p in game.players],
        'board': game.board,
        'pot': game.pot,
        'dealer_button': game.dealer_button,
        'small_blind_pos': game.small_blind_pos,
        'big_blind_pos': game.big_blind_pos,
        'current_player': game.current_player,
        'current_bet': game.current_bet,
        'betting_round': game.betting_round,
        'deck': game.deck,
        'blind_amount': game.blind_amount,
        'game_type': game.game_type,
        'raise_occurred': game.raise_occurred,
        'first_to_act': game.first_to_act,
        'side_pots': side_pots_serializable
    }

def deserialize(data: Dict[str, Any]) -> 'poker_engine.GameState':
    """
    Enhanced deserialization with proper data type restoration
    
    Args:
        data: Serialized game state dictionary
        
    Returns:
        Restored GameState object
    """
    game = poker_engine.GameState(
        num_players=len(data['players']),
        starting_chips=STARTING_CHIPS,
        game_type=data.get('game_type', 'omaha')
    )
    
    # Restore basic game attributes
    game.dealer_button = data['dealer_button']
    game.small_blind_pos = data['small_blind_pos']
    game.big_blind_pos = data['big_blind_pos']
    game.current_player = data['current_player']
    game.current_bet = data['current_bet']
    game.betting_round = data['betting_round']
    game.pot = data['pot']
    game.board = data['board']
    game.deck = data['deck']
    game.blind_amount = data['blind_amount']
    game.game_type = data['game_type']
    game.raise_occurred = data.get('raise_occurred', False)
    game.first_to_act = data.get('first_to_act', None)
    
    # Restore side pots - convert lists back to sets
    side_pots_with_sets = []
    for pot_amount, player_list in data.get('side_pots', []):
        player_set = set(player_list) if isinstance(player_list, list) else player_list
        side_pots_with_sets.append((pot_amount, player_set))
    game.side_pots = side_pots_with_sets
    
    # Restore players
    game.players = []
    for pdata in data['players']:
        p = poker_engine.Player(pdata['id'], pdata['chips'], pdata['is_ai'])
        p.hand = pdata['hand']
        p.folded = pdata['folded']
        p.current_bet = pdata['current_bet']
        p.all_in = pdata.get('all_in', False)
        game.players.append(p)
    
    return game

# === BETTING UTILITIES ===

def get_betting_options(player, game) -> Dict[str, Any]:
    """
    Calculate available betting options for a player
    
    Args:
        player: Player object
        game: GameState object
        
    Returns:
        Dict with betting options and constraints
    """
    if player.folded or player.all_in or player.chips <= 0:
        return {
            'can_fold': False,
            'can_check': False,
            'can_call': False,
            'can_raise': False,
            'can_all_in': False,
            'to_call': 0,
            'min_raise': 0,
            'max_raise': 0,
            'reason': f"Player cannot act: {'folded' if player.folded else 'all-in' if player.all_in else 'eliminated'}"
        }
    
    to_call = game.current_bet - player.current_bet
    min_raise = game.blind_amount * MIN_RAISE_MULTIPLIER
    can_check = (to_call == 0)
    
    return {
        'can_fold': True,
        'can_check': can_check,
        'can_call': to_call > 0 and to_call <= player.chips,
        'can_raise': player.chips > min_raise,
        'can_all_in': player.chips > 0,
        'to_call': to_call,
        'min_raise': min_raise,
        'max_raise': player.chips,
    }

# === TEMPLATE CONTEXT PREPARATION ===

def prepare_template_context(game, current_player_id: int, message: str, session_data: Dict) -> Dict[str, Any]:
    """
    Prepare comprehensive template context for rendering
    
    Args:
        game: GameState object
        current_player_id: ID of current player
        message: Current game message
        session_data: Session state dictionary
        
    Returns:
        Dict with all template context variables
    """
    player = game.players[current_player_id]
    betting_options = get_betting_options(player, game)
    
    # Calculate pot totals
    main_pot = game.pot
    side_pot_total = sum(amt for amt, _ in getattr(game, 'side_pots', []))
    grand_total = main_pot + side_pot_total
    
    # Basic context
    context = {
        'game': game,
        'player_hand': player.hand,
        'board': game.board,
        'pot': main_pot,
        'side_pot': side_pot_total,
        'grand_total': grand_total,
        'players': game.players,
        'current_player': game.current_player,
        'betting_round': game.betting_round,
        'message': message,
        'current_bet': game.current_bet,
        'game_type': game.game_type,
        'can_check': betting_options['can_check'],
        'betting_options': betting_options,
    }
    
    # Add session-based states
    context.update({
        'ai_thinking': session_data.get('ai_thinking', False),
        'thinking_player': session_data.get('current_thinking_ai', None),
        'thinking_time_left': session_data.get('thinking_time', 0),
        'show_timer': session_data.get('show_timer', False),
        'showdown_hands': session_data.get('showdown_hands', []),
        'human_all_in': session_data.get('human_all_in', False),
        'reveal_all_cards': session_data.get('reveal_all_cards', False),
        'showdown_waiting': session_data.get('showdown_waiting', False),
        'single_winner_timer': session_data.get('single_winner_timer', False),
        'auto_winner_by_fold': session_data.get('auto_winner_by_fold', None),
    })
    
    # Try to add unified state if available
    try:
        from unified_game_state import get_unified_game_state
        context['unified_state'] = get_unified_game_state(game)
        context['all_in_state'] = context['unified_state'].get('all_in_state', {})
    except ImportError:
        logger.debug("unified_game_state not available for template context")
        context['unified_state'] = {}
        context['all_in_state'] = {}
    
    return context

# === UTILITY FUNCTIONS ===

def get_cards_per_hand(game_type: str) -> int:
    """Get number of cards per hand for game type"""
    return CARDS_PER_HAND.get(game_type.lower(), 2)

def get_game_constants() -> Dict[str, Any]:
    """Get all game constants for external use"""
    return {
        'STARTING_CHIPS': STARTING_CHIPS,
        'BLIND_AMOUNT': BLIND_AMOUNT,
        'MAX_AI_ITERATIONS': MAX_AI_ITERATIONS,
        'AI_THINKING_TIME': AI_THINKING_TIME,
        'SHOWDOWN_TIMER': SHOWDOWN_TIMER,
        'SINGLE_WINNER_TIMER': SINGLE_WINNER_TIMER,
        'CARDS_PER_HAND': CARDS_PER_HAND,
        'MIN_RAISE_MULTIPLIER': MIN_RAISE_MULTIPLIER,
        'CALL_THRESHOLD': CALL_THRESHOLD,
        'RAISE_THRESHOLD': RAISE_THRESHOLD,
        'FOLD_THRESHOLD': FOLD_THRESHOLD,
        'DEFAULT_PAUSE_DURATION': DEFAULT_PAUSE_DURATION,
        'DRAMATIC_PAUSE_THRESHOLD': DRAMATIC_PAUSE_THRESHOLD
    }

def validate_betting_action(player, action: str, bet_amount: int, game) -> Tuple[bool, str]:
    """
    Validate if a betting action is legal
    
    Args:
        player: Player object
        action: Action string ('fold', 'call', 'raise', 'check', 'all_in')
        bet_amount: Bet amount for raises
        game: GameState object
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if player.folded:
        return False, f"Player {player.id} has already folded"
    
    if player.all_in:
        return False, f"Player {player.id} is already all-in"
    
    if player.chips <= 0:
        return False, f"Player {player.id} has no chips"
    
    betting_options = get_betting_options(player, game)
    
    if action == 'check' and not betting_options['can_check']:
        return False, "Cannot check when there's a bet to call"
    
    if action == 'call' and not betting_options['can_call']:
        return False, "Nothing to call or insufficient chips"
    
    if action == 'raise':
        if not betting_options['can_raise']:
            return False, "Cannot raise with current chip stack"
        min_raise = betting_options['min_raise']
        max_raise = betting_options['max_raise']
        if bet_amount < min_raise or bet_amount > max_raise:
            return False, f"Raise must be between ${min_raise} and ${max_raise}"
    
    if action == 'all_in' and not betting_options['can_all_in']:
        return False, "Cannot go all-in with no chips"
    
    return True, ""

# === GAME STATE ANALYSIS ===

def calculate_pot_odds(to_call: int, pot_size: int) -> float:
    """Calculate pot odds as a percentage"""
    if to_call <= 0:
        return 0.0
    total_pot = pot_size + to_call
    return (to_call / total_pot) * 100

def get_player_status_summary(player) -> Dict[str, Any]:
    """Get comprehensive player status"""
    if player.chips <= 0 and not player.all_in:
        status = "eliminated"
        display = "💀 Eliminated"
        can_act = False
    elif player.folded:
        status = "folded"
        display = "❌ Folded"
        can_act = False
    elif player.all_in:
        status = "all_in"
        display = "🔴 All-In"
        can_act = False
    elif player.chips > 0:
        status = "active"
        display = "⚡ Active"
        can_act = True
    else:
        status = "unknown"
        display = "❓ Unknown"
        can_act = False
    
    return {
        'status': status,
        'display': display,
        'can_act': can_act,
        'is_active': status == "active",
        'is_eliminated': status == "eliminated",
        'is_all_in': status == "all_in",
        'is_folded': status == "folded",
        'has_chips': player.chips > 0
    }

# === ERROR HANDLING ===

class ConfigError(Exception):
    """Custom exception for configuration errors"""
    pass

def validate_game_setup(num_players: int, starting_chips: int, game_type: str) -> Tuple[bool, str]:
    """
    Validate game setup parameters
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if num_players < 2:
        return False, "Need at least 2 players"
    if num_players > 8:
        return False, "Maximum 8 players allowed"
    if starting_chips < BLIND_AMOUNT * 10:
        return False, f"Starting chips must be at least {BLIND_AMOUNT * 10}"
    if game_type.lower() not in CARDS_PER_HAND:
        return False, f"Unsupported game type: {game_type}"
    
    return True, ""

# === DEBUGGING UTILITIES ===

def get_debug_info(game) -> Dict[str, Any]:
    """Get comprehensive debug information"""
    if not game:
        return {"error": "No game state"}
    
    return {
        'betting_round': game.betting_round,
        'current_player': game.current_player,
        'current_bet': game.current_bet,
        'pot': game.pot,
        'board': game.board,
        'side_pots': getattr(game, 'side_pots', []),
        'players': [{
            'id': p.id,
            'chips': p.chips,
            'folded': p.folded,
            'all_in': getattr(p, 'all_in', False),
            'current_bet': p.current_bet,
            'is_ai': p.is_ai,
            'status': get_player_status_summary(p)
        } for p in game.players],
        'game_type': game.game_type,
        'dealer_button': game.dealer_button
    }

def log_game_state(game, prefix: str = "GAME_STATE"):
    """Log current game state for debugging"""
    debug_info = get_debug_info(game)
    logger.debug(f"{prefix}: {debug_info}")

if __name__ == "__main__":
    print("🎯 Updated Config Module - Clean Architecture")
    print("✅ Constants consolidated")
    print("✅ Utilities streamlined") 
    print("✅ Template context unified")
    print("✅ Error handling improved")
    print("✅ Debugging utilities added")
    print("🚀 Ready for production use")