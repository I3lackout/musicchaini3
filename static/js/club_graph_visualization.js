/**
 * High-Society Graph Visualization System
 * 
 * Transforms CLUB scoring engine into living, dynamic prestige network
 * where users can see influence flows, elite circles, and social dynamics
 */

class ClubGraphVisualization {
    constructor(containerId, redisEndpoint) {
        this.containerId = containerId;
        this.redisEndpoint = redisEndpoint;
        this.svg = null;
        this.webgl = null;
        this.nodes = new Map();
        this.edges = new Map();
        this.clusters = new Map();
        this.selectedNode = null;
        this.hoveredNode = null;
        this.animationFrame = 0;
        this.camera = {
            x: 0, y: 0, zoom: 1
        };
        
        // Tier color mapping
        this.tierColors = {
            Iron: '#808080',      // gray
            Bronze: '#CD7F32',     // brown
            Silver: '#C0C0C0',     // silver
            Gold: '#FFD700',       // gold
            Platinum: '#00CED1',    // cyan
            Emerald: '#50C878',     // green
            Diamond: '#B9F2FF',     // blue-white
            Saphir: '#4169E1',     // deep blue
            Pearl: '#FFFAF0'       // white-iridescent
        };
        
        // Edge type colors
        this.edgeColors = {
            like: 'rgba(255, 255, 255, 0.6)',    // soft white
            boost: 'rgba(255, 165, 0, 0.8)',     // bright orange
            follow: 'rgba(0, 123, 255, 0.7)',      // blue
            collab: 'rgba(128, 0, 128, 0.8)',      // purple
            remix: 'rgba(0, 255, 127, 0.8)',       // neon green
            download: 'rgba(255, 255, 0, 0.9)'      // bright white
        };
        
        this.init();
    }
    
    async init() {
        await this.setupWebGL();
        await this.loadGraphData();
        this.setupEventListeners();
        this.startAnimationLoop();
    }
    
    async setupWebGL() {
        const canvas = document.getElementById(this.containerId);
        if (!canvas) return;
        
        this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        this.svg.setAttribute('width', '100%');
        this.svg.setAttribute('height', '100%');
        this.svg.style.position = 'absolute';
        this.svg.style.top = '0';
        this.svg.style.left = '0';
        this.svg.style.pointerEvents = 'none';
        
        canvas.parentElement.appendChild(this.svg);
        
        // Initialize WebGL context
        this.webgl = canvas.getContext('webgl2', {
            alpha: true,
            antialias: true,
            premultipliedAlpha: false
        });
        
        if (!this.webgl) {
            console.error('WebGL not supported');
            return;
        }
        
        this.setupShaders();
        this.setupBuffers();
    }
    
    setupShaders() {
        const vertexShaderSource = `
            attribute vec2 a_position;
            attribute vec3 a_color;
            attribute float a_size;
            attribute float a_glow;
            uniform mat4 u_matrix;
            uniform vec2 u_resolution;
            uniform float u_time;
            
            varying vec3 v_color;
            varying float v_glow;
            
            void main() {
                vec4 position = u_matrix * vec4(a_position, 0.0, 1.0);
                gl_Position = position;
                gl_PointSize = a_size * (1.0 + sin(u_time * 2.0) * 0.1);
                v_color = a_color;
                v_glow = a_glow;
            }
        `;
        
        const fragmentShaderSource = `
            precision mediump float;
            varying vec3 v_color;
            varying float v_glow;
            uniform float u_time;
            
            void main() {
                vec3 color = v_color;
                
                // Glow effect
                float glowIntensity = v_glow * (0.8 + 0.2 * sin(u_time * 3.0));
                float alpha = 0.6 + glowIntensity * 0.4;
                
                gl_FragColor = vec4(color, alpha);
            }
        `;
        
        this.shaderProgram = this.createShaderProgram(vertexShaderSource, fragmentShaderSource);
        
        // Get uniform and attribute locations
        this.uniforms = {
            matrix: this.webgl.getUniformLocation(this.shaderProgram, 'u_matrix'),
            resolution: this.webgl.getUniformLocation(this.shaderProgram, 'u_resolution'),
            time: this.webgl.getUniformLocation(this.shaderProgram, 'u_time')
        };
        
        this.attributes = {
            position: this.webgl.getAttribLocation(this.shaderProgram, 'a_position'),
            color: this.webgl.getAttribLocation(this.shaderProgram, 'a_color'),
            size: this.webgl.getAttribLocation(this.shaderProgram, 'a_size'),
            glow: this.webgl.getAttribLocation(this.shaderProgram, 'a_glow')
        };
    }
    
