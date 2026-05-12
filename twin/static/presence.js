// Presence Renderer System
let currentRenderer = null;
let canvas = null;
let ctx = null;
let animationId = null;
let activityLevel = 0.5;

// Color palettes based on color_temperature param and prefers-color-scheme
function getPalette(colorTemp) {
    const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const warm = isDark ? ['#ff9f43', '#ee5a24', '#f8b500'] : ['#e67e22', '#d35400', '#f39c12'];
    const cool = isDark ? ['#6b8cff', '#4a6fd4', '#00d2d3'] : ['#3498db', '#2980b9', '#1abc9c'];
    const neutral = isDark ? ['#a29bfe', '#6c5ce7', '#fd79a8'] : ['#9b59b6', '#8e44ad', '#e84393'];

    if (colorTemp < 0.4) return cool;
    if (colorTemp > 0.6) return warm;
    return neutral;
}

function initPresence(identity) {
    canvas = document.getElementById('presence-canvas');
    if (!canvas) return;
    ctx = canvas.getContext('2d');

    const form = identity.visual_form || 'breathing_glyph';
    const params = identity.visual_params || {speed: 0.5, density: 0.5, color_temperature: 0.5, complexity: 0.5};

    document.getElementById('presence-form-name').textContent = form.replace(/_/g, ' ');

    if (currentRenderer) currentRenderer.destroy();

    const RendererClass = RENDERERS[form] || BreathingGlyph;
    currentRenderer = new RendererClass(canvas, params);

    function animate() {
        if (currentRenderer) {
            currentRenderer.render(ctx);
            currentRenderer.updateActivity(activityLevel);
        }
        animationId = requestAnimationFrame(animate);
    }
    animate();

    // Load concepts
    loadConcepts();
    // Start WS for activity updates
    connectPresenceWS();
}

function loadConcepts() {
    fetch('/api/concepts?limit=15')
        .then(r => r.json())
        .then(data => {
            const container = document.getElementById('concepts-list');
            container.innerHTML = '';
            (data.concepts || []).forEach(c => {
                const tag = document.createElement('span');
                tag.className = 'concept-tag';
                tag.textContent = c.label;
                container.appendChild(tag);
            });
        });
}

function connectPresenceWS() {
    const ws = new WebSocket(`ws://${window.location.host}/ws`);
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.type === 'activity') {
            activityLevel = data.level || 0.5;
        }
    };
}

// ─── Renderers ───

class BreathingGlyph {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        const cx = w / 2;
        const cy = h / 2;

        ctx.clearRect(0, 0, w, h);

        const baseRadius = 60 + this.density * 40;
        const breath = Math.sin(this.time * (0.5 + this.speed * 1.5)) * 10;
        const pulse = this.activity > 0.7 ? Math.sin(this.time * 3) * 5 : 0;
        const r1 = baseRadius + breath + pulse;
        const r2 = r1 * (0.4 + this.complexity * 0.3);

        ctx.save();
        ctx.translate(cx, cy);

        // Outer circle
        ctx.beginPath();
        ctx.arc(0, 0, r1, 0, Math.PI * 2);
        ctx.strokeStyle = this.palette[0];
        ctx.lineWidth = 2;
        ctx.globalAlpha = 0.6 + Math.sin(this.time) * 0.2;
        ctx.stroke();

        // Inner circle
        ctx.beginPath();
        ctx.arc(0, 0, r2, 0, Math.PI * 2);
        ctx.fillStyle = this.palette[1];
        ctx.globalAlpha = 0.15 + Math.sin(this.time * 1.3) * 0.05;
        ctx.fill();

        // Center dot
        ctx.beginPath();
        ctx.arc(0, 0, 4 + this.activity * 3, 0, Math.PI * 2);
        ctx.fillStyle = this.palette[0];
        ctx.globalAlpha = 0.9;
        ctx.fill();

        ctx.restore();

        this.time += 0.016 * (0.5 + this.speed);
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class ParticleField {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
        this.particles = [];
        const count = Math.floor(20 + this.density * 60);
        for (let i = 0; i < count; i++) {
            this.particles.push({
                x: Math.random() * canvas.width,
                y: Math.random() * canvas.height,
                vx: (Math.random() - 0.5) * 2,
                vy: (Math.random() - 0.5) * 2,
                size: 2 + Math.random() * 3,
            });
        }
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const speedMult = 0.5 + this.speed * 2 + this.activity;

        // Update positions
        this.particles.forEach(p => {
            p.x += p.vx * speedMult;
            p.y += p.vy * speedMult;
            if (p.x < 0) p.x = w;
            if (p.x > w) p.x = 0;
            if (p.y < 0) p.y = h;
            if (p.y > h) p.y = 0;
        });

        // Draw connections
        const connectDist = 80 + this.density * 60;
        ctx.strokeStyle = this.palette[0];
        ctx.lineWidth = 0.5;
        for (let i = 0; i < this.particles.length; i++) {
            for (let j = i + 1; j < this.particles.length; j++) {
                const dx = this.particles[i].x - this.particles[j].x;
                const dy = this.particles[i].y - this.particles[j].y;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist < connectDist) {
                    ctx.globalAlpha = (1 - dist / connectDist) * 0.3;
                    ctx.beginPath();
                    ctx.moveTo(this.particles[i].x, this.particles[i].y);
                    ctx.lineTo(this.particles[j].x, this.particles[j].y);
                    ctx.stroke();
                }
            }
        }

