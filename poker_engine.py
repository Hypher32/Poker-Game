import random

# UPDATED: Import player state manager as single source of truth for player categorization
from player_state_manager import (
    get_player_categories,
    get_active_players,
    get_all_in_players,
    get_remaining_players,
    get_players_with_chips,
    get_eliminated_players,
    count_active_players,
    count_all_in_players,
    has_all_in_scenario,
    get_winner_if_single
)

# UPDATED: Import unified system for other operations
from unified_game_state import (
    UnifiedGameStateManager,
    detect_and_award_single_winner,
    award_pot_unified,
    get_unified_game_state
)

# SIMPLIFIED: Import only essential modules
from side_pot import SidePotManager, create_side_pots_if_needed
from hand_evaluator import evaluate_winner, get_progressive_hand_analysis, unified_evaluator
from config import STARTING_CHIPS, BLIND_AMOUNT, MIN_RAISE_MULTIPLIER, CARDS_PER_HAND

class Player:
    def __init__(self, player_id, chips, is_ai=False):
        self.id = player_id
        self.chips = chips
        self.folded = False
        self.hand = []
        self.current_bet = 0
        self.is_ai = is_ai
        self.all_in = False # Mark if player is all-in

class GameState:
    def __init__(self, num_players=6, starting_chips=None, game_type='omaha'):
        self.num_players = num_players
        self.game_type = game_type
        
        # UPDATED: Use constant instead of hardcoded default
        if starting_chips is None:
            starting_chips = STARTING_CHIPS
        
        self.players = [Player(i, starting_chips, is_ai=(i != 0)) for i in range(num_players)]
        self.pot = 0
        self.side_pots = [] # Maintained for game state, but logic handled by unified system
        self.board = []
        
        self.dealer_button = 0
        self.small_blind_pos = (self.dealer_button + 1) % num_players
        self.big_blind_pos = (self.dealer_button + 2) % num_players
        self.current_player = (self.big_blind_pos + 1) % num_players
        self.current_bet = 0
        self.betting_round = 'pre-flop'
        
        # UPDATED: Use constant instead of hardcoded 10
        self.blind_amount = BLIND_AMOUNT
        
        # Betting round management
        self.raise_occurred = False
        self.first_to_act = None
        self.deck = []
        self.hand_log = []
        
        # UPDATED: Initialize unified game state manager
        self.unified_manager = UnifiedGameStateManager(self)
        
        # SIMPLIFIED: Use basic side pot manager for specific needs
        self.side_pot_manager = SidePotManager()

    def create_deck(self):
        suits = ['c', 'd', 'h', 's']
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', 'T', 'J', 'Q', 'K', 'A']
        return [r + s for r in ranks for s in suits]

    def reset_deck(self):
        self.deck = self.create_deck()
        random.shuffle(self.deck)

    def deal_hands(self):
        self.reset_deck()
        
        # UPDATED: Use player_state_manager for consistency
        players_with_chips = get_players_with_chips(self)
        
        self.pot = 0
        self.side_pots = []
        self.board = []
        self.hand_log = []

        # Reset status and clear hands for everyone, but activate only eligible
        for player in self.players:
            player.hand = []
            if player.chips > 0:
                player.folded = False
                player.current_bet = 0
                player.all_in = False
            else:
                player.folded = True
                player.current_bet = 0
                player.all_in = False

        # UPDATED: Use constant instead of hardcoded values
        cards_per_player = CARDS_PER_HAND.get(self.game_type.lower(), 2)
        
        for _ in range(cards_per_player):
            for player in players_with_chips:
                if not self.deck:
                    raise RuntimeError("Deck exhausted unexpectedly while dealing hands.")
                player.hand.append(self.deck.pop())

        # Post blinds before hands dealt
        self.post_blinds()

        # UPDATED: Refresh unified manager for new hand
        self.unified_manager.refresh_analysis()
        self.side_pot_manager.reset_state()

    def post_blinds(self):
        sb_player = self.players[self.small_blind_pos]
        bb_player = self.players[self.big_blind_pos]

        sb_amount = min(self.blind_amount, sb_player.chips)
        # UPDATED: Use constant instead of hardcoded * 2
        bb_amount = min(self.blind_amount * MIN_RAISE_MULTIPLIER, bb_player.chips)

        sb_player.chips -= sb_amount
        sb_player.current_bet = sb_amount
        if sb_player.chips == 0:
            sb_player.all_in = True

        bb_player.chips -= bb_amount
        bb_player.current_bet = bb_amount
        if bb_player.chips == 0:
            bb_player.all_in = True

        self.pot = sb_amount + bb_amount
        self.current_bet = bb_amount

    def declare_action(self, player_id, action, amount=0):
        """
        UPDATED: Process player actions with player_state_manager validation
        All-in logic handled externally by unified system
        """
        player = self.players[player_id]
        
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(self)
        if player not in active_players:
            return f"Player {player_id} cannot act"

        if action == "call":
            # Call: match the current bet up to available chips
            amount_needed = self.current_bet - player.current_bet
            call_amount = min(amount_needed, player.chips)
            
            if call_amount <= 0:
                return f"Player {player_id} has nothing to call"

            player.current_bet += call_amount
            player.chips -= call_amount

            # Auto all-in if calling exhausts chips
            if player.chips == 0:
                player.all_in = True

            # UPDATED: Use unified system for side pot creation
            create_side_pots_if_needed(self)

            return f"Player {player_id} calls {call_amount} chips"

        elif action == "raise":
            # Raise: validate amount and ensure no negative chips
            if amount <= self.current_bet:
                return f"Raise amount must be greater than current bet of {self.current_bet}"

            total_needed = amount - player.current_bet
            if total_needed > player.chips:
                return f"Player {player_id} doesn't have enough chips to raise to {amount}"

            player.current_bet = amount
            player.chips -= total_needed
            self.current_bet = amount
            self.raise_occurred = True

            # Auto all-in if raising exhausts chips
            if player.chips == 0:
                player.all_in = True

            # UPDATED: Use unified system for side pot creation
            create_side_pots_if_needed(self)

            return f"Player {player_id} raises to {amount} chips"

        elif action == "fold":
            player.folded = True
            return f"Player {player_id} folds"

        elif action == "check":
            # Check: only valid if no bet to call
            if self.current_bet > player.current_bet:
                return f"Player {player_id} cannot check, must call {self.current_bet - player.current_bet}"
            return f"Player {player_id} checks"

        elif action == "all_in":
            # All-in logic offloaded to unified system - this should be handled externally
            return f"All-in action for Player {player_id} must be handled by unified system"

        else:
            return f"Unknown action: {action}"

    def eliminate_busted_players(self):
        """UPDATED: Don't eliminate all-in players with 0 chips"""
        for player in self.players:
            # CRITICAL FIX: Don't eliminate players who are all-in, even with 0 chips
            if player.chips <= 0 and not player.all_in and not player.folded:
                player.folded = True

    def burn_card(self):
        if self.deck:
            self.deck.pop()

    def deal_board(self, n_cards):
        self.burn_card()
        for _ in range(n_cards):
            if not self.deck:
                raise RuntimeError("Deck exhausted unexpectedly while dealing board cards.")
            self.board.append(self.deck.pop())

    def reset_bets(self):
        """UPDATED: Use unified system for bet consolidation"""
        # Consolidate current bets to pot using unified system
        self.unified_manager.pot_manager.consolidate_current_bets_to_pot()
        self.current_bet = 0

    def rotate_player(self):
        """UPDATED: Use player_state_manager for player state checking"""
        n = len(self.players)
        original = self.current_player
        
        active_players = get_active_players(self)
        
        while True:
            self.current_player = (self.current_player + 1) % n
            p = self.players[self.current_player]
            
            # Use player_state_manager's active player determination
            if p in active_players:
                break
            
            if self.current_player == original:
                break

    def all_bets_equal(self):
        """UPDATED: Use player_state_manager for player state checking"""
        active_players = get_active_players(self)
        
        if not active_players:
            return True
        
        active_bets = [p.current_bet for p in active_players]
        return all(b == active_bets[0] for b in active_bets)

    def start_new_betting_round(self):
        self.raise_occurred = False
        self.first_to_act = self.current_player

    def advance_betting_round(self, message=""):
        if self.betting_round == 'pre-flop':
            self.betting_round = 'flop'
            self.deal_board(3)
            message += ' Flop dealt.'
        elif self.betting_round == 'flop':
            self.betting_round = 'turn'
            self.deal_board(1)
            message += ' Turn dealt.'
        elif self.betting_round == 'turn':
            self.betting_round = 'river'
            self.deal_board(1)
            message += ' River dealt.'
        elif self.betting_round == 'river':
            self.betting_round = 'showdown'
            message += ' Showdown! (Hand evaluation)'

        self.reset_bets()
        self.start_new_betting_round()

        # Eliminate busted players at round transition
        self.eliminate_busted_players()

        return message

    def betting_round_complete(self):
        """UPDATED: Betting round completion using player_state_manager"""
        # UPDATED: Use player_state_manager for comprehensive state analysis
        comprehensive_state = self.unified_manager.get_comprehensive_game_state()

        # Check if betting should continue based on unified analysis
        if comprehensive_state['game_flow']['betting_complete']:
            return True

        # Original logic for standard scenarios
        if not self.all_bets_equal():
            return False

        active_players = get_active_players(self)
        if len(active_players) <= 1:
            return True

        if self.raise_occurred:
            return True

        return self.current_player == self.first_to_act

    def update_pot_and_side_pots(self):
        """
        UPDATED: Use unified system for pot management
        """
        # UPDATED: Use unified pot manager instead of local side pot manager
        total_consolidated = self.unified_manager.pot_manager.consolidate_current_bets_to_pot()

        # Check if side pots are needed using existing side pot system
        side_pots_created = create_side_pots_if_needed(self)

        return side_pots_created

    def award_side_pots(self):
        """
        UPDATED: Use unified system for pot distribution
        """
        if not hasattr(self, 'side_pots') or not self.side_pots:
            return []

        # UPDATED: Get hand evaluations for showdown using player_state_manager
        remaining_players = get_remaining_players(self)
        if not remaining_players:
            return []

        hand_evaluations = []
        for player in remaining_players:
            analysis = self.evaluate_hand(player.hand, self.board)
            hand_evaluations.append({
                'player_id': player.id,
                'strength': analysis.get('strength', 9999),
                'hand_rank': analysis.get('best_hand', 'Unknown')
            })

        # UPDATED: Use existing side pot distribution system
        from side_pot import distribute_all_pots
        distribution_results = distribute_all_pots(self, hand_evaluations)

        # Clear pots after distribution
        self.pot = 0
        self.side_pots = []

        # Eliminate players with 0 chips after pot distribution
        self.eliminate_busted_players()

        return [result['player_id'] for result in distribution_results if result['amount_won'] > 0]

    def award_pot(self):
        """UPDATED: Enhanced pot awarding using player_state_manager and unified system"""
        # UPDATED: Use unified system for single winner detection
        result = detect_and_award_single_winner(self)
        if result.success:
            if result.data['game_over']:
                return result.side_effects['winner_id']
            else:
                return result.side_effects['winner_id']

        # Multiple winners - use side pot distribution if needed
        self.update_pot_and_side_pots()
        if self.side_pots:
            winners = self.award_side_pots()
            if winners:
                return winners[0] # Return primary winner
        else:
            return None

        # Standard showdown using unified evaluation
        active_players = get_remaining_players(self)
        if (self.betting_round == 'showdown' and len(active_players) > 1
            and len(self.board) == 5):
            
            winner_id = evaluate_winner(active_players, self.board, self.game_type)
            if winner_id:
                winner = next(p for p in active_players if p.id == winner_id)
                # UPDATED: Use unified system for pot awarding
                amount_awarded = award_pot_unified(self, winner)
                self.eliminate_busted_players()
                return winner_id

        return None

    def advance_dealer_blinds(self):
        n = len(self.players)
        self.dealer_button = (self.dealer_button + 1) % n
        self.small_blind_pos = (self.dealer_button + 1) % n
        self.big_blind_pos = (self.dealer_button + 2) % n
        self.current_player = (self.big_blind_pos + 1) % n

    def evaluate_hand(self, hand, board):
        """Enhanced hand evaluation using unified evaluator"""
        if not hand or not board:
            return {'best_hand': 'Undetermined', 'equity': 0.0, 'strength': 9999}

        analysis = get_progressive_hand_analysis(hand, board, self.game_type)
        if analysis:
            return {
                'best_hand': analysis['best_hand'],
                'equity': analysis['strength_percentage'] / 100.0,
                'hole_cards_used': analysis['hole_cards_used'],
                'strength': analysis['raw_strength']
            }

        return {'best_hand': 'Undetermined', 'equity': 0.0, 'strength': 9999}

    def evaluate_all_active_hands(self):
        """UPDATED: Enhanced showdown evaluation using player_state_manager"""
        remaining_players = get_remaining_players(self)
        
        if (len(remaining_players) <= 1 or self.betting_round != 'showdown'
            or len(self.board) != 5):
            return []

        result = []
        for player in remaining_players:
            analysis = unified_evaluator.evaluate_hand(player.hand, self.board, self.game_type)
            result.append({
                'player_id': player.id,
                'hand': player.hand,
                'hand_rank': analysis['best_hand'],
                'score': analysis['strength'],
                'hole_cards_used': analysis['hole_cards_used']
            })

        # Sort by strength (lower is better)
        result.sort(key=lambda x: x['score'])
        return result

    def get_side_pot_display_info(self):
        """
        UPDATED: Get side pot information for template display using unified system
        """
        from side_pot import get_side_pot_display_info
        return get_side_pot_display_info(self)

    def should_create_side_pots(self):
        """
        UPDATED: Check if side pots should be created using unified analysis
        """
        comprehensive_state = self.unified_manager.get_comprehensive_game_state()
        return comprehensive_state['all_in_state']['requires_side_pots']

    def create_side_pots_now(self):
        """
        UPDATED: Force side pot creation using existing system
        """
        return create_side_pots_if_needed(self)

    def get_comprehensive_game_state(self):
        """
        NEW: Get complete game state using unified system
        """
        return self.unified_manager.get_comprehensive_game_state()

    def get_active_players(self):
        """
        UPDATED: Get active players using player_state_manager
        """
        return get_active_players(self)

    def check_single_winner(self):
        """
        UPDATED: Check for single winner using player_state_manager and unified system
        """
        winner = get_winner_if_single(self)
        if winner:
            # Calculate total pot
            total_pot = self.pot + sum(amt for amt, _ in getattr(self, 'side_pots', []))
            return True, winner, total_pot
        return False, None, 0

    def award_pot_to_winner(self, winner):
        """
        UPDATED: Award pot using unified system
        """
        return award_pot_unified(self, winner)

    # === NEW CONVENIENCE METHODS USING PLAYER_STATE_MANAGER ===

    def count_active_players(self):
        """Count active players using player_state_manager"""
        return count_active_players(self)

    def count_all_in_players(self):
        """Count all-in players using player_state_manager"""
        return count_all_in_players(self)

    def has_all_in_players(self):
        """Check for all-in players using player_state_manager"""
        return has_all_in_scenario(self)

    def get_player_categories_summary(self):
        """Get comprehensive player categorization using player_state_manager"""
        categories = get_player_categories(self)
        
        return {
            'active_count': categories.total_active,
            'all_in_count': categories.total_all_in,
            'remaining_count': categories.total_remaining,
            'folded_count': len(categories.folded_players),
            'has_all_in': categories.has_all_in_players,
            'has_active': categories.has_active_players
        }

    def is_single_player_remaining(self):
        """Check if only one player remains using player_state_manager"""
        remaining_players = get_remaining_players(self)
        return len(remaining_players) == 1

    def get_game_flow_status(self):
        """Get game flow status using unified system"""
        comprehensive_state = get_unified_game_state(self)
        
        return {
            'betting_complete': comprehensive_state['game_flow']['betting_complete'],
            'showdown_required': comprehensive_state['game_flow']['showdown_required'],
            'auto_progression_needed': comprehensive_state['game_flow']['auto_progression_needed'],
            'winner_detected': comprehensive_state['winner_detection']['has_winner']
        }

    # === DEBUG AND LOGGING METHODS ===

    def debug_player_states(self):
        """Debug helper using player_state_manager"""
        categories = get_player_categories(self)
        
        print(f"🎯 PLAYER STATE DEBUG:")
        print(f" Active: {[p.id for p in categories.active_players]}")
        print(f" All-in: {[p.id for p in categories.all_in_players]}")
        print(f" Folded: {[p.id for p in categories.folded_players]}")
        print(f" Remaining: {[p.id for p in categories.remaining_players]}")
        print(f" Totals: Active={categories.total_active}, All-in={categories.total_all_in}, Remaining={categories.total_remaining}")

    def validate_game_state(self):
        """Validate game state consistency using unified system"""
        try:
            from unified_game_state import validate_game_state_consistency
            return validate_game_state_consistency(self)
        except ImportError:
            return {'is_consistent': True, 'warnings': [], 'errors': []}
