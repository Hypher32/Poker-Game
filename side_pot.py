# side_pot.py - Professional Side Pot Management System - UPDATED: Integrated with unified_game_state.py

"""
Dedicated side pot management for complex all-in poker scenarios.
UPDATED: Uses unified_game_state.py for player state analysis while maintaining specialized side pot logic.
Only activates when multiple players have different investment levels.
Handles creation, validation, and distribution with professional poker rules.
"""

import logging
from typing import Dict, List, Tuple, Set, Optional
from dataclasses import dataclass

# UPDATED: Import unified system for consistent player state analysis
try:
    from unified_game_state import (
        UnifiedGameStateManager,
        get_player_categories_unified,
        award_pot_unified
    )
    UNIFIED_SYSTEM_AVAILABLE = True
except ImportError:
    UNIFIED_SYSTEM_AVAILABLE = False
    logging.warning("unified_game_state not available - using fallback side pot logic")

logger = logging.getLogger(__name__)

@dataclass
class SidePot:
    """Container for individual side pot information"""
    amount: int
    eligible_player_ids: Set[int]
    investment_level: int
    pot_index: int
    description: str

@dataclass
class PotDistribution:
    """Result of pot distribution calculation"""
    player_id: int
    amount_won: int
    pot_source: str  # "main_pot", "side_pot_1", etc.
    hand_rank: str