        // Draw particles
        this.particles.forEach((p, i) => {
            ctx.beginPath();
            ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
            ctx.fillStyle = this.palette[i % this.palette.length];
            ctx.globalAlpha = 0.7;
            ctx.fill();
        });

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class FlowField {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const layers = Math.floor(3 + this.complexity * 5);
        const speedMult = 0.3 + this.speed * 1.5;

        for (let l = 0; l < layers; l++) {
            ctx.beginPath();
            ctx.strokeStyle = this.palette[l % this.palette.length];
            ctx.lineWidth = 1.5;
            ctx.globalAlpha = 0.3 - l * 0.04;

            const yOffset = h / 2 + (l - layers / 2) * 25;
            const freq = 0.01 + l * 0.005;
            const amp = 30 + this.density * 40;

            for (let x = 0; x < w; x += 3) {
                const y = yOffset + Math.sin(x * freq + this.time * speedMult * (1 + l * 0.2)) * amp
                    + Math.sin(x * freq * 2 + this.time * speedMult * 0.7) * amp * 0.3;
                if (x === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.stroke();
        }

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class TopologyGraph {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
        this.nodes = [];
        const count = Math.floor(8 + this.density * 20);
        const cx = canvas.width / 2;
        const cy = canvas.height / 2;
        for (let i = 0; i < count; i++) {
            const angle = (i / count) * Math.PI * 2;
            const dist = 50 + Math.random() * 80;
            this.nodes.push({
                x: cx + Math.cos(angle) * dist,
                y: cy + Math.sin(angle) * dist,
                baseX: cx + Math.cos(angle) * dist,
                baseY: cy + Math.sin(angle) * dist,
                size: 4 + Math.random() * 4,
                phase: Math.random() * Math.PI * 2,
            });
        }
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const breathe = Math.sin(this.time * (0.5 + this.speed)) * 5;

        // Draw edges
        ctx.strokeStyle = this.palette[0];
        ctx.lineWidth = 0.8;
        ctx.globalAlpha = 0.25;
        for (let i = 0; i < this.nodes.length; i++) {
            for (let j = i + 1; j < this.nodes.length; j++) {
                if ((i + j) % 3 === 0 || (this.complexity > 0.6 && (i + j) % 2 === 0)) {
                    ctx.beginPath();
                    ctx.moveTo(this.nodes[i].x, this.nodes[i].y);
                    ctx.lineTo(this.nodes[j].x, this.nodes[j].y);
                    ctx.stroke();
                }
            }
        }

        // Draw nodes
        this.nodes.forEach((node, i) => {
            node.x = node.baseX + Math.sin(this.time * 0.5 + node.phase) * breathe;
            node.y = node.baseY + Math.cos(this.time * 0.5 + node.phase) * breathe;

            ctx.beginPath();
            ctx.arc(node.x, node.y, node.size + this.activity * 2, 0, Math.PI * 2);
            ctx.fillStyle = this.palette[i % this.palette.length];
            ctx.globalAlpha = 0.8;
            ctx.fill();
        });

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class TypographicOrbit {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
        this.chars = ['Ω', '∞', 'Σ', '∂', '∫', '∏', '∑', '∇', '∀', '∃'];
        this.orbiters = [];
        const count = Math.floor(5 + this.density * 15);
        for (let i = 0; i < count; i++) {
            this.orbiters.push({
                radius: 40 + i * 12,
                speed: (0.2 + Math.random() * 0.5) * (i % 2 === 0 ? 1 : -1),
                angle: Math.random() * Math.PI * 2,
                char: this.chars[i % this.chars.length],
                size: 12 + Math.random() * 8,
            });
        }
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        const cx = w / 2;
        const cy = h / 2;
        ctx.clearRect(0, 0, w, h);

        const speedMult = 0.5 + this.speed * 1.5;

        this.orbiters.forEach((orb, i) => {
            orb.angle += orb.speed * 0.01 * speedMult;
            const x = cx + Math.cos(orb.angle) * orb.radius;
            const y = cy + Math.sin(orb.angle) * orb.radius * 0.6;

            ctx.save();
            ctx.translate(x, y);
            ctx.rotate(orb.angle * 0.5);
            ctx.font = `${orb.size + this.activity * 3}px serif`;
            ctx.fillStyle = this.palette[i % this.palette.length];
            ctx.globalAlpha = 0.7;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(orb.char, 0, 0);
            ctx.restore();
        });

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class WeatherField {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const spacing = 15 + (1 - this.density) * 15;
        const speedMult = 0.2 + this.speed * 0.8;

        for (let x = 10; x < w; x += spacing) {
            for (let y = 10; y < h; y += spacing) {
                const noise = Math.sin(x * 0.02 + this.time * speedMult) * Math.cos(y * 0.02 + this.time * speedMult * 0.7);
                const alpha = (noise + 1) / 2 * 0.5 + this.activity * 0.2;
                const size = 1.5 + this.complexity * 2;

                ctx.beginPath();
                ctx.arc(x, y, size, 0, Math.PI * 2);
                ctx.fillStyle = this.palette[0];
                ctx.globalAlpha = alpha;
                ctx.fill();
            }
        }

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class CellularGrowth {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
        this.cells = [];
        const count = Math.floor(5 + this.density * 15);
        for (let i = 0; i < count; i++) {
            this.cells.push({
                x: Math.random() * canvas.width,
                y: Math.random() * canvas.height,
                radius: 5 + Math.random() * 15,
                growth: 0.1 + Math.random() * 0.3,
                maxRadius: 20 + Math.random() * 40,
                phase: Math.random() * Math.PI * 2,
            });
        }
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const speedMult = 0.3 + this.speed * 1.2;

        this.cells.forEach((cell, i) => {
            cell.radius += cell.growth * speedMult;
            if (cell.radius > cell.maxRadius) {
                cell.radius = 5;
                cell.x = Math.random() * w;
                cell.y = Math.random() * h;
            }

            ctx.beginPath();
            ctx.arc(cell.x, cell.y, cell.radius, 0, Math.PI * 2);
            ctx.strokeStyle = this.palette[i % this.palette.length];
            ctx.lineWidth = 1.5;
            ctx.globalAlpha = 0.4 - (cell.radius / cell.maxRadius) * 0.2;
            ctx.stroke();

            // Inner glow
            ctx.beginPath();
            ctx.arc(cell.x, cell.y, cell.radius * 0.5, 0, Math.PI * 2);
            ctx.fillStyle = this.palette[i % this.palette.length];
            ctx.globalAlpha = 0.1;
            ctx.fill();
        });

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

class Oscilloscope {
    constructor(canvas, params) {
        this.canvas = canvas;
        this.speed = params.speed || 0.5;
        this.density = params.density || 0.5;
        this.colorTemp = params.color_temperature || 0.5;
        this.complexity = params.complexity || 0.5;
        this.time = 0;
        this.activity = 0.5;
        this.palette = getPalette(this.colorTemp);
    }

    render(ctx) {
        const w = this.canvas.width;
        const h = this.canvas.height;
        ctx.clearRect(0, 0, w, h);

        const speedMult = 0.5 + this.speed * 2;
        const lines = Math.floor(2 + this.complexity * 4);

        for (let l = 0; l < lines; l++) {
            ctx.beginPath();
            ctx.strokeStyle = this.palette[l % this.palette.length];
            ctx.lineWidth = 1.5;
            ctx.globalAlpha = 0.6 - l * 0.1;

            const yOffset = h / 2 + (l - lines / 2) * 30;
            const freq = 0.02 + l * 0.01;
            const amp = 20 + this.density * 40 + this.activity * 10;

            for (let x = 0; x < w; x += 2) {
                const y = yOffset + Math.sin(x * freq + this.time * speedMult * (1 + l * 0.3)) * amp
                    + Math.sin(x * freq * 2.5 + this.time * speedMult * 0.5) * amp * 0.3;
                if (x === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.stroke();
        }

        // Grid lines
        ctx.strokeStyle = this.palette[0];
        ctx.lineWidth = 0.3;
        ctx.globalAlpha = 0.15;
        for (let x = 0; x < w; x += 30) {
            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, h);
            ctx.stroke();
        }
        for (let y = 0; y < h; y += 30) {
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(w, y);
            ctx.stroke();
        }

        this.time += 0.016;
    }

    updateActivity(level) {
        this.activity = level;
    }

    destroy() {}
}

const RENDERERS = {
    breathing_glyph: BreathingGlyph,
    particle_field: ParticleField,
    flow_field: FlowField,
    topology_graph: TopologyGraph,
    typographic_orbit: TypographicOrbit,
    weather_field: WeatherField,
    cellular_growth: CellularGrowth,
    oscilloscope: Oscilloscope,
};

// Export for use in setup.js
window.initPresence = initPresence;
