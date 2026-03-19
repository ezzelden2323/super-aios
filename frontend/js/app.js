/**
 * Super AIOS - Cyber OS Frontend Application
 * Connects to Flask-SocketIO backend for real-time telemetry.
 */
(function () {
    'use strict';

    // SocketIO connection
    const socket = io(window.location.origin, {
        transports: ['websocket', 'polling'],
    });

    // --- State ---
    let lastNetSent = 0;
    let lastNetRecv = 0;

    // --- DOM refs ---
    const el = (id) => document.getElementById(id);

    // --- Helpers ---
    function formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return (bytes / Math.pow(k, i)).toFixed(1) + ' ' + sizes[i];
    }

    function formatUptime(seconds) {
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        return h + 'h ' + m + 'm';
    }

    function setGauge(gaugeId, textId, percent) {
        const circumference = 2 * Math.PI * 52; // r=52
        const offset = circumference * (1 - percent / 100);
        const gaugeEl = el(gaugeId);
        const textEl = el(textId);
        if (gaugeEl) gaugeEl.style.strokeDashoffset = offset;
        if (textEl) textEl.textContent = Math.round(percent) + '%';
    }

    // --- SocketIO Events ---

    socket.on('connect', function () {
        console.log('[AIOS] Connected to Silvia backend');
        const statusText = document.querySelector('.status-text');
        if (statusText) statusText.textContent = 'ONLINE';
        socket.emit('request_snapshot');
        socket.emit('request_processes');
    });

    socket.on('disconnect', function () {
        console.log('[AIOS] Disconnected');
        const statusText = document.querySelector('.status-text');
        if (statusText) statusText.textContent = 'OFFLINE';
    });

    socket.on('connected', function (data) {
        console.log('[AIOS] Agent:', data.agent, 'Status:', data.status);
    });

    socket.on('telemetry', function (data) {
        updateCPU(data.cpu);
        updateMemory(data.memory);
        updateDisks(data.disks);
        updateNetwork(data.network);
        updateAlerts(data.alerts || []);

        if (data.platform) el('platform-info').textContent = data.platform + ' / ' + (data.hostname || '');
        if (data.uptime_seconds) el('uptime-info').textContent = 'UP ' + formatUptime(data.uptime_seconds);
    });

    socket.on('processes', function (data) {
        updateProcessTable(data.processes || []);
    });

    socket.on('process_killed', function (data) {
        const msg = data.killed
            ? 'Process ' + data.pid + ' terminated'
            : 'Failed to terminate ' + data.pid;
        console.log('[AIOS]', msg);
        socket.emit('request_processes');
    });

    socket.on('chat_response', function (data) {
        addChatMessage('silvia', data.response, data.error);
    });

    socket.on('memory_stored', function (data) {
        console.log('[AIOS] Memory stored:', data.id);
        el('mem-store-input').value = '';
        refreshMemoryCount();
    });

    socket.on('memory_results', function (data) {
        displayMemoryResults(data.results || []);
    });

    // --- Update functions ---

    function updateCPU(cpu) {
        if (!cpu) return;
        el('cpu-percent').textContent = cpu.percent.toFixed(1) + '%';
        setGauge('cpu-gauge', 'cpu-gauge-text', cpu.percent);

        const coresEl = el('cpu-cores');
        if (coresEl && cpu.per_cpu_percent) {
            coresEl.innerHTML = cpu.per_cpu_percent.map(function (pct) {
                return '<div class="core-bar"><div class="core-bar-fill" style="width:' + pct + '%"></div></div>';
            }).join('');
        }
    }

    function updateMemory(mem) {
        if (!mem) return;
        el('mem-percent').textContent = mem.percent.toFixed(1) + '%';
        setGauge('mem-gauge', 'mem-gauge-text', mem.percent);

        el('mem-details').innerHTML =
            '<div class="mem-detail-row"><span>Used</span><span>' + formatBytes(mem.used_bytes) + '</span></div>' +
            '<div class="mem-detail-row"><span>Available</span><span>' + formatBytes(mem.available_bytes) + '</span></div>' +
            '<div class="mem-detail-row"><span>Total</span><span>' + formatBytes(mem.total_bytes) + '</span></div>' +
            '<div class="mem-detail-row"><span>Swap</span><span>' + formatBytes(mem.swap_used_bytes) + ' / ' + formatBytes(mem.swap_total_bytes) + '</span></div>';
    }

    function updateDisks(disks) {
        if (!disks) return;
        el('disk-list').innerHTML = disks.map(function (d) {
            return '<div class="disk-item">' +
                '<div class="disk-name"><span>' + d.mountpoint + '</span><span>' + d.percent.toFixed(1) + '%</span></div>' +
                '<div class="disk-bar"><div class="disk-bar-fill" style="width:' + d.percent + '%"></div></div>' +
                '<div class="disk-name" style="margin-top:2px"><span>' + formatBytes(d.used_bytes) + ' / ' + formatBytes(d.total_bytes) + '</span></div>' +
                '</div>';
        }).join('');
    }

    function updateNetwork(net) {
        if (!net) return;
        const sentRate = lastNetSent > 0 ? net.bytes_sent - lastNetSent : 0;
        const recvRate = lastNetRecv > 0 ? net.bytes_recv - lastNetRecv : 0;
        lastNetSent = net.bytes_sent;
        lastNetRecv = net.bytes_recv;

        el('net-stats').innerHTML =
            '<div class="net-stat-row"><span class="net-label">Sent</span><span class="net-value">' + formatBytes(net.bytes_sent) + '</span></div>' +
            '<div class="net-stat-row"><span class="net-label">Received</span><span class="net-value">' + formatBytes(net.bytes_recv) + '</span></div>' +
            '<div class="net-stat-row"><span class="net-label">Packets Out</span><span class="net-value">' + net.packets_sent.toLocaleString() + '</span></div>' +
            '<div class="net-stat-row"><span class="net-label">Packets In</span><span class="net-value">' + net.packets_recv.toLocaleString() + '</span></div>' +
            '<div class="net-stat-row"><span class="net-label">TX Rate</span><span class="net-value">' + formatBytes(Math.max(0, sentRate)) + '/s</span></div>' +
            '<div class="net-stat-row"><span class="net-label">RX Rate</span><span class="net-value">' + formatBytes(Math.max(0, recvRate)) + '/s</span></div>';
    }

    function updateProcessTable(processes) {
        const tbody = el('process-tbody');
        if (!tbody) return;
        tbody.innerHTML = processes.map(function (p) {
            return '<tr>' +
                '<td>' + p.pid + '</td>' +
                '<td>' + (p.name || '--') + '</td>' +
                '<td>' + (p.cpu_percent || 0).toFixed(1) + '</td>' +
                '<td>' + (p.memory_percent || 0).toFixed(1) + '</td>' +
                '<td>' + (p.status || '--') + '</td>' +
                '<td><button class="cyber-btn cyber-btn-danger" onclick="killProcess(' + p.pid + ')">KILL</button></td>' +
                '</tr>';
        }).join('');
    }

    function updateAlerts(alerts) {
        const listEl = el('alerts-list');
        const countEl = el('alert-count');
        if (!listEl) return;

        countEl.textContent = alerts.length;

        if (alerts.length === 0) {
            listEl.innerHTML = '<div class="no-alerts">All systems nominal</div>';
        } else {
            listEl.innerHTML = alerts.map(function (a) {
                return '<div class="alert-item">' + a.message + '</div>';
            }).join('');
        }
    }

    // --- Chat ---

    function addChatMessage(role, text, isError) {
        const messages = el('chat-messages');
        if (!messages) return;
        const cls = role === 'user' ? 'chat-msg-user' : 'chat-msg-silvia';
        const errorCls = isError ? ' chat-msg-error' : '';
        const div = document.createElement('div');
        div.className = 'chat-msg ' + cls + errorCls;
        div.textContent = text;
        messages.appendChild(div);
        messages.scrollTop = messages.scrollHeight;
    }

    function sendChat() {
        const input = el('chat-input');
        const msg = input.value.trim();
        if (!msg) return;
        addChatMessage('user', msg);
        input.value = '';
        socket.emit('chat', { message: msg });
    }

    // --- Memory ---

    function storeMemory() {
        const input = el('mem-store-input');
        const content = input.value.trim();
        if (!content) return;
        socket.emit('memory_store', { content: content });
    }

    function queryMemory() {
        const input = el('mem-query-input');
        const query = input.value.trim();
        if (!query) return;
        socket.emit('memory_query', { query: query, n_results: 5 });
    }

    function displayMemoryResults(results) {
        const container = el('mem-results');
        if (!container) return;
        if (results.length === 0) {
            container.innerHTML = '<div class="mem-result-item">No results found</div>';
            return;
        }
        container.innerHTML = results.map(function (r) {
            return '<div class="mem-result-item">' +
                r.content.substring(0, 120) +
                '<div class="mem-result-distance">distance: ' + (r.distance || 0).toFixed(4) + '</div>' +
                '</div>';
        }).join('');
    }

    function refreshMemoryCount() {
        fetch('/api/memory')
            .then(function (r) { return r.json(); })
            .then(function (data) {
                el('mem-count').textContent = data.count || 0;
            })
            .catch(function () { });
    }

    // --- Global kill function ---
    window.killProcess = function (pid) {
        if (confirm('Terminate process ' + pid + '?')) {
            socket.emit('kill_process', { pid: pid });
        }
    };

    // --- Event listeners ---
    el('refresh-procs').addEventListener('click', function () {
        socket.emit('request_processes');
    });

    el('chat-send').addEventListener('click', sendChat);
    el('chat-input').addEventListener('keypress', function (e) {
        if (e.key === 'Enter') sendChat();
    });

    el('mem-store-btn').addEventListener('click', storeMemory);
    el('mem-store-input').addEventListener('keypress', function (e) {
        if (e.key === 'Enter') storeMemory();
    });

    el('mem-query-btn').addEventListener('click', queryMemory);
    el('mem-query-input').addEventListener('keypress', function (e) {
        if (e.key === 'Enter') queryMemory();
    });

    // Initial memory count
    refreshMemoryCount();
})();