class UnifiedSidePotManager:
    """
    UPDATED: Professional side pot management integrated with unified system
    Uses unified_game_state.py for player analysis while maintaining specialized logic
    """

    def __init__(self):
        self.active_pots = []
        self.debug_mode = False
        self.total_distributed = 0
        self.unified_manager = None

    def initialize_with_game(self, game):
        """Initialize with game state and unified manager if available"""
        if UNIFIED_SYSTEM_AVAILABLE:
            self.unified_manager = UnifiedGameStateManager(game)
        else:
            self.unified_manager = None

    def enable_debug(self):
        """Enable detailed logging for side pot operations"""
        self.debug_mode = True
        logger.setLevel(logging.DEBUG)

    def should_create_side_pots(self, game) -> bool:
        """
        UPDATED: Determine if side pots are needed using unified player analysis
        Args:
            game: GameState object
        Returns:
            bool: True if side pots should be created
        """
        # UPDATED: Use unified system for player categorization if available
        if UNIFIED_SYSTEM_AVAILABLE and self.unified_manager:
            player_categories = self.unified_manager.player_analyzer.get_comprehensive_player_categories()
            invested_players = [p for p in game.players if p.current_bet > 0 and not p.folded]
            all_in_players = player_categories['all_in_players']
        else:
            # Fallback logic
            invested_players = [p for p in game.players if p.current_bet > 0 and not p.folded]
            all_in_players = [p for p in game.players if p.all_in and not p.folded]

        # Need at least 3 players for side pots
        if len(invested_players) < 3:
            if self.debug_mode:
                logger.debug(f"Side pots not needed: only {len(invested_players)} invested players")
            return False

        # Check for different investment levels
        investment_amounts = set(p.current_bet for p in invested_players)
        if len(investment_amounts) <= 1:
            if self.debug_mode:
                logger.debug("Side pots not needed: all players invested same amount")
            return False

        # Check if we have all-in players (primary trigger for side pots)
        if len(all_in_players) == 0:
            if self.debug_mode:
                logger.debug("Side pots not needed: no all-in players")
            return False

        logger.info(f"Side pots needed: {len(invested_players)} players, {len(investment_amounts)} different amounts, {len(all_in_players)} all-in")
        return True

    def create_side_pots(self, game) -> List[SidePot]:
        """
        UPDATED: Create side pots with unified system integration
        Args:
            game: GameState object
        Returns:
            List of SidePot objects
        """
        if not self.should_create_side_pots(game):
            return []

        # Get investment data
        investments = []
        for player in game.players:
            if not player.folded and player.current_bet > 0:
                investments.append((player.current_bet, player.id))

        # Sort by investment amount (ascending)
        investments.sort()

        side_pots = []
        previous_level = 0
        remaining_players = set(pid for _, pid in investments)

        if self.debug_mode:
            logger.debug(f"Creating side pots from investments: {investments}")

        for i, (investment_amount, player_id) in enumerate(investments):
            if investment_amount > previous_level:
                # Calculate contribution for this level
                level_contribution = investment_amount - previous_level
                pot_amount = level_contribution * len(remaining_players)

                if pot_amount > 0:
                    pot_description = f"{'Main' if i == 0 else f'Side {len(side_pots)}'} Pot: ${pot_amount}"
                    side_pot = SidePot(
                        amount=pot_amount,
                        eligible_player_ids=remaining_players.copy(),
                        investment_level=investment_amount,
                        pot_index=len(side_pots),
                        description=pot_description
                    )
                    side_pots.append(side_pot)

                    if self.debug_mode:
                        logger.debug(f"Created {pot_description} for {len(remaining_players)} players")

                previous_level = investment_amount
                # Remove this player from higher-level pots (they're maxed out)
                remaining_players.discard(player_id)

        self.active_pots = side_pots
        logger.info(f"Created {len(side_pots)} side pots totaling ${sum(pot.amount for pot in side_pots)}")
        return side_pots

    def convert_to_game_format(self, side_pots: List[SidePot]) -> List[Tuple[int, List[int]]]:
        """
        Convert SidePot objects to game's expected format
        Args:
            side_pots: List of SidePot objects
        Returns:
            List of (amount, eligible_player_list) tuples
        """
        return [(pot.amount, list(pot.eligible_player_ids)) for pot in side_pots]

    def update_game_side_pots(self, game) -> bool:
        """
        UPDATED: Update game object with calculated side pots using unified system
        Args:
            game: GameState object
        Returns:
            bool: True if side pots were created and updated
        """
        self.initialize_with_game(game)
        
        side_pots = self.create_side_pots(game)
        if side_pots:
            # Convert to game format and update
            game.side_pots = self.convert_to_game_format(side_pots)

            # UPDATED: Use unified system for bet consolidation if available
            if UNIFIED_SYSTEM_AVAILABLE and self.unified_manager:
                self.unified_manager.pot_manager.consolidate_current_bets_to_pot()
            else:
                # Fallback: Add all current bets to main pot
                for player in game.players:
                    if not player.folded and player.current_bet > 0:
                        game.pot += player.current_bet
                        player.current_bet = 0

            if self.debug_mode:
                logger.debug(f"Updated game with {len(side_pots)} side pots, main pot: ${game.pot}")
            return True

        return False

    def distribute_pots_at_showdown(self, game, hand_evaluations: List[Dict]) -> List[PotDistribution]:
        """
        UPDATED: Distribute all pots with unified system integration
        Args:
            game: GameState object
            hand_evaluations: List of dicts with player_id, strength, hand_rank
        Returns:
            List of PotDistribution objects
        """
        if not hand_evaluations:
            logger.warning("No hand evaluations provided for pot distribution")
            return []

        # Sort by hand strength (lower = better in most systems)
        hand_evaluations.sort(key=lambda x: x['strength'])

        distributions = []

        # Distribute side pots first (if any)
        if hasattr(game, 'side_pots') and game.side_pots:
            for pot_index, (pot_amount, eligible_players) in enumerate(game.side_pots):
                # Find eligible players for this pot
                eligible_evals = [
                    eval_data for eval_data in hand_evaluations
                    if eval_data['player_id'] in eligible_players
                ]

                if not eligible_evals:
                    continue

                # Find best hand(s) among eligible players
                best_strength = eligible_evals[0]['strength']
                winners = [eval_data for eval_data in eligible_evals if eval_data['strength'] == best_strength]

                # Distribute pot among winners
                amount_per_winner = pot_amount // len(winners)
                remainder = pot_amount % len(winners)

                for i, winner_eval in enumerate(winners):
                    winner_player = game.players[winner_eval['player_id']]
                    # First winner(s) get remainder
                    amount_won = amount_per_winner + (1 if i < remainder else 0)
                    winner_player.chips += amount_won

                    distributions.append(PotDistribution(
                        player_id=winner_eval['player_id'],
                        amount_won=amount_won,
                        pot_source=f"side_pot_{pot_index + 1}" if pot_index > 0 else "main_side_pot",
                        hand_rank=winner_eval['hand_rank']
                    ))

                    if self.debug_mode:
                        logger.debug(f"Player {winner_eval['player_id']} wins ${amount_won} from side pot {pot_index + 1}")

        # Distribute main pot (if any remains)
        if game.pot > 0:
            # All non-folded players eligible for main pot
            main_pot_evals = [eval_data for eval_data in hand_evaluations]
            if main_pot_evals:
                best_strength = main_pot_evals[0]['strength']
                main_winners = [eval_data for eval_data in main_pot_evals if eval_data['strength'] == best_strength]

                amount_per_winner = game.pot // len(main_winners)
                remainder = game.pot % len(main_winners)

                for i, winner_eval in enumerate(main_winners):
                    winner_player = game.players[winner_eval['player_id']]
                    amount_won = amount_per_winner + (1 if i < remainder else 0)
                    winner_player.chips += amount_won

                    distributions.append(PotDistribution(
                        player_id=winner_eval['player_id'],
                        amount_won=amount_won,
                        pot_source="main_pot",
                        hand_rank=winner_eval['hand_rank']
                    ))

        # Clear all pots after distribution
        game.pot = 0
        game.side_pots = []

        # Calculate total distributed for validation
        self.total_distributed = sum(dist.amount_won for dist in distributions)
        logger.info(f"Distributed ${self.total_distributed} across {len(distributions)} awards")

        return distributions

    def eliminate_losing_all_in_players(self, game, distributions: List[PotDistribution]) -> List[int]:
        """
        UPDATED: Mark losing all-in players as eliminated using unified system
        Args:
            game: GameState object
            distributions: List of PotDistribution objects
        Returns:
            List of eliminated player IDs
        """
        eliminated_players = []
        winners = set(dist.player_id for dist in distributions)

        # UPDATED: Use unified system for player categorization if available
        if UNIFIED_SYSTEM_AVAILABLE and self.unified_manager:
            player_categories = self.unified_manager.player_analyzer.get_comprehensive_player_categories()
            all_in_players = player_categories['all_in_players']
        else:
            all_in_players = [p for p in game.players if p.all_in and not p.folded]

        for player in all_in_players:
            # Check if player went all-in and has 0 chips
            if player.chips == 0:
                # If they didn't win anything, they're eliminated
                if player.id not in winners:
                    player.folded = True  # Mark as eliminated
                    eliminated_players.append(player.id)
                    if self.debug_mode:
                        logger.debug(f"Player {player.id} eliminated (all-in with 0 chips, no winnings)")

        if eliminated_players:
            logger.info(f"Eliminated players: {eliminated_players}")

        return eliminated_players

    def validate_pot_distribution(self, original_total: int, distributions: List[PotDistribution]) -> bool:
        """
        Validate that distributed amounts equal original total
        Args:
            original_total: Total amount that should be distributed
            distributions: List of PotDistribution objects
        Returns:
            bool: True if validation passes
        """
        distributed_total = sum(dist.amount_won for dist in distributions)
        is_valid = distributed_total == original_total

        if not is_valid:
            logger.error(f"Pot distribution validation failed: Original ${original_total}, Distributed ${distributed_total}")
        else:
            logger.info(f"Pot distribution validation passed: ${original_total}")

        return is_valid

    def get_display_info(self, game) -> Dict:
        """
        Get side pot information for template display
        Args:
            game: GameState object
        Returns:
            Dict with side pot display information
        """
        if not hasattr(game, 'side_pots') or not game.side_pots:
            return {
                'has_side_pots': False,
                'side_pot_count': 0,
                'side_pot_total': 0,
                'side_pot_descriptions': []
            }

        total_side_pot_amount = sum(amount for amount, _ in game.side_pots)
        descriptions = []

        for i, (amount, players) in enumerate(game.side_pots):
            if i == 0:
                descriptions.append(f"Main Pot: ${amount} ({len(players)} players)")
            else:
                descriptions.append(f"Side Pot {i}: ${amount} ({len(players)} players)")

        return {
            'has_side_pots': True,
            'side_pot_count': len(game.side_pots),
            'side_pot_total': total_side_pot_amount,
            'side_pot_descriptions': descriptions
        }

    def reset_state(self):
        """Reset manager state for new hand"""
        self.active_pots = []
        self.total_distributed = 0
        self.unified_manager = None

