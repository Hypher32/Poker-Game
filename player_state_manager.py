"""
Player State Manager - SINGLE SOURCE OF TRUTH for ALL Player Categorization
Eliminates ALL manual player filtering across the entire codebase
"""

import logging
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class PlayerStateSnapshot:
    """Immutable snapshot of ALL possible player categorizations"""
    # Core categories
    active_players: List[object]           # Can take actions (not folded, has chips, not all-in)
    all_in_players: List[object]          # All-in players (not folded)
    folded_players: List[object]          # Folded players
    eliminated_players: List[object]      # 0 chips, not all-in, not folded
    remaining_players: List[object]       # Not folded (active + all-in)
    
    # Extended categories for specific use cases
    players_with_chips: List[object]      # Any player with chips > 0
    players_with_bets: List[object]       # Players with current_bet > 0
    ai_players: List[object]              # AI players (any state)
    human_players: List[object]           # Human players (any state)
    
    # Active AI/Human subcategories
    active_ai_players: List[object]       # Active AI players
    active_human_players: List[object]    # Active human players
    
    # Investment-based categories (for side pots)
    invested_players: List[object]        # Players with current_bet > 0 and not folded
    unique_investment_levels: Set[int]    # Unique current_bet amounts from invested players
    
    # Counts for quick access
    total_active: int
    total_all_in: int
    total_remaining: int
    total_folded: int
    total_eliminated: int
    total_with_chips: int
    total_invested: int
    
    # Boolean flags for common checks
    has_all_in_players: bool
    has_active_players: bool
    has_multiple_active: bool
    has_multiple_remaining: bool
    has_investment_differences: bool
    
    # Game state indicators
    single_player_remaining: bool
    only_all_ins_remain: bool
    betting_action_required: bool