    createShaderProgram(vertexSource, fragmentSource) {
        const vertexShader = this.webgl.createShader(this.webgl.VERTEX_SHADER);
        this.webgl.shaderSource(vertexShader, vertexSource);
        this.webgl.compileShader(vertexShader);
        
        const fragmentShader = this.webgl.createShader(this.webgl.FRAGMENT_SHADER);
        this.webgl.shaderSource(fragmentShader, fragmentSource);
        this.webgl.compileShader(fragmentShader);
        
        const program = this.webgl.createProgram();
        this.webgl.attachShader(program, vertexShader);
        this.webgl.attachShader(program, fragmentShader);
        this.webgl.linkProgram(program);
        
        if (!this.webgl.getProgramParameter(program, this.webgl.LINK_STATUS)) {
            console.error('Unable to initialize shader program');
            return null;
        }
        
        return program;
    }
    
    setupBuffers() {
        this.positionBuffer = this.webgl.createBuffer();
        this.colorBuffer = this.webgl.createBuffer();
        this.sizeBuffer = this.webgl.createBuffer();
        this.glowBuffer = this.webgl.createBuffer();
        this.edgeBuffer = this.webgl.createBuffer();
    }
    
    async loadGraphData() {
        try {
            // Load user nodes with CLUB scores
            const response = await fetch(`${this.redisEndpoint}/api/club/graph/nodes`);
            const nodesData = await response.json();
            
            // Load edges with interaction data
            const edgesResponse = await fetch(`${this.redisEndpoint}/api/club/graph/edges`);
            const edgesData = await edgesResponse.json();
            
            // Process nodes
            for (const node of nodesData.nodes) {
                this.nodes.set(node.id, {
                    ...node,
                    x: Math.random() * 800 - 400,  // Initial random position
                    y: Math.random() * 600 - 300,
                    vx: 0,  // Velocity for physics
                    vy: 0,
                    fx: 0,  // Force for physics
                    fy: 0,
                    cluster: node.cluster || null
                });
            }
            
            // Process edges
            for (const edge of edgesData.edges) {
                this.edges.set(`${edge.source}-${edge.target}`, {
                    ...edge,
                    particles: []  // For flow animation
                });
            }
            
            // Detect clusters using simple modularity
            this.detectClusters();
            
        } catch (error) {
            console.error('Failed to load graph data:', error);
        }
    }
    
    detectClusters() {
        // Simple cluster detection based on edge density
        const nodeClusters = new Map();
        
        for (const [nodeId, node] of this.nodes) {
            const neighbors = this.getNodeNeighbors(nodeId);
            if (neighbors.length >= 3) {
                // This node is in a cluster
                const clusterId = this.findClusterId(nodeId, neighbors);
                for (const neighborId of neighbors) {
                    nodeClusters.set(neighborId, clusterId);
                }
                nodeClusters.set(nodeId, clusterId);
            }
        }
        
        // Update node clusters
        for (const [nodeId, clusterId] of nodeClusters) {
            const node = this.nodes.get(nodeId);
            if (node) {
                node.cluster = clusterId;
            }
        }
        
        // Create cluster objects for visualization
        const clusterGroups = new Map();
        for (const [nodeId, clusterId] of nodeClusters) {
            if (!clusterGroups.has(clusterId)) {
                clusterGroups.set(clusterId, []);
            }
            clusterGroups.get(clusterId).push(nodeId);
        }
        
        this.clusters = clusterGroups;
    }
    