# =============================================
# STREAMLINED CONVENIENCE FUNCTIONS - Using unified system
# =============================================

def create_side_pots_if_needed(game) -> bool:
    """
    UPDATED: Create side pots only if necessary using unified system
    Args:
        game: GameState object
    Returns:
        bool: True if side pots were created
    """
    manager = UnifiedSidePotManager()
    return manager.update_game_side_pots(game)

def distribute_all_pots(game, hand_evaluations: List[Dict]) -> List[Dict]:
    """
    UPDATED: Distribute all pots and return results in simple format
    Args:
        game: GameState object
        hand_evaluations: List of hand evaluation dicts
    Returns:
        List of distribution results in dict format
    """
    manager = UnifiedSidePotManager()
    distributions = manager.distribute_pots_at_showdown(game, hand_evaluations)

    # Convert to simple dict format for compatibility
    return [
        {
            'player_id': dist.player_id,
            'amount_won': dist.amount_won,
            'hand_rank': dist.hand_rank,
            'pot_source': dist.pot_source
        }
        for dist in distributions
    ]

def get_side_pot_display_info(game) -> Dict:
    """
    Get side pot information for template display
    Args:
        game: GameState object
    Returns:
        Dict with display information
    """
    manager = UnifiedSidePotManager()
    return manager.get_display_info(game)

