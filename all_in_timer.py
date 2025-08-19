# all_in_timer.py - Dedicated All-In Auto-Progression Timer Management
"""
Handles automatic progression through betting rounds when All-In scenarios occur.
Manages AI thinking timers and state transitions with minimal integration overhead.
"""

import logging
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)

class AllInTimerManager:
    """
    Professional All-In timer management with automatic round progression
    """
    
    def __init__(self):
        self.progression_active = False
        self.current_timer_duration = 2  # Default 2 seconds
        self.progression_queue = []
        
    def should_trigger_auto_progression(self, game) -> Tuple[bool, str]:
        """
        Determine if All-In scenario should trigger auto-progression
        
        Args:
            game: GameState object
            
        Returns:
            (should_trigger, reason)
        """
        all_in_players = [p for p in game.players if p.all_in and not p.folded]
        active_players = [p for p in game.players if not p.folded and p.chips > 0 and not p.all_in]
        
        # Scenario 1: Only all-in players remain
        if len(all_in_players) >= 2 and len(active_players) == 0:
            return True, "Only all-in players remain - auto-progress to showdown"
        
        # Scenario 2: One active player has called all-ins
        if len(all_in_players) >= 1 and len(active_players) == 1:
            active_player = active_players[0]
            if active_player.current_bet >= game.current_bet:
                return True, "Single player called all-in - auto-progress through rounds"
        
        return False, ""
    
    def create_progression_plan(self, game) -> list:
        """
        Create a plan for auto-progression based on current betting round
        
        Args:
            game: GameState object
            
        Returns:
            List of progression steps
        """
        progression_plan = []
        current_round = game.betting_round
        
        if current_round == 'pre-flop':
            progression_plan = [
                {'action': 'advance_to_flop', 'timer': 2, 'message': 'Dealing flop...'},
                {'action': 'advance_to_turn', 'timer': 2, 'message': 'Dealing turn...'},
                {'action': 'advance_to_river', 'timer': 2, 'message': 'Dealing river...'},
                {'action': 'advance_to_showdown', 'timer': 2, 'message': 'Moving to showdown...'}
            ]
        elif current_round == 'flop':
            progression_plan = [
                {'action': 'advance_to_turn', 'timer': 2, 'message': 'Dealing turn...'},
                {'action': 'advance_to_river', 'timer': 2, 'message': 'Dealing river...'},
                {'action': 'advance_to_showdown', 'timer': 2, 'message': 'Moving to showdown...'}
            ]
        elif current_round == 'turn':
            progression_plan = [
                {'action': 'advance_to_river', 'timer': 2, 'message': 'Dealing river...'},
                {'action': 'advance_to_showdown', 'timer': 2, 'message': 'Moving to showdown...'}
            ]
        elif current_round == 'river':
            progression_plan = [
                {'action': 'advance_to_showdown', 'timer': 2, 'message': 'Moving to showdown...'}
            ]
        
        return progression_plan
    
    def start_auto_progression(self, game, session) -> Dict:
        """
        Start auto-progression sequence for All-In scenarios
        
        Args:
            game: GameState object
            session: Flask session object
            
        Returns:
            Dict with timer configuration for template
        """
        should_trigger, reason = self.should_trigger_auto_progression(game)
        
        if not should_trigger:
            return {'auto_progression': False}
        
        # Create progression plan
        progression_plan = self.create_progression_plan(game)
        
        if not progression_plan:
            return {'auto_progression': False}
        
        # Store progression plan in session
        session['all_in_progression_active'] = True
        session['progression_plan'] = progression_plan
        session['progression_step'] = 0
        
        # Get first step
        first_step = progression_plan[0]
        
        logger.info(f"Starting auto-progression: {reason}")
        
        return {
            'auto_progression': True,
            'ai_thinking': True,
            'thinking_player': 'AUTO',
            'thinking_time_left': first_step['timer'],
            'progression_message': first_step['message'],
            'progression_reason': reason
        }
    
    def process_progression_step(self, game, session) -> Tuple[bool, str, Dict]:
        """
        Process the current progression step
        
        Args:
            game: GameState object
            session: Flask session object
            
        Returns:
            (continue_progression, message, timer_config)
        """
        if not session.get('all_in_progression_active', False):
            return False, "", {}
        
        progression_plan = session.get('progression_plan', [])
        current_step = session.get('progression_step', 0)
        
        if current_step >= len(progression_plan):
            # Progression complete
            session.pop('all_in_progression_active', None)
            session.pop('progression_plan', None)
            session.pop('progression_step', None)
            return False, "Auto-progression complete", {}
        
        # Execute current step
        step = progression_plan[current_step]
        action = step['action']
        message = ""
        
        if action == 'advance_to_flop':
            game.betting_round = 'flop'
            game.deal_board(3)
            game.reset_bets()
            message = "Flop dealt"
            
        elif action == 'advance_to_turn':
            game.betting_round = 'turn'
            game.deal_board(1)
            game.reset_bets()
            message = "Turn dealt"
            
        elif action == 'advance_to_river':
            game.betting_round = 'river'
            game.deal_board(1)
            game.reset_bets()
            message = "River dealt"
            
        elif action == 'advance_to_showdown':
            game.betting_round = 'showdown'
            message = "Moving to showdown"
            # Don't reset bets for showdown
        
        # Move to next step
        session['progression_step'] = current_step + 1
        next_step = current_step + 1
        
        # Check if there's a next step
        if next_step < len(progression_plan):
            next_step_info = progression_plan[next_step]
            timer_config = {
                'auto_progression': True,
                'ai_thinking': True,
                'thinking_player': 'AUTO',
                'thinking_time_left': next_step_info['timer'],
                'progression_message': next_step_info['message']
            }
            return True, message, timer_config
        else:
            # Last step completed
            session.pop('all_in_progression_active', None)
            session.pop('progression_plan', None)
            session.pop('progression_step', None)
            return False, message + " - progression complete", {}
    
    def handle_all_in_action(self, game, session, player_id, all_in_amount) -> Dict:
        """
        Handle All-In action and determine if auto-progression should start
        
        Args:
            game: GameState object
            session: Flask session object
            player_id: ID of player going all-in
            all_in_amount: Amount of all-in bet
            
        Returns:
            Dict with timer configuration or empty dict
        """
        logger.info(f"Processing All-In action for player {player_id}: ${all_in_amount}")
        
        # Check if this All-In triggers auto-progression
        return self.start_auto_progression(game, session)
    
    def handle_call_to_all_in(self, game, session, calling_player_id, call_amount) -> Dict:
        """
        Handle Call to All-In and determine if auto-progression should start
        
        Args:
            game: GameState object
            session: Flask session object
            calling_player_id: ID of player calling
            call_amount: Amount of call
            
        Returns:
            Dict with timer configuration or empty dict
        """
        logger.info(f"Processing Call to All-In for player {calling_player_id}: ${call_amount}")
        
        # Check if this Call triggers auto-progression
        return self.start_auto_progression(game, session)

