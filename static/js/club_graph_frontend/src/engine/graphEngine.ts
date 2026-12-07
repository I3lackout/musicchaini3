/**
 * WebGL Graph Engine - Rendering Truth
 * High-performance abstraction layer for prestige field visualization
 */

import type { Node, Edge, RenderNode, RenderEdge, NodeShaderUniforms, EdgeShaderUniforms } from '../types/graph'

export class GraphEngine {
  private gl: WebGLRenderingContext
  private program: WebGLProgram
  private nodeBuffer: WebGLBuffer
  private edgeBuffer: WebGLBuffer
  private flowBuffer: WebGLBuffer
  
  // Shader uniform locations
  private nodeUniforms: {
    projectionMatrix: WebGLUniformLocation
    modelViewMatrix: WebGLUniformLocation
    score: WebGLUniformLocation
    centrality: WebGLUniformLocation
    velocity: WebGLUniformLocation
    baseColor: WebGLUniformLocation
    time: WebGLUniformLocation
  }
  
  private edgeUniforms: {
    projectionMatrix: WebGLUniformLocation
    modelViewMatrix: WebGLUniformLocation
    time: WebGLUniformLocation
    strength: WebGLUniformLocation
    color: WebGLUniformLocation
    flowDirection: WebGLUniformLocation
  }
  
  // Camera state
  private camera = {
    x: 0, y: 0, zoom: 1
  }
  
  constructor(private container: HTMLElement) {
    this.gl = this.createWebGLContext()
    if (!this.gl) {
      throw new Error('WebGL not supported')
    }
    
    this.setupShaders()
    this.setupBuffers()
    this.setupViewport()
  }
  
  private createWebGLContext(): WebGLRenderingContext {
    const canvas = document.createElement('canvas')
    canvas.width = this.container.clientWidth
    canvas.height = this.container.clientHeight
    this.container.appendChild(canvas)
    
    const gl = canvas.getContext('webgl2', {
      alpha: true,
      antialias: true,
      premultipliedAlpha: false
    })
    
    if (!gl) {
      throw new Error('WebGL2 not supported')
    }
    
    return gl
  }
  
  private setupShaders(): void {
    const vertexShaderSource = `
      attribute vec2 a_position;
      uniform mat4 u_projectionMatrix;
      uniform mat4 u_modelViewMatrix;
      
      void main() {
        gl_Position = u_projectionMatrix * u_modelViewMatrix * vec4(a_position, 0.0, 1.0);
      }
    `
    
    // Node fragment shader - prestige field visualization
    const nodeFragmentSource = `
      precision highp float;
      
      uniform float u_score;        // normalized [0,1]
      uniform float u_centrality;   // normalized
      uniform float u_velocity;     // score delta
      uniform vec3 u_baseColor;
      uniform float u_time;
      
      varying vec2 vUv;
      
      void main() {
        float dist = length(gl_PointCoord - vec2(0.5));
        
        // Core glow falloff
        float glow = exp(-8.0 * dist);
        
        // Prestige amplification
        float prestige = pow(u_score, 1.5);
        
        // Centrality influence
        float network = u_centrality * 0.8;
        
        // Momentum (key for "alive" feeling)
        float pulse = sin(u_velocity * 10.0) * 0.2 + 1.0;
        
        float intensity = glow * prestige * network * pulse;
        
        vec3 color = u_baseColor * intensity;
        
        gl_FragColor = vec4(color, intensity);
      }
    `
    
    // Edge fragment shader - influence flow
    const edgeFragmentSource = `
      precision mediump float;
      
      uniform float u_time;
      uniform float u_strength;
      uniform vec3 u_color;
      uniform float u_flowDirection;
      
      varying vec2 vUv;
      
      void main() {
        float flow = fract(vUv.x - u_time * 0.5);
        
        float trail = smoothstep(0.0, 0.2, flow) * 
                      smoothstep(1.0, 0.8, flow);
        
        float intensity = trail * u_strength;
        
        gl_FragColor = vec4(u_color, intensity);
      }
    `
    
    // Compile shaders
    const vertexShader = this.compileShader(vertexShaderSource, this.gl.VERTEX_SHADER)
    const nodeFragmentShader = this.compileShader(nodeFragmentSource, this.gl.FRAGMENT_SHADER)
    const edgeFragmentShader = this.compileShader(edgeFragmentSource, this.gl.FRAGMENT_SHADER)
    
    // Create program
    this.program = this.gl.createProgram()!
    this.gl.attachShader(this.program, vertexShader)
    this.gl.attachShader(this.program, nodeFragmentShader)
    this.gl.linkProgram(this.program)
    
    if (!this.gl.getProgramParameter(this.program, this.gl.LINK_STATUS)) {
      throw new Error('Failed to link shader program')
    }
    
    // Get uniform locations
    this.nodeUniforms = {
      projectionMatrix: this.gl.getUniformLocation(this.program, 'u_projectionMatrix')!,
      modelViewMatrix: this.gl.getUniformLocation(this.program, 'u_modelViewMatrix')!,
      score: this.gl.getUniformLocation(this.program, 'u_score')!,
      centrality: this.gl.getUniformLocation(this.program, 'u_centrality')!,
      velocity: this.gl.getUniformLocation(this.program, 'u_velocity')!,
      baseColor: this.gl.getUniformLocation(this.program, 'u_baseColor')!,
      time: this.gl.getUniformLocation(this.program, 'u_time')!
    }
    
    this.edgeUniforms = {
      projectionMatrix: this.nodeUniforms.projectionMatrix,
      modelViewMatrix: this.nodeUniforms.modelViewMatrix,
      time: this.gl.getUniformLocation(this.program, 'u_time')!,
      strength: this.gl.getUniformLocation(this.program, 'u_strength')!,
      color: this.gl.getUniformLocation(this.program, 'u_color')!,
      flowDirection: this.gl.getUniformLocation(this.program, 'u_flowDirection')!
    }
  }
  
