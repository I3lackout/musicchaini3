/**
 * MusicChain High Society Dashboard - React Components
 * 
 * Real-time visualization of the Economic Cognition System
 * 5-panel live governance cockpit showing user influence across the Tri-Origin Value System
 */

// React imports (assuming React is available in the project)
const { useState, useEffect, useMemo } = React;

// Color scheme for the three economic domains
const DOMAIN_COLORS = {
    off_chain: '#FF6B6B',    // Ember/red for off-chain activity
    bridge: '#4ECDC4',       // Cyan/green for IX3 bridge
    on_chain: '#95E77E'      // Purple/neon lime for on-chain governance
};

const ROLE_COLORS = {
    activist: '#FF6B6B',
    creator: '#4ECDC4', 
    chain: '#95E77E'
};

// Main Dashboard Component
const HighSocietyDashboard = ({ userId }) => {
    const [userData, setUserData] = useState(null);
    const [systemState, setSystemState] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [simulationMode, setSimulationMode] = useState(false);
    const [simulationParams, setSimulationParams] = useState({
        influenceChange: 0,
        itcSupplyChange: 0,
        chunkDensityShift: 0
    });

    useEffect(() => {
        fetchDashboardData();
        const interval = setInterval(fetchDashboardData, 30000); // Update every 30 seconds
        return () => clearInterval(interval);
    }, [userId]);

    const fetchDashboardData = async () => {
        try {
            setLoading(true);
            const response = await fetch(`/api/high-society/dashboard${userId ? `?user_id=${userId}` : ''}`);
            const data = await response.json();
            
            if (response.ok) {
                setUserData(data.user);
                setSystemState(data.system);
                setError(null);
            } else {
                setError(data.error || 'Failed to load dashboard data');
            }
        } catch (err) {
            setError('Network error loading dashboard');
            console.error('Dashboard fetch error:', err);
        } finally {
            setLoading(false);
        }
    };

    const runSimulation = async () => {
        try {
            const response = await fetch('/api/high-society/simulate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    user_id: userId,
                    ...simulationParams
                })
            });
            
            const data = await response.json();
            if (response.ok) {
                setSystemState(prev => ({
                    ...prev,
                    simulation: data.simulation
                }));
            }
        } catch (err) {
            console.error('Simulation error:', err);
        }
    };

    if (loading && !userData) {
        return <div className="dashboard-loading">Loading High Society Dashboard...</div>;
    }

    if (error) {
        return <div className="dashboard-error">Error: {error}</div>;
    }

    return (
        <div className="high-society-dashboard">
            <div className="dashboard-header">
                <h1>🧠 MusicChain Economic Cognition System</h1>
                <h2>High Society Dashboard</h2>
                <div className="simulation-controls">
                    <button 
                        className={`simulation-toggle ${simulationMode ? 'active' : ''}`}
                        onClick={() => setSimulationMode(!simulationMode)}
                    >
                        {simulationMode ? 'Exit Simulation' : 'Enter Simulation'}
                    </button>
                </div>
            </div>

            <div className="dashboard-grid">
                {/* Panel 1: User Impact Core */}
                <UserImpactCore 
                    userData={userData} 
                    systemState={systemState}
                    simulationMode={simulationMode}
                />

                {/* Panel 2: Chunk Ownership Map */}
                <ChunkOwnershipMap 
                    userData={userData}
                    systemState={systemState}
                />

                {/* Panel 3: ITC Power Layer */}
                <ITCPowerLayer 
                    userData={userData}
                    systemState={systemState}
                />

                {/* Panel 4: Tri-Layer Impact Heatmap */}
                <TriLayerHeatmap 
                    userData={userData}
                    systemState={systemState}
                />

                {/* Panel 5: Governance Simulation Layer */}
                {simulationMode && (
                    <GovernanceSimulation 
                        simulationParams={simulationParams}
                        setSimulationParams={setSimulationParams}
                        onRunSimulation={runSimulation}
                        simulationResults={systemState?.simulation}
                    />
                )}
            </div>
        </div>
    );
};

