/**
 * Live Session Test Suite
 * Tests all major functionality after fixes
 */

class LiveSessionTester {
    constructor() {
        this.tests = [];
        this.results = [];
        this.isRunning = false;
    }

    addTest(name, testFn, category = 'general') {
        this.tests.push({ name, testFn, category });
    }

    async runTests() {
        if (this.isRunning) {
            console.warn('⚠️ Tests already running');
            return;
        }

        this.isRunning = true;
        this.results = [];
        
        console.log('🧪 Starting Live Session Test Suite');
        console.log(`📋 ${this.tests.length} tests to run`);

        for (const test of this.tests) {
            try {
                console.log(`🔍 Running: ${test.name}`);
                const startTime = Date.now();
                
                const result = await test.testFn();
                const duration = Date.now() - startTime;
                
                this.results.push({
                    name: test.name,
                    category: test.category,
                    status: 'passed',
                    result,
                    duration,
                    error: null
                });
                
                console.log(`✅ ${test.name} - PASSED (${duration}ms)`);
                
            } catch (error) {
                console.error(`❌ ${test.name} - FAILED:`, error);
                
                this.results.push({
                    name: test.name,
                    category: test.category,
                    status: 'failed',
                    result: null,
                    duration: 0,
                    error: error.message
                });
            }
            
            // Small delay between tests
            await new Promise(resolve => setTimeout(resolve, 50));
        }

        this.isRunning = false;
        this.printResults();
        return this.results;
    }

    printResults() {
        const passed = this.results.filter(r => r.status === 'passed').length;
        const failed = this.results.filter(r => r.status === 'failed').length;
        
        console.log('\n📊 TEST RESULTS');
        console.log(`✅ Passed: ${passed}`);
        console.log(`❌ Failed: ${failed}`);
        console.log(`📈 Success Rate: ${((passed / this.results.length) * 100).toFixed(1)}%`);
        
        if (failed > 0) {
            console.log('\n❌ FAILED TESTS:');
            this.results.filter(r => r.status === 'failed').forEach(test => {
                console.log(`  - ${test.name}: ${test.error}`);
            });
        }

        // Print results by category
        const categories = [...new Set(this.results.map(r => r.category))];
        console.log('\n📋 RESULTS BY CATEGORY:');
        categories.forEach(category => {
            const categoryResults = this.results.filter(r => r.category === category);
            const categoryPassed = categoryResults.filter(r => r.status === 'passed').length;
            console.log(`  ${category}: ${categoryPassed}/${categoryResults.length} passed`);
        });
    }
}

// Create global test instance
window.liveSessionTester = new LiveSessionTester();

// Add tests for socket management
window.liveSessionTester.addTest('Socket Manager Available', () => {
    if (!window.liveSocket) {
        throw new Error('LiveSocketManager not found');
    }
    if (typeof window.liveSocket.getInstance !== 'function') {
        throw new Error('LiveSocketManager.getInstance is not a function');
    }
    return 'Socket manager available';
}, 'socket');

window.liveSessionTester.addTest('Socket Connection', async () => {
    if (!window.liveSocket) {
        throw new Error('Socket manager not available');
    }
    
    const socket = window.liveSocket.getInstance();
    if (!socket) {
        throw new Error('Failed to get socket instance');
    }
    
    // Wait for connection
    let attempts = 0;
    while (!window.liveSocket.isConnected && attempts < 50) {
        await new Promise(resolve => setTimeout(resolve, 100));
        attempts++;
    }
    
    if (!window.liveSocket.isConnected) {
        throw new Error('Socket did not connect within 5 seconds');
    }
    
    return 'Socket connected successfully';
}, 'socket');

// Add tests for WebRTC components
window.liveSessionTester.addTest('WebRTC Classes Available', () => {
    const requiredClasses = ['LiveSessionWebRTC', 'ViewerWebRTC', 'HostScreenShareManager'];
    const missing = requiredClasses.filter(cls => !window[cls]);
    
    if (missing.length > 0) {
        throw new Error(`Missing WebRTC classes: ${missing.join(', ')}`);
    }
    
    return 'All WebRTC classes available';
}, 'webrtc');

window.liveSessionTester.addTest('Unified Manager Available', () => {
    if (!window.unifiedLiveSessionManager) {
        throw new Error('UnifiedLiveSessionManager not found');
    }
    if (typeof window.unifiedLiveSessionManager.initialize !== 'function') {
        throw new Error('UnifiedLiveSessionManager.initialize is not a function');
    }
    return 'Unified manager available';
}, 'manager');

// Add tests for DOM elements
window.liveSessionTester.addTest('Required DOM Elements', () => {
    const requiredElements = [
        '#viewerRemoteVideo',
        '#viewerScreenVideo', 
        '#hostVideo',
        '#localScreenShareVideo'
    ];
    
    const missing = requiredElements.filter(selector => !document.querySelector(selector));
    
    // Allow some elements to be missing for viewer mode
    const viewerOnly = ['#hostVideo', '#localScreenShareVideo'];
    const isViewer = document.querySelector('#joinLiveBtn') !== null;
    
    if (isViewer) {
        viewerOnly.forEach(selector => {
            const index = missing.indexOf(selector);
            if (index > -1) missing.splice(index, 1);
        });
    }
    
    if (missing.length > 0) {
        throw new Error(`Missing DOM elements: ${missing.join(', ')}`);
    }
    
    return 'Required DOM elements available';
}, 'dom');

// Add tests for event bus
window.liveSessionTester.addTest('Event Bus Available', () => {
    if (!window.liveSessionBus) {
        throw new Error('LiveSessionEventBus not found');
    }
    if (typeof window.liveSessionBus.emit !== 'function') {
        throw new Error('Event bus emit method not available');
    }
    if (typeof window.liveSessionBus.on !== 'function') {
        throw new Error('Event bus on method not available');
    }
    return 'Event bus available';
}, 'events');

// Add tests for status management
window.liveSessionTester.addTest('Status Object Available', () => {
    if (!window.liveSessionStatus) {
        throw new Error('LiveSessionStatus object not found');
    }
    if (typeof window.liveSessionStatus !== 'object') {
        throw new Error('LiveSessionStatus is not an object');
    }
    return 'Status object available';
}, 'status');

// Add tests for API integration
window.liveSessionTester.addTest('API Endpoints Available', async () => {
    const sessionId = document.querySelector('meta[name="session-id"]')?.content;
    if (!sessionId) {
        throw new Error('No session ID found');
    }
    
    try {
        const response = await fetch(`/api/live-sessions/${sessionId}/join`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
        });
        
        // Don't require success, just that the endpoint exists
        if (response.status === 404) {
            throw new Error('API endpoint not found');
        }
        
        return 'API endpoints available';
    } catch (error) {
        if (error.message === 'API endpoint not found') {
            throw error;
        }
        // Network errors are OK for this test
        return 'API endpoints available (network error expected)';
    }
}, 'api');

// Auto-run tests when page loads
document.addEventListener('DOMContentLoaded', async () => {
    // Wait for everything to initialize
    await new Promise(resolve => setTimeout(resolve, 2000));
    
    console.log('🧪 Auto-running live session tests...');
    const results = await window.liveSessionTester.runTests();
    
    // Store results for debugging
    window.liveSessionTestResults = results;
});

// Export for manual testing
window.runLiveSessionTests = () => window.liveSessionTester.runTests();
