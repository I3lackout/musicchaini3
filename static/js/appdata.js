// Parse the JSON data safely
const APPDATA_JSON = document.getElementById('appdata-json');
const APPDATA = APPDATA_JSON ? JSON.parse(APPDATA_JSON.textContent) : {};

window.AppData = window.AppData || {};
window.AppData.userFuel = APPDATA.userFuel || 0.0;
window.AppData.creatorGas = APPDATA.creatorGas || 0.0;
window.AppData.playlist = APPDATA.playlist || [];
window.AppData.playlist = window.AppData.playlist.filter(t => t.audioSrc);
