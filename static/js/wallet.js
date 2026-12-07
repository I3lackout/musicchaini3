let web3;
let userAccount;

// --- Helpers ---
function getCSRFToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
}

function showAddress(address) {
    document.getElementById("walletAddress").innerText = "Connected: " + address;
}

async function saveWallet(address) {
    try {
        const res = await fetch("/save_wallet", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCSRFToken()
            },
            body: JSON.stringify({ address })
        });

        if (!res.ok) {
            console.error("Failed to save wallet:", res.statusText);
        }
    } catch (err) {
        console.error("Save wallet request failed:", err);
    }
}

// --- Wallet connectors ---
async function connectMetaMask() {
    if (!window.ethereum) {
        alert("⚠️ MetaMask not found. Please install it!");
        return;
    }
    try {
        await window.ethereum.request({ method: "eth_requestAccounts" });
        web3 = new Web3(window.ethereum);
        const accounts = await web3.eth.getAccounts();
        userAccount = accounts[0];
        showAddress(userAccount);
        saveWallet(userAccount);
    } catch (err) {
        alert("❌ MetaMask connection rejected");
        console.error(err);
    }
}

async function connectCoinbase() {
    if (!(window.ethereum && window.ethereum.isCoinbaseWallet)) {
        alert("⚠️ Coinbase Wallet not detected!");
        return;
    }
    try {
        await window.ethereum.request({ method: "eth_requestAccounts" });
        web3 = new Web3(window.ethereum);
        const accounts = await web3.eth.getAccounts();
        userAccount = accounts[0];
        showAddress(userAccount);
        saveWallet(userAccount);
    } catch (err) {
        alert("❌ Coinbase Wallet connection rejected");
        console.error(err);
    }
}

async function connectWalletConnect() {
    try {
        const provider = new WalletConnectProvider.default({
            infuraId: "YOUR_INFURA_PROJECT_ID" // 🔑 replace with your Infura project ID
        });
        await provider.enable();
        web3 = new Web3(provider);
        const accounts = await web3.eth.getAccounts();
        userAccount = accounts[0];
        showAddress(userAccount);
        saveWallet(userAccount);
    } catch (err) {
        alert("❌ WalletConnect connection failed");
        console.error(err);
    }
}

// --- Event listeners (bind on DOM load) ---
document.addEventListener("DOMContentLoaded", () => {
    const metaMaskBtn = document.getElementById("metaMaskBtn");
    const coinbaseBtn = document.getElementById("coinbaseBtn");
    const walletConnectBtn = document.getElementById("walletConnectBtn");

    if (metaMaskBtn) metaMaskBtn.addEventListener("click", connectMetaMask);
    if (coinbaseBtn) coinbaseBtn.addEventListener("click", connectCoinbase);
    if (walletConnectBtn) walletConnectBtn.addEventListener("click", connectWalletConnect);
});