# Convenience functions for easy integration
def check_all_in_auto_progression(game, session) -> Dict:
    """
    Check if All-In scenario should trigger auto-progression
    
    Args:
        game: GameState object
        session: Flask session object
        
    Returns:
        Dict with timer configuration for template
    """
    manager = AllInTimerManager()
    return manager.start_auto_progression(game, session)

def process_all_in_timer_step(game, session) -> Tuple[bool, str, Dict]:
    """
    Process the current auto-progression step
    
    Args:
        game: GameState object
        session: Flask session object
        
    Returns:
        (continue_progression, message, timer_config)
    """
    manager = AllInTimerManager()
    return manager.process_progression_step(game, session)

def handle_all_in_with_timer(game, session, player_id, all_in_amount) -> Dict:
    """
    Handle All-In action with automatic timer progression
    
    Args:
        game: GameState object
        session: Flask session object
        player_id: ID of player going all-in
        all_in_amount: Amount of all-in
        
    Returns:
        Dict with timer configuration
    """
    manager = AllInTimerManager()
    return manager.handle_all_in_action(game, session, player_id, all_in_amount)

def handle_call_with_timer(game, session, calling_player_id, call_amount) -> Dict:
    """
    Handle Call to All-In with automatic timer progression
    
    Args:
        game: GameState object
        session: Flask session object
        calling_player_id: ID of player calling
        call_amount: Amount of call
        
    Returns:
        Dict with timer configuration
    """
    manager = AllInTimerManager()
    return manager.handle_call_to_all_in(game, session, calling_player_id, call_amount)