// Panel 1: User Impact Core
const UserImpactCore = ({ userData, systemState, simulationMode }) => {
    if (!userData) return <div className="panel-placeholder">No user data available</div>;

    const uisScore = parseFloat(userData.uis_score_cached || 0);
    const rankPercentile = userData.uis_rank_percentile || 0;
    const iieScore = parseFloat(userData.itc_influence_efficiency || 0);

    return (
        <div className="panel user-impact-core">
            <h3>👤 User Impact Core</h3>
            
            <div className="metric-card primary">
                <div className="metric-value">
                    {uisScore.toFixed(6)}
                </div>
                <div className="metric-label">UIS Score</div>
                <div className="metric-description">Unified Influence Score</div>
            </div>

            <div className="metric-row">
                <div className="metric-card">
                    <div className="metric-value">{rankPercentile.toFixed(1)}%</div>
                    <div className="metric-label">Rank Percentile</div>
                </div>
                <div className="metric-card">
                    <div className="metric-value">{iieScore.toFixed(4)}</div>
                    <div className="metric-label">ITC Influence Efficiency</div>
                </div>
            </div>

            <div className="role-dominance">
                <h4>Role Dominance</h4>
                <div className="role-bars">
                    <div className="role-bar">
                        <span className="role-label">Activist</span>
                        <div className="bar-container">
                            <div 
                                className="bar-fill activist"
                                style={{ width: `${userData.activist_dominance || 0}%` }}
                            />
                        </div>
                        <span className="role-percentage">{(userData.activist_dominance || 0).toFixed(1)}%</span>
                    </div>
                    <div className="role-bar">
                        <span className="role-label">Creator</span>
                        <div className="bar-container">
                            <div 
                                className="bar-fill creator"
                                style={{ width: `${userData.creator_dominance || 0}%` }}
                            />
                        </div>
                        <span className="role-percentage">{(userData.creator_dominance || 0).toFixed(1)}%</span>
                    </div>
                    <div className="role-bar">
                        <span className="role-label">Chain</span>
                        <div className="bar-container">
                            <div 
                                className="bar-fill chain"
                                style={{ width: `${userData.chain_dominance || 0}%` }}
                            />
                        </div>
                        <span className="role-percentage">{(userData.chain_dominance || 0).toFixed(1)}%</span>
                    </div>
                </div>
            </div>

            {simulationMode && (
                <div className="simulation-indicator">
                    <span className="indicator-dot"></span>
                    Simulation Mode Active
                </div>
            )}
        </div>
    );
};

// Panel 2: Chunk Ownership Map
const ChunkOwnershipMap = ({ userData, systemState }) => {
    const chunkShare = parseFloat(userData?.total_chunks_owned || 0);
    const totalChunks = parseFloat(systemState?.total_chunks || 1);
    const sharePercentage = totalChunks > 0 ? (chunkShare / totalChunks) * 100 : 0;

    return (
        <div className="panel chunk-ownership-map">
            <h3>📊 Chunk Ownership Map</h3>
            
            <div className="ownership-summary">
                <div className="big-metric">
                    <div className="metric-value">{sharePercentage.toFixed(4)}%</div>
                    <div className="metric-label">System Chunk Ownership</div>
                    <div className="metric-subtitle">{chunkShare.toFixed(6)} / {totalChunks.toFixed(6)} chunks</div>
                </div>
            </div>

            <div className="chunk-breakdown">
                <h4>Attribution Breakdown</h4>
                <div className="attribution-items">
                    {userData?.chunk_attributions?.slice(0, 5).map((attr, index) => (
                        <div key={index} className="attribution-item">
                            <div className="attribution-role" style={{ backgroundColor: ROLE_COLORS[attr.role] }}>
                                {attr.role.charAt(0).toUpperCase() + attr.role.slice(1)}
                            </div>
                            <div className="attribution-details">
                                <div className="attribution-score">{parseFloat(attr.contribution_score || 0).toFixed(6)}</div>
                                <div className="attribution-share">{parseFloat(attr.share_percent || 0).toFixed(3)}%</div>
                            </div>
                        </div>
                    )) || <div className="no-attributions">No chunk attributions found</div>}
                </div>
            </div>

            <div className="historical-chart">
                <h4>Historical Chunk Accumulation</h4>
                <div className="mini-chart-placeholder">
                    <canvas id="chunkHistoryChart" width="300" height="150"></canvas>
                </div>
            </div>
        </div>
    );
};

