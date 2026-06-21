// MemoryOS Background Script
// Handles tab tracking, idle thresholds, and POSTing to the ingestion API.

let sessionCache = {}; // Tracks latest payloads per tabId

// Listen for syncs from the content script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === "MEMORY_SYNC_PAYLOAD") {
        if (sender.tab && sender.tab.id) {
            sessionCache[sender.tab.id] = message.payload;
        }
    }
});

// Function to ingest payload to the backend
function ingestSession(payload) {
    if (!payload || payload.dwell_time_seconds < 10) return;
    
    console.log("MemoryOS Ingesting Session:", payload.url, "Dwell:", payload.dwell_time_seconds);
    
    fetch("http://localhost:8019/api/v1/memoryos/ingest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    })
    .then(response => response.json())
    .then(data => console.log("MemoryOS Ingest Success:", data))
    .catch(error => console.error("MemoryOS API Error:", error));
}

// Trigger ingestion when a tab is closed
chrome.tabs.onRemoved.addListener((tabId, removeInfo) => {
    if (sessionCache[tabId]) {
        ingestSession(sessionCache[tabId]);
        delete sessionCache[tabId];
    }
});

// Configure Idle State (e.g., user walks away from computer)
// When idle, ingest the current active tab's cached payload.
chrome.idle.setDetectionInterval(180); // 3 minutes
chrome.idle.onStateChanged.addListener((newState) => {
    if (newState === "idle" || newState === "locked") {
        console.log("MemoryOS detected system idle. Flushing sessions.");
        // Flush all active cached sessions to backend
        for (let tabId in sessionCache) {
            ingestSession(sessionCache[tabId]);
            // We do not delete it here; if they return, dwell time will continue to accrue 
            // and we'll send an updated payload later. The backend handles deduplication.
        }
    }
});
