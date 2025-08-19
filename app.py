from flask import Flask, render_template, request, session, redirect, url_for
import secrets
import random
import poker_engine

# UPDATED: Import unified system as single source of truth
from unified_game_state import (
    detect_and_award_single_winner,
    get_unified_game_state,
    get_corrected_all_in_state,
    UnifiedGameStateManager,
    process_all_in_action_unified
)

# NEW: Import modular timer system
from all_in_timer import check_all_in_auto_progression, process_all_in_timer_step
from config import serialize, deserialize, STARTING_CHIPS, AI_THINKING_TIME, prepare_template_context
from session_manager import SessionManager
from game_logic import GameLogicManager, continue_ai_play
import logging
import sys
import re

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# Enhanced logging for development
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('poker_debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

@app.before_request
def log_request_info():
    """Simplified request logging"""
    if request.method == 'POST' and app.debug:
        app.logger.info(f'POST to {request.url} - Action: {request.form.get("action", "unknown")}')

@app.route('/')
def index():
    return render_template('setup.html')

@app.route('/start', methods=['POST'])
def start():
    """Initialize new game with clean state"""
    session_mgr = SessionManager(session)
    
    # Get game parameters
    num_players = int(request.form.get('num_players', 6))
    game_type = request.form.get('game_type', 'omaha').lower()
    
    # Create new game
    game = poker_engine.GameState(num_players=num_players, starting_chips=STARTING_CHIPS, game_type=game_type)
    
    # Randomize dealer position
    game.dealer_button = random.randint(0, num_players - 1)
    game.small_blind_pos = (game.dealer_button + 1) % num_players
    game.big_blind_pos = (game.dealer_button + 2) % num_players
    game.current_player = (game.big_blind_pos + 1) % num_players
    
    # Initialize game
    game_manager = GameLogicManager(game)
    success, start_message = game_manager.start_new_hand()
    
    if not success:
        session_mgr.set_message(f"Error starting game: {start_message}")
        return redirect(url_for('index'))
    
    # Set initial session state
    session_mgr.set_game_state(game)
    session_mgr.set_message(f'{game_type.title()} game started with {num_players} players. {start_message}')
    session_mgr.clear_hand_session_vars()
    session_mgr.clear_human_all_in()
    session_mgr.clear_game_over()
    
    return redirect(url_for('game'))

@app.route('/handle_all_in_choice', methods=['POST'])
def handle_all_in_choice():
    """Handle user choice after going all-in"""
    session_mgr = SessionManager(session)
    choice = request.form.get('choice')
    
    if choice == 'watch':
        session_mgr.clear_human_all_in()
        session_mgr.clear_game_over()
        return redirect(url_for('game'))
    elif choice == 'new_game':
        session_mgr.clear_game_session_vars()
        return redirect(url_for('index'))
    else:
        return redirect(url_for('game'))

@app.route('/ai_action', methods=['POST'])
def ai_action():
    """UPDATED: Process single AI action using unified system"""
    session_mgr = SessionManager(session)
    
    if not session_mgr.has_game_state():
        return redirect(url_for('index'))
    
    game = session_mgr.get_game_state()
    message = session_mgr.get_message()
    game_manager = GameLogicManager(game)
    
    session_mgr.clear_ai_thinking()
    
    # Process AI action
    success, ai_message, side_effects = game_manager.process_ai_action()
    if success:
        message += ai_message
        
        # Handle side effects
        if side_effects.get('advance_player'):
            game.rotate_player()
        
        # UPDATED: Use unified winner detection and pot awarding
        result = detect_and_award_single_winner(game)
        if result.success:
            message += f" {result.message}"
            if result.data['game_over']:
                session_mgr.clear_game_session_vars()
                session_mgr.set_message(message)
                return redirect(url_for('index'))
            else:
                session_mgr.set_single_winner_state(message)
                session_mgr.set_game_state(game)
                
                # PATCHED: Get comprehensive state for winner data
                comprehensive_state = get_unified_game_state(game)
                
                context = prepare_template_context(game, 0, message, session)
                context.update({
                    'game': game,
                    'show_timer': True,
                    'single_winner_timer': True,
                    'can_check': False,
                    'showdown_hands': [],
                    'unified_state': comprehensive_state,
                    'all_in_state': comprehensive_state.get('all_in_state', {}),
                    'winner_detection': comprehensive_state.get('winner_detection', {}),
                    # PATCHED: Ensure winner data consistency
                    'primary_winner_id': comprehensive_state['winner_detection'].get('winner_id'),
                    'has_showdown_results': False,
                    'is_showdown_active': False
                })
                return render_template('game.html', **context)
    
    # Check betting round completion
    is_complete, should_advance, next_action = game_manager.check_betting_round_completion()
    if is_complete:
        if should_advance:
            status, advance_message, _ = game_manager.advance_game_state()
            message = advance_message
    
    session_mgr.set_game_state(game)
    session_mgr.set_message(message)
    return redirect(url_for('game'))

# === SIMPLIFIED HELPER FUNCTIONS - Using unified system ===

def extract_action_from_form(form_data):
    """Consolidated action extraction logic"""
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

def parse_bet_amount(bet_str):
    """Consolidated bet amount parsing"""
    if not bet_str:
        return 0
    
    bet_str = str(bet_str).strip()
    
    # Simple integer check first
    if bet_str.isdigit():
        return int(bet_str)
    
    # Extract numbers from string
    numbers = re.findall(r'\d+', bet_str)
    return int(numbers[0]) if numbers else 0

def handle_action_side_effects(game, session_mgr, side_effects, action):
    """SIMPLIFIED: Using unified game state system"""
    if side_effects.get('human_all_in'):
        session_mgr.set_human_all_in(True)
    
    if side_effects.get('reveal_all_cards'):
        session['reveal_all_cards'] = True
    
    # UPDATED: Check for unified single winner flag
    if side_effects.get('skip_fallback_logic') or side_effects.get('single_winner'):
        return 'single_winner'
    
    if side_effects.get('game_over'):
        session_mgr.clear_game_session_vars()
        return 'game_over'
    
    # Only advance player if not a single winner scenario
    if side_effects.get('advance_player') and action != 'fold':
        game.rotate_player()
    
    return 'continue'

def debug_unified_game_state(game, message_prefix=""):
    """UPDATED: Debug using unified game state"""
    if not app.debug:
        return
    
    unified_manager = UnifiedGameStateManager(game)
    comprehensive_state = unified_manager.get_comprehensive_game_state()
    
    app.logger.info(f"{message_prefix} UNIFIED GAME STATE DEBUG:")
    app.logger.info(f" Betting round: {game.betting_round}")
    app.logger.info(f" Current player: {game.current_player}")
    app.logger.info(f" Winner detection: {comprehensive_state['winner_detection']}")
    app.logger.info(f" Game flow: {comprehensive_state['game_flow']}")
    app.logger.info(f" Player categories: Active={comprehensive_state['player_categories']['total_active']}, All-in={comprehensive_state['player_categories']['total_all_in']}")

@app.route('/game', methods=['GET', 'POST'])
def game():
    """PATCHED: Main game route with consistent winner styling fixes"""
    session_mgr = SessionManager(session)
    
    if not session_mgr.has_game_state():
        return redirect(url_for('index'))
    
    game = session_mgr.get_game_state()
    message = session_mgr.get_message()
    game_manager = GameLogicManager(game)
    
    # === CRITICAL FIX #1: AUTO-ADVANCEMENT CHECK FIRST (SIMPLIFIED CONDITION) ===
    # FIXED: Check if showdown timer has expired - REMOVED conflicting timer condition
    if session_mgr.is_showdown_waiting() and not session_mgr.is_timer_active('showdown'):
        app.logger.info("🚨 AUTO-ADVANCING: Showdown timer expired")
        session_mgr.clear_hand_session_vars()
        
        # Check game continuation conditions
        human_player = game.players[0]
        players_with_chips = [p for p in game.players if p.chips > 0]
        
        if human_player.chips <= 0:
            session_mgr.clear_game_session_vars()
            session_mgr.set_message("You have been eliminated! Game over.")
            return redirect(url_for('index'))
        elif len(players_with_chips) < 2:
            session_mgr.clear_game_session_vars()
            session_mgr.set_message("Game complete!")
            return redirect(url_for('index'))
        else:
            # Auto-start next hand
            success, start_message = game_manager.start_new_hand()
            if success:
                session_mgr.set_game_state(game)
                session_mgr.set_message(f"New hand started. {start_message}")
                return redirect(url_for('game'))
    
    # === ENHANCED POST PROCESSING USING UNIFIED SYSTEM ===
    if request.method == 'POST':
        # Validate current player
        curr_player = game.players[game.current_player]
        if curr_player.is_ai:
            session_mgr.set_message("ERROR: Not your turn!")
            return redirect(url_for('game'))
        
        # Extract action and bet amount
        action = extract_action_from_form(request.form)
        if not action:
            session_mgr.set_message("ERROR: No action selected. Please choose an action.")
            return redirect(url_for('game'))
        
        bet_amount = parse_bet_amount(request.form.get('bet_amount', '0'))
        
        try:
            # UPDATED: Use unified all-in processing for all-in actions with ENHANCED DEBUG
            if action == 'all_in':
                # ENHANCED DEBUG: Before processing
                app.logger.info(f"🎯 PROCESSING HUMAN ALL-IN:")
                app.logger.info(f" - Player {curr_player.id}: chips={curr_player.chips}, current_bet={curr_player.current_bet}")
                app.logger.info(f" - Game state: current_bet={game.current_bet}, betting_round={game.betting_round}")
                
                success, action_message, side_effects = process_all_in_action_unified(curr_player, game, session)
                if not success:
                    session_mgr.set_message(f"ERROR: {action_message}")
                    return redirect(url_for('game'))
                
                message = action_message
                
                # ENHANCED DEBUG: After processing
                app.logger.info(f"🎯 POST ALL-IN STATE:")
                app.logger.info(f" - Player {curr_player.id}: all_in={curr_player.all_in}, chips={curr_player.chips}")
                app.logger.info(f" - Other players still active:")
                for p in game.players:
                    if not p.folded and p.chips > 0 and not p.all_in:
                        app.logger.info(f"   - Player {p.id}: chips={p.chips}, current_bet={p.current_bet}")
                
                # Force state refresh and check
                fresh_state = get_unified_game_state(game)
                app.logger.info(f"🎯 FRESH STATE ANALYSIS:")
                app.logger.info(f" - Auto-progression needed: {fresh_state['game_flow']['auto_progression_needed']}")
                app.logger.info(f" - Showdown required: {fresh_state['game_flow']['showdown_required']}")
                app.logger.info(f" - Betting complete: {fresh_state['game_flow']['betting_complete']}")
                
            else:
                # Regular validation and processing for other actions
                is_valid, error_msg, _ = game_manager.validate_player_action(0, action, bet_amount)
                if not is_valid:
                    session_mgr.set_message(f"ERROR: {error_msg}")
                    return redirect(url_for('game'))
                
                success, action_message, side_effects = game_manager.process_human_action(action, bet_amount)
                if not success:
                    session_mgr.set_message(f"ERROR: {action_message}")
                    return redirect(url_for('game'))
                
                message = action_message
            
            # NEW: Check for auto-progression after any action
            timer_config = check_all_in_auto_progression(game, session)
            if timer_config.get('auto_progression', False):
                session_mgr.set_game_state(game)
                session_mgr.set_message(message)
                
                context = prepare_template_context(game, 0, message, session)
                context.update(timer_config)
                return render_template('game.html', **context)
            
            # Handle side effects using simplified helper
            effect_result = handle_action_side_effects(game, session_mgr, side_effects, action)
            
            if effect_result == 'single_winner':
                session_mgr.set_game_state(game)
                
                # PATCHED: Enhanced context with winner data
                comprehensive_state = get_unified_game_state(game)
                
                context = prepare_template_context(game, 0, message, session)
                context.update({
                    'game': game,
                    'show_timer': True,
                    'single_winner_timer': True,
                    'can_check': False,
                    'showdown_hands': [],
                    # PATCHED: Ensure consistent winner data
                    'primary_winner_id': comprehensive_state['winner_detection'].get('winner_id'),
                    'has_showdown_results': False,
                    'is_showdown_active': False,
                    'unified_state': comprehensive_state
                })
                return render_template('game.html', **context)
            
            if effect_result == 'game_over':
                session_mgr.set_message(message)
                return redirect(url_for('index'))
            
            # UPDATED: Check betting round completion with unified single winner handling
            is_complete, should_advance, next_action = game_manager.check_betting_round_completion()
            if is_complete:
                # UPDATED: Handle single winner using unified system
                if next_action.get('single_winner'):
                    result = detect_and_award_single_winner(game)
                    if result.success:
                        message += f" {result.message}"
                        if result.data['game_over']:
                            session_mgr.clear_game_session_vars()
                            session_mgr.set_message(message)
                            return redirect(url_for('index'))
                        else:
                            # Start new hand after single winner
                            session_mgr.clear_hand_session_vars()
                            success, start_message = game_manager.start_new_hand()
                            if success:
                                session_mgr.set_game_state(game)
                                session_mgr.set_message(f"{message} Starting new hand. {start_message}")
                                return redirect(url_for('game'))
                
                elif should_advance:
                    # Multiple players remain - advance to next betting round
                    status, advance_message, _ = game_manager.advance_game_state()
                    message = advance_message
                    session_mgr.set_game_state(game)
                    session_mgr.set_message(message)
                    return redirect(url_for('game'))
            
        except Exception as e:
            app.logger.error(f"POST processing error: {str(e)}", exc_info=True)
            session_mgr.set_message(f"ERROR: Failed to process action - {str(e)}")
            return redirect(url_for('game'))
    
    # === SIMPLIFIED GET REQUEST PROCESSING ===
    
    # Handle dramatic pause state
    if session.get('dramatic_pause_active'):
        pause_info = session.get('pause_info', {})
        session.pop('dramatic_pause_active', None)
        session.pop('pause_info', None)
        
        context = prepare_template_context(game, game.current_player, message, session)
        context.update({
            'game': game,
            'dramatic_pause': True,
            'pause_duration': pause_info.get('duration', 2),
            'pause_message': pause_info.get('message', 'All-in situation - revealing cards...'),
            'next_action': pause_info.get('next_action', 'continue')
        })
        return render_template('game.html', **context)
    
    # NEW: Handle All-In auto-progression
    if session.get('all_in_progression_active'):
        continue_progression, progression_message, timer_config = process_all_in_timer_step(game, session)
        message += f" {progression_message}"
        
        if continue_progression:
            session_mgr.set_game_state(game)
            session_mgr.set_message(message)
            
            context = prepare_template_context(game, 0, message, session)
            context.update(timer_config)
            return render_template('game.html', **context)
    
    # UPDATED: Use unified game state analysis
    unified_manager = UnifiedGameStateManager(game)
    comprehensive_state = unified_manager.get_comprehensive_game_state()
    
    # DEBUG: Unified game state logging
    debug_unified_game_state(game, "UNIFIED STATE CHECK")
    
    # Skip to active player
    game_manager._advance_to_next_active_player()
    
    # AI thinking state
    if session_mgr.is_ai_thinking():
        current_ai = session_mgr.get_thinking_ai()
        session_mgr.set_game_state(game)
        
        context = prepare_template_context(game, 0, message, session)
        context.update({
            'game': game,
            'ai_thinking': True,
            'thinking_player': current_ai,
            'thinking_time_left': session_mgr.get_thinking_time()
        })
        return render_template('game.html', **context)
    
    # Start AI thinking timer if current player is AI
    curr_player = game.players[game.current_player]
    if curr_player.is_ai and not curr_player.folded and curr_player.chips > 0 and not curr_player.all_in:
        session_mgr.start_ai_thinking(game.current_player, AI_THINKING_TIME)
        session_mgr.set_game_state(game)
        
        context = prepare_template_context(game, 0, message, session)
        context.update({
            'game': game,
            'ai_thinking': True,
            'thinking_player': game.current_player,
            'thinking_time_left': AI_THINKING_TIME
        })
        return render_template('game.html', **context)
    
    # === PATCHED: SHOWDOWN PROCESSING WITH CONSISTENT WINNER DATA ===
    winner = None
    showdown_hands = []
    auto_winner_by_fold = None
    
    # UPDATED: Use unified game state for showdown detection
    all_in_state = comprehensive_state['all_in_state']
    should_showdown = False
    showdown_reason = ""
    
    # Layer 1: Direct showdown state
    if game.betting_round == 'showdown':
        should_showdown = True
        showdown_reason = "Direct showdown state"
    
    # Layer 2: Auto-showdown from unified system
    elif comprehensive_state['game_flow']['showdown_required']:
        should_showdown = True
        showdown_reason = "Unified system auto-showdown"
    
    # Layer 3: Auto-progression needed should trigger showdown
    elif comprehensive_state['game_flow']['auto_progression_needed']:
        should_showdown = True
        showdown_reason = "Auto-progression triggered - forcing showdown"
        game.betting_round = 'showdown'
    
    app.logger.info(f"SHOWDOWN DECISION: should_showdown={should_showdown}, reason='{showdown_reason}'")
    
    if should_showdown:
        app.logger.info(f"PROCESSING SHOWDOWN: {showdown_reason}")
        try:
            # Process showdown
            unified_manager.pot_manager.consolidate_current_bets_to_pot()
            winner, showdown_hands, showdown_message, showdown_effects = game_manager.handle_showdown()
            
            # PATCHED: Ensure consistent winner data structure
            if winner and showdown_hands:
                # Mark the winner in showdown_hands for consistent template rendering
                for hand in showdown_hands:
                    if hand.get('player_id') == winner:
                        hand['is_winner'] = True
                        hand['amount_won'] = hand.get('amount_won', 0)
                    else:
                        hand['is_winner'] = False
            
            message += f" {showdown_message}"
            
            # CRITICAL FIX #3: Use ONLY showdown_waiting method (consistent timer)
            session_mgr.clear_all_timers()  # Clear any conflicting timers first
            session_mgr.set_showdown_waiting(True)  # This automatically starts 3-second timer
            
            # Check for game over
            if showdown_effects.get('game_over'):
                session_mgr.clear_game_session_vars()
                session_mgr.set_message(message)
                return redirect(url_for('index'))
            
            # Check if human player is eliminated
            human_player = game.players[0]
            active_opponents = [p for p in game.players[1:] if p.chips > 0 and not p.folded]
            
            if human_player.chips == 0 and active_opponents:
                session_mgr.set_game_over(True)
            else:
                session_mgr.clear_game_over()
                
        except Exception as e:
            app.logger.error(f"Showdown processing error: {str(e)}", exc_info=True)
            # Emergency fallback with consistent timer
            result = detect_and_award_single_winner(game)
            if result.success:
                message += f" Emergency resolution: {result.message}"
                # Create consistent showdown_hands structure for emergency wins
                showdown_hands = [{
                    'player_id': result.side_effects.get('winner_id'),
                    'is_winner': True,
                    'amount_won': result.side_effects.get('amount_won', 0),
                    'hand_rank': 'Winner by elimination'
                }]
            session_mgr.clear_all_timers()
            session_mgr.set_showdown_waiting(True)
    
    # Continue AI vs AI play if applicable
    curr_player = game.players[game.current_player]
    if curr_player.is_ai and not session_mgr.is_ai_thinking():
        status, ai_message = continue_ai_play(game, message)
        message = ai_message
        
        if status == 'game_over':
            session_mgr.clear_game_session_vars()
            session_mgr.set_message(message)
            return redirect(url_for('index'))
        elif status == 'single_winner':
            session_mgr.set_single_winner_state(message)
        elif status == 'showdown':
            game.betting_round = 'showdown'
    
    # PATCHED: Prepare final template context with consistent winner data
    session_mgr.set_game_state(game)
    session_mgr.set_message(message)
    
    context = prepare_template_context(game, game.current_player, message, session)
    
    # PATCHED: Enhanced context preparation with consistent winner data
    context.update({
        'showdown_hands': showdown_hands,
        'game': game,
        'human_all_in': session_mgr.is_human_all_in(),
        'all_in_state': all_in_state,
        'unified_game_state': comprehensive_state,
        'reveal_all_cards': session.get('reveal_all_cards', False),
        'hand_analysis': game_manager.get_hand_strength_analysis(0),
        'game_state_summary': game_manager.get_game_state_summary(),
        # PATCHED: Consistent winner detection for all scenarios
        'primary_winner_id': winner if winner else comprehensive_state['winner_detection'].get('winner_id'),
        'has_showdown_results': bool(showdown_hands),
        'is_showdown_active': should_showdown or session_mgr.is_showdown_waiting(),
        'auto_winner_by_fold': auto_winner_by_fold
    })
    
    return render_template('game.html', **context)

@app.route('/debug/session')
def debug_session():
    """Debug endpoint to view session state"""
    if app.debug:
        session_mgr = SessionManager(session)
        return f"<pre>{session_mgr.get_session_summary()}</pre>"
    return "Debug mode only", 403

@app.route('/debug/game')
def debug_game_route():
    """UPDATED: Debug endpoint using unified game state"""
    if app.debug:
        session_mgr = SessionManager(session)
        if session_mgr.has_game_state():
            game = session_mgr.get_game_state()
            unified_manager = UnifiedGameStateManager(game)
            comprehensive_state = unified_manager.get_comprehensive_game_state()
            
            debug_info = {
                'betting_round': game.betting_round,
                'current_player': game.current_player,
                'current_bet': game.current_bet,
                'pot': game.pot,
                'players': [{
                    'id': p.id,
                    'chips': p.chips,
                    'folded': p.folded,
                    'all_in': p.all_in,
                    'current_bet': p.current_bet,
                    'is_ai': p.is_ai
                } for p in game.players],
                'unified_state': comprehensive_state,
                'session_summary': session_mgr.get_session_summary()
            }
            return f"<pre>{debug_info}</pre>"
        else:
            return "<pre>No game state found</pre>"
    return "Debug mode only", 403

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8642, debug=True)
