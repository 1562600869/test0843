const API = '/api';

function fmt(price) {
    return '¥' + (price / 100).toFixed(2);
}

function typeBadge(type) {
    const map = {
        '机身': 'badge-type-body',
        '镜头': 'badge-type-lens',
        '闪光灯': 'badge-type-flash',
        '三脚架': 'badge-type-tripod',
        '滤镜': 'badge-type-filter',
        '配件': 'badge-type-accessory'
    };
    return `<span class="badge ${map[type] || ''}">${type}</span>`;
}

function profitClass(profit) {
    return profit >= 0 ? 'profit-positive' : 'profit-negative';
}

document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(tab.dataset.tab).classList.add('active');
        
        if (tab.dataset.tab === 'holding') loadHolding();
        if (tab.dataset.tab === 'profit') loadProfit();
        if (tab.dataset.tab === 'sell') loadEquipmentSelect();
        if (tab.dataset.tab === 'brand') loadBrands();
    });
});

document.getElementById('eqForm').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    const data = {
        name: form.name.value,
        brand: form.brand.value,
        type: form.type.value,
        condition: form.condition.value,
        buy_price: parseInt(form.buy_price.value),
        buy_date: form.buy_date.value
    };
    
    const res = await fetch(API + '/equipment', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    
    if (res.ok) {
        alert('登记成功');
        form.reset();
    } else {
        const err = await res.json();
        alert('登记失败: ' + err.error);
    }
});

document.getElementById('sellForm').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.target;
    const data = {
        equipment_id: parseInt(form.equipment_id.value),
        sell_price: parseInt(form.sell_price.value),
        platform: form.platform.value,
        sell_date: form.sell_date.value
    };
    
    const res = await fetch(API + '/sales', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    
    if (res.ok) {
        alert('出售记录已保存');
        form.reset();
        loadEquipmentSelect();
    } else {
        const err = await res.json();
        alert('记录失败: ' + err.error);
    }
});

async function loadEquipmentSelect() {
    const res = await fetch(API + '/holding');
    const items = await res.json();
    const sel = document.getElementById('eqSelect');
    sel.innerHTML = '';
    
    if (items.length === 0) {
        sel.innerHTML = '<option value="">暂无可出售器材</option>';
        return;
    }
    
    items.forEach(item => {
        const opt = document.createElement('option');
        opt.value = item.id;
        opt.textContent = `${item.brand} ${item.name} (${item.type}, ${item.condition}, 买入: ${fmt(item.buy_price)})`;
        sel.appendChild(opt);
    });
}

async function loadHolding() {
    const res = await fetch(API + '/holding');
    const items = await res.json();
    const container = document.getElementById('holdingTable');
    
    document.getElementById('holdCount').textContent = items.length;
    const total = items.reduce((sum, i) => sum + i.buy_price, 0);
    document.getElementById('holdTotal').textContent = fmt(total);
    
    if (items.length === 0) {
        container.innerHTML = '<div class="empty">暂无持有的器材</div>';
        return;
    }
    
    let html = '<table><thead><tr><th>品牌</th><th>品名</th><th>类型</th><th>成色</th><th>买入价</th><th>买入日期</th><th>操作</th></tr></thead><tbody>';
    items.forEach(item => {
        html += `<tr>
            <td>${item.brand}</td>
            <td>${item.name}</td>
            <td>${typeBadge(item.type)}</td>
            <td>${item.condition}</td>
            <td>${fmt(item.buy_price)}</td>
            <td>${item.buy_date}</td>
            <td><button class="danger" onclick="deleteEq(${item.id})">删除</button></td>
        </tr>`;
    });
    html += '</tbody></table>';
    container.innerHTML = html;
}

async function loadProfit() {
    const res = await fetch(API + '/profit');
    const data = await res.json();
    const container = document.getElementById('profitTable');
    
    document.getElementById('soldCount').textContent = data.items.length;
    document.getElementById('totalBuy').textContent = fmt(data.total_buy);
    document.getElementById('totalSell').textContent = fmt(data.total_sell);
    const profitEl = document.getElementById('totalProfit');
    profitEl.textContent = fmt(data.total_profit);
    profitEl.className = 'value ' + profitClass(data.total_profit);
    
    if (data.items.length === 0) {
        container.innerHTML = '<div class="empty">暂无已出售的器材</div>';
        return;
    }
    
    let html = '<table><thead><tr><th>品牌</th><th>品名</th><th>类型</th><th>买入价</th><th>卖出价</th><th>平台</th><th>买入日期</th><th>卖出日期</th><th>盈亏</th></tr></thead><tbody>';
    data.items.forEach(item => {
        html += `<tr>
            <td>${item.brand}</td>
            <td>${item.name}</td>
            <td>${typeBadge(item.type)}</td>
            <td>${fmt(item.buy_price)}</td>
            <td>${fmt(item.sell_price)}</td>
            <td>${item.platform}</td>
            <td>${item.buy_date}</td>
            <td>${item.sell_date}</td>
            <td class="${profitClass(item.profit)}">${fmt(item.profit)}</td>
        </tr>`;
    });
    html += '</tbody></table>';
    container.innerHTML = html;
}

async function loadBrands() {
    const res = await fetch(API + '/brands');
    const brands = await res.json();
    const sel = document.getElementById('brandSelect');
    sel.innerHTML = '';
    
    if (brands.length === 0) {
        sel.innerHTML = '<option value="">暂无品牌数据</option>';
        return;
    }
    
    brands.forEach(b => {
        const opt = document.createElement('option');
        opt.value = b;
        opt.textContent = b;
        sel.appendChild(opt);
    });
}

document.getElementById('searchBrand').addEventListener('click', async () => {
    const brand = document.getElementById('brandSelect').value;
    if (!brand) return;
    
    const res = await fetch(API + '/brand?brand=' + encodeURIComponent(brand));
    const items = await res.json();
    const container = document.getElementById('brandTable');
    
    if (items.length === 0) {
        container.innerHTML = '<div class="empty">该品牌暂无交易记录</div>';
        return;
    }
    
    let html = '<table><thead><tr><th>品名</th><th>类型</th><th>成色</th><th>买入价</th><th>买入日期</th><th>状态</th><th>卖出价</th><th>平台</th><th>卖出日期</th><th>盈亏</th></tr></thead><tbody>';
    items.forEach(item => {
        const status = item.sold ? '已出售' : '持有中';
        const sellPrice = item.sell_price ? fmt(item.sell_price) : '-';
        const platform = item.platform || '-';
        const sellDate = item.sell_date || '-';
        const profit = item.profit !== null ? fmt(item.profit) : '-';
        const profitCls = item.profit !== null ? profitClass(item.profit) : '';
        
        html += `<tr>
            <td>${item.name}</td>
            <td>${typeBadge(item.type)}</td>
            <td>${item.condition}</td>
            <td>${fmt(item.buy_price)}</td>
            <td>${item.buy_date}</td>
            <td>${status}</td>
            <td>${sellPrice}</td>
            <td>${platform}</td>
            <td>${sellDate}</td>
            <td class="${profitCls}">${profit}</td>
        </tr>`;
    });
    html += '</tbody></table>';
    container.innerHTML = html;
});

async function deleteEq(id) {
    if (!confirm('确认删除该器材？出售记录也会一并删除。')) return;
    const res = await fetch(API + '/equipment/' + id, { method: 'DELETE' });
    if (res.ok) {
        loadHolding();
    } else {
        alert('删除失败');
    }
}

loadEquipmentSelect();