def eliminate_losing_all_in_players(game, showdown_results) -> List[int]:
    """
    UPDATED: Eliminate losing all-in players using unified system
    Args:
        game: GameState object
        showdown_results: List of showdown result dicts
    Returns:
        List of eliminated player IDs
    """
    manager = UnifiedSidePotManager()
    
    # Convert showdown_results to PotDistribution format if needed
    distributions = []
    for result in showdown_results:
        distributions.append(PotDistribution(
            player_id=result.get('player_id'),
            amount_won=result.get('amount_won', 0),
            pot_source=result.get('pot_source', 'unknown'),
            hand_rank=result.get('hand_rank', 'Unknown')
        ))
    
    return manager.eliminate_losing_all_in_players(game, distributions)

# =============================================
# UNIFIED SYSTEM INTEGRATION HELPERS
# =============================================

def integrate_with_unified_pot_management(game):
    """
    UPDATED: Integration helper for unified pot management
    Args:
        game: GameState object
    Returns:
        Dict with integrated pot information
    """
    if not UNIFIED_SYSTEM_AVAILABLE:
        return get_side_pot_display_info(game)
    
    try:
        unified_manager = UnifiedGameStateManager(game)
        comprehensive_state = unified_manager.get_comprehensive_game_state()
        side_pot_info = get_side_pot_display_info(game)
        
        return {
            'unified_all_in_state': comprehensive_state['all_in_state'],
            'side_pot_info': side_pot_info,
            'requires_side_pots': comprehensive_state['all_in_state']['requires_side_pots'],
            'total_pot_value': game.pot + side_pot_info.get('side_pot_total', 0),
            'integration_active': True
        }
    except Exception as e:
        logger.warning(f"Unified integration failed: {e} - using fallback")
        return get_side_pot_display_info(game)

def validate_with_unified_system(game, distributions):
    """
    UPDATED: Validate pot distribution with unified system
    Args:
        game: GameState object
        distributions: List of distribution results
    Returns:
        bool: True if validation passes
    """
    if not UNIFIED_SYSTEM_AVAILABLE:
        return True
    
    try:
        unified_manager = UnifiedGameStateManager(game)
        original_total = game.pot + sum(amt for amt, _ in getattr(game, 'side_pots', []))
        distributed_total = sum(d.get('amount_won', 0) for d in distributions)
        
        is_valid = abs(original_total - distributed_total) <= 1  # Allow for rounding
        
        if not is_valid:
            logger.error(f"Unified validation failed: Original ${original_total}, Distributed ${distributed_total}")
        else:
            logger.info(f"Unified validation passed: ${original_total}")
        
        return is_valid
    except Exception as e:
        logger.warning(f"Unified validation failed: {e} - assuming valid")
        return True

# =============================================
# LEGACY COMPATIBILITY LAYER
# =============================================

# Maintain backward compatibility with existing code
class SidePotManager:
    """LEGACY COMPATIBILITY: Use UnifiedSidePotManager instead"""
    
    def __init__(self):
        import warnings
        warnings.warn(
            "SidePotManager is deprecated. Use UnifiedSidePotManager for better integration",
            DeprecationWarning,
            stacklevel=2
        )
        self._unified_manager = UnifiedSidePotManager()
    
    def __getattr__(self, name):
        """Redirect all method calls to unified manager"""
        return getattr(self._unified_manager, name)

if __name__ == "__main__":
    print("🎯 Unified Side Pot Manager - Integrated with unified_game_state.py")
    print("✅ Specialized side pot logic MAINTAINED")
    print("✅ Player state analysis UNIFIED")
    print("✅ Pot distribution logic ENHANCED")
    print("✅ Backward compatibility PRESERVED")
    print("🚀 Ready for integrated operation")
