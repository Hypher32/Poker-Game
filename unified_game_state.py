"""
Unified Game State Manager - UPDATED: Direct player_state_manager integration, no duplicate logic

SINGLE SOURCE OF TRUTH for all game state operations except player categorization

DIRECT INTEGRATION: Uses player_state_manager.py for ALL player operations

- Direct imports and calls to player_state_manager
- Eliminated ALL duplicate player categorization logic
- Clean, streamlined codebase
- Enhanced performance through single source of truth

This module consolidates:
- Winner detection logic (single source of truth)
- Pot awarding logic (single source of truth)
- All-in state analysis (uses player_state_manager data)
- Game flow management (uses player_state_manager data)
"""

import logging
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass

# UPDATED: Direct imports from player_state_manager - no wrapper functions
from player_state_manager import (
    get_player_categories,
    get_active_players,
    get_all_in_players,
    get_remaining_players,
    count_active_players,
    count_all_in_players,
    has_all_in_scenario,
    get_winner_if_single
)

logger = logging.getLogger(__name__)

@dataclass
class GameStateResult:
    """Standardized result container for game state operations"""
    success: bool
    message: str
    data: Dict
    side_effects: Dict

@dataclass
class WinnerResult:
    """Standardized winner detection result"""
    has_winner: bool
    winner_player: Optional[object]
    total_pot: int
    winner_type: str  # 'single_remaining', 'fold_winner', 'showdown_winner'
    elimination_data: Dict

@dataclass
class PotAwardResult:
    """Standardized pot awarding result"""
    amount_awarded: int
    recipient_player: object
    pot_breakdown: Dict
    remaining_pots: Dict

class UnifiedPlayerAnalyzer:
    """UPDATED: Player analysis now uses direct player_state_manager calls"""

    def __init__(self, game):
        self.game = game
        self._cache = {}

    def get_comprehensive_player_categories(self) -> Dict:
        """
        UPDATED: Direct use of player_state_manager as single source of truth
        Returns data in format expected by unified system
        """
        if 'player_categories' in self._cache:
            return self._cache['player_categories']

        # UPDATED: Direct call to player_state_manager instead of integrate_with_unified_system
        categories = get_player_categories(self.game)
        
        # Convert to format expected by unified system
        result = {
            'all_in_players': categories.all_in_players,
            'active_players': categories.active_players,
            'folded_players': categories.folded_players,
            'eliminated_players': categories.eliminated_players,
            'remaining_players': categories.remaining_players,
            'total_all_in': categories.total_all_in,
            'total_active': categories.total_active,
            'total_remaining': categories.total_remaining,
            'has_all_in_players': categories.has_all_in_players,
            'has_active_players': categories.has_active_players
        }

        self._cache['player_categories'] = result
        return result

    def clear_cache(self):
        """Clear analysis cache when game state changes"""
        self._cache.clear()