// Panel 3: ITC Power Layer
const ITCPowerLayer = ({ userData, systemState }) => {
    const itcBalance = parseFloat(userData?.itc_balance || 0);
    const iieScore = parseFloat(userData?.itc_influence_efficiency || 0);
    const sdf = parseFloat(systemState?.system_density_factor || 1);

    return (
        <div className="panel itc-power-layer">
            <h3>⚡ ITC Power Layer</h3>
            
            <div className="itc-balance-card">
                <div className="balance-amount">{itcBalance.toFixed(6)}</div>
                <div className="balance-label">ITC Balance</div>
            </div>

            <div className="power-metrics">
                <div className="power-metric">
                    <div className="metric-value">{iieScore.toFixed(6)}</div>
                    <div className="metric-label">ITC Influence Efficiency</div>
                    <div className="metric-description">UIS per ITC</div>
                </div>
                <div className="power-metric">
                    <div className="metric-value">{sdf.toFixed(4)}</div>
                    <div className="metric-label">System Density Factor</div>
                    <div className="metric-description">Chunk/ITC ratio</div>
                </div>
            </div>

            <div className="power-analysis">
                <h4>How Powerful is 1 ITC Today?</h4>
                <div className="power-indicator">
                    <div className="power-bar">
                        <div 
                            className="power-fill"
                            style={{ 
                                width: `${Math.min(100, iieScore * 1000)}%`,
                                backgroundColor: iieScore > 0.001 ? '#95E77E' : '#FF6B6B'
                            }}
                        />
                    </div>
                    <div className="power-text">
                        {iieScore > 0.001 ? 'High Influence' : 'Low Influence'}
                    </div>
                </div>
            </div>

            <div className="density-trend">
                <h4>System Density Trend</h4>
                <div className="trend-indicator">
                    <span className="trend-value">{sdf.toFixed(3)}</span>
                    <span className={`trend-arrow ${sdf > 1.0 ? 'up' : 'down'}`}>
                        {sdf > 1.0 ? '▲' : '▼'}
                    </span>
                </div>
            </div>
        </div>
    );
};

// Panel 4: Tri-Layer Impact Heatmap
const TriLayerHeatmap = ({ userData, systemState }) => {
    const impactData = userData?.uis_components || {
        activist_component: 0,
        creator_component: 0,
        chain_component: 0
    };

    const total = Object.values(impactData).reduce((sum, val) => sum + parseFloat(val || 0), 0);

    return (
        <div className="panel tri-layer-heatmap">
            <h3>🔥 Tri-Layer Impact Heatmap</h3>
            
            <div className="heatmap-container">
                <div className="heatmap-row">
                    <div className="domain-label off-chain">Off-Chain</div>
                    <div className="heatmap-bar">
                        <div 
                            className="heatmap-fill off-chain"
                            style={{ 
                                width: `${total > 0 ? (parseFloat(impactData.activist_component || 0) / total) * 100 : 0}%`,
                                backgroundColor: DOMAIN_COLORS.off_chain
                            }}
                        />
                    </div>
                    <div className="domain-value">{parseFloat(impactData.activist_component || 0).toFixed(6)}</div>
                </div>

                <div className="heatmap-row">
                    <div className="domain-label bridge">IX3 Bridge</div>
                    <div className="heatmap-bar">
                        <div 
                            className="heatmap-fill bridge"
                            style={{ 
                                width: `${total > 0 ? (parseFloat(impactData.creator_component || 0) / total) * 100 : 0}%`,
                                backgroundColor: DOMAIN_COLORS.bridge
                            }}
                        />
                    </div>
                    <div className="domain-value">{parseFloat(impactData.creator_component || 0).toFixed(6)}</div>
                </div>

                <div className="heatmap-row">
                    <div className="domain-label on-chain">On-Chain</div>
                    <div className="heatmap-bar">
                        <div 
                            className="heatmap-fill on-chain"
                            style={{ 
                                width: `${total > 0 ? (parseFloat(impactData.chain_component || 0) / total) * 100 : 0}%`,
                                backgroundColor: DOMAIN_COLORS.on_chain
                            }}
                        />
                    </div>
                    <div className="domain-value">{parseFloat(impactData.chain_component || 0).toFixed(6)}</div>
                </div>
            </div>

            <div className="impact-summary">
                <div className="total-impact">
                    <div className="total-value">{total.toFixed(6)}</div>
                    <div className="total-label">Total Unified Impact</div>
                </div>
            </div>

            <div className="color-legend">
                <div className="legend-item">
                    <div className="legend-color" style={{ backgroundColor: DOMAIN_COLORS.off_chain }}></div>
                    <span>Off-Chain Activity</span>
                </div>
                <div className="legend-item">
                    <div className="legend-color" style={{ backgroundColor: DOMAIN_COLORS.bridge }}></div>
                    <span>IX3 Bridge</span>
                </div>
                <div className="legend-item">
                    <div className="legend-color" style={{ backgroundColor: DOMAIN_COLORS.on_chain }}></div>
                    <span>On-Chain Governance</span>
                </div>
            </div>
        </div>
    );
};