    getNodeNeighbors(nodeId) {
        const neighbors = [];
        for (const [edgeKey, edge] of this.edges) {
            if (edge.source === nodeId) {
                neighbors.push(edge.target);
            } else if (edge.target === nodeId) {
                neighbors.push(edge.source);
            }
        }
        return [...new Set(neighbors)];
    }
    
    findClusterId(nodeId, neighbors) {
        // Find the lowest node ID in the connected component as cluster ID
        let minId = nodeId;
        for (const neighborId of neighbors) {
            if (neighborId < minId) {
                minId = neighborId;
            }
        }
        return minId;
    }
    
    setupEventListeners() {
        const canvas = document.getElementById(this.containerId);
        
        // Mouse events
        canvas.addEventListener('mousemove', (e) => this.handleMouseMove(e));
        canvas.addEventListener('click', (e) => this.handleClick(e));
        canvas.addEventListener('wheel', (e) => this.handleWheel(e));
        
        // Touch events for mobile
        canvas.addEventListener('touchstart', (e) => this.handleTouchStart(e));
        canvas.addEventListener('touchmove', (e) => this.handleTouchMove(e));
        canvas.addEventListener('touchend', (e) => this.handleTouchEnd(e));
        
        // Keyboard events
        document.addEventListener('keydown', (e) => this.handleKeyDown(e));
    }
    
    handleMouseMove(e) {
        const rect = e.target.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        
        // Convert to graph coordinates
        const graphCoords = this.screenToGraph(x, y);
        
        // Find hovered node
        this.hoveredNode = this.findNodeAtPosition(graphCoords.x, graphCoords.y);
        
        if (this.hoveredNode) {
            this.showNodeTooltip(this.hoveredNode, x, y);
            document.body.style.cursor = 'pointer';
        } else {
            this.hideNodeTooltip();
            document.body.style.cursor = 'grab';
        }
    }
    
    handleClick(e) {
        const rect = e.target.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        
        const graphCoords = this.screenToGraph(x, y);
        const clickedNode = this.findNodeAtPosition(graphCoords.x, graphCoords.y);
        
        if (clickedNode) {
            this.selectNode(clickedNode);
            this.expandEgoNetwork(clickedNode);
        }
    }
    
    selectNode(node) {
        this.selectedNode = node;
        this.showUserCentricView(node);
        
        // Pulse animation for selected node
        this.createNodePulse(node);
    }
    
    expandEgoNetwork(centerNode) {
        // Show 2-hop network around selected node
        const egoNodes = new Set([centerNode.id]);
        const egoEdges = new Set();
        
        // First hop
        for (const [edgeKey, edge] of this.edges) {
            if (edge.source === centerNode.id || edge.target === centerNode.id) {
                egoEdges.add(edgeKey);
                egoNodes.add(edge.source === centerNode.id ? edge.target : edge.source);
            }
        }
        
        // Second hop
        const secondHopNodes = new Set();
        for (const nodeId of egoNodes) {
            if (nodeId !== centerNode.id) {
                for (const [edgeKey, edge] of this.edges) {
                    if ((edge.source === nodeId || edge.target === nodeId) && 
                        egoNodes.has(edge.source) && egoNodes.has(edge.target)) {
                        secondHopNodes.add(edge.source === nodeId ? edge.target : edge.source);
                        secondHopNodes.add(edge.source === nodeId ? edge.source : edge.target);
                    }
                }
            }
        }
        
        // Highlight ego network
        this.highlightEgoNetwork(centerNode.id, Array.from(egoNodes), Array.from(secondHopNodes));
    }
    