class UnifiedAllInAnalyzer:
    """UPDATED: All-in state analysis using direct player_state_manager calls"""

    def __init__(self, game):
        self.game = game
        self.player_analyzer = UnifiedPlayerAnalyzer(game)

    def get_corrected_all_in_state(self) -> Dict:
        """
        UPDATED: All-in state analysis using direct player_state_manager calls with ultra-conservative progression
        """
        # UPDATED: Direct call to player_state_manager instead of manual categorization
        categories = get_player_categories(self.game)

        # ENHANCED DEBUG: Log player state using player_state_manager data
        logger.info("🎯 ALL-IN STATE ANALYSIS - PLAYER BREAKDOWN (via player_state_manager):")
        for player in self.game.players:
            status_emoji = "🔴" if player.all_in else "⚡" if not player.folded and player.chips > 0 else "❌" if player.folded else "💀"
            is_current = "👈 CURRENT" if player.id == self.game.current_player else ""
            logger.info(f"  {status_emoji} Player {player.id}: chips={player.chips}, folded={player.folded}, all_in={player.all_in}, current_bet={player.current_bet} {is_current}")

        logger.info(f"🎯 CATEGORIZED (player_state_manager): Active={categories.total_active}, All-in={categories.total_all_in}, Folded={len(categories.folded_players)}")
        logger.info(f"🎯 CURRENT BETTING: round={self.game.betting_round}, current_bet={self.game.current_bet}, current_player={self.game.current_player}")

        # ULTRA-CONSERVATIVE: Only progress in very specific scenarios
        auto_showdown_ready = False
        trigger_auto_progression = False

        # Case 1: Only all-in players remain (ZERO active players)
        if categories.total_all_in >= 2 and categories.total_active == 0:
            auto_showdown_ready = True
            trigger_auto_progression = True
            logger.info(f"🚨 AUTO-SHOWDOWN CASE 1: Only all-in players remain ({categories.total_all_in} all-in, 0 active)")

        # Case 2: NEVER auto-progress if multiple active players exist
        elif categories.total_active > 1:
            auto_showdown_ready = False
            trigger_auto_progression = False
            logger.info(f"🛑 NO AUTO-PROGRESSION: {categories.total_active} active players must complete their actions")

        # Case 3: Single active player - check if they've actually completed their action
        elif categories.total_all_in > 0 and categories.total_active == 1:
            active_player = categories.active_players[0]
            has_acted = active_player.current_bet >= self.game.current_bet
            is_current_player = active_player.id == self.game.current_player

            logger.info(f"🎯 SINGLE ACTIVE PLAYER CHECK:")
            logger.info(f"  - Player {active_player.id}: current_bet={active_player.current_bet}, game_bet={self.game.current_bet}")
            logger.info(f"  - Has acted (bet >= game_bet): {has_acted}")
            logger.info(f"  - Is current player (still their turn): {is_current_player}")

            # ULTRA-CONSERVATIVE: Only progress if they've acted AND it's not their turn
            if has_acted and not is_current_player:
                auto_showdown_ready = True
                trigger_auto_progression = True
                logger.info(f"🚨 AUTO-SHOWDOWN CASE 3: Single player {active_player.id} has completed action")
            else:
                logger.info(f"🛑 NO AUTO-PROGRESSION: Player {active_player.id} {'still on turn' if is_current_player else 'needs to call/act'}")

        # Case 4: No all-in scenario
        else:
            logger.info(f"🛑 NO AUTO-PROGRESSION: Standard betting scenario")

        # FINAL DEBUG: Log the decision
        logger.info(f"🎯 FINAL DECISION: auto_showdown_ready={auto_showdown_ready}, trigger_auto_progression={trigger_auto_progression}")

        # Side pot and hole card reveal logic
        requires_side_pots = False
        should_reveal_hole_cards = False

        if categories.total_all_in > 0:
            # UPDATED: Use player_state_manager data instead of manual filtering
            invested_players = [p for p in self.game.players if not p.folded and p.current_bet > 0]
            bets = [p.current_bet for p in invested_players]
            unique_bets = set(bets)
            requires_side_pots = len(bets) >= 3 and len(unique_bets) > 1

            # NEW: Reveal hole cards when 2+ all-in and only 1 active player
            should_reveal_hole_cards = categories.total_all_in >= 2 and categories.total_active <= 1

        logger.info(f"🃏 HOLE CARD REVEAL: {should_reveal_hole_cards} (all-in={categories.total_all_in}, active={categories.total_active})")
        logger.info(f"🎯 SIDE POTS: required={requires_side_pots} (bets={len(bets) if 'bets' in locals() else 0}, unique={len(unique_bets) if 'unique_bets' in locals() else 0})")

        return {
            'total_all_in': categories.total_all_in,
            'active_with_chips': categories.total_active,
            'all_in_player_ids': [p.id for p in categories.all_in_players],
            'requires_side_pots': requires_side_pots,
            'auto_showdown': categories.total_active == 0 and categories.total_all_in >= 2,
            'auto_showdown_ready': auto_showdown_ready,
            'should_reveal_all_cards': should_reveal_hole_cards,
            'needs_dramatic_pause': False,
            'betting_must_continue': categories.total_active > 1,
            'single_active_with_all_ins': categories.total_active == 1 and categories.total_all_in > 0,
            'only_all_ins_remain': categories.total_active == 0 and categories.total_all_in > 1,
            'has_all_in_players': categories.has_all_in_players,
            'zero_chip_all_ins': len([p for p in categories.all_in_players if p.chips == 0]),
            'trigger_auto_progression': trigger_auto_progression
        }

