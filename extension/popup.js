const toggleBtn = document.getElementById('toggle-pause');
const statusText = document.getElementById('status-text');
const blocklistInput = document.getElementById('blocklist-input');
const saveBtn = document.getElementById('save-settings');
const saveStatus = document.getElementById('save-status');

const DEFAULT_BLOCKLIST = [
    "bank", "chase.com", "wellsfargo.com", "citi.com", "capitalone.com", 
    "health", "kaiser", "mychart", "epic", "webmd.com", "login", "auth"
];

// Load current state
chrome.storage.local.get(['isPaused', 'blocklist'], (data) => {
    const isPaused = data.isPaused || false;
    updateToggleUI(isPaused);
    
    const currentBlocklist = data.blocklist || DEFAULT_BLOCKLIST;
    blocklistInput.value = currentBlocklist.join(', ');
});

// Toggle Pause State
toggleBtn.addEventListener('click', () => {
    chrome.storage.local.get(['isPaused'], (data) => {
        const newState = !data.isPaused;
        chrome.storage.local.set({ isPaused: newState }, () => {
            updateToggleUI(newState);
        });
    });
});

// Save Blocklist
saveBtn.addEventListener('click', () => {
    const rawVal = blocklistInput.value;
    const newBlocklist = rawVal.split(',').map(s => s.trim()).filter(s => s.length > 0);
    
    chrome.storage.local.set({ blocklist: newBlocklist }, () => {
        saveStatus.style.display = 'block';
        setTimeout(() => { saveStatus.style.display = 'none'; }, 2000);
    });
});

function updateToggleUI(isPaused) {
    if (isPaused) {
        toggleBtn.textContent = 'Resume';
        toggleBtn.classList.add('paused');
        statusText.innerHTML = 'Capture is <strong>Paused</strong>';
    } else {
        toggleBtn.textContent = 'Pause';
        toggleBtn.classList.remove('paused');
        statusText.innerHTML = 'Capture is <strong>Active</strong>';
    }
}
