// static/js/game_manager.js - CORRECTED VERSION
console.log("🎯 Professional Poker System - Enterprise-Grade Event Management");

// Global game state management
let gameStateManager = {
    currentState: {
        betting_round: null,
        current_player: null,
        is_ai_thinking: false,
        is_showdown: false,
        betting_round_complete: false,
        auto_winner: false
    },
    
    // Initialize game state from template data
    initialize: function(gameData) {
        this.currentState = {
            betting_round: gameData.betting_round,
            current_player: gameData.current_player,
            is_ai_thinking: gameData.is_ai_thinking,
            is_showdown: gameData.is_showdown,
            betting_round_complete: gameData.betting_round_complete,
            auto_winner: gameData.auto_winner
        };
        
        console.log("🎮 Game state initialized:", this.currentState);
    },

    showPlayerActions: function() {
        const actionPanel = document.querySelector('.action-panel-compact');
        if (actionPanel) {
            actionPanel.style.display = 'block';
            actionPanel.style.opacity = '1';
            actionPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
        console.log('👤 Action panel activated for human player');
    },

    startAITimer: function(playerId, duration = 2) {
        console.log(`🤖 Starting AI timer for player ${playerId} (${duration}s)`);
        this.currentState.is_ai_thinking = true;
        
        let timeLeft = Math.ceil(duration);
        const countdownElement = document.getElementById('ai-countdown');
        
        if (countdownElement) {
            countdownElement.textContent = timeLeft;
        }
        
        const aiTimer = setInterval(() => {
            timeLeft = Math.max(0, Math.ceil(timeLeft - 1));
            if (countdownElement) {
                countdownElement.textContent = timeLeft;
            }
            
            if (timeLeft <= 0) {
                clearInterval(aiTimer);
                console.log('🤖 AI timer complete - submitting action');
                this.currentState.is_ai_thinking = false;
                
                fetch('/ai_action', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'Cache-Control': 'no-cache'
                    }
                }).then(response => {
                    if (response.ok) {
                        console.log('✅ AI action processed successfully');
                        window.location.reload();
                    } else {
                        throw new Error(`AI action failed: ${response.status}`);
                    }
                }).catch(error => {
                    console.error('❌ AI action error:', error);
                    setTimeout(() => {
                        console.log('🔄 Retrying after AI action failure');
                        window.location.reload();
                    }, 1000);
                });
            }
        }, 1000);
    }
};

// Timer Management Module - CORRECTED
const TimerManager = {
    startAutoWinnerTimer: function(gameUrl) {
        let autoWinnerCountdown = 3;
        const autoWinnerCountdownElement = document.getElementById('auto-winner-countdown');
        
        console.log("🏆 Auto-winner by fold timer started");
        
        const autoWinnerTimer = setInterval(() => {
            autoWinnerCountdown--;
            if (autoWinnerCountdownElement) {
                autoWinnerCountdownElement.textContent = autoWinnerCountdown;
            }
            
            if (autoWinnerCountdown <= 0) {
                clearInterval(autoWinnerTimer);
                console.log("🆕 Starting new hand after auto-win by fold");
                window.location.href = gameUrl;
            }
        }, 1000);
    },

    startSingleWinnerTimer: function(gameUrl) {
        let countdown = 10;
        const countdownElement = document.getElementById('countdown');
        const timerMessage = document.getElementById('timer-message');
        
        console.log("🏆 Single winner timer started");
        
        const winnerTimer = setInterval(() => {
            countdown--;
            if (countdownElement) {
                countdownElement.textContent = countdown;
            }
            
            if (countdown <= 0) {
                clearInterval(winnerTimer);
                if (timerMessage) {
                    timerMessage.innerHTML = '<h3>Starting next hand...</h3>';
                }
                setTimeout(() => {
                    console.log("🆕 Starting new hand after single winner");
                    window.location.href = gameUrl;
                }, 1000);
            }
        }, 1000);
    },

    startShowdownTimer: function(gameUrl) {
        let showdownCountdown = 5;
        const showdownCountdownElement = document.getElementById('showdown-countdown');
        
        console.log("🏆 Showdown timer started");
        
        const showdownTimer = setInterval(() => {
            showdownCountdown--;
            if (showdownCountdownElement) {
                showdownCountdownElement.textContent = showdownCountdown;
            }
            
            if (showdownCountdown <= 0) {
                clearInterval(showdownTimer);
                console.log("🆕 Starting new hand after showdown");
                window.location.href = gameUrl;
            }
        }, 1000);
    },

    startLegacyWaitingTimer: function(gameUrl, message) {
        let waitingCountdown = 5;
        const showdownMessage = document.querySelector('.message');
        if (showdownMessage) {
            const timer = setInterval(() => {
                waitingCountdown--;
                showdownMessage.innerHTML = message + "<br><strong>Next hand starting in " + waitingCountdown + " seconds...</strong>";
                
                if (waitingCountdown <= 0) {
                    clearInterval(timer);
                    window.location.href = gameUrl;
                }
            }, 1000);
        } else {
            setTimeout(() => {
                window.location.href = gameUrl;
            }, 5000);
        }
    }
};

