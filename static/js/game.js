// Synchronize slider and numeric input
const slider = document.getElementById('bet-slider');
const numberInput = document.getElementById('bet-amount');

if (slider && numberInput) {
  slider.addEventListener('input', () => {
    numberInput.value = slider.value;
  });

  numberInput.addEventListener('input', () => {
    let val = Number(numberInput.value);
    if (isNaN(val)) val = Number(slider.min);
    val = Math.min(Math.max(val, Number(slider.min)), Number(slider.max));
    numberInput.value = val;
    slider.value = val;
  });
}

// Show/hide bet amount input if 'Raise' is selected
function toggleBetAmount() {
  // Support both id="bet-amount" and "bet_amount" in case of minor naming differences
  const raiseRadio = document.getElementById('raise-radio') || document.getElementById('raise_radio');
  const betInput = document.getElementById('bet-amount') || document.getElementById('bet_amount');
  if (raiseRadio && betInput) {
    betInput.style.display = raiseRadio.checked ? 'inline-block' : 'none';
    if (!raiseRadio.checked) {
      betInput.value = '';
      // Optionally, reset the slider to min
      const slider = document.getElementById('bet-slider');
      if (slider) slider.value = slider.min;
    }
  }
}

// Countdown timer for player's turn
function startTimer(duration, display, form) {
  let timer = duration;
  const interval = setInterval(() => {
    if (display) display.textContent = timer;
    if (--timer < 0) {
      clearInterval(interval);
      // Auto-select the 'fold' action and submit the form
      const radios = form.elements['action'];
      for (let radio of radios) {
        if (!radio.disabled && (radio.value === 'fold' || radio.id === 'fold-radio' || radio.id === 'fold_radio')) {
          radio.checked = true;
          break;
        }
      }
      form.submit();
    }
  }, 1000);
}

// Initialize on page load
window.addEventListener('load', () => {
  const form = document.getElementById('bet-form') || document.getElementById('bet_form');
  if (!form) return;

  // Sync bet amount controls visibility / default state
  toggleBetAmount();

  // Attach event listener to toggle bet amount input when Raise radio is selected/deselected
  const raiseRadio = document.getElementById('raise-radio') || document.getElementById('raise_radio');
  if (raiseRadio) {
    raiseRadio.addEventListener('change', toggleBetAmount);
  }

  // Check if it's the human player's turn using data-attribute on the body
  const isHumanTurn = document.body.getAttribute('data-human-turn');
  if (isHumanTurn === 'true') {
    const timerDisplay = document.getElementById('timer-display') || document.getElementById('timer_display');
    if (timerDisplay) {
      startTimer(20, timerDisplay, form);
    }
  }
});

// AJAX handler for the "Learn" button to display AI stats without page reload (optional)
const learnButton = document.getElementById('learn-button');
if (learnButton) {
  learnButton.addEventListener('click', () => {
    fetch('/learn')
      .then(response => response.json())
      .then(data => {
        const output = `
          <strong>AI Learning Summary</strong><br>
          Total Games: ${data.total_games}<br>
          Total Wins: ${data.total_wins}<br>
          Win Rate: ${(data.win_rate * 100).toFixed(1)}%
        `;
        const learnOutput = document.getElementById('learn-output');
        if (learnOutput) {
          learnOutput.innerHTML = output;
        }
      })
      .catch(e => {
        const learnOutput = document.getElementById('learn-output');
        if (learnOutput) {
          learnOutput.innerHTML = 'Error loading AI data.';
        }
        console.error('Error fetching learning data:', e);
      });
  });
}