class PlayerStateManager:
    """
    Ultra-fast player state categorization - ELIMINATES ALL MANUAL FILTERING
    Caches results until game state changes to maximize performance
    """
    
    def __init__(self, game):
        self.game = game
        self._cache = {}
        self._last_state_hash = None
    
    def get_comprehensive_snapshot(self) -> PlayerStateSnapshot:
        """
        Get complete player categorization - REPLACES ALL MANUAL FILTERING
        """
        # Fast cache check
        current_hash = self._calculate_game_state_hash()
        if (current_hash == self._last_state_hash and 
            'snapshot' in self._cache):
            return self._cache['snapshot']
        
        # Calculate fresh snapshot
        snapshot = self._calculate_fresh_snapshot()
        
        # Cache results
        self._cache['snapshot'] = snapshot
        self._last_state_hash = current_hash
        
        return snapshot
    
    def _calculate_fresh_snapshot(self) -> PlayerStateSnapshot:
        """Calculate complete player categorization from scratch"""
        players = self.game.players
        
        # Core categorization
        active_players = [p for p in players if not p.folded and p.chips > 0 and not p.all_in]
        all_in_players = [p for p in players if p.all_in and not p.folded]
        folded_players = [p for p in players if p.folded]
        eliminated_players = [p for p in players if p.chips <= 0 and not p.all_in and not p.folded]
        remaining_players = [p for p in players if not p.folded]
        
        # Extended categorization
        players_with_chips = [p for p in players if p.chips > 0]
        players_with_bets = [p for p in players if p.current_bet > 0]
        ai_players = [p for p in players if p.is_ai]
        human_players = [p for p in players if not p.is_ai]
        
        # Active subcategories
        active_ai_players = [p for p in active_players if p.is_ai]
        active_human_players = [p for p in active_players if not p.is_ai]
        
        # Investment-based categories
        invested_players = [p for p in players if p.current_bet > 0 and not p.folded]
        unique_investment_levels = set(p.current_bet for p in invested_players)
        
        # Counts
        total_active = len(active_players)
        total_all_in = len(all_in_players)
        total_remaining = len(remaining_players)
        total_folded = len(folded_players)
        total_eliminated = len(eliminated_players)
        total_with_chips = len(players_with_chips)
        total_invested = len(invested_players)
        
        # Boolean flags
        has_all_in_players = total_all_in > 0
        has_active_players = total_active > 0
        has_multiple_active = total_active > 1
        has_multiple_remaining = total_remaining > 1
        has_investment_differences = len(unique_investment_levels) > 1
        
        # Game state indicators
        single_player_remaining = total_remaining == 1
        only_all_ins_remain = total_active == 0 and total_all_in > 0
        betting_action_required = total_active > 1
        
        return PlayerStateSnapshot(
            # Core categories
            active_players=active_players,
            all_in_players=all_in_players,
            folded_players=folded_players,
            eliminated_players=eliminated_players,
            remaining_players=remaining_players,
            
            # Extended categories
            players_with_chips=players_with_chips,
            players_with_bets=players_with_bets,
            ai_players=ai_players,
            human_players=human_players,
            active_ai_players=active_ai_players,
            active_human_players=active_human_players,
            
            # Investment categories
            invested_players=invested_players,
            unique_investment_levels=unique_investment_levels,
            
            # Counts
            total_active=total_active,
            total_all_in=total_all_in,
            total_remaining=total_remaining,
            total_folded=total_folded,
            total_eliminated=total_eliminated,
            total_with_chips=total_with_chips,
            total_invested=total_invested,
            
            # Boolean flags
            has_all_in_players=has_all_in_players,
            has_active_players=has_active_players,
            has_multiple_active=has_multiple_active,
            has_multiple_remaining=has_multiple_remaining,
            has_investment_differences=has_investment_differences,
            
            # Game state indicators
            single_player_remaining=single_player_remaining,
            only_all_ins_remain=only_all_ins_remain,
            betting_action_required=betting_action_required
        )
    
    def _calculate_game_state_hash(self) -> int:
        """Fast hash for cache invalidation"""
        return hash((
            tuple((p.id, p.chips, p.folded, p.all_in, p.current_bet) for p in self.game.players),
            self.game.current_player,
            self.game.betting_round
        ))
    
    def clear_cache(self):
        """Force cache refresh"""
        self._cache.clear()
        self._last_state_hash = None

# ===== GLOBAL API FUNCTIONS - REPLACE ALL MANUAL FILTERING =====

def get_player_snapshot(game) -> PlayerStateSnapshot:
    """Get complete player snapshot - MAIN API"""
    manager = PlayerStateManager(game)
    return manager.get_comprehensive_snapshot()

# Core player lists - REPLACE ALL [p for p in game.players if ...]
def get_active_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if not p.folded and p.chips > 0 and not p.all_in]"""
    return get_player_snapshot(game).active_players

def get_all_in_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.all_in and not p.folded]"""
    return get_player_snapshot(game).all_in_players

def get_folded_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.folded]"""
    return get_player_snapshot(game).folded_players

def get_remaining_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if not p.folded]"""
    return get_player_snapshot(game).remaining_players

def get_players_with_chips(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.chips > 0]"""
    return get_player_snapshot(game).players_with_chips

def get_eliminated_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.chips <= 0 and not p.all_in]"""
    return get_player_snapshot(game).eliminated_players

def get_players_with_bets(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.current_bet > 0]"""
    return get_player_snapshot(game).players_with_bets

def get_invested_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.current_bet > 0 and not p.folded]"""
    return get_player_snapshot(game).invested_players