    highlightEgoNetwork(centerId, firstHop, secondHop) {
        // Visual highlighting of ego network
        for (const [nodeId, node] of this.nodes) {
            const isFirstHop = firstHop.includes(nodeId);
            const isSecondHop = secondHop.includes(nodeId);
            const isCenter = nodeId === centerId;
            
            if (isFirstHop) {
                node.highlight = 1.0;  // Full brightness
            } else if (isSecondHop) {
                node.highlight = 0.6;  // Medium brightness
            } else if (isCenter) {
                node.highlight = 1.2;  // Extra bright
            } else {
                node.highlight = 0.3;  // Dim background
            }
        }
    }
    
    showNodePulse(node) {
        // Create expanding ring pulse effect
        const pulse = {
            nodeId: node.id,
            startTime: Date.now(),
            duration: 1000,  // 1 second pulse
            maxRadius: 50
        };
        
        if (!this.pulses) {
            this.pulses = [];
        }
        this.pulses.push(pulse);
    }
    
    showUserCentricView(node) {
        // Show influence breakdown panel
        const panel = document.getElementById('user-panel');
        if (panel) {
            panel.innerHTML = this.generateUserPanelHTML(node);
            panel.style.display = 'block';
        }
    }
    
    generateUserPanelHTML(node) {
        const tier = node.tier || 'Iron';
        const score = node.club_score || 0;
        const rank = node.rank || 0;
        
        return `
            <div class="user-panel-content">
                <div class="user-header">
                    <div class="user-avatar" style="background: ${this.tierColors[tier]}">
                        <div class="user-rank">#${rank}</div>
                    </div>
                    <div class="user-info">
                        <h3>${node.username || 'User ' + node.id}</h3>
                        <div class="tier-badge tier-${tier.toLowerCase()}">${tier}</div>
                    </div>
                </div>
                <div class="prestige-breakdown">
                    <h4>🏆 Prestige Score: ${score.toFixed(2)}</h4>
                    <div class="score-components">
                        <div class="component">
                            <span class="label">Economic Value</span>
                            <div class="bar">
                                <div class="fill" style="width: ${(node.components?.econ || 0) / score * 100}%"></div>
                            </div>
                            <span class="value">${(node.components?.econ || 0).toFixed(1)}</span>
                        </div>
                        <div class="component">
                            <span class="label">Graph Centrality</span>
                            <div class="bar">
                                <div class="fill" style="width: ${(node.components?.centrality || 0) / score * 100}%"></div>
                            </div>
                            <span class="value">${(node.components?.centrality || 0).toFixed(1)}</span>
                        </div>
                        <div class="component">
                            <span class="label">Social Signal</span>
                            <div class="bar">
                                <div class="fill" style="width: ${(node.components?.social || 0) / score * 100}%"></div>
                            </div>
                            <span class="value">${(node.components?.social || 0).toFixed(1)}</span>
                        </div>
                        <div class="component">
                            <span class="label">Trust Weight</span>
                            <div class="bar">
                                <div class="fill" style="width: ${(node.components?.trust || 0) * 100}%"></div>
                            </div>
                            <span class="value">${(node.components?.trust || 0).toFixed(2)}</span>
                        </div>
                    </div>
                </div>
                <div class="influence-attribution">
                    <h4>🎯 Who Made You Elite:</h4>
                    <div class="influence-list">
                        ${this.generateInfluenceList(node.influence_sources || [])}
                    </div>
                </div>
            </div>
        `;
    }
    
    generateInfluenceList(influenceSources) {
        return influenceSources.slice(0, 5).map(source => `
            <div class="influence-item">
                <div class="influence-user">User ${source.user_id}</div>
                <div class="influence-bar">
                    <div class="influence-fill" style="width: ${source.contribution}%"></div>
                </div>
                <div class="influence-value">${source.contribution.toFixed(2)}</div>
            </div>
        `).join('');
    }
    
    startAnimationLoop() {
        const animate = () => {
            this.animationFrame++;
            this.updatePhysics();
            this.updatePulses();
            this.updateEdgeFlows();
            this.render();
            
            requestAnimationFrame(animate);
        };
        
        animate();
    }
    
