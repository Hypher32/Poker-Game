"""
Session Management Module for Poker Game - ENHANCED: Includes moved app.py functionality

Centralizes all session-related operations including form processing, state transitions, and auto-advancement
"""

from config import serialize, deserialize, AI_THINKING_TIME, SHOWDOWN_TIMER, SINGLE_WINNER_TIMER
import time
import re
import logging

logger = logging.getLogger(__name__)

class SimpleTimer:
    """Simplified unified timer management - replaces complex TimerManager"""
    
    def __init__(self, session):
        self.session = session
    
    def start(self, timer_type, duration, player_id=None, message=None):
        """Start any timer type with unified interface"""
        self.session[f'{timer_type}_timer'] = {
            'start': time.time(),
            'duration': duration,
            'player_id': player_id,
            'message': message or self._default_message(timer_type, player_id)
        }
        
        self.session['active_timer'] = timer_type
        return True
    
    def get_remaining(self, timer_type):
        """Get remaining time for specific timer"""
        timer = self.session.get(f'{timer_type}_timer')
        if not timer: return 0
        elapsed = time.time() - timer['start']
        return max(0, timer['duration'] - elapsed)
    
    def get_active(self):
        """Get active timer info or None"""
        active_type = self.session.get('active_timer')
        if not active_type: return None
        remaining = self.get_remaining(active_type)
        if remaining <= 0:
            self.clear(active_type)
            return None
        
        timer = self.session[f'{active_type}_timer']
        return {
            'type': active_type,
            'remaining_time': int(remaining),
            'player_id': timer.get('player_id'),
            'message': timer.get('message')
        }
    
    def is_active(self, timer_type=None):
        """Check if timer is active"""
        if timer_type:
            return self.get_remaining(timer_type) > 0
        return self.get_active() is not None
    
    def clear(self, timer_type):
        """Clear specific timer"""
        self.session.pop(f'{timer_type}_timer', None)
        if self.session.get('active_timer') == timer_type:
            self.session.pop('active_timer', None)
    
    def clear_all(self):
        """Clear all timers"""
        for key in list(self.session.keys()):
            if key.endswith('_timer') or key == 'active_timer':
                self.session.pop(key, None)
    
    def _default_message(self, timer_type, player_id):
        """Simple default messages"""
        messages = {
            'ai_thinking': f"Player {player_id} is thinking..." if player_id else "AI is thinking...",
            'showdown': "Showdown results...",
            'single_winner': "Hand complete!"
        }
        return messages.get(timer_type, "Timer active...")