// Panel 5: Governance Simulation Layer
const GovernanceSimulation = ({ simulationParams, setSimulationParams, onRunSimulation, simulationResults }) => {
    return (
        <div className="panel governance-simulation">
            <h3>🎮 Governance Simulation</h3>
            
            <div className="simulation-controls">
                <div className="control-group">
                    <label>User Influence Change (%)</label>
                    <input
                        type="range"
                        min="-50"
                        max="50"
                        step="1"
                        value={simulationParams.influenceChange}
                        onChange={(e) => setSimulationParams(prev => ({
                            ...prev,
                            influenceChange: parseFloat(e.target.value)
                        }))}
                    />
                    <span className="control-value">{simulationParams.influenceChange}%</span>
                </div>

                <div className="control-group">
                    <label>ITC Supply Change (%)</label>
                    <input
                        type="range"
                        min="-30"
                        max="30"
                        step="1"
                        value={simulationParams.itcSupplyChange}
                        onChange={(e) => setSimulationParams(prev => ({
                            ...prev,
                            itcSupplyChange: parseFloat(e.target.value)
                        }))}
                    />
                    <span className="control-value">{simulationParams.itcSupplyChange}%</span>
                </div>

                <div className="control-group">
                    <label>Chunk Density Shift (%)</label>
                    <input
                        type="range"
                        min="-20"
                        max="20"
                        step="0.5"
                        value={simulationParams.chunkDensityShift}
                        onChange={(e) => setSimulationParams(prev => ({
                            ...prev,
                            chunkDensityShift: parseFloat(e.target.value)
                        }))}
                    />
                    <span className="control-value">{simulationParams.chunkDensityShift}%</span>
                </div>

                <button className="run-simulation-btn" onClick={onRunSimulation}>
                    Run Simulation
                </button>
            </div>

            {simulationResults && (
                <div className="simulation-results">
                    <h4>Simulation Results</h4>
                    <div className="result-item">
                        <span className="result-label">Governance Weight Change:</span>
                        <span className={`result-value ${Math.abs(simulationResults.governance_weight_change) > 10 ? 'warning' : 'normal'}`}>
                            {simulationResults.governance_weight_change.toFixed(2)}%
                        </span>
                    </div>
                    <div className="result-item">
                        <span className="result-label">New SDF:</span>
                        <span className="result-value">{simulationResults.new_sdf.toFixed(4)}</span>
                    </div>
                    <div className="result-item">
                        <span className="result-label">Influence Percentile:</span>
                        <span className="result-value">{simulationResults.influence_percentile.toFixed(1)}%</span>
                    </div>
                    <div className="result-item">
                        <span className="result-label">System Stability:</span>
                        <span className={`result-value stability-${simulationResults.system_stability.toLowerCase()}`}>
                            {simulationResults.system_stability}
                        </span>
                    </div>
                </div>
            )}
        </div>
    );
};

// Export components for use
window.HighSocietyDashboard = HighSocietyDashboard;
window.UserImpactCore = UserImpactCore;
window.ChunkOwnershipMap = ChunkOwnershipMap;
window.ITCPowerLayer = ITCPowerLayer;
window.TriLayerHeatmap = TriLayerHeatmap;
window.GovernanceSimulation = GovernanceSimulation;
