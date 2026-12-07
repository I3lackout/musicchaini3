// Quick test to run force functions
console.log('🚀 Running force initialization tests...');

// Wait a moment for everything to load
setTimeout(async () => {
    console.log('📹 Testing camera initialization...');
    try {
        await forceInitializeCamera();
        console.log('✅ Camera force init completed');
        
        // Wait a bit then check
        setTimeout(() => {
            console.log('🔍 Checking camera status...');
            checkVideoElements();
        }, 2000);
        
    } catch (error) {
        console.error('❌ Camera force init failed:', error);
    }
    
    // Test screen share after camera
    setTimeout(async () => {
        console.log('🖥️ Testing screen share initialization...');
        try {
            await forceInitializeScreenShare();
            console.log('✅ Screen share force init completed');
            
            // Final check
            setTimeout(() => {
                console.log('🔍 Final status check...');
                checkVideoElements();
            }, 2000);
            
        } catch (error) {
            console.error('❌ Screen share force init failed:', error);
        }
    }, 5000);
    
}, 2000);

console.log('⏳ Force tests scheduled...');