    updatePhysics() {
        const dt = 0.016;  // 60 FPS timestep
        const damping = 0.95;
        const repulsion = 100.0;
        const attraction = 0.001;
        
        // Apply forces to nodes
        for (const [nodeId, node] of this.nodes) {
            if (nodeId === this.selectedNode) continue;  // Don't move selected node
            
            // Repulsion between all nodes
            let fx = 0, fy = 0;
            for (const [otherId, other] of this.nodes) {
                if (nodeId !== otherId) {
                    const dx = node.x - other.x;
                    const dy = node.y - other.y;
                    const distance = Math.sqrt(dx * dx + dy * dy) + 0.1;
                    
                    if (distance < 200) {  // Only repel nearby nodes
                        const force = repulsion / (distance * distance);
                        fx += (dx / distance) * force;
                        fy += (dy / distance) * force;
                    }
                }
            }
            
            // Attraction along edges
            for (const [edgeKey, edge] of this.edges) {
                if (edge.source === nodeId) {
                    const target = this.nodes.get(edge.target);
                    if (target) {
                        const dx = target.x - node.x;
                        const dy = target.y - node.y;
                        fx += dx * attraction;
                        fy += dy * attraction;
                    }
                }
            }
            
            // Prestige gravity toward center
            const centerX = 400, centerY = 300;
            const prestigeGravity = node.club_score * 0.00001;
            fx += (centerX - node.x) * prestigeGravity;
            fy += (centerY - node.y) * prestigeGravity;
            
            // Update velocity and position
            node.vx = (node.vx + fx) * damping;
            node.vy = (node.vy + fy) * damping;
            node.x += node.vx * dt;
            node.y += node.vy * dt;
            
            // Boundary constraints
            node.x = Math.max(50, Math.min(750, node.x));
            node.y = Math.max(50, Math.min(550, node.y));
        }
    }
    
    updatePulses() {
        if (!this.pulses) return;
        
        const now = Date.now();
        this.pulses = this.pulses.filter(pulse => now - pulse.startTime < pulse.duration);
        
        // Update pulse radii
        for (const pulse of this.pulses) {
            pulse.currentRadius = (now - pulse.startTime) / pulse.duration * pulse.maxRadius;
        }
    }
    
    updateEdgeFlows() {
        // Animate particles flowing along edges
        for (const [edgeKey, edge] of this.edges) {
            if (!edge.particles) continue;
            
            // Add new particles periodically
            if (Math.random() < 0.1) {
                const source = this.nodes.get(edge.source);
                if (source) {
                    edge.particles.push({
                        x: source.x,
                        y: source.y,
                        targetX: 0,  // Will be updated to target position
                        targetY: 0,
                        progress: 0,
                        speed: 2.0 + Math.random() * 2.0,
                        color: this.edgeColors[edge.type] || 'rgba(255, 255, 255, 0.6)'
                    });
                }
            }
            
            // Update existing particles
            const target = this.nodes.get(edge.target);
            if (target) {
                for (const particle of edge.particles) {
                    particle.progress += particle.speed * 0.016;
                    
                    if (particle.progress >= 1.0) {
                        // Reset particle
                        particle.x = target.x;
                        particle.y = target.y;
                        particle.progress = 0;
                    } else {
                        // Move particle along edge
                        particle.targetX = target.x;
                        particle.targetY = target.y;
                    }
                }
            }
            
            // Remove old particles
            edge.particles = edge.particles.filter(p => particle.progress < 2.0);
        }
    }
    
