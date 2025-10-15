// static/js/editor.js

// 初始化编辑器
document.addEventListener('DOMContentLoaded', function() {
    initializeEditor();
    renderLayersList();
    renderCanvas();
    setupEventListeners();
});

// 初始化编辑器
function initializeEditor() {
    console.log('初始化模板编辑器:', currentTemplateId, currentTemplate);
    
    // 设置画布尺寸
    const canvas = document.getElementById('previewCanvas');
    canvas.width = currentTemplate.width;
    canvas.height = currentTemplate.height;
    
    // 初始渲染
    renderCanvas();
    
    // 如果没有图层，添加默认图层
    if (currentTemplate.layers.length === 0) {
        addDefaultLayers();
    }
}

// 设置事件监听器
function setupEventListeners() {
    const canvas = document.getElementById('previewCanvas');
    
    // 画布点击事件（选择图层）
    canvas.addEventListener('click', function(event) {
        const rect = canvas.getBoundingClientRect();
        const x = (event.clientX - rect.left) / canvasZoom;
        const y = (event.clientY - rect.top) / canvasZoom;
        
        selectLayerAtPosition(x, y);
    });
    
    // 自动保存
    setInterval(saveTemplate, 30000); // 每30秒自动保存
    
    // 键盘快捷键
    document.addEventListener('keydown', function(event) {
        if (event.ctrlKey || event.metaKey) {
            switch(event.key) {
                case 's':
                    event.preventDefault();
                    saveTemplate();
                    break;
                case 'z':
                    event.preventDefault();
                    // 撤销功能可以在这里实现
                    break;
            }
        }
        
        // 删除键
        if (event.key === 'Delete' && selectedLayerId) {
            deleteLayer(selectedLayerId);
        }
    });
}

// 添加默认图层
function addDefaultLayers() {
    const scoreLayer = {
        id: generateId(),
        type: 'text',
        name: '比分显示',
        content: '{team_a} {score_a} - {score_b} {team_b}',
        position: { x: currentTemplate.width / 2, y: 100 },
        style: {
            fontSize: 72,
            color: '#ffffff',
            fontFamily: 'Arial',
            backgroundColor: '#00000080',
            padding: 20,
            borderRadius: 10,
            textAlign: 'center'
        },
        visible: true
    };
    
    const periodLayer = {
        id: generateId(),
        type: 'text',
        name: '节次时间',
        content: '{period} {time}',
        position: { x: currentTemplate.width / 2, y: 200 },
        style: {
            fontSize: 36,
            color: '#ffffff',
            fontFamily: 'Arial',
            backgroundColor: '#00000080',
            padding: 10,
            borderRadius: 5,
            textAlign: 'center'
        },
        visible: true
    };
    
    currentTemplate.layers.push(scoreLayer, periodLayer);
    renderLayersList();
    renderCanvas();
    selectLayer(scoreLayer.id);
}

// 生成唯一ID
function generateId() {
    return 'layer_' + Math.random().toString(36).substr(2, 9);
}

