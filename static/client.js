(() => {
  const $ = id => document.getElementById(id);
  let ws=null, playerId=null, state=null, selectedTarget=null, timerInterval=null, timerEnd=0;
  const screens=['entry','lobby','game','gameOver'];
  function show(name){screens.forEach(s=>$(s).classList.toggle('hidden',s!==name));}
  function toast(message){const el=$('toast');el.textContent=message;el.classList.remove('hidden');setTimeout(()=>el.classList.add('hidden'),2800);}
  function connect(){
    const scheme=location.protocol==='https:'?'wss':'ws';
    ws=new WebSocket(`${scheme}://${location.host}/ws`);
    ws.onopen=()=>{$('connection').textContent='● Connected';$('connection').className='connection online';toast('Connected to MafiaNet');};
    ws.onmessage=e=>{try{handle(JSON.parse(e.data));}catch(err){console.error('Bad server message',err);}};
    ws.onclose=()=>{$('connection').textContent='● Disconnected';$('connection').className='connection offline';toast('Connection lost. Refresh to reconnect.');};
    ws.onerror=()=>toast('Connection error');
  }
  function send(obj){if(ws&&ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(obj));else toast('Not connected to server');}
  function handle(msg){
    switch(msg.type){
      case 'joined':playerId=msg.player_id;show('lobby');$('lobbyCode').textContent=msg.room;break;
      case 'lobby':$('lobbyCode').textContent=msg.room;$('gameCode').textContent=msg.room;renderPlayers(msg.players,'lobbyPlayers');$('playerCount').textContent=`${msg.players.length} / 10`;$('startButton').disabled=msg.players.length<4||msg.host!==playerId;show('lobby');break;
      case 'state':state=msg.state;renderState();break;
      case 'chat':appendChat(msg.name,msg.text,msg.channel);break;
      case 'event':appendEvent(msg.text);break;
      case 'private':appendEvent('PRIVATE · '+msg.text,true);break;
      case 'error':toast(msg.message);break;
      case 'game_over':renderGameOver(msg);break;
    }
  }
  function renderPlayers(players,container){
    const el=$(container);el.innerHTML='';
    players.forEach(p=>{const row=document.createElement('div');row.className='player'+(p.alive===false?' dead':'');const av=document.createElement('span');av.className='avatar';av.textContent=p.name.slice(0,1).toUpperCase();const name=document.createElement('span');name.textContent=p.name;row.append(av,name);if(p.is_you){const you=document.createElement('span');you.className='you';you.textContent='YOU';row.append(you);}el.append(row);});
  }
  const roles={mafia:['♜','Mafia','Eliminate the town without being discovered. Choose a victim each night.'],doctor:['✚','Doctor','Protect one player each night. Your choice can save them from the Mafia.'],detective:['⌕','Detective','Investigate one player each night to discover whether they are Mafia.'],villager:['♙','Villager','You have no night action. Listen carefully, discuss and vote.']};
  function renderState(){
    if(!state)return;show('game');$('gameCode').textContent=state.room;document.body.classList.toggle('night',state.phase==='night');
    startCountdown(state.seconds_left||0);
    const phase=state.phase;$('phaseEyebrow').textContent=phase==='night'?'DARKNESS COVERS THE CITY':phase==='day'?'THE CITY AWAKENS':phase==='vote'?'THE PEOPLE DECIDE':'GAME IN PROGRESS';$('phaseTitle').textContent=phase==='night'?'Night phase':phase==='day'?'Discussion phase':phase==='vote'?'Voting phase':phase;
    const role=roles[state.role]||['?','Waiting…','Your role will appear here.'];$('roleIcon').textContent=role[0];$('roleName').textContent=role[1];$('roleDescription').textContent=role[2];$('allies').textContent=state.mafia_allies?.length?'Mafia teammates: '+state.mafia_allies.join(', '):'';
    renderPlayers(state.players,'gamePlayers');$('aliveCount').textContent=state.players.filter(p=>p.alive).length+' alive';
    const targets=$('actionTargets');targets.innerHTML='';selectedTarget=null;
    const canAct=state.can_act, canVote=state.can_vote;
    $('actionTitle').textContent=phase==='night'?'Night action':phase==='vote'?'Cast your vote':'Your move';
    $('actionHint').textContent=phase==='night'?(canAct?'Select a target':'You have no night action'):(canVote?'Choose who to eliminate':'Wait for the next phase');
    const eligible=state.players.filter(p=>p.alive&&p.id!==playerId);
    if(canAct||canVote){eligible.forEach(p=>{const b=document.createElement('button');b.className='target';b.textContent=p.name;b.onclick=()=>{targets.querySelectorAll('button').forEach(x=>x.classList.remove('selected'));b.classList.add('selected');selectedTarget=p.id;send(canVote?{type:'vote',target:p.id}:{type:'action',target:p.id});targets.querySelectorAll('button').forEach(x=>x.disabled=true);};targets.append(b);});}
    else {const note=document.createElement('span');note.className='muted';note.textContent=phase==='night'?'Your role is asleep.': 'No action available right now.';targets.append(note);}
    $('chatMode').textContent=phase==='night'&&state.role==='mafia'?'MAFIA CHANNEL':'PUBLIC';
  }
  function startCountdown(seconds){
    if(timerInterval)clearInterval(timerInterval);
    timerEnd=Date.now()+seconds*1000;
    const tick=()=>{const left=Math.max(0,Math.ceil((timerEnd-Date.now())/1000));$('phaseTimer').textContent=`${String(Math.floor(left/60)).padStart(2,'0')}:${String(left%60).padStart(2,'0')}`;};
    tick();timerInterval=setInterval(tick,250);
  }
  function appendChat(name,text,channel){const line=document.createElement('div');line.className='chat-line '+(channel==='mafia'?'mafia':'');const sender=document.createElement('span');sender.className='sender';sender.textContent=name+': ';line.append(sender,document.createTextNode(text));$('chatLog').append(line);$('chatLog').scrollTop=$('chatLog').scrollHeight;}
  function appendEvent(text,privateMsg=false){const line=document.createElement('div');line.className='event-item';line.textContent=(privateMsg?'🔒 ':'')+text;$('eventLog').prepend(line);}
  function renderGameOver(msg){show('gameOver');document.body.classList.remove('night');const town=msg.winner==='town';$('winnerIcon').textContent=town?'♙':'♜';$('winnerTitle').textContent=town?'The town survives':'The Mafia wins';$('winnerText').textContent=town?'The Mafia has been eliminated. The city is safe… for now.':'The Mafia has taken control of the city.';$('finalRoles').innerHTML='';msg.players.forEach(p=>{const el=document.createElement('div');el.className='final-role';el.textContent=p.name;const small=document.createElement('small');small.textContent=p.role.toUpperCase()+(p.alive?' · SURVIVED':' · ELIMINATED');el.append(small);$('finalRoles').append(el);});}
  $('joinForm').addEventListener('submit',e=>{e.preventDefault();if(!ws||ws.readyState!==WebSocket.OPEN){connect();setTimeout(()=>sendJoin(),250);return;}sendJoin();});
  function sendJoin(){send({type:'join',name:$('nickname').value.trim(),room:$('roomCode').value.trim()});}
  $('startButton').onclick=()=>send({type:'start'});
  $('chatForm').addEventListener('submit',e=>{e.preventDefault();const text=$('chatInput').value.trim();if(text){const channel=state?.phase==='night'&&state.role==='mafia'?'mafia':'public';send({type:'chat',text,channel});$('chatInput').value='';}});
  $('lobbyButton').onclick=()=>send({type:'return_lobby'});
  connect();
})();
