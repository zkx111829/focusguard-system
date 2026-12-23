// =====================================
// FocusGuard Player: Music + Eye Tracking
// 注入音乐选择器（底部）+ 眼动追踪面板（右上角）
// 在游戏页面末尾引入此文件即可自动启用
// =====================================

(function(){
    if (window.top !== window.self) return;
    if (window.__fgPlayerInjected) return;
    window.__fgPlayerInjected = true;

    const MUSICS = [
        {file:'music1.mp3', name:'专注冥想'},
        {file:'music2.mp3', name:'森林鸟鸣'},
        {file:'music3.mp3', name:'海浪声'},
        {file:'music4.mp3', name:'雨声'},
        {file:'music5.mp3', name:'咖啡馆'},
        {file:'music6.mp3', name:'轻音乐'},
        {file:'music7.mp3', name:'白噪音'},
        {file:'music8.mp3', name:'钢琴独奏'},
    ];

    const PANEL_CSS = `
    <style>
    .fg-player-root{all:unset;position:fixed;bottom:20px;left:50%;transform:translateX(-50%);z-index:9999;font-family:-apple-system,'Segoe UI','PingFang SC',sans-serif}
    .fg-player{
        display:flex;align-items:center;gap:12px;padding:10px 18px;
        background:rgba(255,255,255,.95);backdrop-filter:blur(16px);
        border-radius:32px;box-shadow:0 6px 24px rgba(61,122,154,.12);
        border:1px solid rgba(61,122,154,.08);
    }
    .fg-music-list{
        display:flex;gap:6px;align-items:center;max-width:360px;overflow-x:auto;
    }
    .fg-music-list::-webkit-scrollbar{display:none}
    .fg-music-chip{
        padding:5px 12px;border-radius:16px;font-size:12px;cursor:pointer;
        background:#f0f6fb;color:#5a8aaa;white-space:nowrap;border:1px solid transparent;
        transition:all .2s;user-select:none;
    }
    .fg-music-chip:hover{background:#e5eff7}
    .fg-music-chip.active{
        background:linear-gradient(135deg,#5aa8c4,#3d7a9a);color:#fff;
        box-shadow:0 2px 8px rgba(61,122,154,.2);
    }
    .fg-btn{
        width:32px;height:32px;border-radius:50%;border:none;cursor:pointer;
        background:linear-gradient(135deg,#5aa8c4,#3d7a9a);color:#fff;
        display:flex;align-items:center;justify-content:center;
        box-shadow:0 2px 8px rgba(61,122,154,.2);transition:all .2s;flex-shrink:0;
    }
    .fg-btn:hover{transform:scale(1.05)}
    .fg-btn svg{width:14px;height:14px}
    .fg-btn.small{width:26px;height:26px;background:#f0f6fb;color:#3d7a9a;box-shadow:none}
    .fg-btn.small svg{width:12px;height:12px}
    .fg-vol{display:flex;align-items:center;gap:8px}
    .fg-vol input{width:70px;accent-color:#3d7a9a;cursor:pointer}

    .fg-eye-root{all:unset;position:fixed;top:16px;right:16px;z-index:9998;font-family:-apple-system,'Segoe UI','PingFang SC',sans-serif}
    .fg-eye-panel{
        width:180px;background:rgba(255,255,255,.97);backdrop-filter:blur(16px);
        border-radius:16px;overflow:hidden;border:1px solid rgba(61,122,154,.12);
        box-shadow:0 4px 20px rgba(61,122,154,.1);transition:all .3s;
    }
    .fg-eye-panel.collapsed{width:auto}
    .fg-eye-header{
        display:flex;align-items:center;justify-content:space-between;
        padding:8px 12px;background:linear-gradient(135deg,#eaf4fb,#e0f0f7);
        cursor:pointer;user-select:none;
    }
    .fg-eye-title{font-size:11px;font-weight:600;color:#3d7a9a;letter-spacing:1px}
    .fg-eye-toggle{font-size:10px;color:rgba(61,122,154,.5);cursor:pointer;background:none;border:none}
    .fg-eye-video-wrap{position:relative;background:#eaf4fb}
    .fg-eye-video{width:100%;display:block;transform:scaleX(-1)}
    .fg-eye-canvas{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none}
    .fg-eye-placeholder{
        height:110px;display:flex;flex-direction:column;align-items:center;justify-content:center;
        gap:6px;color:rgba(61,122,154,.45);font-size:11px;
    }
    .fg-eye-stats{
        padding:8px 10px;display:flex;justify-content:space-around;gap:8px;
        border-top:1px solid rgba(61,122,154,.08);
    }
    .fg-eye-stat{text-align:center;flex:1}
    .fg-eye-stat-val{font-size:14px;font-weight:600;color:#3d7a9a;font-variant-numeric:tabular-nums}
    .fg-eye-stat-val.good{color:#4a9a6a}
    .fg-eye-stat-val.warn{color:#c49a4a}
    .fg-eye-stat-val.bad{color:#c46a6a}
    .fg-eye-stat-lbl{font-size:9px;color:rgba(61,122,154,.4);letter-spacing:.5px;margin-top:1px}
    .fg-eye-controls{
        padding:8px;display:flex;gap:6px;border-top:1px solid rgba(61,122,154,.06);
    }
    .fg-eye-btn{
        flex:1;padding:5px 8px;border-radius:10px;font-size:10px;cursor:pointer;
        border:1px solid rgba(61,122,154,.12);background:#f7fafd;color:#3d7a9a;
        transition:all .2s;font-family:inherit;
    }
    .fg-eye-btn:hover{background:#eaf4fb}
    .fg-eye-btn.active{background:linear-gradient(135deg,#5aa8c4,#3d7a9a);color:#fff;border-color:transparent}
    .fg-eye-panel.collapsed .fg-eye-video-wrap,
    .fg-eye-panel.collapsed .fg-eye-stats,
    .fg-eye-panel.collapsed .fg-eye-controls{display:none}
    </style>`;

    document.head.insertAdjacentHTML('beforeend', PANEL_CSS);

    // ========== 音乐选择器 ==========
    const playerRoot = document.createElement('div');
    playerRoot.className = 'fg-player-root';
    playerRoot.innerHTML = `
        <div class="fg-player">
            <button class="fg-btn" id="fgPlayBtn" title="播放/暂停">
                <svg id="fgPlayIcon" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
            </button>
            <div class="fg-music-list" id="fgMusicList">
                ${MUSICS.map((m,i)=>`<div class="fg-music-chip${i===0?' active':''}" data-idx="${i}">${m.name}</div>`).join('')}
            </div>
            <div class="fg-vol">
                <button class="fg-btn small" id="fgStopBtn" title="停止">
                    <svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12"/></svg>
                </button>
                <input type="range" min="0" max="100" value="60" id="fgVol" title="音量">
            </div>
        </div>
    `;
    document.body.appendChild(playerRoot);

    const audio = new Audio();
    audio.volume = 0.6;
    audio.loop = true;
    let currentIdx = 0;
    let isPlaying = false;

    const playBtn = document.getElementById('fgPlayBtn');
    const playIcon = document.getElementById('fgPlayIcon');
    const musicList = document.getElementById('fgMusicList');
    const volSlider = document.getElementById('fgVol');
    const stopBtn = document.getElementById('fgStopBtn');

    function updatePlayIcon(){
        if(isPlaying){
            playIcon.innerHTML = '<path d="M6 4h4v16H6zM14 4h4v16h-4z"/>';
        } else {
            playIcon.innerHTML = '<path d="M8 5v14l11-7z"/>';
        }
    }

    function playMusic(idx){
        currentIdx = idx;
        const m = MUSICS[idx];
        audio.src = `/static/music/${m.file}`;
        audio.play().then(()=>{
            isPlaying = true;
            updatePlayIcon();
        }).catch(()=>{});
        musicList.querySelectorAll('.fg-music-chip').forEach(c=>c.classList.toggle('active', +c.dataset.idx === idx));
    }

    playBtn.onclick = () => {
        if(isPlaying){ audio.pause(); isPlaying=false; }
        else{
            if(!audio.src) playMusic(currentIdx);
            else{ audio.play(); isPlaying=true; }
        }
        updatePlayIcon();
    };
    stopBtn.onclick = () => { audio.pause(); audio.currentTime=0; isPlaying=false; updatePlayIcon(); };
    volSlider.oninput = e => { audio.volume = +e.target.value/100; };
    musicList.onclick = e => {
        const chip = e.target.closest('.fg-music-chip');
        if(chip){ playMusic(+chip.dataset.idx); }
    };

    // 启动时自动播放第一首（用户交互后浏览器才允许）
    const firstTouch = () => {
        if(!isPlaying){ playMusic(0); }
        document.removeEventListener('click', firstTouch);
        document.removeEventListener('keydown', firstTouch);
    };
    document.addEventListener('click', firstTouch);
    document.addEventListener('keydown', firstTouch);

    // ========== 眼动追踪面板 ==========
    const eyeRoot = document.createElement('div');
    eyeRoot.className = 'fg-eye-root';
    eyeRoot.innerHTML = `
        <div class="fg-eye-panel" id="fgEyePanel">
            <div class="fg-eye-header">
                <div class="fg-eye-title">眼动追踪</div>
                <button class="fg-eye-toggle" id="fgEyeToggle">−</button>
            </div>
            <div class="fg-eye-video-wrap">
                <video class="fg-eye-video" id="fgEyeVideo" playsinline muted></video>
                <canvas class="fg-eye-canvas" id="fgEyeCanvas"></canvas>
                <div class="fg-eye-placeholder" id="fgEyePh">
                    <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#9cc4d8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                    <span>点击下方开启摄像头</span>
                </div>
            </div>
            <div class="fg-eye-stats">
                <div class="fg-eye-stat">
                    <div class="fg-eye-stat-val" id="fgFocusVal">--</div>
                    <div class="fg-eye-stat-lbl">专注度</div>
                </div>
                <div class="fg-eye-stat">
                    <div class="fg-eye-stat-val" id="fgOpenVal">--</div>
                    <div class="fg-eye-stat-lbl">眼睛开度</div>
                </div>
            </div>
            <div class="fg-eye-controls">
                <button class="fg-eye-btn" id="fgEyeStart">开启</button>
                <button class="fg-eye-btn" id="fgEyeStop">关闭</button>
            </div>
        </div>
    `;
    document.body.appendChild(eyeRoot);

    const panel = document.getElementById('fgEyePanel');
    const toggleBtn = document.getElementById('fgEyeToggle');
    const video = document.getElementById('fgEyeVideo');
    const canvas = document.getElementById('fgEyeCanvas');
    const ph = document.getElementById('fgEyePh');
    const focusVal = document.getElementById('fgFocusVal');
    const openVal = document.getElementById('fgOpenVal');
    const startBtn = document.getElementById('fgEyeStart');
    const eyeStopBtn = document.getElementById('fgEyeStop');

    let stream = null, detectionTimer = null, focusHistory = [];
    let eyeRunning = false, trackingId = null;

    toggleBtn.onclick = () => {
        panel.classList.toggle('collapsed');
        toggleBtn.textContent = panel.classList.contains('collapsed') ? '+' : '−';
    };

    startBtn.onclick = async () => {
        if(eyeRunning) return;
        startBtn.disabled = true;
        try{
            stream = await navigator.mediaDevices.getUserMedia({video:true});
            video.srcObject = stream;
            await video.play();
            const startRes = await fetch('/api/eye-tracking/start', {method:'POST'});
            const startData = await startRes.json();
            if(!startData.success || !startData.tracking_id) throw new Error(startData.message || '追踪会话创建失败');
            trackingId = startData.tracking_id;
            ph.style.display = 'none';
            startBtn.classList.add('active');
            eyeStopBtn.classList.remove('active');
            eyeRunning = true;
            detect();
        }catch(e){
            if(stream){ stream.getTracks().forEach(t=>t.stop()); stream=null; }
            video.srcObject = null;
            alert('无法开启摄像头: '+e.message);
        }finally{
            startBtn.disabled = false;
        }
    };
    eyeStopBtn.onclick = async () => {
        eyeRunning = false;
        if(detectionTimer){ clearTimeout(detectionTimer); detectionTimer=null; }
        if(stream){ stream.getTracks().forEach(t=>t.stop()); stream=null; }
        video.srcObject = null;
        ph.style.display = 'flex';
        focusVal.textContent = '--'; openVal.textContent = '--';
        focusVal.className = 'fg-eye-stat-val';
        startBtn.classList.remove('active');
        eyeStopBtn.classList.remove('active');
        if(trackingId){
            try{
                await fetch('/api/eye-tracking/stop', {
                    method:'POST',
                    headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({tracking_id:trackingId})
                });
            }catch(e){}
        }
        trackingId = null;
    };

    async function detect(){
        if(!eyeRunning || !video || !stream) return;
        if(video.videoWidth === 0){
            detectionTimer = setTimeout(detect, 150);
            return;
        }
        try{
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            const img = canvas.toDataURL('image/jpeg', 0.7);
            const res = await fetch('/api/eye-tracking', {
                method:'POST',
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({image: img, tracking_id: trackingId})
            });
            const data = await res.json();
            if(data.success && data.attention_state === 'calibrating'){
                focusVal.textContent = '校准 ' + (data.calibration_progress || 0) + '%';
                focusVal.className = 'fg-eye-stat-val warn';
                openVal.textContent = '--';
            } else if(data.success && data.face_detected){
                const f = data.focus_score;
                const o = data.eye_openness;
                focusVal.textContent = f + '%';
                openVal.textContent = o + '%';
                focusVal.className = 'fg-eye-stat-val ' + (f>=70?'good':f>=50?'warn':'bad');
                ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
                if(data.face_rect){
                    const r = data.face_rect;
                    ctx.strokeStyle = f>=70?'#4a9a6a':f>=50?'#c49a4a':'#c46a6a';
                    ctx.lineWidth = 3;
                    ctx.strokeRect(r.x, r.y, r.w, r.h);
                }
                if(data.tracking_status === 'tracking'){
                    focusHistory.push(f);
                    if(focusHistory.length>60) focusHistory.shift();
                }
            } else {
                focusVal.textContent = '--';
                openVal.textContent = '--';
                focusVal.className = 'fg-eye-stat-val bad';
            }
        }catch(e){
            focusVal.textContent = '--';
            openVal.textContent = '--';
        }finally{
            if(eyeRunning) detectionTimer = setTimeout(detect, 150);
        }
    }

    window.__fgPlayer = {
        getFocusHistory: () => focusHistory,
        getAvgFocus: () => focusHistory.length ? Math.round(focusHistory.reduce((a,b)=>a+b,0)/focusHistory.length) : 0,
        startEyeTracking: () => startBtn.click(),
        stopEyeTracking: () => eyeStopBtn.click(),
    };
})();