  private compileShader(source: string, type: number): WebGLShader {
    const shader = this.gl.createShader(type)!
    this.gl.shaderSource(shader, source)
    this.gl.compileShader(shader)
    
    if (!this.gl.getShaderParameter(shader, this.gl.COMPILE_STATUS)) {
      const info = this.gl.getShaderInfoLog(shader)
      throw new Error(`Shader compilation error: ${info}`)
    }
    
    return shader
  }
  
  private setupBuffers(): void {
    this.nodeBuffer = this.gl.createBuffer()!
    this.edgeBuffer = this.gl.createBuffer()!
    this.flowBuffer = this.gl.createBuffer()!
  }
  
  private setupViewport(): void {
    this.gl.viewport(0, 0, this.gl.canvas.width, this.gl.canvas.height)
    this.gl.enable(this.gl.BLEND)
    this.gl.blendFunc(this.gl.SRC_ALPHA, this.gl.ONE_MINUS_SRC_ALPHA)
  }
  
  // Public API
  updateNode(node: Node): void {
    // Compute render properties
    const renderNode: RenderNode = {
      ...node,
      size: Math.log(node.score + 1) * 3,  // Size from score
      glow: Math.min(1.0, Math.abs(node.velocity) * 0.1),  // Glow from velocity
      color: this.getTierColor(node.tier)
    }
    
    // Update node buffer data
    this.updateNodeBuffer(renderNode)
  }
  
  updateEdge(edge: Edge): void {
    // Compute render properties
    const renderEdge: RenderEdge = {
      ...edge,
      thickness: Math.log(edge.weight + 1) * 2,  // Thickness from weight
      opacity: edge.recency || 0.8,  // Opacity from recency
      flow_speed: edge.weight * 0.1  // Flow speed from weight
    }
    
    // Update edge buffer data
    this.updateEdgeBuffer(renderEdge)
  }
  
  updateCamera(camera: typeof this.camera): void {
    this.camera = { ...camera }
  }
  
  render(time: number): void {
    // Clear canvas
    this.gl.clearColor(0.04, 0.04, 0.07, 1.0)  // Dark background
    this.gl.clear(this.gl.COLOR_BUFFER_BIT)
    
    // Use shader program
    this.gl.useProgram(this.program)
    
    // Set camera matrices
    this.setCameraMatrices()
    
    // Set time uniform for animations
    this.gl.uniform1f(this.nodeUniforms.time, time)
    this.gl.uniform1f(this.edgeUniforms.time, time)
    
    // Render nodes
    this.renderNodes(time)
    
    // Render edges
    this.renderEdges(time)
  }
  
  private setCameraMatrices(): void {
    const projectionMatrix = this.createProjectionMatrix()
    const modelViewMatrix = this.createModelViewMatrix()
    
    this.gl.uniformMatrix4fv(this.nodeUniforms.projectionMatrix, false, projectionMatrix)
    this.gl.uniformMatrix4fv(this.nodeUniforms.modelViewMatrix, false, modelViewMatrix)
  }
  
  private createProjectionMatrix(): Float32Array {
    const aspect = this.gl.canvas.width / this.gl.canvas.height
    const fov = Math.PI / 4  // 45 degrees
    const near = 0.1
    const far = 1000
    
    const f = Math.tan(Math.PI * 0.5 - 0.5 * fov)
    const rangeInv = 1.0 / (near - far)
    
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (near + far) * rangeInv, -1,
      0, 0, near * far * rangeInv * 2, 0
    ])
  }
  
  private createModelViewMatrix(): Float32Array {
    const matrix = new Float32Array(16)
    
    // Identity matrix
    matrix[0] = 1 / this.camera.zoom
    matrix[5] = 1 / this.camera.zoom
    matrix[10] = 1
    matrix[12] = -this.camera.x
    matrix[13] = -this.camera.y
    matrix[15] = 1
    
    return matrix
  }
  
  private renderNodes(time: number): void {
    // This would render nodes with the shader
    // Implementation depends on specific rendering approach
    // For now, placeholder for node rendering
  }
  
  private renderEdges(time: number): void {
    // This would render edges with flow animation
    // Implementation depends on specific rendering approach
    // For now, placeholder for edge rendering
  }
  
  private updateNodeBuffer(node: RenderNode): void {
    // Update WebGL buffer with node data
    // Implementation depends on specific vertex format
  }
  
  private updateEdgeBuffer(edge: RenderEdge): void {
    // Update WebGL buffer with edge data
    // Implementation depends on specific vertex format
  }
  
  private getTierColor(tier: string): [number, number, number] {
    const colors: Record<string, [number, number, number]> = {
      Iron: [0.5, 0.5, 0.5],
      Bronze: [0.8, 0.5, 0.2],
      Silver: [0.75, 0.75, 0.75],
      Gold: [1.0, 0.84, 0.0],
      Platinum: [0.0, 0.81, 0.82],
      Emerald: [0.31, 0.78, 0.47],
      Diamond: [0.73, 0.95, 1.0],
      Saphir: [0.25, 0.41, 0.88],
      Pearl: [1.0, 0.98, 0.94]
    }
    
    return colors[tier] || colors.Iron
  }
  
  // Cleanup
  dispose(): void {
    this.gl.deleteProgram(this.program)
    this.gl.deleteBuffer(this.nodeBuffer)
    this.gl.deleteBuffer(this.edgeBuffer)
    this.gl.deleteBuffer(this.flowBuffer)
    this.container.removeChild(this.gl.canvas)
  }
}
