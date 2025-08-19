"""
All-In Logic Module - UPDATED: Uses player_state_manager.py as single source of truth
Handles all-in specific scenarios with timer integration while eliminating duplicate logic
"""

# UPDATED: Import player_state_manager as single source of truth
from player_state_manager import (
    get_player_categories,
    get_active_players,
    get_all_in_players,
    get_remaining_players,
    get_players_with_chips,
    get_players_with_bets,
    count_active_players,
    count_all_in_players,
    has_all_in_scenario,
    get_winner_if_single
)

# UPDATED: Import unified system for other operations
from unified_game_state import (
    UnifiedGameStateManager,
    detect_and_award_single_winner,
    check_single_winner_unified,
    award_pot_unified,
    get_unified_game_state,
    get_corrected_all_in_state
)

from config import DEFAULT_PAUSE_DURATION
from all_in_timer import handle_all_in_with_timer, handle_call_with_timer, check_all_in_auto_progression
import logging

logger = logging.getLogger(__name__)

class StreamlinedAllInProcessor:
    """
    UPDATED: All-in processing using player_state_manager for all player categorization
    Eliminates duplicate logic while maintaining timer integration
    """
    
    def __init__(self, game):
        self.game = game
        self.unified_manager = UnifiedGameStateManager(game)

    def process_all_in_action(self, player, session=None):
        """
        UPDATED: All-in processing using player_state_manager and unified validation
        Returns: (success, message, side_effects)
        """
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(self.game)
        if player not in active_players:
            return False, f"Player {player.id} cannot go all-in", {}

        if player.chips <= 0:
            return False, f"Player {player.id} has no chips to go all-in", {}

        # FIXED: Calculate correct pot contribution
        current_commitment = player.current_bet
        additional_chips = player.chips  # Additional chips being added
        total_commitment = current_commitment + additional_chips

        # Update player state
        player.current_bet = total_commitment
        self.game.pot += additional_chips  # Add only additional chips
        player.chips = 0
        player.all_in = True

        # Update game bet if this raises
        if player.current_bet > self.game.current_bet:
            self.game.current_bet = player.current_bet
            self.game.raise_occurred = True

        # Check for side pots using existing side_pot.py logic
        from side_pot import create_side_pots_if_needed
        side_pots_created = create_side_pots_if_needed(self.game)

        # NEW: Timer integration with unified state
        timer_config = {}
        if session:
            updated_state = self.unified_manager.get_comprehensive_game_state()
            if updated_state['game_flow']['auto_progression_needed']:
                timer_config = handle_all_in_with_timer(self.game, session, player.id, additional_chips)

        side_effects = {
            'reveal_cards': True,
            'all_in_amount': additional_chips,
            'pot_updated': True,
            'side_pots_created': side_pots_created,
            **timer_config
        }

        message = f"Player {player.id} went All-In with ${additional_chips} (Total: ${total_commitment}, Pot: ${self.game.pot})"
        logger.info(message)
        return True, message, side_effects

    def process_call_to_all_in(self, calling_player, session=None):
        """
        UPDATED: Process call when all-in players exist using player_state_manager
        Returns: (success, message, side_effects)
        """
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(self.game)
        if calling_player not in active_players:
            return False, f"Player {calling_player.id} cannot call", {}

        # Calculate call amount
        to_call = self.game.current_bet - calling_player.current_bet
        actual_call = min(to_call, calling_player.chips)

        if actual_call <= 0:
            return False, f"Player {calling_player.id} has nothing to call", {}

        # Update player and pot
        calling_player.chips -= actual_call
        calling_player.current_bet += actual_call
        self.game.pot += actual_call

        if calling_player.chips == 0:
            calling_player.all_in = True
            message = f"Player {calling_player.id} called ${actual_call} and is now all-in."
        else:
            message = f"Player {calling_player.id} called ${actual_call}."

        # Check for side pots using existing side_pot.py logic
        from side_pot import create_side_pots_if_needed
        side_pots_created = create_side_pots_if_needed(self.game)

        # NEW: Timer integration with unified state
        timer_config = {}
        if session:
            updated_state = self.unified_manager.get_comprehensive_game_state()
            if updated_state['game_flow']['auto_progression_needed']:
                timer_config = handle_call_with_timer(self.game, session, calling_player.id, actual_call)

        side_effects = {
            'advance_player': True,
            'pot_updated': True,
            'side_pots_created': side_pots_created,
            **timer_config
        }

        logger.info(message)
        return True, message, side_effects

