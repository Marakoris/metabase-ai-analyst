(function(){
if(document.querySelector(".ai-btn"))return;

var css = `
.ai-btn{position:fixed;bottom:20px;right:20px;padding:15px 25px;background:linear-gradient(135deg,#667eea,#764ba2);color:white;border:none;border-radius:8px;cursor:pointer;z-index:999999;font-size:16px}
.ai-panel{position:fixed;top:0;right:-450px;width:430px;height:100%;background:#fff;box-shadow:-4px 0 20px rgba(0,0,0,0.2);transition:right 0.3s;z-index:999999;display:flex;flex-direction:column}
.ai-panel.open{right:0}
.ai-hdr{padding:15px 20px;background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;font-weight:bold}
.ai-close{float:right;background:none;border:none;color:#fff;font-size:20px;cursor:pointer}
.ai-body{padding:15px;overflow-y:auto;flex:1;font-size:14px;line-height:1.7}
.ai-msg{margin-bottom:15px;padding:12px;border-radius:8px;white-space:pre-wrap}
.ai-msg.assistant{background:#f0f4ff}
.ai-msg.user{background:#e8f5e9}
.ai-hints{display:flex;flex-wrap:wrap;gap:8px;margin-top:15px}
.ai-hint{padding:8px 14px;background:#eef;border:1px solid #dde;border-radius:18px;cursor:pointer;font-size:13px;transition:all 0.2s}
.ai-hint:hover{background:#ddf;transform:scale(1.02)}
.ai-input{display:flex;padding:12px;border-top:1px solid #eee;background:#fafafa}
.ai-input input{flex:1;padding:12px;border:1px solid #ddd;border-radius:20px;margin-right:10px;font-size:14px}
.ai-input button{padding:12px 20px;background:#667eea;color:#fff;border:none;border-radius:20px;cursor:pointer;font-size:14px}
`;

var style = document.createElement("style");
style.textContent = css;
document.head.appendChild(style);

var btn = document.createElement("button");
btn.className = "ai-btn";
btn.textContent = "AI Анализ";
document.body.appendChild(btn);

var panel = document.createElement("div");
panel.className = "ai-panel";
panel.innerHTML = '<div class="ai-hdr"><button class="ai-close">✕</button> AI Аналитик</div><div class="ai-body" id="ai-chat"></div><div class="ai-input"><input id="ai-q" placeholder="Задайте вопрос..."><button id="ai-send">➤</button></div>';
document.body.appendChild(panel);

var chat = document.getElementById("ai-chat");
var currentId = null;
var currentType = null;

panel.querySelector(".ai-close").onclick = function(){
    panel.classList.remove("open");
};

function addMsg(text, role){
    var d = document.createElement("div");
    d.className = "ai-msg " + role;
    d.textContent = text;
    chat.appendChild(d);
    chat.scrollTop = chat.scrollHeight;
    return d;
}

function addHints(hints){
    if(!hints || hints.length === 0) return;
    var h = document.createElement("div");
    h.className = "ai-hints";
    hints.forEach(function(t){
        var b = document.createElement("button");
        b.className = "ai-hint";
        b.textContent = t;
        b.onclick = function(){ askQ(t); };
        h.appendChild(b);
    });
    chat.appendChild(h);
    chat.scrollTop = chat.scrollHeight;
}

function askQ(q){
    addMsg(q, "user");
    var loading = addMsg("Думаю...", "assistant");

    var url = currentType === "dashboard"
        ? "/api/ai/dashboard/" + currentId + "/question"
        : "/api/ai/analyze/" + currentId + "/question";

    fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question: q})
    })
    .then(function(r){ return r.json(); })
    .then(function(d){
        loading.textContent = d.success ? d.analysis : "Ошибка: " + (d.error || "unknown");
        if(d.success && d.hints) addHints(d.hints);
    })
    .catch(function(e){
        loading.textContent = "Ошибка сети: " + e.message;
    });
}

document.getElementById("ai-send").onclick = function(){
    var input = document.getElementById("ai-q");
    var q = input.value.trim();
    if(q){
        input.value = "";
        askQ(q);
    }
};

document.getElementById("ai-q").onkeypress = function(e){
    if(e.key === "Enter"){
        document.getElementById("ai-send").click();
    }
};

function parseUrl(){
    var u = location.href;

    var d = u.indexOf("dashboard/");
    if(d !== -1){
        var rest = u.substring(d + 10);
        var id = rest.split("-")[0].split("/")[0].split("?")[0];
        if(id && !isNaN(id)) return { type: "dashboard", id: id };
    }

    var q = u.indexOf("question/");
    if(q !== -1){
        var rest = u.substring(q + 9);
        var id = rest.split("-")[0].split("/")[0].split("?")[0];
        if(id && !isNaN(id)) return { type: "card", id: id };
    }

    var m = u.indexOf("model/");
    if(m !== -1){
        var rest = u.substring(m + 6);
        var id = rest.split("-")[0].split("/")[0].split("?")[0];
        if(id && !isNaN(id)) return { type: "card", id: id };
    }

    return null;
}

btn.onclick = function(){
    var parsed = parseUrl();

    if(!parsed){
        chat.innerHTML = '<div class="ai-msg assistant">Откройте карточку или дашборд для анализа</div>';
        panel.classList.add("open");
        return;
    }

    currentId = parsed.id;
    currentType = parsed.type;

    var label = currentType === "dashboard" ? "дашборд" : "карточку";
    chat.innerHTML = '<div class="ai-msg assistant">Анализирую ' + label + ' #' + currentId + '...</div>';
    panel.classList.add("open");

    var url = currentType === "dashboard"
        ? "/api/ai/dashboard/" + currentId
        : "/api/ai/analyze/" + currentId;

    fetch(url)
    .then(function(r){ return r.json(); })
    .then(function(d){
        chat.innerHTML = "";
        if(d.success){
            var info = currentType === "dashboard" && d.cards_count
                ? "(карточек: " + d.cards_count + ")\n\n"
                : "";
            addMsg(info + d.analysis, "assistant");
            if(d.hints) addHints(d.hints);
        } else {
            addMsg("Ошибка: " + (d.error || "unknown"), "assistant");
        }
    })
    .catch(function(e){
        chat.innerHTML = '<div class="ai-msg assistant">Ошибка сети: ' + e.message + '</div>';
    });
};
})();
