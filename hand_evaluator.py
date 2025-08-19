"""
Unified Hand Evaluator for Poker Game
Handles both Texas Hold'em and Omaha hand evaluation in a single module
"""

import itertools
from treys import Card, Evaluator

# Global evaluator instance for reuse
evaluator = Evaluator()

class UnifiedHandEvaluator:
    """Main class for unified hand evaluation across game types"""
    
    def __init__(self):
        self.evaluator = Evaluator()
    
    def evaluate_hand(self, hand, board, game_type='texas'):
        """
        Unified hand evaluation for both Texas Hold'em and Omaha
        
        Args:
            hand (list): Player's hole cards
            board (list): Community cards
            game_type (str): 'texas' or 'omaha'
            
        Returns:
            dict: Hand analysis with best_hand, strength, cards, hole_cards_used
        """
        game_type = game_type.lower()
        
        if game_type == 'omaha':
            return self._evaluate_omaha(hand, board)
        else:
            return self._evaluate_texas(hand, board)
    
    def _evaluate_texas(self, hand, board):
        """
        Texas Hold'em: use any 5 cards from available cards
        Player can use 0, 1, or 2 hole cards
        """
        if len(hand) != 2 or len(board) < 3:
            return {
                'best_hand': 'Invalid Hand/Board',
                'cards': [],
                'hole_cards_used': [],
                'strength': 9999
            }
        
        all_cards = hand + board
        best_strength = 9999
        best_cards = []
        best_hole_cards = []
        
        # Try all 5-card combinations from available cards
        for combo in itertools.combinations(all_cards, 5):
            cards_treys = [Card.new(c) for c in combo]
            strength = self.evaluator.evaluate(cards_treys, [])
            
            if strength < best_strength:
                best_strength = strength
                best_cards = list(combo)
                best_hole_cards = [c for c in combo if c in hand]
        
        rank_class = self.evaluator.get_rank_class(best_strength)
        hand_name = self.evaluator.class_to_string(rank_class)
        
        return {
            'best_hand': hand_name,
            'cards': best_cards,
            'hole_cards_used': best_hole_cards,
            'strength': best_strength
        }
    
    def _evaluate_omaha(self, hand, board):
        """
        Omaha: exactly 2 from hand, exactly 3 from board (mandatory)
        """
        if len(hand) != 4 or len(board) < 3:
            return {
                'best_hand': 'Invalid Hand/Board',
                'cards': [],
                'hole_cards_used': [],
                'strength': 9999
            }
        
        best_strength = 9999
        best_cards = []
        best_hole_cards = []
        
        # All combinations: exactly 2 from hand, exactly 3 from board
        for hand_combo in itertools.combinations(hand, 2):
            for board_combo in itertools.combinations(board, 3):
                five_cards = list(hand_combo) + list(board_combo)
                cards_treys = [Card.new(c) for c in five_cards]
                strength = self.evaluator.evaluate(cards_treys, [])
                
                if strength < best_strength:
                    best_strength = strength
                    best_cards = five_cards
                    best_hole_cards = list(hand_combo)
        
        rank_class = self.evaluator.get_rank_class(best_strength)
        hand_name = self.evaluator.class_to_string(rank_class)
        
        return {
            'best_hand': hand_name,
            'cards': best_cards,
            'hole_cards_used': best_hole_cards,
            'strength': best_strength
        }

# Global instance for backward compatibility
unified_evaluator = UnifiedHandEvaluator()

def evaluate_hand_omaha(hand, board):
    """
    BACKWARD COMPATIBILITY: Original Omaha evaluation function
    """
    return unified_evaluator.evaluate_hand(hand, board, 'omaha')

def evaluate_hand_texas(hand, board):
    """
    Texas Hold'em evaluation function
    """
    return unified_evaluator.evaluate_hand(hand, board, 'texas')

def evaluate_winner(players, board, game_type='texas'):
    """
    Unified winner evaluation for both game types
    
    Args:
        players (list): List of Player objects
        board (list): Community cards
        game_type (str): 'texas' or 'omaha'
        
    Returns:
        int: Winner's player ID, or list of IDs for ties
    """
    if not players or not board:
        return None
    
    # For showdown, we need 5 board cards
    if len(board) != 5:
        return None
    
    best_strength = 9999
    winners = []
    
    for player in players:
        if player.folded:
            continue
        
        # Get player's best hand using unified evaluator
        hand_analysis = unified_evaluator.evaluate_hand(player.hand, board, game_type)
        strength = hand_analysis.get('strength', 9999)
        
        # Attach analysis to player for UI display
        player.hand_analysis = hand_analysis
        
        if strength < best_strength:
            best_strength = strength
            winners = [player]
        elif strength == best_strength:
            winners.append(player)
    
    # Return single winner ID for compatibility, or list for ties
    if len(winners) == 1:
        return winners[0].id
    elif len(winners) > 1:
        return [p.id for p in winners]
    
    return None

def get_hand_strength_percentage(strength):
    """
    Convert treys strength to percentage (0-100%, higher is better)
    """
    if strength >= 7462:  # Invalid hand
        return 0
    
    # Invert and scale: lower treys score = higher percentage
    return max(0, 100 - (strength / 7462 * 100))

def compare_hands(hand1, board, hand2, game_type='texas'):
    """
    Compare two hands directly
    
    Returns:
        int: -1 if hand1 wins, 1 if hand2 wins, 0 if tie
    """
    eval1 = unified_evaluator.evaluate_hand(hand1, board, game_type)
    eval2 = unified_evaluator.evaluate_hand(hand2, board, game_type)
    
    strength1 = eval1['strength']
    strength2 = eval2['strength']
    
    if strength1 < strength2:
        return -1
    elif strength1 > strength2:
        return 1
    else:
        return 0

def get_progressive_hand_analysis(hand, board, game_type='texas'):
    """
    Get hand analysis that updates with each street
    For use in real-time hand strength display
    """
    if not hand or not board:
        return None
    
    analysis = unified_evaluator.evaluate_hand(hand, board, game_type)
    
    # Convert strength to percentage (higher is better for display)
    strength_percentage = get_hand_strength_percentage(analysis['strength'])
    
    return {
        'best_hand': analysis['best_hand'],
        'strength_percentage': strength_percentage,
        'hole_cards_used': analysis['hole_cards_used'],
        'cards_used': analysis['cards'],
        'raw_strength': analysis['strength']
    }

# Legacy compatibility functions
def evaluate_winner_omaha(players, board):
    """BACKWARD COMPATIBILITY: Original Omaha winner function"""
    return evaluate_winner(players, board, 'omaha')

def evaluate_winner_texas(players, board):
    """BACKWARD COMPATIBILITY: Original Texas Hold'em winner function"""  
    return evaluate_winner(players, board, 'texas')