class StreamlinedAllInValidator:
    """
    UPDATED: All-in validation using player_state_manager for all player categorization
    """
    
    @staticmethod
    def validate_action_with_all_in(player, action, game):
        """
        UPDATED: Validation using player_state_manager and unified game state system
        Returns: (is_valid, error_message)
        """
        # UPDATED: Use player_state_manager for validation
        active_players = get_active_players(game)
        all_in_players = get_all_in_players(game)

        # Basic player validation
        if player.folded:
            return False, f"Player {player.id} has folded"

        if player.all_in:
            return False, f"Player {player.id} is already all-in"

        if player.chips <= 0:
            return False, f"Player {player.id} has no chips"

        # Action-specific validation with all-in context
        if len(all_in_players) > 0:  # UPDATED: Use player_state_manager
            # With all-in players present, limit actions
            valid_actions = ['call', 'fold', 'all_in']
            if action not in valid_actions:
                return False, "With all-in players present, only call, fold, or all-in are allowed"

            # Call validation in all-in context
            if action == 'call':
                to_call = game.current_bet - player.current_bet
                if to_call >= player.chips:
                    return False, "Insufficient chips to call - must go all-in or fold"

        return True, ""

# =============================================
# UPDATED API FUNCTIONS - Using player_state_manager
# =============================================

def process_all_in_action(player, game, session=None):
    """
    UPDATED: Main all-in processing function using player_state_manager
    """
    processor = StreamlinedAllInProcessor(game)
    return processor.process_all_in_action(player, session)

def process_call_to_all_in(calling_player, game, session=None):
    """
    UPDATED: Main call processing function using player_state_manager
    """
    processor = StreamlinedAllInProcessor(game)
    return processor.process_call_to_all_in(calling_player, session)

def validate_action_with_all_in(player, action, game):
    """
    UPDATED: Main validation function using player_state_manager
    """
    return StreamlinedAllInValidator.validate_action_with_all_in(player, action, game)

# =============================================
# WINNER DETECTION - Using unified system (eliminates duplicates)
# =============================================

def check_single_winner_after_fold(game):
    """
    UPDATED: Uses unified winner detection system
    Returns: (has_single_winner, winner_player, total_pot_amount)
    """
    return check_single_winner_unified(game)

def award_single_winner_pot(game, winner):
    """
    UPDATED: Uses unified pot awarding system
    """
    return award_pot_unified(game, winner)

# =============================================
# STATE ANALYSIS - Using player_state_manager (eliminates duplicates)
# =============================================

def get_all_in_game_state(game):
    """
    UPDATED: Returns unified all-in state with guaranteed consistency
    """
    return get_corrected_all_in_state(game)

def get_all_in_display_info(game):
    """
    UPDATED: Get display information using player_state_manager
    """
    # UPDATED: Use player_state_manager instead of manual categorization
    all_in_players = get_all_in_players(game)
    return {
        'has_all_in_players': len(all_in_players) > 0,
        'all_in_player_ids': [p.id for p in all_in_players],
        'all_in_count': len(all_in_players),
        'show_hole_cards': len(all_in_players) > 0,
        'dramatic_reveal': False  # Using timer system instead
    }

# =============================================
# BETTING ROUND INTEGRATION - Using player_state_manager
# =============================================

def integrate_with_betting_round_complete(game):
    """
    UPDATED: Integration with betting round completion using player_state_manager
    """
    # UPDATED: Use player_state_manager for all-in detection
    if not has_all_in_scenario(game):
        return None

    comprehensive_state = get_unified_game_state(game)

    # Check if betting should continue
    if comprehensive_state['game_flow']['betting_complete']:
        return True

    return False