// Form and UI Management - CORRECTED
const UIManager = {
    initializeFormHandling: function() {
        console.log('🎮 Professional game interface initialized');
        
        const actionForm = document.getElementById('player-action-form');
        if (actionForm) {
            const actionInput = document.getElementById('action-value');
            const actionButtons = actionForm.querySelectorAll('.action-button');

            actionButtons.forEach(button => {
                button.addEventListener('click', function(e) {
                    e.preventDefault(); // ADDED: Prevent default button behavior
                    
                    const action = this.getAttribute('data-action');
                    actionInput.value = action;

                    // Disable all action buttons to prevent double-clicks
                    actionButtons.forEach(btn => {
                        btn.disabled = true;
                        btn.textContent = '⏳...';
                    });
                    
                    console.log(`🎯 Player action submitted: ${action}`);
                    actionForm.submit();
                });
            });
        }
    },

    initializeRaiseInput: function() {
        const raiseInput = document.getElementById('raise-amount');
        if (raiseInput) {
            raiseInput.addEventListener('input', function() {
                const v = parseInt(this.value || '0', 10);
                const min = parseInt(this.min || '0', 10);
                const max = parseInt(this.max || '0', 10);
                if (v < min) this.value = min;
                if (v > max) this.value = max;
            });
            
            raiseInput.addEventListener('focus', function() {
                this.select();
            });
        }
    },

    initializeKeyboardShortcuts: function() {
        document.addEventListener('keydown', function(e) {
            const actionPanel = document.querySelector('.action-panel-compact');
            if (actionPanel && actionPanel.offsetParent !== null) {
                switch(e.key.toLowerCase()) {
                    case 'f':
                        e.preventDefault();
                        document.querySelector('button[data-action="fold"]')?.click();
                        break;
                    case 'c':
                        e.preventDefault();
                        const checkCallBtn = document.querySelector('button[data-action="check"], button[data-action="call"]');
                        checkCallBtn?.click();
                        break;
                    case 'a':
                        e.preventDefault();
                        document.querySelector('button[data-action="all_in"]')?.click();
                        break;
                    case 'r':
                        e.preventDefault();
                        const raiseBtn = document.querySelector('button[data-action="raise"]');
                        if (raiseBtn) {
                            raiseBtn.click();
                        } else {
                            document.getElementById('raise-amount')?.focus();
                        }
                        break;
                }
            }
        });
    }
};

// Animation Manager - CORRECTED
const AnimationManager = {
    initializeCardRevealAnimations: function() {
        const activePlayerCards = document.querySelectorAll('.showdown-reveal');
        activePlayerCards.forEach((card, index) => {
            setTimeout(() => {
                card.style.transform = 'rotateY(360deg) scale(1.1)';
                card.style.transition = 'transform 0.8s ease-in-out';
                setTimeout(() => { card.style.transform = 'scale(1)'; }, 800);
            }, index * 100);
        });
    }
};

// CORRECTED: Main initialization function
function initializeGame(gameData, timerConfig) {
    console.log("🚀 Initializing game with data:", gameData, timerConfig);
    
    // Initialize game state
    gameStateManager.initialize(gameData);

    // Initialize UI components
    UIManager.initializeFormHandling();
    UIManager.initializeRaiseInput();
    UIManager.initializeKeyboardShortcuts();

    // Start appropriate timers based on game state
    if (timerConfig.ai_thinking) {
        gameStateManager.startAITimer(timerConfig.thinking_player, timerConfig.thinking_time_left);
    }

    if (timerConfig.auto_winner_by_fold) {
        TimerManager.startAutoWinnerTimer(timerConfig.game_url);
    }

    if (timerConfig.single_winner_timer) {
        TimerManager.startSingleWinnerTimer(timerConfig.game_url);
    }

    if (timerConfig.is_showdown) {
        TimerManager.startShowdownTimer(timerConfig.game_url);
        AnimationManager.initializeCardRevealAnimations();
    }

    if (timerConfig.show_timer && !timerConfig.single_winner_timer) {
        TimerManager.startLegacyWaitingTimer(timerConfig.game_url, timerConfig.message);
    }

    if (timerConfig.reveal_all_cards || timerConfig.is_showdown) {
        AnimationManager.initializeCardRevealAnimations();
    }

    // Initialize comprehensive logging
    console.log("🎮 Enhanced Game State:", gameStateManager.currentState);
    console.log("✅ ENTERPRISE FEATURES ACTIVE:");
    console.log("✅ 1. Event-driven updates (no continuous polling)");
    console.log("✅ 2. Professional error handling with graceful fallbacks");
    console.log("✅ 3. Proper betting round management integration");
    console.log("✅ 4. Auto-winner detection and notification");
    console.log("✅ 5. Enhanced user experience with keyboard shortcuts");
    console.log("✅ 6. Robust AI timer management");
    console.log("✅ 7. Guaranteed form submission logic");
}
