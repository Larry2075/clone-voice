(() => {
  const box = document.querySelector('[data-kaikou-stage]');
  if (!box) return;
  const stage = box.dataset.kaikouStage;
  const isEn = () => document.documentElement.lang.startsWith('en');
  const tr = (zh, en) => isEn() ? en : zh;
  const names = {
    record: ['准备盲听音色', 'prepare the blind audition'],
    audition: ['生成整段试听', 'generate the voice sample'],
    sample: ['试听改稿', 'review the wording'],
    compare: ['制作成品', 'master the narration']
  };
  const controls = {
    record: [['done','确认录完','Confirm recordings']],
    sample: [['ok','声音可以，继续','Approve voice'],['revise','需要调整','Request changes']],
    compare: [['A','用 A 原版','Use A'],['B','用 B 新版','Use B']],
    final: [['done','确认完成','Finish'],['revise','需要调整','Request changes']]
  };
  const style = document.createElement('style');
  style.textContent = '[data-kaikou-stage]:not([hidden]){display:block;padding:15px 18px;border:1px solid #b4c6b9;border-left:5px solid #326558;border-radius:9px;background:#f0f5ed;color:#283c33;margin:14px 0;scroll-margin-top:16px}[data-kaikou-stage] .kh-title{display:block;font:bold 17px/1.5 -apple-system,sans-serif}[data-kaikou-stage] .kh-hint{font:14px/1.6 -apple-system,sans-serif;color:#435348;margin:3px 0 8px}[data-kaikou-stage] .kh-links{display:flex;align-items:center;gap:8px;flex-wrap:wrap}[data-kaikou-stage] .kh-btn{display:inline-block;text-decoration:none;padding:7px 13px;border-radius:7px;border:1px solid #527063;color:#264c41;background:#fffdf6;font:600 14px/1.45 -apple-system,sans-serif;cursor:pointer}[data-kaikou-stage] .kh-primary{background:#285a50;color:white}';
  document.head.append(style);
  const title = document.createElement('strong');
  title.className='kh-title';
  const hint = document.createElement('p');
  hint.className='kh-hint';
  const links = document.createElement('div');
  links.className='kh-links';
  box.replaceChildren(title,hint,links);
  box.setAttribute('aria-live','polite');
  let state, lastView='', busy=false, requestId=0, fresh=false;
  let failure='';
  const originalTitle=document.title;
  function button(label, href, click, primary=false) {
    const b = document.createElement(href ? 'a' : 'button');
    b.textContent=label;
    b.className='kh-btn'+(primary?' kh-primary':'');
    if (href) b.href=href;
    else {b.type='button'; b.onclick=click; b.disabled=busy;}
    links.append(b);
  }
  async function rpc(action, data) {
    const options=data?{method:'PUT',headers:{'Content-Type':'application/json','X-Kaikou':'1'},body:JSON.stringify(data)}:{};
    const r=await fetch('/_kaikou/'+stage+'/'+action,{cache:'no-store',...options});
    if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(err.error || String(r.status))}
    return r.json();
  }
  function paint() {
    const view=JSON.stringify([state,failure,busy,isEn()]);
    if(view===lastView) return;
    lastView=view;
    links.replaceChildren();
    if(!state) {
      title.textContent=tr('正在连接本机工作台…','Connecting to the local workspace…');
      hint.textContent=failure;
      return;
    }
    const {choice,received,waiting,next,ready,chat}=state;
    const done=stage==='final'&&choice==='done';
    const step=names[stage]?.[isEn()?1:0];
    if(choice){
      const labels={record:tr('录音已确认','Recordings confirmed'),audition:tr('音色已选定','Voice selected'),sample:tr('试听意见已保存','Feedback saved'),compare:tr('已选 '+choice+' 版','Version '+choice+' selected'),final:tr('本次配音已完成','Narration complete')};
      title.textContent=choice==='revise'?tr('已选「需要调整」','Changes requested'):labels[stage];
      if(next){
        hint.textContent=tr('下一步已准备好。','The next step is ready.');
        if (document.hidden) document.title=tr('下一步已就绪 · ','Next step ready · ')+originalTitle;
        button(tr('打开下一步','Open next step'),next,null,true);
        if(fresh){fresh=false;location.assign(next)}
      } else if(done) {
        hint.textContent=tr('成品可以在上方播放或下载。','You can play or download the finished audio above.');
      } else if(choice==='revise'){
        hint.textContent=tr('回到这次聊天，告诉我具体想改哪里。','Return to this chat and describe the change.');
      } else if(received||waiting){
        hint.textContent=tr('下一步会'+step+'。准备好后这里会出现入口。','Next, we will '+step+'. The link will appear here when ready.');
        if(received&&!waiting) hint.textContent+=tr('若聊天已停止，点下方按钮发「继续」。',' If the chat has stopped, return below and send “continue”.');
      } else {
        hint.textContent=tr('下一步是'+step+'。回到本次聊天，发「继续」就能接着做。','Next, '+step+'. Return to this chat and send “continue” to resume.');
      }
      if(chat)button(tr('回到本次聊天','Return to this chat'),chat,null,!next&&!done);
    } else {
      const intros={record:tr('必录内容已保存','Required recordings saved'),sample:tr('听完后，确认这版声音','Confirm the voice after listening'),compare:tr('听完后，选用一个版本','Choose a version after listening'),final:tr('成品听完了？','Finished listening?')};
      title.textContent=intros[stage]||tr('正在读取选择…','Reading your selection…');
      hint.textContent=waiting?tr('我正在等你的选择，点一下就会继续。','I’m waiting for your choice. Confirm here to continue.'):
        tr('在这里确认即可保存。','Confirm here to save your choice.');
      if(ready)for(const [value,zh,en] of controls[stage]||[])button(tr(zh,en),null,()=>confirmChoice(value),value!=='revise');
      if(chat && !ready)button(tr('回到本次聊天','Return to this chat'),chat);
    }
    if(failure) hint.textContent=failure;
  }
  async function confirmChoice(choice) {
    if(busy||!state||state.choice)return;
    busy=true;++requestId;failure='';paint();
    try{state=await rpc('confirm',{version:state.version,choice});fresh=true}
    catch(e){failure=tr('确认未完成，请重试。','Could not confirm. Please retry. ')+e.message}
    finally{busy=false;paint()}
  }
  async function refresh() {
    if(busy||box.hidden)return;
    const id=++requestId;
    try{
      const updated=await rpc('state');
      if(id!==requestId)return;
      state=updated;failure='';paint();
    }catch(e){
      if(id!==requestId)return;
      failure=tr('本机工作台未连接。回到聊天发「继续」，可以恢复。','Workspace disconnected. Return to the chat and send “continue”.');paint();
    }
  }
  box.addEventListener('kaikou-visible',e=>{if(e.detail?.fresh)fresh=true;refresh()});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden){document.title=originalTitle;refresh()}});
  refresh();
  setInterval(refresh,1800);
})();