    render() {
        const gl = this.webgl;
        const canvas = gl.canvas;
        
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.clear(gl.COLOR_BUFFER_BIT);
        
        // Use shader program
        gl.useProgram(this.shaderProgram);
        
        // Set uniforms
        gl.uniformMatrix4fv(this.uniforms.matrix, false, this.getViewMatrix());
        gl.uniform2f(this.uniforms.resolution, canvas.width, canvas.height);
        gl.uniform1f(this.uniforms.time, this.animationFrame * 0.01);
        
        // Prepare render data
        const positions = [];
        const colors = [];
        const sizes = [];
        const glows = [];
        
        // Render nodes
        for (const [nodeId, node] of this.nodes) {
            positions.push(node.x, node.y);
            
            // Node color based on tier
            const tier = node.tier || 'Iron';
            const color = this.hexToRgb(this.tierColors[tier]);
            colors.push(color.r / 255, color.g / 255, color.b / 255);
            
            // Node size based on CLUB score
            const baseSize = 10;
            const scoreSize = Math.log(1 + (node.club_score || 0)) * 3;
            sizes.push(baseSize + scoreSize);
            
            // Glow based on velocity (rising/falling)
            const velocity = Math.sqrt(node.vx * node.vx + node.vy * node.vy);
            const glowIntensity = Math.min(1.0, velocity * 0.1);
            glows.push(glowIntensity);
        }
        
        // Render edges
        for (const [edgeKey, edge] of this.edges) {
            const source = this.nodes.get(edge.source);
            const target = this.nodes.get(edge.target);
            
            if (source && target) {
                // Edge as two triangles (thick line)
                const dx = target.x - source.x;
                const dy = target.y - source.y;
                const length = Math.sqrt(dx * dx + dy * dy);
                
                const perpX = -dy / length;
                const perpY = dx / length;
                const thickness = Math.max(1, Math.log(1 + edge.weight) * 2);
                
                // First triangle
                positions.push(source.x, source.y);
                colors.push(...this.hexToRgb(this.edgeColors[edge.type] || 'rgba(255, 255, 255, 0.6)'));
                sizes.push(thickness);
                glows.push(0.5);
                
                // Second triangle (reversed)
                positions.push(source.x, source.y);
                colors.push(...this.hexToRgb(this.edgeColors[edge.type] || 'rgba(255, 255, 255, 0.6)'));
                sizes.push(-thickness);
                glows.push(0.5);
            }
        }
        
        // Update buffers
        this.updateNodeBuffer(positions, colors, sizes, glows);
        this.updateEdgeBuffer();
        this.updateParticleBuffers();
        
        // Draw everything
        this.drawNodes();
        this.drawEdges();
        this.drawPulses();
        this.drawClusterBoundaries();
    }
    
    updateNodeBuffer(positions, colors, sizes, glows) {
        const gl = this.webgl;
        
        gl.bindBuffer(gl.ARRAY_BUFFER, this.positionBuffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(positions), gl.STATIC_DRAW);
        
        gl.bindBuffer(gl.ARRAY_BUFFER, this.colorBuffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(colors), gl.STATIC_DRAW);
        
        gl.bindBuffer(gl.ARRAY_BUFFER, this.sizeBuffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(sizes), gl.STATIC_DRAW);
        
        gl.bindBuffer(gl.ARRAY_BUFFER, this.glowBuffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(glows), gl.STATIC_DRAW);
    }
    
    drawNodes() {
        const gl = this.webgl;
        const nodeCount = this.nodes.size;
        
        gl.enableVertexAttribArray(this.attributes.position);
        gl.enableVertexAttribArray(this.attributes.color);
        gl.enableVertexAttribArray(this.attributes.size);
        gl.enableVertexAttribArray(this.attributes.glow);
        
        gl.vertexAttribPointer(this.attributes.position, 2, gl.FLOAT, false, 0, 0);
        gl.vertexAttribPointer(this.attributes.color, 3, gl.FLOAT, false, 0, 6);
        gl.vertexAttribPointer(this.attributes.size, 1, gl.FLOAT, false, 0, 9);
        gl.vertexAttribPointer(this.attributes.glow, 1, gl.FLOAT, false, 0, 12);
        
        gl.drawArrays(gl.POINTS, 0, nodeCount);
        
        gl.disableVertexAttribArray(this.attributes.position);
        gl.disableVertexAttribArray(this.attributes.color);
        gl.disableVertexAttribArray(this.attributes.size);
        gl.disableVertexAttribArray(this.attributes.glow);
    }
    
