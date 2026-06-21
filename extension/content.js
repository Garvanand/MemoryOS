// MemoryOS Passive Capture Content Script
// Tracks active dwell time via Page Visibility API, scroll depth, and contextual highlights.

let isActive = !document.hidden;
let activeDwellTimeMs = 0;
let lastActiveTimestamp = isActive ? Date.now() : null;
let maxScrollPct = 0;
let highlights = [];
let captureEnabled = true;

// Default Blocklist (checked against window.location.hostname)
const DEFAULT_BLOCKLIST = [
    "bank", "chase.com", "wellsfargo.com", "citi.com", "capitalone.com", 
    "health", "kaiser", "mychart", "epic", "webmd.com", "login", "auth"
];

// 1. Privacy Checks
chrome.storage.local.get(['isPaused', 'blocklist'], (data) => {
    if (data.isPaused) {
        captureEnabled = false;
        return;
    }
    
    const blocklist = data.blocklist || DEFAULT_BLOCKLIST;
    const hostname = window.location.hostname.toLowerCase();
    
    for (let blocked of blocklist) {
        if (hostname.includes(blocked.toLowerCase())) {
            captureEnabled = false;
            console.log(`MemoryOS: Capture disabled on domain matching blocklist ('${blocked}')`);
            return;
        }
    }
});

// 2. Track Active Dwell Time (Page Visibility API)
document.addEventListener('visibilitychange', () => {
    if (!captureEnabled) return;
    
    if (document.hidden) {
        if (isActive && lastActiveTimestamp) {
            activeDwellTimeMs += (Date.now() - lastActiveTimestamp);
        }
        isActive = false;
        lastActiveTimestamp = null;
        
        // Sync payload to background when tab is hidden
        syncToBackground();
    } else {
        isActive = true;
        lastActiveTimestamp = Date.now();
    }
});

window.addEventListener('blur', () => {
    if (!captureEnabled) return;
    if (isActive && lastActiveTimestamp) {
        activeDwellTimeMs += (Date.now() - lastActiveTimestamp);
    }
    isActive = false;
    lastActiveTimestamp = null;
});

window.addEventListener('focus', () => {
    if (!captureEnabled) return;
    isActive = true;
    lastActiveTimestamp = Date.now();
});

// 3. Track Scroll Depth
let scrollTimeout;
window.addEventListener('scroll', () => {
    if (!captureEnabled) return;
    
    // Debounce scroll events
    if (scrollTimeout) clearTimeout(scrollTimeout);
    scrollTimeout = setTimeout(() => {
        let currentScroll = window.scrollY + window.innerHeight;
        let documentHeight = Math.max(
            document.body.scrollHeight, document.documentElement.scrollHeight,
            document.body.offsetHeight, document.documentElement.offsetHeight,
            document.body.clientHeight, document.documentElement.clientHeight
        );
        let pct = currentScroll / documentHeight;
        if (pct > maxScrollPct) maxScrollPct = pct;
    }, 250);
});

// 4. Track Highlights with Surrounding Context
document.addEventListener('mouseup', () => {
    if (!captureEnabled) return;
    
    let selection = window.getSelection();
    let selectedText = selection.toString().trim();
    
    if (selectedText.length > 20) {
        // Find the closest block element for context
        let container = selection.anchorNode.parentNode;
        while (container && container.nodeType === 1 && !['P', 'DIV', 'SECTION', 'ARTICLE'].includes(container.tagName)) {
            container = container.parentNode;
        }
        
        let context = container ? container.textContent.trim() : selectedText;
        
        // Check for duplicates
        if (!highlights.some(h => h.text === selectedText)) {
            highlights.push({
                text: selectedText,
                surrounding_context: context
            });
        }
    }
});

// 5. Payload Construction & Sync
function syncToBackground() {
    if (!captureEnabled) return;
    
    // Calculate final dwell time up to this precise moment
    let totalDwellMs = activeDwellTimeMs;
    if (isActive && lastActiveTimestamp) {
        totalDwellMs += (Date.now() - lastActiveTimestamp);
    }
    const dwellSeconds = Math.floor(totalDwellMs / 1000);
    
    if (dwellSeconds < 10) return; // Ignore very quick bounces
    
    // Use Mozilla Readability to strip boilerplate if it's available
    let cleanText = "";
    try {
        let documentClone = document.cloneNode(true);
        let article = new Readability(documentClone).parse();
        if (article && article.textContent) {
            cleanText = article.textContent.trim();
        } else {
            cleanText = document.body.innerText;
        }
    } catch (e) {
        console.error("MemoryOS Readability failed:", e);
        cleanText = document.body.innerText;
    }
    
    const payload = {
        url: window.location.href,
        title: document.title,
        dwell_time_seconds: dwellSeconds,
        max_scroll_pct: maxScrollPct,
        highlights: highlights,
        raw_text: cleanText.substring(0, 100000), // Cap length
        captured_at: new Date().toISOString()
    };
    
    chrome.runtime.sendMessage({
        type: "MEMORY_SYNC_PAYLOAD",
        payload: payload
    });
}

// Sync before unloading entirely
window.addEventListener('beforeunload', () => {
    syncToBackground();
});
