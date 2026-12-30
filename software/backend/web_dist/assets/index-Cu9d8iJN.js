(function(){const t=document.createElement("link").relList;if(t&&t.supports&&t.supports("modulepreload"))return;for(const i of document.querySelectorAll('link[rel="modulepreload"]'))s(i);new MutationObserver(i=>{for(const a of i)if(a.type==="childList")for(const o of a.addedNodes)o.tagName==="LINK"&&o.rel==="modulepreload"&&s(o)}).observe(document,{childList:!0,subtree:!0});function e(i){const a={};return i.integrity&&(a.integrity=i.integrity),i.referrerPolicy&&(a.referrerPolicy=i.referrerPolicy),i.crossOrigin==="use-credentials"?a.credentials="include":i.crossOrigin==="anonymous"?a.credentials="omit":a.credentials="same-origin",a}function s(i){if(i.ep)return;i.ep=!0;const a=e(i);fetch(i.href,a)}})();const f="/api",v="dafeiyu_api_key";function E(){return localStorage.getItem(v)||""}function S(l){const t=l.trim();t?localStorage.setItem(v,t):localStorage.removeItem(v)}function g(l={}){const t=E();return t?{...l,"X-API-Key":t}:{...l}}async function m(l,t){const e=await fetch(f+l,{...t,headers:g({"Content-Type":"application/json",...(t==null?void 0:t.headers)||{}})});if(e.status===401)throw window.dispatchEvent(new Event("dafeiyu-auth-required")),new Error("Unauthorized");if(!e.ok){const s=await e.json().catch(()=>({detail:e.statusText}));throw new Error(s.detail||`HTTP ${e.status}`)}return e.json()}function w(l="邯郸"){return m(`/weather?city=${encodeURIComponent(l)}`)}function L(l){return fetch(f+"/tts",{method:"POST",headers:g({"Content-Type":"application/json"}),body:JSON.stringify({text:l})}).then(t=>{if(t.status===401)throw window.dispatchEvent(new Event("dafeiyu-auth-required")),new Error("Unauthorized");if(!t.ok)throw new Error("TTS failed");return t.arrayBuffer()})}function C(l,t){return m("/chat",{method:"POST",body:JSON.stringify({messages:l,stream:!1,max_tokens:1024,temperature:.7})})}function x(l){return m("/light/control",{method:"POST",body:JSON.stringify({color:l})})}function B(){return m("/light/status")}function k(){return m("/camera/status")}function b(){const l=E(),t=l?`?token=${encodeURIComponent(l)}&t=${Date.now()}`:`?t=${Date.now()}`;return`${f}/camera/stream${t}`}class T{constructor(t){this.callbacks=t,this._weatherCity="邯郸",this._refreshTimer=null,this._lightPollTimer=null,this._camStreaming=!1,this._lightColor="off";const e=this.element=document.createElement("div");e.id="hotel-sidebar",e.innerHTML=`
      <!-- 天气 -->
      <div class="panel weather-panel">
        <div class="panel-title"> 天气</div>
        <div class="weather-main">
          <div class="weather-temp" id="hs-temp">--°</div>
          <div>
            <div class="weather-desc" id="hs-desc">加载中...</div>
            <div class="weather-city" id="hs-city">📍 邯郸</div>
          </div>
        </div>
        <div class="weather-extra">
          <span>💧 湿度 <b id="hs-humidity">--</b></span>
          <span>🌬 风速 <b id="hs-wind">--</b></span>
        </div>
      </div>

      <!-- 住房 -->
      <div class="panel room-panel">
        <div class="panel-title room-title" id="hs-room-panel-title">C207</div>
        <div class="room-stats">
          <div class="room-stat occupied">
            <div class="stat-dot red"></div>
            <div class="stat-label">已入住</div>
          </div>
          <div class="room-stat available">
            <div class="stat-dot green off"></div>
            <div class="stat-label">未入住</div>
          </div>
          <div class="room-stat cleaning">
            <div class="stat-dot yellow off"></div>
            <div class="stat-label">待打扫</div>
          </div>
        </div>
      </div>

      <!-- 灯光 -->
      <div class="panel light-panel">
        <div class="panel-title">💡 灯光控制</div>
        <div class="light-color-btns" id="hs-light-btns">
          <button class="light-btn" data-color="red">🔴 红灯</button>
          <button class="light-btn" data-color="yellow">🟡 黄灯</button>
          <button class="light-btn" data-color="green">🟢 绿灯</button>
          <button class="light-btn active" data-color="off">⚫ 关灯</button>
        </div>
        <div class="light-label">
          <span id="hs-light-label">⚫ 灯已关闭</span>
        </div>
      </div>

      <!-- 实时视觉 -->
      <div class="panel camera-panel">
        <div class="camera-header">
          <div class="panel-title">📷 实时视觉</div>
          <span class="cam-badge">
            <i class="cam-dot" id="hs-cam-dot"></i>
            <span id="hs-cam-status">未连接</span>
          </span>
        </div>
        <div class="camera-view" id="hs-cam-view" title="点击放大画面">
          <img id="hs-cam-img" alt="ESP32-S3-CAM 画面" />
          <div class="camera-placeholder">点击下方按钮开启预览</div>
        </div>
        <div class="cam-actions">
          <button class="cam-toggle-btn" id="hs-cam-toggle">▶ 开启实时画面</button>
          <button class="cam-expand-btn" id="hs-cam-expand" title="大屏查看">🔍 大屏</button>
        </div>
      </div>

      <!-- 大屏预览弹窗 -->
      <div class="camera-lightbox" id="hs-cam-lightbox">
        <div class="camera-lightbox-box">
          <div class="camera-lightbox-bar">
            <span>📷 ESP32-S3-CAM 实时画面</span>
            <button class="camera-lightbox-close" id="hs-cam-lb-close">✕ 关闭</button>
          </div>
          <img id="hs-cam-lb-img" alt="ESP32-S3-CAM 大屏画面" />
        </div>
      </div>
    `,this._weatherCityEl=e.querySelector("#hs-city"),this._weatherTempEl=e.querySelector("#hs-temp"),this._weatherDescEl=e.querySelector("#hs-desc"),this._weatherHumidityEl=e.querySelector("#hs-humidity"),this._weatherWindEl=e.querySelector("#hs-wind"),this._lightBtns=e.querySelectorAll("#hs-light-btns .light-btn"),this._lightLabelEl=e.querySelector("#hs-light-label"),this._camDotEl=e.querySelector("#hs-cam-dot"),this._camStatusEl=e.querySelector("#hs-cam-status"),this._camToggleBtn=e.querySelector("#hs-cam-toggle"),this._camViewEl=e.querySelector("#hs-cam-view"),this._camImgEl=e.querySelector("#hs-cam-img"),this._camExpandBtn=e.querySelector("#hs-cam-expand"),this._camLightboxEl=e.querySelector("#hs-cam-lightbox"),this._camLightboxImgEl=e.querySelector("#hs-cam-lb-img"),this._bindEvents()}_bindEvents(){var t;this._lightBtns.forEach(e=>{e.addEventListener("click",()=>{const s=e.dataset.color||"off";this.setLightColor(s)})}),this._camToggleBtn.addEventListener("click",()=>{this._toggleCameraStream()}),this._camExpandBtn.addEventListener("click",()=>{this._openCameraLightbox()}),this._camViewEl.addEventListener("click",()=>{this._camStreaming&&this._openCameraLightbox()}),(t=this._camLightboxEl.querySelector("#hs-cam-lb-close"))==null||t.addEventListener("click",()=>{this._closeCameraLightbox()}),this._camLightboxEl.addEventListener("click",e=>{e.target===this._camLightboxEl&&this._closeCameraLightbox()})}_updateLightBtns(t){this._lightBtns.forEach(s=>{s.classList.toggle("active",s.dataset.color===t)});const e={red:"🔴 红灯",yellow:"🟡 黄灯",green:"🟢 绿灯",off:"⚫ 灯已关闭"};this._lightLabelEl.textContent=e[t]||"⚫ 灯已关闭"}_syncLightToDevice(t){x(t).catch(e=>{console.warn("[sidebar] 灯光控制失败:",e)})}setLightColor(t){this._lightColor=t,this._updateLightBtns(t),this._syncLightToDevice(t),this.callbacks.onLightChange(t)}get lightColor(){return this._lightColor}applyLightFromChat(t){t!==this._lightColor&&(this._lightColor=t,this._updateLightBtns(t))}async loadData(){await this._loadWeather(),this._refreshTimer=setInterval(()=>this._loadWeather(),30*60*1e3),this._pollLightStatus(),this._lightPollTimer=setInterval(()=>this._pollLightStatus(),5e3)}async _loadWeather(){var t,e;try{const s=await w(this._weatherCity);this._renderWeather(s),(e=(t=this.callbacks).onWeatherUpdate)==null||e.call(t,s)}catch(s){console.warn("[sidebar] 天气加载失败:",s),this._weatherTempEl.textContent="--°",this._weatherDescEl.textContent="天气不可用"}}_renderWeather(t){if(t.error){this._weatherTempEl.textContent="--°",this._weatherDescEl.textContent=t.error;return}this._weatherCityEl.textContent=`📍 ${t.city}`,this._weatherTempEl.textContent=`${t.temperature}°`,this._weatherDescEl.textContent=t.weather_desc,this._weatherHumidityEl.textContent=`${t.humidity}%`,this._weatherWindEl.textContent=`${t.wind_speed||"--"}`}setWeatherCity(t){this._weatherCity=t,this._loadWeather()}get weatherCity(){return this._weatherCity}destroy(){this._refreshTimer&&clearInterval(this._refreshTimer),this._lightPollTimer&&clearInterval(this._lightPollTimer)}async _pollLightStatus(){try{const e=(await B()).color;e&&e!=="unknown"&&e!==this._lightColor&&(this._lightColor=e,this._updateLightBtns(e),this.callbacks.onLightChange(e))}catch(t){console.warn("[sidebar] 灯光状态轮询失败:",t)}try{const t=await k();this._camDotEl.classList.toggle("online",t.online),this._camStatusEl.textContent=t.online?"在线":"离线"}catch{this._camDotEl.classList.remove("online"),this._camStatusEl.textContent="未连接"}}_toggleCameraStream(){this._camStreaming=!this._camStreaming,this._camStreaming?(this._camImgEl.src=b(),this._camViewEl.classList.add("active"),this._camToggleBtn.textContent="⏹ 暂停画面",this._camToggleBtn.classList.add("active")):(this._camImgEl.removeAttribute("src"),this._camViewEl.classList.remove("active"),this._camToggleBtn.textContent="▶ 开启实时画面",this._camToggleBtn.classList.remove("active"),this._closeCameraLightbox())}_openCameraLightbox(){this._camStreaming||this._toggleCameraStream(),this._camLightboxImgEl.src=this._camImgEl.src||b(),this._camLightboxEl.classList.add("open")}_closeCameraLightbox(){this._camLightboxEl.classList.remove("open"),this._camLightboxImgEl.removeAttribute("src")}}class A{constructor(t={}){this.callbacks=t,this._sending=!1,this._recording=!1,this._autoSpeak=!0,this._currentAudio=null,this._recognition=null,this._voiceTimer=null,this._speakingMsgEl=null,this._sessionId=this._genSessionId();const e=this.element=document.createElement("div");e.id="chat-dialog",e.innerHTML=`
      <div class="chat-header">
        <span class="online-dot"></span>
        🐟 大肥鱼
      </div>
      <div class="chat-messages" id="cd-messages">
        <div class="msg ai">
          <div class="msg-label">大肥鱼</div>
          你好呀！欢迎使用大肥鱼控制系统，我是大肥鱼，请问有什么可以帮你的？😊
        </div>
      </div>
      <div class="chat-input-area">
        <button class="btn-voice" id="cd-voice" title="按住说话">🎤</button>
        <button class="btn-tts-toggle" id="cd-tts-toggle" title="朗读模式：开">🔊</button>
        <input type="text" id="cd-input" placeholder="输入消息..." autocomplete="off">
        <button id="cd-send">📨 发送</button>
      </div>
    `,this._messagesEl=e.querySelector("#cd-messages"),this._inputEl=e.querySelector("#cd-input"),this._sendBtn=e.querySelector("#cd-send"),this._voiceBtn=e.querySelector("#cd-voice"),this._ttsToggleBtn=e.querySelector("#cd-tts-toggle"),this._bindEvents()}_genSessionId(){return"web_"+Math.random().toString(36).slice(2,10)}_bindEvents(){this._sendBtn.addEventListener("click",()=>this._send()),this._inputEl.addEventListener("keydown",t=>{t.key==="Enter"&&this._send()}),this._voiceBtn.addEventListener("mousedown",t=>{t.preventDefault(),this._startRecording()}),this._voiceBtn.addEventListener("mouseup",()=>this._stopRecording()),this._voiceBtn.addEventListener("mouseleave",()=>this._stopRecording()),this._voiceBtn.addEventListener("touchstart",t=>{t.preventDefault(),this._startRecording()}),this._voiceBtn.addEventListener("touchend",t=>{t.preventDefault(),this._stopRecording()}),this._messagesEl.addEventListener("click",t=>{var i,a;const e=(a=(i=t.target).closest)==null?void 0:a.call(i,".btn-speak");if(!e)return;const s=e.closest(".msg.ai");s&&this._toggleSpeak(s,e)}),this._ttsToggleBtn.addEventListener("click",()=>{this._autoSpeak=!this._autoSpeak,this._autoSpeak||(this._currentAudio&&(this._currentAudio.pause(),this._currentAudio=null),this._speakingMsgEl=null,this._updateSpeakBtns(null)),this._updateTtsToggle()})}_startRecording(){if(this._recording)return;this._currentAudio&&(this._currentAudio.pause(),this._currentAudio=null),this._speakingMsgEl=null,this._updateSpeakBtns(null);const t=window.SpeechRecognition||window.webkitSpeechRecognition;if(!t){alert("当前浏览器不支持语音识别，请使用 Chrome 或 Edge");return}const e=new t;e.lang="zh-CN",e.interimResults=!0,e.maxAlternatives=1;let s="";e.onresult=i=>{let a="";for(let o=i.resultIndex;o<i.results.length;o++)i.results[o].isFinal?s+=i.results[o][0].transcript:a+=i.results[o][0].transcript;this._inputEl.value=s+a},e.onerror=i=>{console.error("[语音] 识别错误:",i.error),this._cleanup()},e.onend=()=>{this._cleanup(),this._inputEl.value.trim()&&this._send()},e.start(),this._recognition=e,this._recording=!0,this._voiceBtn.textContent="⏹",this._voiceBtn.classList.add("recording"),this._inputEl.placeholder="🎤 正在聆听...",this._voiceTimer=setTimeout(()=>{this._recording&&this._stopRecording()},15e3)}_stopRecording(){if(this._recognition)try{this._recognition.stop()}catch{}}_cleanup(){this._voiceTimer&&(clearTimeout(this._voiceTimer),this._voiceTimer=null),this._recognition=null,this._recording=!1,this._voiceBtn.textContent="🎤",this._voiceBtn.classList.remove("recording"),this._inputEl.placeholder="输入消息..."}async _send(){var s,i,a,o,r,c,n,d;const t=this._inputEl.value.trim();if(!t||this._sending)return;this._sending=!0,this._inputEl.value="",this._sendBtn.disabled=!0,this._sendBtn.textContent="⏳...",this._appendMessage("user",t);const e=this._appendMessage("ai","...");this._scrollBottom();try{const h=await C([{role:"user",content:t}]);h.emotion&&((i=(s=this.callbacks).onEmotion)==null||i.call(s,h.emotion)),h.action&&((o=(a=this.callbacks).onAction)==null||o.call(a,h.action)),h.light!==void 0&&h.light!==null&&((c=(r=this.callbacks).onLightState)==null||c.call(r,h.light));const u=h.content||"(AI 回复为空)";e.querySelector(".msg-text").textContent=u,(d=(n=this.callbacks).onReply)==null||d.call(n,u);const y=e.querySelector(".msg-content");if(y){const _=document.createElement("button");_.className="btn-speak",_.title="朗读/停止",_.textContent="🔊",y.appendChild(_)}this._autoSpeak&&this._speak(u,e)}catch(h){e.querySelector(".msg-text").textContent="抱歉，AI 服务暂时不可用，请稍后再试 😥",console.error("[chat] 发送失败:",h)}finally{this._sending=!1,this._sendBtn.disabled=!1,this._sendBtn.textContent="📨 发送",this._inputEl.focus(),this._scrollBottom()}}_appendMessage(t,e){const s=document.createElement("div");return s.className=`msg ${t}`,t==="ai"?s.innerHTML=`
        <div class="msg-label">大肥鱼</div>
        <div class="msg-content">
          <span class="msg-text">${e}</span>
        </div>
      `:s.innerHTML=`
        <div class="msg-label">我</div>
        <span class="msg-text">${e}</span>
      `,this._messagesEl.appendChild(s),s}_toggleSpeak(t,e){var i;if(this._speakingMsgEl===t){this._currentAudio&&(this._currentAudio.pause(),this._currentAudio=null),this._speakingMsgEl=null,this._updateSpeakBtns(null);return}const s=((i=t.querySelector(".msg-text"))==null?void 0:i.textContent)||"";s&&this._speak(s,t)}_speak(t,e){this._currentAudio&&(this._currentAudio.pause(),this._currentAudio=null);const s=t.replace(/[\u{1F000}-\u{1FFFF}]|[\u{2600}-\u{27BF}]|[\u{FE00}-\u{FE0F}]|\u{200D}/gu,"").replace(/\s+/g," ").trim();s&&L(s).then(i=>{const a=new Blob([i],{type:"audio/mpeg"}),o=URL.createObjectURL(a),r=new Audio(o);this._currentAudio=r,r.onplay=()=>{this._speakingMsgEl=e||null,this._updateSpeakBtns(e||null)},r.onended=r.onerror=()=>{this._speakingMsgEl=null,this._updateSpeakBtns(null),URL.revokeObjectURL(o),this._currentAudio=null},r.play()}).catch(i=>{console.error("[TTS] 失败:",i)})}_updateSpeakBtns(t){this._messagesEl.querySelectorAll(".btn-speak").forEach(e=>{const s=e.closest(".msg.ai");e.textContent=s===t?"🔇":"🔊"})}_updateTtsToggle(){this._autoSpeak?(this._ttsToggleBtn.textContent="🔊",this._ttsToggleBtn.title="朗读模式：开（点击关闭）",this._ttsToggleBtn.classList.remove("tts-off")):(this._ttsToggleBtn.textContent="🔇",this._ttsToggleBtn.title="朗读模式：关（点击开启）",this._ttsToggleBtn.classList.add("tts-off"))}_scrollBottom(){this._messagesEl.scrollTop=this._messagesEl.scrollHeight}addAiMessage(t){this._appendMessage("ai",t),this._scrollBottom()}addPetSyncMessage(t,e){const s=this._appendMessage(t,e),i=s.querySelector(".msg-label");if(i&&(i.textContent=t==="ai"?"大肥鱼 · 桌宠":"我 · 桌宠"),t==="ai"){const a=s.querySelector(".msg-content");if(a){const o=document.createElement("button");o.className="btn-speak",o.title="朗读/停止",o.textContent="🔊",a.appendChild(o)}this._autoSpeak&&this._speak(e,s)}this._scrollBottom()}focus(){this._inputEl.focus()}destroy(){}}M();function p(l){fetch("/api/pet/action",{method:"POST",headers:g({"Content-Type":"application/json"}),body:JSON.stringify(l)}).catch(()=>{})}function I(l){fetch("/api/pet/say",{method:"POST",headers:g({"Content-Type":"application/json"}),body:JSON.stringify({text:l})}).catch(()=>{})}function q(l){const t=document.getElementById("auth-modal"),e=document.getElementById("auth-user"),s=document.getElementById("auth-input"),i=document.getElementById("auth-err"),a=document.getElementById("auth-submit"),o=document.getElementById("btn-auth"),r=(n="")=>{e.value=localStorage.getItem("dafeiyu_user")||"",s.value="",i.textContent=n,t.classList.add("open"),setTimeout(()=>e.value?s.focus():e.focus(),50)},c=async()=>{const n=e.value.trim(),d=s.value.trim();if(!n||!d){i.textContent="请输入账号和密码";return}i.textContent="登录验证中...";try{const h=await fetch("/api/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:n,password:d})}),u=await h.json().catch(()=>({}));if(!h.ok||!u.ok){i.textContent=u.detail||"账号或密码错误";return}localStorage.setItem("dafeiyu_user",n),S(u.token||d),t.classList.remove("open"),l()}catch{i.textContent="无法连接后端服务"}};a.addEventListener("click",()=>void c()),e.addEventListener("keydown",n=>{n.key==="Enter"&&s.focus()}),s.addEventListener("keydown",n=>{n.key==="Enter"&&c()}),o.addEventListener("click",()=>r()),window.addEventListener("dafeiyu-auth-required",()=>{t.classList.contains("open")||r("请先登录以使用控制功能")})}async function M(){const l=document.getElementById("main-area"),t=document.getElementById("ambient-bg"),e=document.getElementById("chat-stage"),s=document.getElementById("btn-tb"),i=document.getElementById("tb-stage"),a=document.getElementById("tb-frame");s&&i&&a&&s.addEventListener("click",()=>{const n=!i.classList.contains("open");n&&!a.src&&(a.src="/api/thingsboard"),i.classList.toggle("open",n),s.classList.toggle("active",n),s.textContent=n?"🐟 返回控制面板":"📡 ThingsBoard Lite"});const o=n=>{t.style.filter=n==="off"?"brightness(0.25)":"brightness(1)"},r=new T({onLightChange(n){o(n),p({light:n})}});l.insertBefore(r.element,e),r.loadData();const c=new A({onEmotion(n){p({action:n})},onAction(n){p({action:n})},onWeatherData(n){r.setWeatherCity(n.city)},onLightState(n){r.applyLightFromChat(n),o(n),p({light:n})},onReply(n){I(n)}});e.appendChild(c.element),q(()=>{r.loadData()}),P(c)}function P(l){let t=!1;const e=new Set,s=(a,o)=>{const r=(a.content??a.text??"").trim(),c=a.ts??a.time??"";return`${a.role??""}|${c}|${r}|${c?"":o}`},i=async()=>{try{const a=await fetch("/api/pet/chat-history?rounds=10",{headers:g()});if(!a.ok)return;const o=await a.json();if(!o.ok||!Array.isArray(o.messages))return;const r=o.messages;if(!t){r.forEach((c,n)=>e.add(s(c,n))),t=!0;return}for(let c=0;c<r.length;c++){const n=r[c],d=s(n,c);if(e.has(d))continue;e.add(d);const h=(n.content??n.text??"").trim();if(!h)continue;const u=n.role==="user"?"user":"ai";l.addPetSyncMessage(u,h)}}catch{}};i(),window.setInterval(i,2500)}