    drawEdges() {
        // This would be implemented with edge rendering
        // For now, edges are rendered as SVG overlay
        this.updateSVGOverlay();
    }
    
    drawPulses() {
        if (!this.pulses) return;
        
        for (const pulse of this.pulses) {
            const node = this.nodes.get(pulse.nodeId);
            if (!node) continue;
            
            // Draw pulse ring
            const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            circle.setAttribute('cx', node.x);
            circle.setAttribute('cy', node.y);
            circle.setAttribute('r', pulse.currentRadius);
            circle.setAttribute('fill', 'none');
            circle.setAttribute('stroke', this.tierColors[node.tier] || '#808080');
            circle.setAttribute('stroke-width', '2');
            circle.setAttribute('opacity', 1.0 - (pulse.currentRadius / pulse.maxRadius));
            
            this.svg.appendChild(circle);
        }
    }
    
    drawClusterBoundaries() {
        for (const [clusterId, nodes] of this.clusters) {
            if (nodes.length < 3) continue;
            
            // Calculate cluster boundary
            let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
            for (const nodeId of nodes) {
                const node = this.nodes.get(nodeId);
                if (node) {
                    minX = Math.min(minX, node.x);
                    minY = Math.min(minY, node.y);
                    maxX = Math.max(maxX, node.x);
                    maxY = Math.max(maxY, node.y);
                }
            }
            
            // Draw cluster boundary
            const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
            rect.setAttribute('x', minX - 10);
            rect.setAttribute('y', minY - 10);
            rect.setAttribute('width', maxX - minX + 20);
            rect.setAttribute('height', maxY - minY + 20);
            rect.setAttribute('fill', 'none');
            rect.setAttribute('stroke', 'rgba(255, 255, 255, 0.1)');
            rect.setAttribute('stroke-width', '1');
            rect.setAttribute('rx', '15');
            rect.setAttribute('ry', '15');
            
            this.svg.appendChild(rect);
        }
    }
    
    updateSVGOverlay() {
        // Clear SVG
        while (this.svg.lastChild) {
            this.svg.removeChild(this.svg.lastChild);
        }
        
        // Draw edges as SVG
        for (const [edgeKey, edge] of this.edges) {
            const source = this.nodes.get(edge.source);
            const target = this.nodes.get(edge.target);
            
            if (source && target) {
                const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
                line.setAttribute('x1', source.x);
                line.setAttribute('y1', source.y);
                line.setAttribute('x2', target.x);
                line.setAttribute('y2', target.y);
                line.setAttribute('stroke', this.edgeColors[edge.type] || 'rgba(255, 255, 255, 0.6)');
                line.setAttribute('stroke-width', Math.max(1, Math.log(1 + edge.weight) * 2));
                line.setAttribute('opacity', 0.8);
                
                this.svg.appendChild(line);
                
                // Draw edge particles
                for (const particle of edge.particles || []) {
                    const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
                    circle.setAttribute('cx', particle.x);
                    circle.setAttribute('cy', particle.y);
                    circle.setAttribute('r', 2);
                    circle.setAttribute('fill', particle.color);
                    circle.setAttribute('opacity', 1.0 - particle.progress);
                    
                    this.svg.appendChild(circle);
                }
            }
        }
    }
    