def should_auto_advance_to_showdown(game):
    """
    UPDATED: Auto-advance logic using player_state_manager and unified system
    """
    comprehensive_state = get_unified_game_state(game)

    if comprehensive_state['game_flow']['showdown_required']:
        return True, "Auto-showdown triggered by unified system"

    return False, ""

# =============================================
# POT MANAGEMENT - Using existing side_pot.py (eliminates duplicates)
# =============================================

def consolidate_current_bets_to_pot(game):
    """
    UTILITY: Consolidate current bets to pot
    """
    from unified_game_state import UnifiedPotManager
    pot_manager = UnifiedPotManager(game)
    return pot_manager.consolidate_current_bets_to_pot()

def distribute_pots_at_showdown(game, hand_evaluations):
    """
    UPDATED: Use existing side_pot.py distribution system
    """
    # Import here to avoid circular dependency
    from side_pot import distribute_all_pots
    return distribute_all_pots(game, hand_evaluations)

def eliminate_losing_all_in_players(game, showdown_results):
    """
    UPDATED: Eliminate players using player_state_manager
    """
    eliminated_players = []
    winners = set(result['player_id'] for result in showdown_results if result.get('amount_won', 0) > 0)

    # UPDATED: Use player_state_manager for all-in player detection
    all_in_players = get_all_in_players(game)

    for player in all_in_players:
        if player.chips == 0 and player.id not in winners:
            player.folded = True  # Mark as eliminated
            eliminated_players.append(player.id)
            logger.info(f"Player {player.id} eliminated (all-in with no winnings)")

    return eliminated_players

# =============================================
# SIDE POT CREATION - Using existing side_pot.py system
# =============================================

def create_side_pots_for_all_in(game):
    """
    UPDATED: Use existing side_pot.py system instead of duplicate logic
    """
    # Import here to avoid circular dependency
    from side_pot import create_side_pots_if_needed
    return create_side_pots_if_needed(game)

# =============================================
# TIMER INTEGRATION - Preserved from original
# =============================================

def check_all_in_requirements(game):
    """
    UPDATED: Requirements check using player_state_manager
    """
    # UPDATED: Use player_state_manager for comprehensive analysis
    categories = get_player_categories(game)
    all_in_count = len(categories.all_in_players)
    active_count = len(categories.active_players)

    comprehensive_state = get_unified_game_state(game)
    all_in_state = comprehensive_state['all_in_state']

    return all_in_state['requires_side_pots'], {
        'total_all_in': all_in_count,
        'active_remaining': active_count,
        'all_in_players': [p.id for p in categories.all_in_players],
        'requires_side_pots': all_in_state['requires_side_pots'],
        'auto_showdown': all_in_state['auto_showdown_ready']
    }

# =============================================
# PLAYER STATE ANALYSIS - Using player_state_manager
# =============================================

def get_all_in_player_analysis(game):
    """
    NEW: Comprehensive all-in player analysis using player_state_manager
    """
    categories = get_player_categories(game)

    return {
        'all_in_players': categories.all_in_players,
        'all_in_count': categories.total_all_in,
        'active_players': categories.active_players,
        'active_count': categories.total_active,
        'remaining_players': categories.remaining_players,
        'remaining_count': categories.total_remaining,
        'has_all_in_scenario': categories.has_all_in_players,
        'betting_action_required': categories.total_active > 1,
        'single_active_remaining': categories.total_active == 1,
        'only_all_ins_remain': categories.total_active == 0 and categories.total_all_in > 0
    }

def should_reveal_hole_cards(game):
    """
    NEW: Determine if hole cards should be revealed using player_state_manager
    """
    categories = get_player_categories(game)

    # Reveal cards when 2+ all-in players and 1 or fewer active players
    should_reveal = categories.total_all_in >= 2 and categories.total_active <= 1

    return should_reveal, {
        'reason': 'Multiple all-in players with minimal active players' if should_reveal else 'Normal betting continues',
        'all_in_count': categories.total_all_in,
        'active_count': categories.total_active
    }