class SessionManager:
    """
    ENHANCED: Centralized session management with moved app.py functionality
    
    Now includes:
    - Form processing and validation
    - Action side effect handling  
    - Auto-advancement logic
    - All original session management features
    """
    
    def __init__(self, session):
        self.session = session
        self.timer = SimpleTimer(session)
    
    # === Core Session State Management ===
    
    def set_game_state(self, game):
        """Store the game state in session"""
        self.session['game_state'] = serialize(game)
    
    def get_game_state(self):
        """Retrieve and deserialize game state from session"""
        if 'game_state' not in self.session:
            return None
        return deserialize(self.session['game_state'])
    
    def has_game_state(self):
        """Check if game state exists in session"""
        return 'game_state' in self.session
    
    # === Message Management ===
    
    def set_message(self, message):
        """Set a message for display"""
        self.session['message'] = message
    
    def get_message(self, default=''):
        """Get and remove message from session"""
        return self.session.pop('message', default)
    
    def peek_message(self, default=''):
        """Get message without removing it"""
        return self.session.get('message', default)
    
    # === NEW: FORM PROCESSING METHODS (moved from app.py) ===
    
    def extract_action_from_form(self, form_data):
        """
        MOVED FROM APP.PY: Extract and validate action from form data
        """
        # Try direct action field first
        action = form_data.get('action', '').strip().lower()
        if action:
            return action
        
        # Try alternative field names
        for key in ['player_action', 'move', 'choice']:
            if key in form_data:
                action = form_data.get(key, '').strip().lower()
                if action:
                    return action
        
        # Try extracting from form values
        valid_actions = ['fold', 'call', 'raise', 'check', 'all_in']
        for key, value in form_data.items():
            if value.strip().lower() in valid_actions:
                return value.strip().lower()
        
        return None
    
    def parse_bet_amount(self, bet_str):
        """
        MOVED FROM APP.PY: Parse and validate bet amount from form
        """
        if not bet_str:
            return 0
        
        bet_str = str(bet_str).strip()
        
        # Simple integer check first
        if bet_str.isdigit():
            return int(bet_str)
        
        # Extract numbers from string
        numbers = re.findall(r'\d+', bet_str)
        return int(numbers[0]) if numbers else 0
    
    def validate_action_request(self, form_data, current_player):
        """
        NEW: Complete validation of human action request
        Combines form processing with player validation
        """
        action = self.extract_action_from_form(form_data)
        bet_amount = self.parse_bet_amount(form_data.get('bet_amount', '0'))
        
        if not action:
            return False, "No action selected. Please choose an action.", None, None
        
        if current_player.is_ai:
            return False, "ERROR: Not your turn!", None, None
            
        return True, "", action, bet_amount
    
    # === NEW: SIDE EFFECT PROCESSING (moved from app.py) ===
    
    def handle_action_side_effects(self, game, side_effects, action):
        """
        MOVED FROM APP.PY: Handle all session state changes from game actions
        """
        if side_effects.get('human_all_in'):
            self.set_human_all_in(True)
        
        if side_effects.get('reveal_all_cards'):
            self.session['reveal_all_cards'] = True
        
        # Check for unified single winner flag
        if side_effects.get('skip_fallback_logic') or side_effects.get('single_winner'):
            return 'single_winner'
        
        if side_effects.get('game_over'):
            self.clear_game_session_vars()
            return 'game_over'
        
        # Only advance player if not a single winner scenario
        if side_effects.get('advance_player') and action != 'fold':
            game.rotate_player()
        
        return 'continue'
    
    def process_game_flow_transition(self, game, result_type, message):
        """
        NEW: Handle game flow transitions (single winner, game over, etc.)
        """
        if result_type == 'single_winner':
            self.set_single_winner_state(message)
            return 'single_winner_template'
        elif result_type == 'game_over':
            self.clear_game_session_vars()
            return 'redirect_index'
        elif result_type == 'continue':
            # Standard game continuation
            return 'continue_game'
        
        return 'unknown_transition'
    
    # === NEW: AUTO-ADVANCEMENT LOGIC (moved from app.py) ===
    
    def should_auto_advance_after_showdown(self, game):
        """
        MOVED FROM APP.PY: Check if showdown timer expired and should auto-advance
        """
        if self.is_showdown_waiting() and not self.is_timer_active('showdown'):
            return True, self._determine_advancement_type(game)
        return False, None
    
    def _determine_advancement_type(self, game):
        """
        NEW: Determine how to advance (new hand, game over, elimination)
        """
        human_player = game.players[0]
        players_with_chips = [p for p in game.players if p.chips > 0]
        
        if human_player.chips <= 0:
            return 'human_eliminated'
        elif len(players_with_chips) < 2:
            return 'game_complete'
        else:
            return 'new_hand'
    
    def handle_auto_advancement(self, game_manager, advancement_type):
        """
        FIXED: Handle auto-advancement based on type
        Uses self instead of game_manager.session_mgr
        """
        if advancement_type == 'human_eliminated':
            self.clear_game_session_vars()  # FIXED: Use self instead of game_manager.session_mgr
            self.set_message("You have been eliminated! Game over.")
            return {'success': True, 'redirect': 'index'}
        
        elif advancement_type == 'game_complete':
            self.clear_game_session_vars()  # FIXED: Use self instead of game_manager.session_mgr
            self.set_message("Game complete!")
            return {'success': True, 'redirect': 'index'}
        
        elif advancement_type == 'new_hand':
            self.clear_hand_session_vars()  # FIXED: Use self instead of game_manager.session_mgr
            success, start_message = game_manager.start_new_hand()
            if success:
                self.set_game_state(game_manager.game)  # FIXED: Use self instead of game_manager.session_mgr
                self.set_message(f"New hand started. {start_message}")
                return {'success': True, 'redirect': 'game'}
        
        return {'success': False, 'redirect': 'game'}
    
    # === Simplified Timer Interface - UPDATED: Using constants ===
    
    def start_ai_thinking(self, player_id, thinking_time=None):
        """Start AI thinking timer using constants"""
        if thinking_time is None:
            thinking_time = AI_THINKING_TIME
        return self.timer.start('ai_thinking', thinking_time, player_id)
    
    def start_showdown_timer(self, duration=None, message=None):
        """Start showdown display timer using constants"""
        if duration is None:
            duration = SHOWDOWN_TIMER
        return self.timer.start('showdown', duration, message=message)
    
    def start_single_winner_timer(self, duration=None, message=None):
        """Start single winner display timer using constants"""
        if duration is None:
            duration = SINGLE_WINNER_TIMER
        return self.timer.start('single_winner', duration, message=message)
    
    def get_active_timer_info(self):
        """Get information about currently active timer"""
        return self.timer.get_active()
    
    def is_timer_active(self, timer_type=None):
        """Check if any timer or specific timer type is active"""
        return self.timer.is_active(timer_type)
    
    def clear_timer(self, timer_type):
        """Clear specific timer"""
        self.timer.clear(timer_type)
    
    def clear_all_timers(self):
        """Clear all timers"""
        self.timer.clear_all()
    
    # === Legacy Timer Methods (Backward Compatibility) ===
    
    def clear_ai_thinking(self):
        """Clear AI thinking timer (legacy method)"""
        self.timer.clear('ai_thinking')
    
    def is_ai_thinking(self):
        """Check if AI is currently thinking (legacy method)"""
        return self.timer.is_active('ai_thinking')
    
    def get_thinking_ai(self):
        """Get the ID of the currently thinking AI (legacy method)"""
        timer_info = self.timer.get_active()
        if timer_info and timer_info['type'] == 'ai_thinking':
            return timer_info.get('player_id')
        return None
    
    def get_thinking_time(self):
        """Get remaining thinking time (legacy method)"""
        return self.timer.get_remaining('ai_thinking')
    
    def set_show_timer(self, show=True):
        """Set timer display state (legacy method) - UPDATED: Using constants"""
        if show and not self.is_timer_active():
            self.start_showdown_timer(SHOWDOWN_TIMER)
        elif not show:
            self.clear_all_timers()
    
    def should_show_timer(self):
        """Check if timer should be shown (legacy method)"""
        return self.is_timer_active()
    
    def clear_show_timer(self):
        """Clear timer display state (legacy method)"""
        self.clear_all_timers()
    
    # === Game Flow State Management - UPDATED: Using constants ===
    
    def set_showdown_waiting(self, waiting=True):
        """Set showdown waiting state"""
        self.session['showdown_waiting'] = waiting
        if waiting:
            self.start_showdown_timer(SHOWDOWN_TIMER, "Showdown results...")
    
    def is_showdown_waiting(self):
        """Check if waiting for showdown"""
        return self.session.get('showdown_waiting', False)
    
    def clear_showdown_waiting(self):
        """Clear showdown waiting state"""
        self.session.pop('showdown_waiting', None)
        self.clear_timer('showdown')
    
    # === Winner State Management - UPDATED: Using constants ===
    
    def set_single_winner_state(self, message):
        """Standardized way to set single winner state"""
        self.session['showdown_waiting'] = True
        self.session['winner_message'] = message
        self.start_single_winner_timer(SINGLE_WINNER_TIMER, message)
    
    def is_single_winner_timer(self):
        """Check if single winner timer is active"""
        return self.timer.is_active('single_winner')
    
    def get_winner_message(self):
        """Get winner message"""
        return self.session.get('winner_message', '')
    
    def clear_winner_state(self):
        """Clear winner-related state"""
        self.session.pop('winner_message', None)
        self.clear_timer('single_winner')
    
    # === Player State Management ===
    
    def set_human_all_in(self, all_in=True):
        """Set human all-in state"""
        self.session['human_all_in'] = all_in
    
    def is_human_all_in(self):
        """Check if human player is all-in"""
        return self.session.get('human_all_in', False)
    
    def clear_human_all_in(self):
        """Clear human all-in state"""
        self.session.pop('human_all_in', None)
    
    def set_game_over(self, game_over=True):
        """Set game over state"""
        self.session['game_over'] = game_over
    
    def is_game_over(self):
        """Check if game is over"""
        return self.session.get('game_over', False)
    
    def clear_game_over(self):
        """Clear game over state"""
        self.session.pop('game_over', None)
    
    # === Batch Clear Operations ===
    
    def clear_hand_session_vars(self):
        """Clear session variables specific to current hand"""
        vars_to_clear = ['showdown_waiting', 'winner_message', 'reveal_all_cards']
        for var in vars_to_clear:
            self.session.pop(var, None)
        self.clear_all_timers()
    
    def clear_game_session_vars(self):
        """Clear all game-related session variables"""
        vars_to_clear = [
            'game_state', 'showdown_waiting', 'winner_message',
            'human_all_in', 'game_over', 'message', 'reveal_all_cards'
        ]
        
        for var in vars_to_clear:
            self.session.pop(var, None)
        self.clear_all_timers()
    
    def clear_ui_states(self):
        """Clear UI-specific states while preserving game state"""
        ui_vars = [
            'showdown_waiting', 'winner_message',
            'human_all_in', 'game_over', 'message', 'reveal_all_cards'
        ]
        
        for var in ui_vars:
            self.session.pop(var, None)
        self.clear_all_timers()
    
    # === NEW: ERROR HANDLING AND VALIDATION ===
    
    def validate_session_state(self):
        """
        NEW: Validate session state consistency
        """
        validation_results = {
            'is_valid': True,
            'warnings': [],
            'errors': []
        }
        
        # Check for required session components
        if self.has_game_state():
            game = self.get_game_state()
            if not game:
                validation_results['errors'].append("Game state exists but cannot be deserialized")
                validation_results['is_valid'] = False
        
        # Check timer consistency
        if self.is_showdown_waiting() and not self.is_timer_active('showdown'):
            validation_results['warnings'].append("Showdown waiting but no showdown timer active")
        
        # Check for conflicting states
        if self.is_human_all_in() and self.is_game_over():
            validation_results['warnings'].append("Both human_all_in and game_over flags set")
        
        return validation_results
    
    def recover_from_session_error(self):
        """
        NEW: Attempt to recover from session state errors
        """
        logger.warning("Attempting session state recovery")
        
        # Clear potentially corrupted states
        corrupted_vars = ['showdown_waiting', 'winner_message', 'reveal_all_cards']
        for var in corrupted_vars:
            self.session.pop(var, None)
        
        # Clear all timers
        self.clear_all_timers()
        
        # Keep game state and basic player states if they seem valid
        try:
            if self.has_game_state():
                game = self.get_game_state()
                if game and hasattr(game, 'players'):
                    logger.info("Game state preserved during recovery")
                    return True
        except Exception as e:
            logger.error(f"Could not preserve game state during recovery: {e}")
            self.clear_game_session_vars()
        
        return False
    
    # === Session State Utilities ===
    
    def get_session_summary(self):
        """ENHANCED: Get a summary of current session state (useful for debugging)"""
        active_timer = self.get_active_timer_info()
        
        return {
            'has_game_state': self.has_game_state(),
            'active_timer': active_timer['type'] if active_timer else None,
            'timer_remaining': active_timer['remaining_time'] if active_timer else 0,
            'showdown_waiting': self.is_showdown_waiting(),
            'single_winner_timer': self.is_single_winner_timer(),
            'human_all_in': self.is_human_all_in(),
            'game_over': self.is_game_over(),
            'has_message': bool(self.peek_message()),
            'reveal_all_cards': self.session.get('reveal_all_cards', False),
            'session_keys': list(self.session.keys())  # For debugging
        }
    
    def reset_to_clean_state(self):
        """Reset session to a clean state for new game"""
        self.clear_game_session_vars()
    
    # === NEW: INTEGRATION HELPERS ===
    
    def prepare_template_context_additions(self):
        """
        NEW: Prepare session-related template context additions
        """
        return {
            'ai_thinking': self.is_ai_thinking(),
            'thinking_player': self.get_thinking_ai(),
            'thinking_time_left': self.get_thinking_time(),
            'show_timer': self.should_show_timer(),
            'showdown_waiting': self.is_showdown_waiting(),
            'single_winner_timer': self.is_single_winner_timer(),
            'human_all_in': self.is_human_all_in(),
            'game_over': self.is_game_over(),
            'reveal_all_cards': self.session.get('reveal_all_cards', False),
            'winner_message': self.get_winner_message()
        }

# === Legacy Functions for Backward Compatibility ===

def clear_hand_session_vars(session):
    """Legacy function - use SessionManager.clear_hand_session_vars() instead"""
    manager = SessionManager(session)
    manager.clear_hand_session_vars()

def clear_game_session_vars(session):
    """Legacy function - use SessionManager.clear_game_session_vars() instead"""
    manager = SessionManager(session)
    manager.clear_game_session_vars()

def set_single_winner_state(session, message):
    """Legacy function - use SessionManager.set_single_winner_state() instead"""
    manager = SessionManager(session)
    manager.set_single_winner_state(message)

if __name__ == "__main__":
    print("🎯 Enhanced Session Manager - FIXED: Auto-advancement AttributeError")
    print("✅ Form processing MOVED from app.py")
    print("✅ Side effect handling CENTRALIZED")
    print("✅ Auto-advancement logic INTEGRATED and FIXED")
    print("✅ All original functionality PRESERVED")
    print("✅ Error handling and validation ADDED")
    print("🚀 Ready for streamlined app.py integration")
