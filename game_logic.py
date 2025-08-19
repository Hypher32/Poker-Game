"""
Game Logic Module - UPDATED: Uses player_state_manager.py for ALL player categorization
Handles all poker game logic, AI actions, and state transitions with eliminated duplication
"""

import ai_agent

# UPDATED: Import new player state manager instead of scattered logic
from player_state_manager import (
    get_player_categories,
    get_active_players,
    get_all_in_players,
    get_remaining_players,
    count_active_players,
    count_all_in_players,
    has_all_in_scenario,
    get_winner_if_single,
    get_players_with_chips,
    get_eliminated_players
)

# UPDATED: Import unified system for other operations
from unified_game_state import (
    UnifiedGameStateManager,
    detect_and_award_single_winner,
    check_single_winner_unified,
    award_pot_unified
)

from config import MAX_AI_ITERATIONS, MIN_RAISE_MULTIPLIER
from hand_evaluator import get_progressive_hand_analysis

def get_betting_options_local(player, game):
    """
    STREAMLINED: Local betting options using constants
    Returns: dict with available actions and constraints
    """
    # Basic player state validation
    if player.folded or player.all_in or player.chips <= 0:
        return {
            'can_fold': False, 'can_check': False, 'can_call': False,
            'can_raise': False, 'can_all_in': False,
            'to_call': 0, 'min_raise': 0, 'max_raise': 0,
            'reason': f"Player cannot act: {'folded' if player.folded else 'all-in' if player.all_in else 'eliminated'}"
        }

    to_call = game.current_bet - player.current_bet
    min_raise = game.blind_amount * MIN_RAISE_MULTIPLIER
    can_check = (to_call == 0)

    return {
        'can_fold': True, 'can_check': can_check,
        'can_call': to_call > 0 and to_call <= player.chips,
        'can_raise': player.chips > min_raise, 'can_all_in': player.chips > 0,
        'to_call': to_call, 'min_raise': min_raise, 'max_raise': player.chips,
    }