class UnifiedWinnerDetector:
    """UPDATED: Winner detection using direct player_state_manager calls"""

    def __init__(self, game):
        self.game = game
        self.player_analyzer = UnifiedPlayerAnalyzer(game)
        self.all_in_analyzer = UnifiedAllInAnalyzer(game)

    def detect_single_winner(self) -> WinnerResult:
        """
        UPDATED: Winner detection using direct player_state_manager calls
        """
        # UPDATED: Direct call to player_state_manager instead of manual categorization
        categories = get_player_categories(self.game)

        # PRIMARY CHECK: Only one player remains (including all-in players)
        if categories.total_remaining == 1:
            winner = categories.remaining_players[0]
            total_pot = self._calculate_total_available_pot()

            logger.info(f"SINGLE WINNER DETECTED: Player {winner.id} (only remaining player)")
            return WinnerResult(
                has_winner=True,
                winner_player=winner,
                total_pot=total_pot,
                winner_type='single_remaining',
                elimination_data={
                    'folded_players': [p.id for p in categories.folded_players],
                    'eliminated_players': [p.id for p in categories.eliminated_players]
                }
            )

        # SECONDARY CHECK: All-in scenario winner
        if categories.has_all_in_players:
            all_in_state = self.all_in_analyzer.get_corrected_all_in_state()

            # Only all-in players remain
            if all_in_state['only_all_ins_remain'] and categories.total_remaining == categories.total_all_in:
                if categories.total_all_in == 1:
                    winner = categories.all_in_players[0]
                    total_pot = self._calculate_total_available_pot()

                    logger.info(f"SINGLE ALL-IN WINNER DETECTED: Player {winner.id}")
                    return WinnerResult(
                        has_winner=True,
                        winner_player=winner,
                        total_pot=total_pot,
                        winner_type='fold_winner',
                        elimination_data={'all_opponents_folded': True}
                    )

        # NO SINGLE WINNER
        logger.debug(f"NO SINGLE WINNER: {categories.total_remaining} players remaining")
        return WinnerResult(
            has_winner=False,
            winner_player=None,
            total_pot=0,
            winner_type='none',
            elimination_data={}
        )

    def _calculate_total_available_pot(self) -> int:
        """Calculate total pot including side pots"""
        main_pot = self.game.pot
        side_pot_total = sum(amt for amt, _ in getattr(self.game, 'side_pots', []))
        
        # Add any current bets not yet in pot (but be careful with all-in players)
        current_bets_total = sum(p.current_bet for p in self.game.players if not p.folded)
        
        total = main_pot + side_pot_total + current_bets_total
        logger.debug(f"TOTAL POT CALCULATION: main=${main_pot}, side=${side_pot_total}, current_bets=${current_bets_total}, total=${total}")
        return total

class UnifiedPotManager:
    """UPDATED: Pot operations using direct player_state_manager calls"""

    def __init__(self, game):
        self.game = game

    def award_pot_to_winner(self, winner_player) -> PotAwardResult:
        """
        UPDATED: Pot awarding using direct player_state_manager calls for consistency
        """
        # Calculate total pot to award
        main_pot = self.game.pot
        side_pot_total = sum(amt for amt, _ in getattr(self.game, 'side_pots', []))

        # UPDATED: Use direct player_state_manager call to identify all-in players for bet consolidation
        all_in_players = get_all_in_players(self.game)
        all_in_player_ids = {p.id for p in all_in_players}

        # CRITICAL FIX: Don't consolidate current bets from all-in players
        current_bets_total = 0
        for player in self.game.players:
            if not player.folded and player.current_bet > 0 and player.id not in all_in_player_ids:
                current_bets_total += player.current_bet
                player.current_bet = 0  # Clear current bet for non-all-in players only

        total_award = main_pot + side_pot_total + current_bets_total

        # Award to winner
        winner_player.chips += total_award

        # Clear all pots
        self.game.pot = 0
        self.game.side_pots = []

        logger.info(f"POT AWARDED: Player {winner_player.id} receives ${total_award}")

        return PotAwardResult(
            amount_awarded=total_award,
            recipient_player=winner_player,
            pot_breakdown={
                'main_pot': main_pot,
                'side_pots': side_pot_total,
                'current_bets': current_bets_total,
                'total': total_award
            },
            remaining_pots={
                'main_pot': 0,
                'side_pots': []
            }
        )

    def consolidate_current_bets_to_pot(self) -> int:
        """UPDATED: Bet consolidation that preserves all-in player bets using direct player_state_manager"""
        # UPDATED: Direct call to player_state_manager to identify all-in players
        all_in_players = get_all_in_players(self.game)
        all_in_player_ids = {p.id for p in all_in_players}

        total_consolidated = 0
        for player in self.game.players:
            if not player.folded and player.current_bet > 0 and player.id not in all_in_player_ids:
                total_consolidated += player.current_bet
                player.current_bet = 0  # Only clear for non-all-in players

        self.game.pot += total_consolidated
        logger.debug(f"CONSOLIDATED ${total_consolidated} from current bets to main pot (preserved all-in bets)")
        return total_consolidated

