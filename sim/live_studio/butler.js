export function attachButler(ws,mode) {
  const $ = id => document.getElementById(id);
  const input = $('command'), log = $('dialogue'), voice = $('voice'), mute = $('mute');
  const synth = window.speechSynthesis;
  let muted = true, waiting = false, listening = false;
  function show(text, kind='note') {
    const row = document.createElement('div');
    row.className = kind;
    row.textContent = text;
    log.append(row);
    while (log.children.length > 30) log.firstElementChild.remove();
    log.scrollTop = log.scrollHeight;
  }
  function busy(value) {
    waiting = value;
    $('send-command').disabled = value || ws.readyState !== 1;
    $('send-command').textContent = value ? '稍候' : '发送';
  }
  const modes = {local:'本地 Mock',cloud:'云端对话',fallback:'云端不可用 · 本地'};
  $('brain').textContent=modes[mode];
  busy(false);
  ws.addEventListener('open',()=>busy(false));
  ws.addEventListener('close',()=>{
    busy(false);
    $('conn-dot').textContent = '● 离线';
    $('conn-dot').style.color = '#b45309';
    show('连接已断开，请刷新页面。');
  });
  $('command-form').onsubmit = e => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || waiting || ws.readyState !== 1) return;
    if (listening) rec.stop();
    synth?.cancel();
    ws.send(JSON.stringify({type:'chat',text}));
    show(text,'mine');
    input.value = '';
    busy(true);
  };
  $('butler-fold').onclick = () => {
    const folded = $('butler').classList.toggle('folded');
    $('butler-fold').textContent = folded ? '展开' : '收起';
    $('butler-fold').setAttribute('aria-expanded',String(!folded));
    if (!folded) log.scrollTop=log.scrollHeight;
  };
  mute.disabled = !synth || !window.SpeechSynthesisUtterance;
  mute.onclick = () => {
    muted = !muted;
    if (muted) synth.cancel();
    mute.textContent = muted ? '静音' : '播报中';
    mute.setAttribute('aria-pressed',String(!muted));
  };
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const rec = Speech ? new Speech() : null;
  if (rec) {
    rec.lang='zh-CN';
    rec.onresult = e => {
      input.value = e.results[0][0].transcript.slice(0,500);
      input.focus();
    };
    rec.onerror = e => show(e.error==='not-allowed' ? '麦克风未授权，可继续打字。' : '没听清，请重试或打字。');
    rec.onend = () => { listening=false;voice.textContent='语音'; };
    voice.onclick = () => {
      if (listening) return rec.stop();
      synth?.cancel();
      try {rec.start();listening=true;voice.textContent='停止';}
      catch {show('语音输入暂不可用，请打字。');}
    };
  } else {
    voice.disabled=true;voice.title='当前浏览器不支持语音输入';
  }
  return msg => {
    if (!msg.reminder) {
      busy(false);
      $('brain').textContent=modes[msg.mode];
    } else if ($('butler').classList.contains('folded')) $('butler-fold').click();
    show(msg.reply,'answer');
    $('gesture').textContent=msg.label;
    if (!muted && !listening && synth) {
      synth.cancel();
      const speech = new SpeechSynthesisUtterance(msg.reply);
      speech.lang = 'zh-CN';
      synth.speak(speech);
    }
  };
}