    updateParticleBuffers() {
        // Update particle buffers for edge flow animation
        const gl = this.webgl;
        const particlePositions = [];
        const particleColors = [];
        
        for (const [edgeKey, edge] of this.edges) {
            for (const particle of edge.particles || []) {
                particlePositions.push(particle.x, particle.y);
                const color = this.hexToRgb(particle.color);
                particleColors.push(color.r / 255, color.g / 255, color.b / 255);
            }
        }
        
        if (particlePositions.length > 0) {
            gl.bindBuffer(gl.ARRAY_BUFFER, this.particleBuffer);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(particlePositions), gl.DYNAMIC_DRAW);
            gl.bindBuffer(gl.ARRAY_BUFFER, this.particleColorBuffer);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(particleColors), gl.DYNAMIC_DRAW);
        }
    }
    
    getViewMatrix() {
        // Create view matrix for camera
        const matrix = new Float32Array(16);
        
        // Identity matrix
        matrix[0] = 1; matrix[1] = 0; matrix[2] = 0; matrix[3] = 0;
        matrix[4] = 0; matrix[5] = 1; matrix[6] = 0; matrix[7] = 0;
        matrix[8] = 0; matrix[9] = 0; matrix[10] = 1; matrix[11] = 0;
        matrix[12] = 0; matrix[13] = 0; matrix[14] = 0; matrix[15] = 1;
        
        // Apply translation and zoom
        matrix[12] = -this.camera.x / this.camera.zoom;
        matrix[13] = -this.camera.y / this.camera.zoom;
        
        return matrix;
    }
    
    screenToGraph(screenX, screenY) {
        // Convert screen coordinates to graph coordinates
        const canvas = this.webgl.canvas;
        const rect = canvas.getBoundingClientRect();
        
        const x = (screenX - rect.left) / this.camera.zoom - this.camera.x;
        const y = (screenY - rect.top) / this.camera.zoom - this.camera.y;
        
        return { x, y };
    }
    
    graphToScreen(graphX, graphY) {
        // Convert graph coordinates to screen coordinates
        const canvas = this.webgl.canvas;
        const rect = canvas.getBoundingClientRect();
        
        const x = (graphX + this.camera.x) * this.camera.zoom + rect.left;
        const y = (graphY + this.camera.y) * this.camera.zoom + rect.top;
        
        return { x, y };
    }
    
    hexToRgb(hex) {
        const result = /^#?([a-f\d]{2})([a-f\d]{2})$/.exec(hex);
        return result ? {
            r: parseInt(result[1], 16),
            g: parseInt(result[2], 16),
            b: parseInt(result[3], 16)
        } : { r: 0, g: 0, b: 0 };
    }
    
    handleWheel(e) {
        e.preventDefault();
        const zoomSpeed = 0.1;
        if (e.deltaY < 0) {
            this.camera.zoom = Math.max(0.5, this.camera.zoom - zoomSpeed);
        } else {
            this.camera.zoom = Math.min(3.0, this.camera.zoom + zoomSpeed);
        }
    }
    
    handleKeyDown(e) {
        switch(e.key) {
            case 'Escape':
                this.selectedNode = null;
                this.hideUserPanel();
                break;
            case ' ':
                // Reset camera
                this.camera = { x: 0, y: 0, zoom: 1 };
                break;
        }
    }
    
    showNodeTooltip(node, x, y) {
        // Implementation for node tooltip
        const tooltip = document.getElementById('node-tooltip');
        if (tooltip) {
            tooltip.innerHTML = `
                <div class="tooltip-content">
                    <strong>${node.username || 'User ' + node.id}</strong><br>
                    Tier: ${node.tier || 'Iron'}<br>
                    Score: ${(node.club_score || 0).toFixed(2)}<br>
                    Rank: #${node.rank || 0}
                </div>
            `;
            tooltip.style.left = x + 10 + 'px';
            tooltip.style.top = y + 10 + 'px';
            tooltip.style.display = 'block';
        }
    }
    
    hideNodeTooltip() {
        const tooltip = document.getElementById('node-tooltip');
        if (tooltip) {
            tooltip.style.display = 'none';
        }
    }
    
    hideUserPanel() {
        const panel = document.getElementById('user-panel');
        if (panel) {
            panel.style.display = 'none';
        }
    }
}

// Export for global use
window.ClubGraphVisualization = ClubGraphVisualization;