// 渲染图层列表
function renderLayersList() {
    const container = document.getElementById('layersList');
    
    if (currentTemplate.layers.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div>🎨</div>
                <p>暂无图层</p>
                <p style="font-size: 12px; margin-top: 5px;">点击上方按钮添加图层</p>
            </div>
        `;
        return;
    }
    
    let html = '';
    currentTemplate.layers.forEach(layer => {
        const isActive = layer.id === selectedLayerId;
        html += `
            <div class="layer-item ${isActive ? 'active' : ''}" data-layer-id="${layer.id}">
                <div class="layer-handle">☰</div>
                <div class="layer-content">
                    <div class="layer-name">${layer.name || '未命名图层'}</div>
                    <div class="layer-type">${layer.type === 'text' ? '文字' : '图片'}</div>
                </div>
                <div class="layer-actions">
                    <button class="layer-btn visibility ${layer.visible ? '' : 'hidden'}" 
                            onclick="toggleLayerVisibility('${layer.id}')">
                        ${layer.visible ? '👁️' : '👁️‍🗨️'}
                    </button>
                    <button class="layer-btn delete" onclick="deleteLayer('${layer.id}')">🗑️</button>
                </div>
            </div>
        `;
    });
    
    container.innerHTML = html;
    
    // 添加图层点击事件
    container.querySelectorAll('.layer-item').forEach(item => {
        item.addEventListener('click', function() {
            const layerId = this.getAttribute('data-layer-id');
            selectLayer(layerId);
        });
    });
}

// 渲染画布
function renderCanvas() {
    const canvas = document.getElementById('previewCanvas');
    const ctx = canvas.getContext('2d');
    
    // 清空画布
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    // 绘制背景（透明棋盘格）
    drawCheckerboardBackground(ctx, canvas.width, canvas.height);
    
    // 绘制所有可见图层
    currentTemplate.layers.forEach(layer => {
        if (layer.visible) {
            drawLayer(ctx, layer);
        }
    });
    
    // 绘制选中图层的边框
    if (selectedLayerId) {
        const layer = getLayerById(selectedLayerId);
        if (layer && layer.visible) {
            drawSelectionBorder(ctx, layer);
        }
    }
}

// 绘制棋盘格背景
function drawCheckerboardBackground(ctx, width, height) {
    const size = 20;
    for (let y = 0; y < height; y += size) {
        for (let x = 0; x < width; x += size) {
            const isDark = ((x + y) / size) % 2 === 0;
            ctx.fillStyle = isDark ? '#f0f0f0' : '#ffffff';
            ctx.fillRect(x, y, size, size);
        }
    }
}

// 绘制图层
function drawLayer(ctx, layer) {
    if (layer.type === 'text') {
        drawTextLayer(ctx, layer);
    } else if (layer.type === 'image') {
        drawImageLayer(ctx, layer);
    }
}

// 绘制文字图层
function drawTextLayer(ctx, layer) {
    const style = layer.style || {};
    const position = layer.position || { x: 0, y: 0 };
    
    ctx.save();
    
    // 设置文字样式
    ctx.font = `${style.fontSize || 36}px ${style.fontFamily || 'Arial'}`;
    ctx.fillStyle = style.color || '#000000';
    ctx.textAlign = style.textAlign || 'left';
    ctx.textBaseline = 'middle';
    
    // 处理模板变量（显示示例文本）
    let content = layer.content || '';
    const sampleData = {
        team_a: '主队',
        team_b: '客队',
        score_a: '0',
        score_b: '0',
        period: '第一节',
        time: '12:00'
    };
    
    for (const [key, value] of Object.entries(sampleData)) {
        content = content.replace(new RegExp(`{${key}}`, 'g'), value);
    }
    
    // 测量文字尺寸
    const metrics = ctx.measureText(content);
    const textWidth = metrics.width;
    const textHeight = (style.fontSize || 36) * 1.2;
    
    // 绘制背景（如果有）
    if (style.backgroundColor && style.backgroundColor !== 'transparent') {
        const padding = style.padding || 0;
        const borderRadius = style.borderRadius || 0;
        
        ctx.fillStyle = style.backgroundColor;
        
        // 绘制圆角矩形背景
        ctx.beginPath();
        roundRect(ctx, 
            position.x - textWidth/2 - padding, 
            position.y - textHeight/2 - padding,
            textWidth + padding * 2,
            textHeight + padding * 2,
            borderRadius
        );
        ctx.fill();
    }
    
    // 绘制文字
    ctx.fillStyle = style.color || '#000000';
    ctx.fillText(content, position.x, position.y);
    
    ctx.restore();
}

// 绘制图片图层（占位符）
function drawImageLayer(ctx, layer) {
    const position = layer.position || { x: 0, y: 0 };
    const size = layer.size || { width: 100, height: 100 };
    
    ctx.save();
    
    // 绘制图片占位符
    ctx.strokeStyle = '#3498db';
    ctx.lineWidth = 2;
    ctx.setLineDash([5, 5]);
    ctx.strokeRect(position.x - size.width/2, position.y - size.height/2, size.width, size.height);
    
    // 绘制图片图标
    ctx.fillStyle = '#3498db';
    ctx.font = '24px Arial';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('🖼️', position.x, position.y);
    
    // 绘制图层名称
    ctx.font = '12px Arial';
    ctx.fillStyle = '#2c3e50';
    ctx.fillText(layer.name || '图片', position.x, position.y + 30);
    
    ctx.restore();
}

// 绘制选中边框
function drawSelectionBorder(ctx, layer) {
    let x, y, width, height;
    
    if (layer.type === 'text') {
        const style = layer.style || {};
        const position = layer.position || { x: 0, y: 0 };
        
        ctx.save();
        ctx.font = `${style.fontSize || 36}px ${style.fontFamily || 'Arial'}`;
        ctx.textAlign = style.textAlign || 'left';
        
        let content = layer.content || '';
        const sampleData = {
            team_a: '主队', team_b: '客队', score_a: '0', score_b: '0',
            period: '第一节', time: '12:00'
        };
        
        for (const [key, value] of Object.entries(sampleData)) {
            content = content.replace(new RegExp(`{${key}}`, 'g'), value);
        }
        
        const metrics = ctx.measureText(content);
        const textWidth = metrics.width;
        const textHeight = (style.fontSize || 36) * 1.2;
        const padding = style.padding || 0;
        
        x = position.x - textWidth/2 - padding;
        y = position.y - textHeight/2 - padding;
        width = textWidth + padding * 2;
        height = textHeight + padding * 2;
        ctx.restore();
    } else if (layer.type === 'image') {
        const position = layer.position || { x: 0, y: 0 };
        const size = layer.size || { width: 100, height: 100 };
        
        x = position.x - size.width/2;
        y = position.y - size.height/2;
        width = size.width;
        height = size.height;
    }
    
    // 绘制选中边框
    ctx.save();
    ctx.strokeStyle = '#3498db';
    ctx.lineWidth = 2;
    ctx.setLineDash([4, 4]);
    ctx.strokeRect(x, y, width, height);
    
    // 绘制控制点
    const handleSize = 6;
    ctx.fillStyle = '#3498db';
    ctx.setLineDash([]);
    
    // 四个角的控制点
    ctx.fillRect(x - handleSize/2, y - handleSize/2, handleSize, handleSize);
    ctx.fillRect(x + width - handleSize/2, y - handleSize/2, handleSize, handleSize);
    ctx.fillRect(x - handleSize/2, y + height - handleSize/2, handleSize, handleSize);
    ctx.fillRect(x + width - handleSize/2, y + height - handleSize/2, handleSize, handleSize);
    
    ctx.restore();
}

// 圆角矩形辅助函数
function roundRect(ctx, x, y, width, height, radius) {
    if (radius > width/2) radius = width/2;
    if (radius > height/2) radius = height/2;
    
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.lineTo(x + width - radius, y);
    ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
    ctx.lineTo(x + width, y + height - radius);
    ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
    ctx.lineTo(x + radius, y + height);
    ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.closePath();
}

// 添加文字图层
function addTextLayer() {
    const newLayer = {
        id: generateId(),
        type: 'text',
        name: `文字图层 ${currentTemplate.layers.filter(l => l.type === 'text').length + 1}`,
        content: '请输入文字内容',
        position: { 
            x: Math.floor(currentTemplate.width / 2),
            y: Math.floor(currentTemplate.height / 2)
        },
        style: {
            fontSize: 36,
            color: '#ffffff',
            fontFamily: 'Arial',
            backgroundColor: '#00000080',
            padding: 10,
            borderRadius: 5,
            textAlign: 'center'
        },
        visible: true
    };
    
    currentTemplate.layers.push(newLayer);
    renderLayersList();
    renderCanvas();
    selectLayer(newLayer.id);
    showSaveIndicator();
}

// 添加图片图层
function addImageLayer() {
    const newLayer = {
        id: generateId(),
        type: 'image',
        name: `图片图层 ${currentTemplate.layers.filter(l => l.type === 'image').length + 1}`,
        position: { 
            x: Math.floor(currentTemplate.width / 2),
            y: Math.floor(currentTemplate.height / 2)
        },
        size: { width: 200, height: 150 },
        visible: true
    };
    
    currentTemplate.layers.push(newLayer);
    renderLayersList();
    renderCanvas();
    selectLayer(newLayer.id);
    showSaveIndicator();
}

// 选择图层
function selectLayer(layerId) {
    selectedLayerId = layerId;
    renderLayersList();
    renderCanvas();
    renderPropertiesPanel();
}

// 通过位置选择图层
function selectLayerAtPosition(x, y) {
    // 从后向前检查（上面的图层优先）
    for (let i = currentTemplate.layers.length - 1; i >= 0; i--) {
        const layer = currentTemplate.layers[i];
        if (!layer.visible) continue;
        
        if (isPositionInLayer(x, y, layer)) {
            selectLayer(layer.id);
            return;
        }
    }
    
    // 如果没有点击到任何图层，取消选择
    selectedLayerId = null;
    renderLayersList();
    renderCanvas();
    renderPropertiesPanel();
}

// 检查位置是否在图层内
function isPositionInLayer(x, y, layer) {
    if (layer.type === 'text') {
        // 文字图层的点击检测需要更复杂的逻辑
        // 这里简化为点击文字中心区域
        const position = layer.position || { x: 0, y: 0 };
        const distance = Math.sqrt(Math.pow(x - position.x, 2) + Math.pow(y - position.y, 2));
        return distance < 50; // 假设点击半径为50像素
    } else if (layer.type === 'image') {
        const position = layer.position || { x: 0, y: 0 };
        const size = layer.size || { width: 100, height: 100 };
        return x >= position.x - size.width/2 && x <= position.x + size.width/2 &&
               y >= position.y - size.height/2 && y <= position.y + size.height/2;
    }
    return false;
}

// 删除图层
function deleteLayer(layerId) {
    if (!confirm('确定要删除这个图层吗？')) return;
    
    currentTemplate.layers = currentTemplate.layers.filter(layer => layer.id !== layerId);
    
    if (selectedLayerId === layerId) {
        selectedLayerId = null;
    }
    
    renderLayersList();
    renderCanvas();
    renderPropertiesPanel();
    showSaveIndicator();
}

// 切换图层可见性
function toggleLayerVisibility(layerId) {
    const layer = getLayerById(layerId);
    if (layer) {
        layer.visible = !layer.visible;
        renderLayersList();
        renderCanvas();
        showSaveIndicator();
    }
}

// 根据ID获取图层
function getLayerById(layerId) {
    return currentTemplate.layers.find(layer => layer.id === layerId);
}

// 渲染属性面板
function renderPropertiesPanel() {
    const container = document.getElementById('propertiesContent');
    
    if (!selectedLayerId) {
        container.innerHTML = `
            <div class="empty-state">
                <div>⚙️</div>
                <p>未选择图层</p>
                <p style="font-size: 12px; margin-top: 5px;">选择一个图层来编辑属性</p>
            </div>
        `;
        return;
    }
    
    const layer = getLayerById(selectedLayerId);
    if (!layer) return;
    
    let html = '';
    
    if (layer.type === 'text') {
        html = renderTextLayerProperties(layer);
    } else if (layer.type === 'image') {
        html = renderImageLayerProperties(layer);
    }
    
    container.innerHTML = html;
    setupPropertyEventListeners(layer);
}

// 渲染文字图层属性
function renderTextLayerProperties(layer) {
    const style = layer.style || {};
    
    return `
        <div class="property-group">
            <h4>基本属性</h4>
            <div class="property-item">
                <label>图层名称</label>
                <input type="text" id="layerName" value="${layer.name || ''}" placeholder="输入图层名称">
            </div>
            <div class="property-item">
                <label>文字内容</label>
                <textarea id="layerContent" rows="3" placeholder="输入文字内容，可使用 {team_a} {score_a} 等变量">${layer.content || ''}</textarea>
            </div>
            <div class="property-item">
                <label>位置 X</label>
                <input type="number" id="positionX" value="${layer.position.x}">
            </div>
            <div class="property-item">
                <label>位置 Y</label>
                <input type="number" id="positionY" value="${layer.position.y}">
            </div>
        </div>
        
        <div class="property-group">
            <h4>文字样式</h4>
            <div class="property-item">
                <label>字体大小</label>
                <div class="range-input">
                    <input type="range" id="fontSize" min="12" max="200" value="${style.fontSize || 36}">
                    <span class="range-value">${style.fontSize || 36}px</span>
                </div>
            </div>
            <div class="property-item">
                <label>字体</label>
                <select id="fontFamily">
                    ${availableFonts.map(font => 
                        `<option value="${font}" ${font === style.fontFamily ? 'selected' : ''}>${font}</option>`
                    ).join('')}
                </select>
            </div>
            <div class="property-item">
                <label>文字颜色</label>
                <div class="color-input">
                    <input type="color" id="textColor" value="${style.color || '#ffffff'}">
                    <input type="text" id="textColorText" value="${style.color || '#ffffff'}">
                </div>
            </div>
            <div class="property-item">
                <label>文字对齐</label>
                <select id="textAlign">
                    <option value="left" ${style.textAlign === 'left' ? 'selected' : ''}>左对齐</option>
                    <option value="center" ${(!style.textAlign || style.textAlign === 'center') ? 'selected' : ''}>居中</option>
                    <option value="right" ${style.textAlign === 'right' ? 'selected' : ''}>右对齐</option>
                </select>
            </div>
        </div>
        
        <div class="property-group">
            <h4>背景样式</h4>
            <div class="property-item">
                <label>背景颜色</label>
                <div class="color-input">
                    <input type="color" id="backgroundColor" value="${style.backgroundColor || '#000000'}">
                    <input type="text" id="backgroundColorText" value="${style.backgroundColor || '#000000'}">
                </div>
            </div>
            <div class="property-item">
                <label>内边距</label>
                <div class="range-input">
                    <input type="range" id="padding" min="0" max="50" value="${style.padding || 0}">
                    <span class="range-value">${style.padding || 0}px</span>
                </div>
            </div>
            <div class="property-item">
                <label>圆角</label>
                <div class="range-input">
                    <input type="range" id="borderRadius" min="0" max="50" value="${style.borderRadius || 0}">
                    <span class="range-value">${style.borderRadius || 0}px</span>
                </div>
            </div>
        </div>
        
        <div class="property-group">
            <h4>操作</h4>
            <div class="property-item">
                <button class="btn btn-danger" onclick="deleteLayer('${layer.id}')" style="width: 100%;">
                    🗑️ 删除图层
                </button>
            </div>
        </div>
    `;
}

// 渲染图片图层属性
function renderImageLayerProperties(layer) {
    const size = layer.size || { width: 100, height: 100 };
    
    return `
        <div class="property-group">
            <h4>基本属性</h4>
            <div class="property-item">
                <label>图层名称</label>
                <input type="text" id="layerName" value="${layer.name || ''}" placeholder="输入图层名称">
            </div>
            <div class="property-item">
                <label>位置 X</label>
                <input type="number" id="positionX" value="${layer.position.x}">
            </div>
            <div class="property-item">
                <label>位置 Y</label>
                <input type="number" id="positionY" value="${layer.position.y}">
            </div>
        </div>
        
        <div class="property-group">
            <h4>尺寸</h4>
            <div class="property-item">
                <label>宽度</label>
                <input type="number" id="sizeWidth" value="${size.width}" min="10" max="2000">
            </div>
            <div class="property-item">
                <label>高度</label>
                <input type="number" id="sizeHeight" value="${size.height}" min="10" max="2000">
            </div>
        </div>
        
        <div class="property-group">
            <h4>图片</h4>
            <div class="property-item">
                <label>上传图片</label>
                <input type="file" id="imageUpload" accept="image/*" style="padding: 5px;">
                <p style="font-size: 12px; color: #6c757d; margin-top: 5px;">支持 PNG, JPG, GIF 格式</p>
            </div>
        </div>
        
        <div class="property-group">
            <h4>操作</h4>
            <div class="property-item">
                <button class="btn btn-danger" onclick="deleteLayer('${layer.id}')" style="width: 100%;">
                    🗑️ 删除图层
                </button>
            </div>
        </div>
    `;
}

// 设置属性事件监听
function setupPropertyEventListeners(layer) {
    // 基本属性
    document.getElementById('layerName')?.addEventListener('input', function() {
        layer.name = this.value;
        renderLayersList();
        showSaveIndicator();
    });
    
    document.getElementById('layerContent')?.addEventListener('input', function() {
        layer.content = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('positionX')?.addEventListener('input', function() {
        layer.position.x = parseInt(this.value);
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('positionY')?.addEventListener('input', function() {
        layer.position.y = parseInt(this.value);
        renderCanvas();
        showSaveIndicator();
    });
    
    // 文字样式
    document.getElementById('fontSize')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.fontSize = parseInt(this.value);
        document.querySelector('#fontSize + .range-value').textContent = this.value + 'px';
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('fontFamily')?.addEventListener('change', function() {
        if (!layer.style) layer.style = {};
        layer.style.fontFamily = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('textColor')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.color = this.value;
        document.getElementById('textColorText').value = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('textColorText')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.color = this.value;
        document.getElementById('textColor').value = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('textAlign')?.addEventListener('change', function() {
        if (!layer.style) layer.style = {};
        layer.style.textAlign = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    // 背景样式
    document.getElementById('backgroundColor')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.backgroundColor = this.value;
        document.getElementById('backgroundColorText').value = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('backgroundColorText')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.backgroundColor = this.value;
        document.getElementById('backgroundColor').value = this.value;
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('padding')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.padding = parseInt(this.value);
        document.querySelector('#padding + .range-value').textContent = this.value + 'px';
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('borderRadius')?.addEventListener('input', function() {
        if (!layer.style) layer.style = {};
        layer.style.borderRadius = parseInt(this.value);
        document.querySelector('#borderRadius + .range-value').textContent = this.value + 'px';
        renderCanvas();
        showSaveIndicator();
    });
    
    // 图片尺寸
    document.getElementById('sizeWidth')?.addEventListener('input', function() {
        if (!layer.size) layer.size = { width: 100, height: 100 };
        layer.size.width = parseInt(this.value);
        renderCanvas();
        showSaveIndicator();
    });
    
    document.getElementById('sizeHeight')?.addEventListener('input', function() {
        if (!layer.size) layer.size = { width: 100, height: 100 };
        layer.size.height = parseInt(this.value);
        renderCanvas();
        showSaveIndicator();
    });
    
    // 图片上传
    document.getElementById('imageUpload')?.addEventListener('change', function(event) {
        const file = event.target.files[0];
        if (file) {
            // 这里可以实现图片上传逻辑
            alert('图片上传功能开发中...');
        }
    });
}

// 缩放控制
function zoomIn() {
    canvasZoom = Math.min(canvasZoom + 0.1, 3.0);
    updateCanvasZoom();
}

function zoomOut() {
    canvasZoom = Math.max(canvasZoom - 0.1, 0.1);
    updateCanvasZoom();
}

function resetView() {
    canvasZoom = 1.0;
    canvasOffsetX = 0;
    canvasOffsetY = 0;
    updateCanvasZoom();
}

function updateCanvasZoom() {
    const container = document.getElementById('canvasContainer');
    const zoomValue = document.getElementById('zoomValue');
    
    container.style.transform = `scale(${canvasZoom})`;
    zoomValue.textContent = Math.round(canvasZoom * 100) + '%';
    renderCanvas();
}

// 清空所有图层
function clearLayers() {
    if (!confirm('确定要清空所有图层吗？此操作不可撤销。')) return;
    
    currentTemplate.layers = [];
    selectedLayerId = null;
    renderLayersList();
    renderCanvas();
    renderPropertiesPanel();
    showSaveIndicator();
}

// 保存模板
function saveTemplate() {
    fetch(`/api/templates/${currentTemplateId}/save`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(currentTemplate)
    })
    .then(response => response.json())
    .then(result => {
        if (result.status === 'success') {
            showSaveIndicator(true);
        } else {
            alert('保存失败: ' + (result.error || '未知错误'));
        }
    })
    .catch(error => {
        console.error('保存模板失败:', error);
        alert('保存失败: ' + error.message);
    });
}

// 显示保存指示器
function showSaveIndicator(saved = false) {
    const indicator = document.getElementById('saveIndicator');
    
    if (saved) {
        indicator.textContent = '已保存';
        indicator.style.background = '#28a745';
        indicator.classList.remove('unsaved');
    } else {
        indicator.textContent = '未保存';
        indicator.style.background = '#ffc107';
        indicator.style.color = '#212529';
        indicator.classList.add('unsaved');
    }
    
    indicator.classList.add('show');
    
    if (saved) {
        setTimeout(() => {
            indicator.classList.remove('show');
        }, 2000);
    }
}

// 更新空状态渲染函数
function renderEmptyState(container, icon, title, subtitle) {
    container.innerHTML = `
        <div class="empty-state">
            <div class="icon">${icon}</div>
            <p>${title}</p>
            <p style="font-size: 12px; margin-top: 5px;">${subtitle}</p>
        </div>
    `;
}

// 页面离开前提示保存
window.addEventListener('beforeunload', function(event) {
    // 这里可以添加检查是否有未保存的更改
    // 如果有，显示确认对话框
    // event.returnValue = '您有未保存的更改，确定要离开吗？';
});