def get_progression_requirements(game):
    """
    NEW: Get auto-progression requirements using player_state_manager
    """
    categories = get_player_categories(game)
    comprehensive_state = get_unified_game_state(game)

    return {
        'auto_progression_needed': comprehensive_state['game_flow']['auto_progression_needed'],
        'showdown_required': comprehensive_state['game_flow']['showdown_required'],
        'betting_complete': comprehensive_state['game_flow']['betting_complete'],
        'player_breakdown': {
            'active': categories.total_active,
            'all_in': categories.total_all_in,
            'remaining': categories.total_remaining,
            'folded': len(categories.folded_players)
        },
        'next_action': 'auto_progress' if comprehensive_state['game_flow']['auto_progression_needed'] else 'continue_betting'
    }

# =============================================
# LEGACY COMPATIBILITY (temporary during migration)
# =============================================

def check_single_winner(game):
    """LEGACY COMPATIBILITY: Use unified system"""
    return check_single_winner_unified(game)

def award_pot_to_winner(game, winner):
    """LEGACY COMPATIBILITY: Use unified system"""
    return award_pot_unified(game, winner)

# =============================================
# DEBUG AND LOGGING - Using player_state_manager
# =============================================

def debug_all_in_state(game, message_prefix=""):
    """UPDATED: Debug helper using player_state_manager"""
    if not logger.isEnabledFor(logging.DEBUG):
        return

    # UPDATED: Use player_state_manager for comprehensive analysis
    categories = get_player_categories(game)
    comprehensive_state = get_unified_game_state(game)

    logger.debug(f"{message_prefix} ALL-IN DEBUG (PLAYER_STATE_MANAGER):")
    logger.debug(f" Player categories: Active={categories.total_active}, All-in={categories.total_all_in}, Remaining={categories.total_remaining}")
    logger.debug(f" All-in state: {comprehensive_state['all_in_state']}")
    logger.debug(f" Game flow: {comprehensive_state['game_flow']}")
    logger.debug(f" Winner detection: {comprehensive_state['winner_detection']}")

    # UPDATED: Log individual player states using categories
    logger.debug(f" Active players: {[p.id for p in categories.active_players]}")
    logger.debug(f" All-in players: {[p.id for p in categories.all_in_players]}")
    logger.debug(f" Folded players: {[p.id for p in categories.folded_players]}")

def validate_all_in_consistency(game):
    """
    NEW: Validate all-in state consistency using player_state_manager
    """
    categories = get_player_categories(game)
    comprehensive_state = get_unified_game_state(game)

    validation_results = {
        'is_consistent': True,
        'warnings': [],
        'errors': []
    }

    # Check if player categorization is consistent
    total_players = len(game.players)
    categorized_players = (
        categories.total_active +
        categories.total_all_in +
        len(categories.folded_players) +
        len(categories.eliminated_players)
    )

    if categorized_players != total_players:
        validation_results['errors'].append(f"Player categorization mismatch: {categorized_players} categorized vs {total_players} total")
        validation_results['is_consistent'] = False

    # Check all-in state consistency
    if categories.has_all_in_players != comprehensive_state['all_in_state']['has_all_in_players']:
        validation_results['errors'].append("All-in state mismatch between player_state_manager and unified_game_state")
        validation_results['is_consistent'] = False

    # Check for proper betting completion logic
    if categories.total_active > 1 and comprehensive_state['game_flow']['auto_progression_needed']:
        validation_results['warnings'].append("Auto-progression triggered with multiple active players - may cause issues")

    return validation_results

if __name__ == "__main__":
    print("🎯 Updated All-In Module - Uses player_state_manager.py")
    print("✅ Player categorization UNIFIED through player_state_manager")
    print("✅ Duplicate logic ELIMINATED")
    print("✅ Winner detection CONSOLIDATED")
    print("✅ Pot management UNIFIED")
    print("✅ Timer integration PRESERVED")
    print("✅ Debug and validation ENHANCED")
    print("🚀 Ready for streamlined operation with single source of truth")