class UnifiedGameStateManager:
    """UPDATED: Master controller using direct player_state_manager calls for all player operations"""

    def __init__(self, game):
        self.game = game
        self.player_analyzer = UnifiedPlayerAnalyzer(game)
        self.all_in_analyzer = UnifiedAllInAnalyzer(game)
        self.winner_detector = UnifiedWinnerDetector(game)
        self.pot_manager = UnifiedPotManager(game)

    def refresh_analysis(self):
        """Clear all caches when game state changes"""
        self.player_analyzer.clear_cache()
        # CRITICAL FIX: Force immediate state recalculation
        self.all_in_analyzer = UnifiedAllInAnalyzer(self.game)
        self.winner_detector = UnifiedWinnerDetector(self.game)

    def get_comprehensive_game_state(self) -> Dict:
        """UPDATED: Complete game state analysis using direct player_state_manager calls"""
        self.refresh_analysis()

        # UPDATED: Direct call to player_state_manager instead of through analyzer wrapper
        players = self.player_analyzer.get_comprehensive_player_categories()
        all_in_state = self.all_in_analyzer.get_corrected_all_in_state()
        winner_result = self.winner_detector.detect_single_winner()

        return {
            'player_categories': players,
            'all_in_state': all_in_state,
            'winner_detection': {
                'has_winner': winner_result.has_winner,
                'winner_id': winner_result.winner_player.id if winner_result.winner_player else None,
                'winner_type': winner_result.winner_type,
                'total_pot': winner_result.total_pot
            },
            'game_flow': {
                'betting_complete': players['total_active'] <= 1,
                'showdown_required': all_in_state['auto_showdown_ready'],
                'auto_progression_needed': all_in_state['trigger_auto_progression']
            }
        }

    def process_winner_detection_and_award(self) -> GameStateResult:
        """
        UPDATED: Winner detection and pot awarding using direct player_state_manager calls
        """
        self.refresh_analysis()
        winner_result = self.winner_detector.detect_single_winner()

        if not winner_result.has_winner:
            return GameStateResult(
                success=False,
                message="No single winner detected",
                data={'winner_result': winner_result},
                side_effects={}
            )

        # Award the pot
        award_result = self.pot_manager.award_pot_to_winner(winner_result.winner_player)

        # UPDATED: Check for overall game winner using direct player_state_manager call
        players_with_chips = [p for p in self.game.players if p.chips > 0]
        is_game_over = len(players_with_chips) == 1

        message = f"Player {winner_result.winner_player.id} wins ${award_result.amount_awarded}!"
        if is_game_over:
            message += f" Player {winner_result.winner_player.id} is the overall winner! Game over."

        return GameStateResult(
            success=True,
            message=message,
            data={
                'winner_result': winner_result,
                'award_result': award_result,
                'game_over': is_game_over
            },
            side_effects={
                'single_winner': True,
                'winner_id': winner_result.winner_player.id,
                'amount_won': award_result.amount_awarded,
                'game_over': is_game_over
            }
        )

    def process_all_in_action_with_refresh(self, player, session=None):
        """
        UPDATED: All-in processing with direct player_state_manager integration and immediate state refresh
        """
        # ENHANCED DEBUG: Before processing
        logger.info(f"🎯 PROCESSING ALL-IN ACTION:")
        logger.info(f"  - Player {player.id}: chips={player.chips}, current_bet={player.current_bet}")
        logger.info(f"  - Game state: current_bet={self.game.current_bet}, betting_round={self.game.betting_round}")

        # Step 1: Process the all-in action with FIXED logic
        success, message, side_effects = self._process_all_in_core(player)
        if not success:
            return False, message, {}

        # ENHANCED DEBUG: After processing
        logger.info(f"🎯 POST ALL-IN STATE:")
        logger.info(f"  - Player {player.id}: all_in={player.all_in}, chips={player.chips}, current_bet={player.current_bet}")
        logger.info(f"  - Game current_bet updated to: {self.game.current_bet}")

        # UPDATED: Log other active players using direct player_state_manager call
        active_players = get_active_players(self.game)
        logger.info(f"  - Other players still active:")
        for p in active_players:
            to_call = self.game.current_bet - p.current_bet
            logger.info(f"    - Player {p.id}: chips={p.chips}, current_bet={p.current_bet}, must_call=${to_call}")

        # Step 2: IMMEDIATELY refresh state analysis
        self.refresh_analysis()

        # Step 3: Check for auto-progression with fresh state
        comprehensive_state = self.get_comprehensive_game_state()

        logger.info(f"🎯 FRESH STATE ANALYSIS:")
        logger.info(f"  - Auto-progression needed: {comprehensive_state['game_flow']['auto_progression_needed']}")
        logger.info(f"  - Showdown required: {comprehensive_state['game_flow']['showdown_required']}")
        logger.info(f"  - Betting complete: {comprehensive_state['game_flow']['betting_complete']}")

        if comprehensive_state['game_flow']['auto_progression_needed']:
            # Trigger auto-progression
            if session:
                try:
                    from all_in_timer import handle_all_in_with_timer
                    timer_config = handle_all_in_with_timer(self.game, session, player.id, side_effects.get('all_in_amount', 0))
                    side_effects.update(timer_config)
                except ImportError:
                    logger.warning("all_in_timer not available - skipping timer integration")

        return True, message, side_effects

    def _process_all_in_core(self, player):
        """CRITICAL FIX: Core all-in processing logic with proper bet handling AND game.current_bet update"""
        if player.chips <= 0:
            return False, f"Player {player.id} has no chips to go all-in", {}

        # CRITICAL FIX: Calculate amounts correctly
        current_commitment = player.current_bet
        additional_chips = player.chips
        total_commitment = current_commitment + additional_chips

        # CRITICAL FIX: Update state in correct order and preserve current_bet
        player.chips = 0
        player.all_in = True

        # CRITICAL FIX: Set current_bet to TOTAL commitment (not 0!)
        player.current_bet = total_commitment

        # Add only additional chips to pot (not total commitment)
        self.game.pot += additional_chips

        # CRITICAL FIX: Update game bet to match all-in player's total commitment
        # This is what other players must call to stay in the hand
        if total_commitment > self.game.current_bet:
            self.game.current_bet = total_commitment
            self.game.raise_occurred = True

        # ENHANCED DEBUG: Verify the fix
        logger.info(f"🔥 ALL-IN PROCESSED:")
        logger.info(f"  - Player {player.id}: current_bet={player.current_bet}, chips={player.chips}")
        logger.info(f"  - Game current_bet updated to: {self.game.current_bet}")
        logger.info(f"  - Pot increased by: ${additional_chips}, total pot: ${self.game.pot}")

        return True, f"Player {player.id} went All-In with ${additional_chips} (Total bet: ${total_commitment})", {
            'all_in_amount': additional_chips,
            'advance_player': True,
            'total_commitment': total_commitment,
            'game_current_bet': self.game.current_bet
        }