class GameLogicManager:
    """UPDATED: Main class using player_state_manager.py for ALL player categorization"""
    
    def __init__(self, game):
        self.game = game
        self.max_ai_iterations = MAX_AI_ITERATIONS
        # Initialize unified game state manager for other operations
        self.unified_manager = UnifiedGameStateManager(game)

    def check_single_winner(self):
        """
        UPDATED: Uses unified winner detection - no more duplicate logic
        Returns: (is_single_winner, winner_player_or_none, total_pot_amount)
        """
        return check_single_winner_unified(self.game)

    def process_human_action(self, action, bet_amount=0):
        """
        UPDATED: Process human actions using player_state_manager
        Returns: (success, message, side_effects)
        """
        player = self.game.players[self.game.current_player]
        
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(self.game)
        if not active_players or player not in active_players:
            return False, f"Player {player.id} cannot act", {}

        # Process each action type
        if action == 'fold':
            return self._process_fold(player)
        elif action == 'call':
            return self._process_call(player)
        elif action == 'raise':
            return self._process_raise(player, bet_amount)
        elif action == 'check':
            return self._process_check(player)
        elif action == 'all_in':
            return self._process_all_in(player)
        elif action == 'test':
            return True, f"TEST ACTION RECEIVED - Player {player.id} test successful", {'advance_player': False}

        return False, f"Unknown action: {action}", {}

    def _process_fold(self, player):
        """UPDATED: Process fold using player_state_manager and unified winner detection"""
        player.folded = True
        message = f"Player {player.id} folded."

        # UPDATED: Use unified winner detection and pot awarding
        result = detect_and_award_single_winner(self.game)
        if result.success:
            message += f" {result.message}"
            if result.data['game_over']:
                return True, message, {
                    'game_over': True,
                    'overall_winner': result.side_effects['winner_id']
                }
            else:
                return True, message, {
                    'single_winner': True,
                    'winner_id': result.side_effects['winner_id'],
                    'skip_fallback_logic': True,
                    'advance_player': False
                }

        return True, message, {'advance_player': True}

    def _process_call(self, player):
        """UPDATED: Process call with player_state_manager integration"""
        # UPDATED: Check for all-in players using player_state_manager
        if has_all_in_scenario(self.game):
            # Use unified all-in call processing
            import all_in
            success, message, side_effects = all_in.process_call_to_all_in(player, self.game)
            return success, message, side_effects
        else:
            # Regular call logic
            to_call = self.game.current_bet - player.current_bet
            call_amt = min(to_call, player.chips)
            player.chips -= call_amt
            player.current_bet += call_amt
            self.game.pot += call_amt

            if player.chips == 0:
                player.all_in = True
                message = f"Player {player.id} called ${call_amt} and is now all-in."
            else:
                message = f"Player {player.id} called ${call_amt}."

            return True, message, {'advance_player': True}

    def _process_raise(self, player, bet_amount):
        """STREAMLINED: Process raise with validation"""
        to_call = self.game.current_bet - player.current_bet
        min_raise = self.game.blind_amount * MIN_RAISE_MULTIPLIER

        if bet_amount < min_raise:
            return False, f"Invalid raise amount. Minimum raise: ${min_raise}.", {}

        if bet_amount > player.chips:
            return False, f"Invalid raise amount. Maximum: ${player.chips}.", {}

        total_bet = to_call + bet_amount
        if total_bet >= player.chips:
            return self._process_all_in(player)

        # Normal raise
        player.chips -= total_bet
        player.current_bet += total_bet
        self.game.pot += total_bet
        self.game.current_bet = player.current_bet
        self.game.raise_occurred = True

        message = f"Player {player.id} raised by ${bet_amount}."
        return True, message, {'advance_player': True}

    def _process_check(self, player):
        """Process check action"""
        to_call = self.game.current_bet - player.current_bet
        if to_call > 0:
            return False, "Cannot check when there's a bet to call.", {}

        message = f"Player {player.id} checked."
        return True, message, {'advance_player': True}

    def _process_all_in(self, player):
        """UPDATED: Process all-in using unified system"""
        import all_in
        success, action_message, side_effects = all_in.process_all_in_action(player, self.game)
        
        if success:
            # Get updated state from unified system
            comprehensive_state = self.unified_manager.get_comprehensive_game_state()
            all_in_state = comprehensive_state['all_in_state']
            
            side_effects['reveal_all_cards'] = all_in_state['should_reveal_all_cards']
            side_effects['human_all_in'] = True
            side_effects['advance_player'] = True
            
            return True, action_message, side_effects
        else:
            return False, action_message, {}

    def process_ai_action(self):
        """
        UPDATED: Process AI actions using player_state_manager
        Returns: (success, message, side_effects)
        """
        curr_player = self.game.players[self.game.current_player]
        
        # UPDATED: Validate using player_state_manager
        active_players = get_active_players(self.game)
        if curr_player not in active_players:
            return False, "Current player cannot act", {}

        # Get AI decision
        action, bet_amount = ai_agent.decide_move(curr_player.hand, self.game.board, self.game)
        to_call = self.game.current_bet - curr_player.current_bet

        # Process AI action
        if action == 'all_in':
            import all_in
            success, action_message, side_effects = all_in.process_all_in_action(curr_player, self.game)
            if success:
                message = f' {action_message}'
                return True, message, {'advance_player': True, **side_effects}
        
        elif action == 'fold':
            curr_player.folded = True
            message = f' Player {curr_player.id} folded.'
        
        elif action == 'call':
            # UPDATED: Check for all-in players using player_state_manager
            if has_all_in_scenario(self.game):
                import all_in
                success, call_message, side_effects = all_in.process_call_to_all_in(curr_player, self.game)
                if success:
                    message = f' {call_message}'
                    return True, message, side_effects
            else:
                # Regular call logic
                call_amt = min(to_call, curr_player.chips)
                curr_player.chips -= call_amt
                curr_player.current_bet += call_amt
                self.game.pot += call_amt

                if curr_player.chips == 0:
                    curr_player.all_in = True
                    message = f' Player {curr_player.id} called and is all-in.'
                else:
                    message = f' Player {curr_player.id} called.'
        
        elif action == 'raise':
            min_raise = max(self.game.blind_amount * MIN_RAISE_MULTIPLIER, to_call * 2)
            raise_amt = max(bet_amount, min_raise)
            raise_amt = min(raise_amt, curr_player.chips)
            total_bet = to_call + raise_amt

            if total_bet >= curr_player.chips:
                import all_in
                success, action_message, side_effects = all_in.process_all_in_action(curr_player, self.game)
                if success:
                    message = f' {action_message}'
                    return True, message, {'advance_player': True, **side_effects}
            else:
                curr_player.chips -= total_bet
                curr_player.current_bet += total_bet
                self.game.pot += total_bet
                self.game.current_bet = curr_player.current_bet
                self.game.raise_occurred = True
                message = f' Player {curr_player.id} raised ${raise_amt}.'
        
        elif action == 'check':
            message = f' Player {curr_player.id} checked.'

        return True, message, {'advance_player': True}

    def continue_ai_vs_ai_play(self, initial_message=""):
        """
        UPDATED: AI continuation using player_state_manager and unified winner detection
        Returns: (status, final_message)
        """
        message = initial_message
        iteration_count = 0

        while iteration_count < MAX_AI_ITERATIONS:
            iteration_count += 1

            # UPDATED: Use unified winner detection
            result = detect_and_award_single_winner(self.game)
            if result.success:
                message += f" {result.message}"
                if result.data['game_over']:
                    return 'game_over', message
                else:
                    return 'single_winner', message

            # Find next active player using player_state_manager
            self._advance_to_next_active_player()
            curr_player = self.game.players[self.game.current_player]
            
            if not curr_player.is_ai:
                break

            # Process AI action
            success, ai_message, side_effects = self.process_ai_action()
            if success:
                message += ai_message
                if side_effects.get('advance_player'):
                    self.game.rotate_player()

            # Check if betting round is complete
            if self.game.betting_round_complete():
                if self.game.betting_round == 'river':
                    self.game.betting_round = 'showdown'
                    return 'showdown', message
                else:
                    message = self.game.advance_betting_round(message)
                    self.game.reset_bets()
                    self.game.start_new_betting_round()

        return 'continue', message

    def _advance_to_next_active_player(self):
        """UPDATED: Skip to next active player using player_state_manager"""
        active_players = get_active_players(self.game)
        if not active_players:
            return

        attempts = 0
        max_attempts = len(self.game.players)
        
        while attempts < max_attempts:
            curr_player = self.game.players[self.game.current_player]
            if curr_player in active_players:
                break
            self.game.rotate_player()
            attempts += 1

    def check_betting_round_completion(self):
        """
        UPDATED: Enhanced betting round completion using unified winner detection
        Returns: (is_complete, should_advance, next_action)
        """
        if self.game.betting_round_complete():
            # Check for single winner BEFORE deciding to advance
            is_single_winner, winner, total_pot = check_single_winner_unified(self.game)
            
            if is_single_winner:
                # Single winner - award pot, don't advance betting round
                return True, False, {
                    'single_winner': True,
                    'winner_player': winner,
                    'total_pot': total_pot,
                    'award_pot': True
                }
            else:
                # Multiple players remain - advance to next betting round
                return True, True, {'advance_round': True}
        
        return False, False, {'continue_betting': True}

    def advance_game_state(self):
        """Handle game state advancement after betting round completion"""
        if self.game.betting_round == 'river':
            self.game.betting_round = 'showdown'
            return 'showdown', 'Moving to showdown!', {}
        else:
            message = self.game.advance_betting_round("")
            self.game.reset_bets()
            self.game.start_new_betting_round()
            return 'continue', message, {}

    def handle_showdown(self):
        """
        UPDATED: Showdown processing using unified pot distribution and player_state_manager
        Returns: (winner_id, showdown_hands, final_message, side_effects)
        """
        try:
            # UPDATED: Get non-folded players using player_state_manager
            remaining_players = get_remaining_players(self.game)
            
            if len(remaining_players) <= 1:
                return None, [], "Showdown with insufficient players.", {}

            hand_evaluations = []
            for player in remaining_players:
                analysis = self.game.evaluate_hand(player.hand, self.game.board)
                hand_evaluations.append({
                    'player_id': player.id,
                    'strength': analysis.get('strength', 9999),
                    'hand_rank': analysis.get('best_hand', 'Unknown'),
                    'hand': player.hand
                })

            # Use unified pot distribution system
            from unified_game_state import UnifiedPotManager
            pot_manager = UnifiedPotManager(self.game)

            # Consolidate current bets first
            pot_manager.consolidate_current_bets_to_pot()

            # Use existing side pot distribution
            import all_in
            showdown_results = all_in.distribute_pots_at_showdown(self.game, hand_evaluations)
            eliminated_players = all_in.eliminate_losing_all_in_players(self.game, showdown_results)

            # Build comprehensive showdown message
            message = "Showdown complete!"
            for result in showdown_results:
                message += f" Player {result['player_id']} wins ${result['amount_won']} with {result['hand_rank']}."
            
            if eliminated_players:
                message += f" Players {eliminated_players} eliminated."

            # UPDATED: Check for overall game completion using player_state_manager
            players_with_chips = get_players_with_chips(self.game)
            
            if len(players_with_chips) == 1:
                winner_player = players_with_chips[0]
                message += f" Player {winner_player.id} is the overall winner! Game over."
                return showdown_results[0]['player_id'] if showdown_results else None, hand_evaluations, message, {'game_over': True}

            return showdown_results[0]['player_id'] if showdown_results else None, hand_evaluations, message, {}

        except Exception as e:
            print(f"Showdown error: {e}")
            # Emergency pot award using unified system
            result = detect_and_award_single_winner(self.game)
            if result.success:
                return result.side_effects['winner_id'], [], f"Emergency showdown: {result.message}", {}
            return None, [], "Showdown completed.", {}

    def start_new_hand(self):
        """Initialize a new hand with proper state reset"""
        try:
            # Advance dealer position
            self.game.advance_dealer_blinds()

            # Reset betting state
            self.game.reset_bets()

            # Deal new hands
            self.game.deal_hands()

            # Reset player states
            for p in self.game.players:
                p.all_in = False

            # Initialize betting round
            self.game.start_new_betting_round()
            self.game.betting_round = 'pre-flop'

            # Refresh unified manager for new hand
            self.unified_manager.refresh_analysis()

            return True, "Starting new hand."

        except Exception as e:
            return False, f"Error starting new hand: {str(e)}"

    def get_hand_strength_analysis(self, player_id):
        """Get real-time hand strength analysis for a player"""
        player = self.game.players[player_id]
        
        if not player.hand or not self.game.board:
            return {
                'best_hand': 'Undetermined', 'strength_percentage': 0,
                'hole_cards_used': [], 'equity': 0.0
            }

        analysis = get_progressive_hand_analysis(player.hand, self.game.board, self.game.game_type)
        if analysis:
            return {
                'best_hand': analysis['best_hand'],
                'strength_percentage': analysis['strength_percentage'],
                'hole_cards_used': analysis['hole_cards_used'],
                'equity': analysis['strength_percentage'] / 100.0,
                'cards_used': analysis.get('cards_used', [])
            }

        return {'best_hand': 'Undetermined', 'strength_percentage': 0, 'hole_cards_used': [], 'equity': 0.0}

    def validate_player_action(self, player_id, action, bet_amount=0):
        """
        UPDATED: Comprehensive action validation using player_state_manager
        Returns: (is_valid, error_message, can_proceed)
        """
        player = self.game.players[player_id]
        
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(self.game)
        
        if player.folded:
            return False, f"Player {player_id} has already folded", False
        
        if player.all_in:
            return False, f"Player {player_id} is already all-in", False
        
        if player not in active_players:
            return False, f"Player {player_id} cannot act", False

        # Use unified all-in validation
        import all_in
        is_valid, error_msg = all_in.validate_action_with_all_in(player, action, self.game)
        if not is_valid:
            return False, error_msg, False

        # Action-specific validation using local function
        betting_options = get_betting_options_local(player, self.game)

        if action == 'test':
            return True, "Test action validated", True

        if action == 'check' and not betting_options['can_check']:
            return False, "Cannot check when there's a bet to call", False

        if action == 'call' and not betting_options['can_call']:
            return False, "Nothing to call or insufficient chips", False

        if action == 'raise':
            if not betting_options['can_raise']:
                return False, "Cannot raise with current chip stack", False
            if bet_amount < betting_options['min_raise'] or bet_amount > betting_options['max_raise']:
                return False, f"Raise must be between ${betting_options['min_raise']} and ${betting_options['max_raise']}", False

        return True, "", True

    def get_game_state_summary(self):
        """
        UPDATED: Get comprehensive game state summary using player_state_manager
        Returns: dict with current state information
        """
        categories = get_player_categories(self.game)
        
        return {
            'current_player': self.game.current_player,
            'betting_round': self.game.betting_round,
            'current_bet': self.game.current_bet,
            'pot': self.game.pot,
            'board_cards': len(self.game.board),
            'active_players': categories.total_active,
            'all_in_players': categories.total_all_in,
            'remaining_players': categories.total_remaining,
            'game_type': self.game.game_type,
            'dealer_button': self.game.dealer_button,
            'player_categories': {
                'active': [p.id for p in categories.active_players],
                'all_in': [p.id for p in categories.all_in_players],
                'folded': [p.id for p in categories.folded_players],
                'remaining': [p.id for p in categories.remaining_players]
            }
        }

# === UPDATED UTILITY FUNCTIONS - Using player_state_manager ===

def process_player_action(game, player_id, action, amount=0):
    """UPDATED: Standalone function using player_state_manager"""
    manager = GameLogicManager(game)
    return manager.process_human_action(action, amount)

def continue_ai_play(game, message=""):
    """UPDATED: Standalone function using player_state_manager"""
    manager = GameLogicManager(game)
    return manager.continue_ai_vs_ai_play(message)

def check_game_completion(game):
    """UPDATED: Check game completion using player_state_manager"""
    manager = GameLogicManager(game)
    return manager.check_betting_round_completion()

def get_player_hand_analysis(game, player_id):
    """Get hand strength analysis for any player"""
    manager = GameLogicManager(game)
    return manager.get_hand_strength_analysis(player_id)

# === BACKWARD COMPATIBILITY LAYER ===

def check_single_winner(game):
    """LEGACY COMPATIBILITY: Uses unified winner detection"""
    return check_single_winner_unified(game)

def award_pot_to_winner(game, winner):
    """LEGACY COMPATIBILITY: Uses unified pot awarding"""
    return award_pot_unified(game, winner)