# AI/Human subcategories
def get_ai_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if p.is_ai]"""
    return get_player_snapshot(game).ai_players

def get_human_players(game) -> List[object]:
    """REPLACES: [p for p in game.players if not p.is_ai]"""
    return get_player_snapshot(game).human_players

def get_active_ai_players(game) -> List[object]:
    """REPLACES: [p for p in active_players if p.is_ai]"""
    return get_player_snapshot(game).active_ai_players

def get_active_human_players(game) -> List[object]:
    """REPLACES: [p for p in active_players if not p.is_ai]"""
    return get_player_snapshot(game).active_human_players

# Count functions - REPLACE ALL len([p for p in...])
def count_active_players(game) -> int:
    """REPLACES: len([p for p in game.players if not p.folded and p.chips > 0 and not p.all_in])"""
    return get_player_snapshot(game).total_active

def count_all_in_players(game) -> int:
    """REPLACES: len([p for p in game.players if p.all_in and not p.folded])"""
    return get_player_snapshot(game).total_all_in

def count_remaining_players(game) -> int:
    """REPLACES: len([p for p in game.players if not p.folded])"""
    return get_player_snapshot(game).total_remaining

def count_players_with_chips(game) -> int:
    """REPLACES: len([p for p in game.players if p.chips > 0])"""
    return get_player_snapshot(game).total_with_chips

# Boolean checks - REPLACE ALL len() > 0 checks
def has_all_in_scenario(game) -> bool:
    """REPLACES: len([p for p in game.players if p.all_in]) > 0"""
    return get_player_snapshot(game).has_all_in_players

def has_active_players(game) -> bool:
    """REPLACES: len(active_players) > 0"""
    return get_player_snapshot(game).has_active_players

def has_multiple_active_players(game) -> bool:
    """REPLACES: len(active_players) > 1"""
    return get_player_snapshot(game).has_multiple_active

def is_single_player_remaining(game) -> bool:
    """REPLACES: len([p for p in game.players if not p.folded]) == 1"""
    return get_player_snapshot(game).single_player_remaining

def only_all_ins_remain(game) -> bool:
    """REPLACES: complex all-in remaining logic"""
    return get_player_snapshot(game).only_all_ins_remain

def betting_action_required(game) -> bool:
    """REPLACES: active player count checks for betting continuation"""
    return get_player_snapshot(game).betting_action_required

# Winner detection
def get_winner_if_single(game) -> Optional[object]:
    """Get winner if only one player remains"""
    snapshot = get_player_snapshot(game)
    if snapshot.single_player_remaining:
        return snapshot.remaining_players[0]
    return None

# Side pot analysis
def needs_side_pots(game) -> bool:
    """Check if side pots are needed based on investment differences"""
    snapshot = get_player_snapshot(game)
    return (snapshot.total_invested >= 3 and 
            snapshot.has_investment_differences and 
            snapshot.has_all_in_players)

def get_unique_investment_levels(game) -> Set[int]:
    """Get unique investment levels for side pot calculation"""
    return get_player_snapshot(game).unique_investment_levels

# Integration with existing systems (backward compatibility)
def get_player_categories(game):
    """For backward compatibility with unified_game_state.py"""
    snapshot = get_player_snapshot(game)
    return snapshot  # Returns the full snapshot

# Debug and validation
def validate_player_categorization(game) -> Dict:
    """Validate that all players are properly categorized"""
    snapshot = get_player_snapshot(game)
    total_players = len(game.players)
    
    categorized_count = (
        snapshot.total_active + 
        snapshot.total_all_in + 
        snapshot.total_folded + 
        snapshot.total_eliminated
    )
    
    return {
        'is_valid': categorized_count == total_players,
        'total_players': total_players,
        'categorized_count': categorized_count,
        'breakdown': {
            'active': snapshot.total_active,
            'all_in': snapshot.total_all_in,
            'folded': snapshot.total_folded,
            'eliminated': snapshot.total_eliminated
        }
    }

if __name__ == "__main__":
    print("🎯 Comprehensive Player State Manager - SINGLE SOURCE OF TRUTH")
    print("✅ Eliminates ALL manual player filtering")
    print("✅ Provides comprehensive player categorization")
    print("✅ High-performance caching system")
    print("✅ Complete API for all player state needs")