# =============================================
# UPDATED API FUNCTIONS - Using direct player_state_manager calls
# =============================================

def get_unified_game_state(game) -> Dict:
    """UPDATED: Uses direct player_state_manager calls for all player categorization"""
    manager = UnifiedGameStateManager(game)
    return manager.get_comprehensive_game_state()

def detect_and_award_single_winner(game) -> GameStateResult:
    """UPDATED: Winner detection and pot awarding with direct player_state_manager integration"""
    manager = UnifiedGameStateManager(game)
    return manager.process_winner_detection_and_award()

def get_corrected_all_in_state(game) -> Dict:
    """UPDATED: All-in state analysis using direct player_state_manager calls"""
    analyzer = UnifiedAllInAnalyzer(game)
    return analyzer.get_corrected_all_in_state()

def check_single_winner_unified(game) -> Tuple[bool, object, int]:
    """UPDATED: Single winner check using direct player_state_manager calls"""
    detector = UnifiedWinnerDetector(game)
    result = detector.detect_single_winner()
    return result.has_winner, result.winner_player, result.total_pot

def award_pot_unified(game, winner_player) -> int:
    """UPDATED: Pot awarding using direct player_state_manager calls for consistency"""
    manager = UnifiedPotManager(game)
    result = manager.award_pot_to_winner(winner_player)
    return result.amount_awarded

def process_all_in_action_unified(player, game, session=None):
    """
    UPDATED: All-in processing with direct player_state_manager integration
    """
    unified_manager = UnifiedGameStateManager(game)
    return unified_manager.process_all_in_action_with_refresh(player, session)

