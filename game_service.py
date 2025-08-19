"""
Unified Game Service - Consolidates all game operations and constants
Replaces scattered logic across app.py, game_logic.py, and poker_engine.py
"""

from flask import session, request, redirect, url_for
from session_manager import SessionManager
from config import PotManager, PlayerStateManager
from game_logic import GameLogicManager
import all_in

# === CONSOLIDATED GAME CONSTANTS ===
# Quick Win #3: All magic numbers centralized here
STARTING_CHIPS = 1000
BLIND_AMOUNT = 10
MAX_AI_ITERATIONS = 100
AI_THINKING_TIME = 2
SHOWDOWN_TIMER = 3
SINGLE_WINNER_TIMER = 3

# Card-related constants
CARDS_PER_HAND = {'texas': 2, 'omaha': 4}

# Timer-related constants
DEFAULT_PAUSE_DURATION = 2
DRAMATIC_PAUSE_THRESHOLD = 1  # Minimum all-in players for dramatic pause

# Betting constants
MIN_RAISE_MULTIPLIER = 2  # Minimum raise = blind_amount * 2
CALL_THRESHOLD = 0.1      # Max percentage of chips for auto-call decisions
RAISE_THRESHOLD = 0.25    # Bet size threshold for raise decisions
FOLD_THRESHOLD = 0.3      # Bet size threshold for fold decisions

class GameService:
    """Central service for all game operations"""
    
    def __init__(self, flask_session):
        self.session_mgr = SessionManager(flask_session)
        self.flask_session = flask_session
    
    def process_human_action_request(self, form_data):
        """
        CRITICAL FIX: Unified human action processing
        Consolidates logic from app.py and game_logic.py
        """
        if not self.session_mgr.has_game_state():
            return self._error_response("No active game", 'index')
        
        game = self.session_mgr.get_game_state()
        game_manager = GameLogicManager(game)
        
        # Extract and validate form data
        action = form_data.get('action', '').strip()
        if not action:
            return self._error_response("No action selected. Please choose an action.", 'game')
        
        # Parse bet amount with better error handling using constants
        bet_amount = self._parse_bet_amount(form_data.get('bet_amount', '0'))
        
        # Validate current player state
        curr_player = game.players[game.current_player]
        if curr_player.is_ai:
            return self._error_response("Cannot process human action for AI player", 'game')
        
        # Enhanced validation chain
        validation_result = self._validate_action_chain(game_manager, curr_player, action, bet_amount)
        if not validation_result['valid']:
            return self._error_response(validation_result['error'], 'game')
        
        # Process the action
        success, message, side_effects = game_manager.process_human_action(action, bet_amount)
        if not success:
            return self._error_response(message, 'game')
        
        # Handle side effects and game state updates
        return self._handle_action_success(game, message, side_effects)
    
    def _validate_action_chain(self, game_manager, player, action, bet_amount):
        """Consolidated validation chain using constants"""
        # Player state validation
        state = PlayerStateManager.get_player_state_summary(player)
        if not state['can_act']:
            return {'valid': False, 'error': f"Player cannot act: {state['display_status']}"}
        
        # All-in validation
        is_valid, error_msg = all_in.validate_action_with_all_in(player, action, game_manager.game)
        if not is_valid:
            return {'valid': False, 'error': error_msg}
        
        # Betting validation using constants
        if action == 'raise':
            min_raise = BLIND_AMOUNT * MIN_RAISE_MULTIPLIER
            if bet_amount < min_raise:
                return {'valid': False, 'error': f"Minimum raise is ${min_raise}"}
        
        # Game logic validation
        is_valid, error_msg, can_proceed = game_manager.validate_player_action(0, action, bet_amount)
        if not is_valid:
            return {'valid': False, 'error': error_msg}
        
        return {'valid': True, 'error': None}
    
    def _parse_bet_amount(self, bet_str):
        """Enhanced bet amount parsing"""
        try:
            bet_str = str(bet_str).strip()
            if bet_str.isdigit():
                return int(bet_str)
            return 0
        except (ValueError, AttributeError):
            return 0
    
    def _handle_action_success(self, game, message, side_effects):
        """Handle successful action processing with constant-based timers"""
        # Update game state
        self.session_mgr.set_game_state(game)
        self.session_mgr.set_message(message)
        
        # Handle special side effects using constants
        if side_effects.get('human_all_in'):
            self.session_mgr.set_human_all_in(True)
        
        if side_effects.get('single_winner'):
            return self._handle_single_winner(message)
        
        if side_effects.get('game_over'):
            return self._handle_game_over(message)
        
        # Advance player if needed
        if side_effects.get('advance_player'):
            game.rotate_player()
        
        return {'success': True, 'redirect': 'game'}
    
    def _handle_single_winner(self, message):
        """Handle single winner scenario using constants"""
        self.session_mgr.set_single_winner_state(message)
        # Use constant for timer duration
        self.session_mgr.start_single_winner_timer(SINGLE_WINNER_TIMER, message)
        return {'success': True, 'redirect': 'game', 'winner_state': True}
    
    def _handle_game_over(self, message):
        """Handle game over scenario"""
        self.session_mgr.clear_game_session_vars()
        self.session_mgr.set_message(message)
        return {'success': True, 'redirect': 'index'}
    
    def _error_response(self, message, redirect_to):
        """Standardized error response"""
        self.session_mgr.set_message(message)
        return {'success': False, 'redirect': redirect_to, 'error': message}
    
    # === NEW: Constants access methods ===
    @staticmethod
    def get_game_constants():
        """Get all game constants for external use"""
        return {
            'STARTING_CHIPS': STARTING_CHIPS,
            'BLIND_AMOUNT': BLIND_AMOUNT,
            'MAX_AI_ITERATIONS': MAX_AI_ITERATIONS,
            'AI_THINKING_TIME': AI_THINKING_TIME,
            'SHOWDOWN_TIMER': SHOWDOWN_TIMER,
            'SINGLE_WINNER_TIMER': SINGLE_WINNER_TIMER,
            'CARDS_PER_HAND': CARDS_PER_HAND,
            'DEFAULT_PAUSE_DURATION': DEFAULT_PAUSE_DURATION,
            'MIN_RAISE_MULTIPLIER': MIN_RAISE_MULTIPLIER
        }
    
    @staticmethod
    def get_cards_per_hand(game_type):
        """Get cards per hand for specific game type"""
        return CARDS_PER_HAND.get(game_type.lower(), 2)