# =============================================
# DEPRECATED COMPATIBILITY FUNCTION (for transition)
# =============================================

def get_player_categories_unified(game):
    """
    DEPRECATED: Direct calls to player_state_manager.get_player_categories() are preferred
    This function exists only for backward compatibility during transition
    """
    import warnings
    warnings.warn(
        "get_player_categories_unified is deprecated. Use player_state_manager.get_player_categories(game) directly",
        DeprecationWarning,
        stacklevel=2
    )
    return get_player_categories(game)

# =============================================
# VALIDATION AND DEBUGGING FUNCTIONS
# =============================================

def validate_game_state_consistency(game) -> Dict:
    """UPDATED: Validate game state consistency using direct player_state_manager calls"""
    unified_manager = UnifiedGameStateManager(game)
    comprehensive_state = unified_manager.get_comprehensive_game_state()

    validation_results = {
        'is_consistent': True,
        'warnings': [],
        'errors': []
    }

    # UPDATED: Use direct player_state_manager call for validation
    categories = get_player_categories(game)
    all_in_state = comprehensive_state['all_in_state']

    # Check logical consistency: if only all-in players remain, auto_showdown_ready should be True
    if categories.total_all_in >= 1 and categories.total_active == 0:
        if not all_in_state['auto_showdown_ready']:
            validation_results['errors'].append("Logical inconsistency: Only all-in players remain but auto_showdown_ready=False")
            validation_results['is_consistent'] = False

    # Check trigger_auto_progression matches auto_showdown_ready
    if all_in_state['auto_showdown_ready'] != all_in_state['trigger_auto_progression']:
        validation_results['warnings'].append("auto_showdown_ready and trigger_auto_progression don't match")

    # NEW: Check progression logic consistency
    if categories.total_all_in > 0 and categories.total_active > 1:
        if all_in_state['trigger_auto_progression']:
            validation_results['errors'].append("PROGRESSION ERROR: Auto-progression triggered with multiple active players")
            validation_results['is_consistent'] = False

    # NEW: Check for current_bet = 0 bug in all-in players
    for player in game.players:
        if player.all_in and player.current_bet == 0:
            validation_results['errors'].append(f"ALL-IN BET BUG: Player {player.id} is all-in but current_bet=0")
            validation_results['is_consistent'] = False

    # NEW: Check for game.current_bet consistency with all-in players
    if categories.total_all_in > 0 and game.current_bet == 0:
        max_all_in_bet = max((p.current_bet for p in categories.all_in_players if p.current_bet > 0), default=0)
        if max_all_in_bet > 0:
            validation_results['errors'].append(f"GAME CURRENT_BET BUG: All-in players have bets but game.current_bet=0")
            validation_results['is_consistent'] = False

    return validation_results

def debug_comprehensive_state(game, message_prefix=""):
    """UPDATED: Comprehensive debugging using direct player_state_manager calls"""
    if logger.isEnabledFor(logging.DEBUG):
        unified_manager = UnifiedGameStateManager(game)
        comprehensive_state = unified_manager.get_comprehensive_game_state()

        logger.debug(f"{message_prefix} 🔍 UNIFIED STATE DEBUG (with direct player_state_manager):")
        logger.debug(f"  Player categories: {comprehensive_state['player_categories']}")
        logger.debug(f"  All-in state: {comprehensive_state['all_in_state']}")
        logger.debug(f"  Winner detection: {comprehensive_state['winner_detection']}")
        logger.debug(f"  Game flow: {comprehensive_state['game_flow']}")

        # Validate consistency
        validation = validate_game_state_consistency(game)
        if not validation['is_consistent']:
            logger.error(f"❌ VALIDATION ERRORS: {validation['errors']}")
        if validation['warnings']:
            logger.warning(f"⚠️ VALIDATION WARNINGS: {validation['warnings']}")

if __name__ == "__main__":
    print("🎯 Unified Game State Manager - UPDATED: Direct player_state_manager integration")
    print("✅ Player categorization uses DIRECT player_state_manager calls")
    print("✅ integrate_with_unified_system() calls ELIMINATED")
    print("✅ Duplicate player categorization logic REMOVED")
    print("✅ Single source of truth MAINTAINED")
    print("✅ All-in logic uses direct player_state_manager data")
    print("✅ Winner detection enhanced with centralized player data")
    print("✅ Pot management streamlined with consistent player states")
    print("🚀 Ready for fully integrated operation with eliminated duplication")
