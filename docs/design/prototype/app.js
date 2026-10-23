'use strict';

// All stories and analysis are authored demonstration material, not real reporting.
const photos = {
  city: {src:'assets/city.jpg', alt:'夜幕下的城市天际线，示意配图', credit:'CHUTTERSNAP / Unsplash'},
  solar: {src:'assets/solar.jpg', alt:'户外太阳能电池板，示意配图', credit:'Thomas Coker / Unsplash'},
  earth: {src:'assets/earthrise.jpg', alt:'阿波罗10号拍摄的月球地平线上方地球，历史示意配图', credit:'NASA / Apollo 10 · 1969'}
};
const articles = [
  {id:1,topic:'科技',source:'示例科技媒体 A',media:'image',photo:'city',
    title:'The invisible infrastructure shaping our digital world',
    summary:'Beyond the skyline, networks and computing systems quietly shape the way we live. A closer look at the questions behind the technology.',
    reason:'匹配科技兴趣 · 补充基础设施视角',
    body:[
      'This fictional reading sample explores the networks and computing infrastructure behind everyday digital services. A city skyline is used as an illustrative photograph, not as evidence of a particular project.',
      'The sample compares possible trade-offs between response time, energy use, and reliability. A faster response in one test setup does not establish better performance in every setting.',
      'No independent measurements or real project results are supplied in this demonstration. Any conclusion about a specific system would require its original methods and data.'
    ], takeaway:'示例讨论数字基础设施，以及速度、能耗和可靠性之间的取舍。',
    reported:'正文提出了比较维度，没有提供真实项目的测量结果。',
    uncertainty:'没有独立测量或真实数据，不能据此判断某个系统表现更好。',
    term:['Latency · 延迟','从发出请求到收到响应所经历的时间。比较时要先说明测量范围。','输入长度和硬件不同，两次速度数字就可能不能直接比较。']},
  {id:2,topic:'经济',source:'示例能源观察 B',media:'video',photo:'solar',
    title:'A closer look at the world’s changing energy landscape',
    summary:'A video-format placeholder about energy infrastructure, with a cover image and an introduction. No video or transcript is attached.',
    reason:'拓宽阅读主题 · 能源与经济',body:[],
    term:['Energy mix · 能源结构','不同能源在整体能源供应或消费中所占的组成关系。','比较两个地区时，需要先确认统计的是发电量还是总能源消费。']},
  {id:3,topic:'人工智能',source:'示例研究简讯 C',media:'text',
    title:'What a model benchmark can — and cannot — tell us',
    summary:'A limited benchmark is a starting point for questions, rather than the final word on a model’s capabilities.',
    reason:'匹配 model 与人工智能主题',
    body:[
      'This fictional article describes a small research team comparing two language models on a limited collection of tasks.',
      'The team reports lower latency in its own test setup. The sample does not establish that the model is better on every task.',
      'The article does not include an independent replication. Broader conclusions would require additional evidence.'
    ],takeaway:'这篇示例讨论有限测试能说明什么，以及结果的适用边界。',reported:'团队只在自己的设置下报告延迟变化，不能推广到所有任务。',uncertainty:'示例没有提供独立复现，广泛结论仍需更多证据。',
    term:['Benchmark · 基准测试','用相对固定的任务和评估规则比较系统表现。','某个模型答题分数高，不代表它在你的实际工作中一定更合适。']},
  {id:4,topic:'科研',source:'示例科学观察 D',media:'image',photo:'earth',
    title:'A different perspective on our changing planet',
    summary:'Looking from a distance can change the questions we ask. Why an image needs context before it becomes evidence.',
    reason:'与你的科研兴趣相近',
    body:[
      'This fictional reading sample considers how images can shape our understanding of the planet. Its illustration is a historical Apollo 10 photograph, not a new observation.',
      'A single photograph records a particular viewpoint and moment. Comparing change over time requires dates, consistent measurements, and a documented method.',
      'No time series or new scientific finding is included here. The image alone cannot establish a present-day environmental trend.'
    ],takeaway:'示例讨论观察视角如何影响问题，并区分历史照片与新的观测证据。',reported:'单张照片记录特定时间和视角，跨时间比较需要一致的测量方法。',uncertainty:'这里没有时间序列数据，不能从配图推断当下的变化趋势。',
    term:['Time series · 时间序列','按时间顺序排列的一组观测值。','判断气温趋势需要一段时间的记录，而不是某一天的温度。']},
  {id:5,topic:'科研',source:'示例研究机构 E',media:'text',
    title:'Why independent replication matters in scientific research',
    summary:'Separating a reported result from independent evidence is an essential part of careful reading.',
    reason:'匹配科研主题 · 深入理解证据',
    body:[
      'This fictional article distinguishes a result reported by a research team from evidence gathered by other researchers.',
      'Independent replication asks whether a result can be reproduced under a documented method. A failed replication may have several explanations that require examination.',
      'The sample does not describe a real replication study or settle any particular scientific dispute.'
    ],takeaway:'示例区分团队自行报告的结果与其他研究者提供的证据。',reported:'独立复现需要清楚的方法；复现失败也需要分析条件与原因。',uncertainty:'没有具体真实研究，不能据此裁定某项科学结论。',
    term:['Independent replication · 独立复现','由原研究团队之外的人重新开展验证。','一组人报告结果，另一组人按方法重新验证，是两个不同证据环节。']},
  {id:6,topic:'国际时事',source:'示例国际媒体 F',media:'text',
    title:'Following a world event beyond its first headline',
    summary:'Dates, sources, and the missing background can matter as much as the headline itself.',
    reason:'补充国际资讯视角',
    body:[
      'This fictional sample presents a reading method for following an international event. It does not report an actual event.',
      'Readers are encouraged to separate the date an event occurred from the date a report was published, and to distinguish direct sources from commentary.',
      'Several reports repeating the same original statement do not necessarily provide independent confirmation.'
    ],takeaway:'示例介绍追踪事件时核对日期、直接来源与评论的阅读方法。',reported:'事件发生时间和报道发布时间不同，引用链也需要辨认。',uncertainty:'多篇报道可能来自同一条原始信息，数量不等于独立验证。',
    term:['Primary source · 一手来源','直接来自事件参与者、原始记录或研究本身的资料。','查看研究论文与查看转述该论文的新闻，离原始材料的距离不同。']},
  {id:7,topic:'经济',source:'示例经济媒体 G',media:'text',
    title:'How to read an economic forecast with uncertainty in mind',
    summary:'A forecast is built on assumptions. Understanding those assumptions is part of understanding the number.',
    reason:'探索经济主题',
    body:[
      'This fictional sample describes an economic forecast as a conditional estimate rather than a guarantee.',
      'Its conclusions depend on assumptions about the inputs and the model. Changes to those assumptions can change the estimate.',
      'No numerical forecast or investment advice is provided in this sample.'
    ],takeaway:'预测是建立在假设上的条件估计，并非对未来的保证。',reported:'输入和模型假设变化，预测结果也可能变化。',uncertainty:'样例没有真实预测数字，不可据此作具体经济判断。',
    term:['Assumption · 假设','分析时暂时采用的前提，需要说明并接受检验。','预测如果假设成本保持不变，成本上涨后就需要重新评估。']},
  {id:8,topic:'科技',source:'示例技术观察 H',media:'image',photo:'solar',
    title:'The questions behind a cleaner energy system',
    summary:'Technology, infrastructure, and the local context all belong in a conversation about energy.',
    reason:'匹配科技主题 · 跨领域探索',
    body:[
      'This fictional article discusses questions a reader could ask about an energy system. The solar photograph is illustrative only.',
      'The sample suggests examining storage, local infrastructure, and the conditions used in any comparison, rather than evaluating a system from its name alone.',
      'It contains no measured emissions, cost figures, or claims about the photographed installation.'
    ],takeaway:'示例提出阅读能源技术资讯时，可以同时关注储能、基础设施和比较条件。',reported:'系统比较需要具体条件，仅凭技术名称无法下结论。',uncertainty:'没有排放或成本测量，也没有关于照片中设施的实际结论。',
    term:['System boundary · 系统边界','明确一项分析把哪些过程算在内，哪些没有算在内。','比较能耗时，是否计入生产设备的能耗，会影响结果含义。']},
  {id:9,topic:'国际时事',source:'示例阅读通讯 I',media:'text',
    title:'When a headline needs more context',
    summary:'A short guide to the questions worth keeping open while a story develops.',
    reason:'补充阅读方法',
    body:[
      'This fictional sample asks what information might be missing from a short headline.',
      'Background, the source of a claim, and uncertainty can all change how a statement should be interpreted.',
      'The sample offers reading questions, not a factual assessment of a current news event.'
    ],takeaway:'示例建议阅读标题时继续追问背景、主张来源和不确定性。',reported:'上下文会影响同一句话应当如何理解。',uncertainty:'这是阅读方法演示，没有对真实事件进行事实核查。',
    term:['Context · 上下文','帮助理解一段信息所需的前后关系和背景。','一段话在什么时间、什么问题下说出，会影响它的含义。']}
];

const state = {
  read:new Set(), history:new Set(), hidden:new Set(), favorites:new Set([5]),
  groups:['待深入阅读','科技观察'], groupOf:{5:'待深入阅读'},
  notes:{5:'示例笔记：先区分文章报告的结果，与独立验证的结果。'}, drafts:{},
  snapshot:[...articles], tab:'recommended', topic:'全部', source:'全部', media:'all', query:'',
  collection:'全部收藏', panel:'analysis', mobilePane:'article', generated:false,
  mode:'normal', configured:false, origin:'home', scroll:{}, undo:null, generation:0
};
const topics = ['国际时事','科技','经济','科研','人工智能'];
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icons = {
  bookmark:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z"/></svg>',
  more:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg>'
};
const getArticle = id => articles.find(a=>a.id===Number(id));
const route = () => location.hash.slice(1) || 'home';

function toast(message,undo) {
  state.undo=undo || null;
  const node=document.querySelector('#toast');
  node.innerHTML=`<span>${esc(message)}</span>${undo?'<button type="button" onclick="undoAction()">撤销</button>':''}<button type="button" aria-label="关闭提示" onclick="this.parentElement.hidden=true">关闭</button>`;
  node.hidden=false;
}
function undoAction() {
  const action=state.undo;
  if (!action) return;
  state.undo=null; action(); document.querySelector('#toast').hidden=true; render();
}
function go(next) {
  state.scroll[route()]=scrollY;
  history.pushState({},'',`#${next}`); render();
  scrollTo({top:state.scroll[next] || 0,behavior:'instant'});
  document.querySelector('#main').focus({preventScroll:true});
}
function changeFeed(tab) {state.tab=tab; go('home');}
function changeTopic(topic) {state.topic=topic;state.media='all';go('discover');}
function showVideos() {state.topic='全部';state.media='video';state.source='全部';state.query='';go('discover');}
function heading(title,description) {
  return `<div class="heading"><div><div class="eyebrow">WORLD IN VIEW</div><h1>${esc(title)}</h1><p>${esc(description)}</p></div></div>`;
}
function empty(title,description) {
  return `<section class="empty"><h2>${esc(title)}</h2><p>${esc(description)}</p><a href="#discover">去发现页查找 →</a></section>`;
}
function openArticle(id,panel='analysis') {
  if(!getArticle(id)) return;
  state.origin=route().startsWith('article/') ? state.origin : route();
  state.panel=panel; state.mobilePane=panel==='note'?'assist':'article';
  state.generated=false;state.generation++;
  state.read.add(id);state.history.add(id);go(`article/${id}`);
}
function favorite(id) {
  if(state.favorites.has(id)) {
    state.favorites.delete(id);delete state.groupOf[id];
    toast('已取消演示收藏；不视为不感兴趣。');
  } else {state.favorites.add(id);toast('已加入演示收藏，可在阅读页选择分组。');}
  render();
}
function dislike(id) {
  state.hidden.add(id);render();
  toast('已隐藏这条演示资讯，不会屏蔽整个主题。',()=>state.hidden.delete(id));
  if(route()===`article/${id}`) go(state.origin || 'home');
}
function unread(id) {state.read.delete(id);render();toast('已标为未读，下次刷新时恢复推荐资格；历史保留。');}
function refreshFeed() {
  state.snapshot=articles.filter(a=>!state.read.has(a.id)&&!state.hidden.has(a.id));
  state.mode='normal';state.tab='recommended';render();
  toast('已刷新演示列表，排除当前已读及不感兴趣的资讯。');
}
function media(a) {
  if(!a.photo) return '';
  const p=photos[a.photo];
  const label=a.media==='video'?'查看视频形式预留说明':'阅读图文资讯';
  return `<button class="story-media" type="button" aria-label="${label}：${esc(a.title)}" onclick="${a.media==='video'?`openVideo(${a.id})`:`openArticle(${a.id})`}"><img src="${p.src}" alt="${esc(p.alt)}" width="800" height="500" loading="${a.id===1?'eager':'lazy'}" ${a.id===1?'fetchpriority="high"':''}>${a.media==='video'?'<span class="video-label">视频 · 形式预留</span><span class="play-mark" aria-hidden="true">▶</span>':''}<span class="photo-label">示意配图</span></button>`;
}
function story(a,context='feed',showImage=true) {
  const saved=state.favorites.has(a.id), title=esc(a.title);
  return `<article class="story ${!a.photo||!showImage?'no-image':''}" data-article-id="${a.id}">
    ${showImage?media(a):''}
    <div class="story-kicker">${esc(a.topic)}${a.media==='video'?'<span>／ 视频预留</span>':''}${context==='world'&&a.id===1?'<span class="curated-mark">／ 编辑精选示例</span>':''}${state.read.has(a.id)?'<span class="read-mark">· 已读</span>':''}</div>
    <h2><a href="#article/${a.id}" onclick="event.preventDefault();openArticle(${a.id})">${title}</a></h2>
    <p class="story-summary">${esc(a.summary)}</p>
    <div class="story-meta"><span>${esc(a.source)}</span><span>·</span><span>示例资讯</span></div>
    <div class="story-footer">${context==='feed'?`<span class="reason">${esc(a.reason)}</span>`:'<span></span>'}<div class="story-tools">
      <button class="icon-button" type="button" aria-pressed="${saved}" aria-label="${saved?'取消收藏':'收藏'}：${title}" onclick="favorite(${a.id})">${icons.bookmark}</button>
      <details class="story-options"><summary aria-label="更多操作：${title}">${icons.more}</summary><div class="options-menu"><button onclick="openArticle(${a.id})">阅读与 AI 解读</button>${context==='feed'?`<button onclick="dislike(${a.id})">不感兴趣</button>`:''}${state.read.has(a.id)?`<button onclick="unread(${a.id})">标为未读</button>`:''}</div></details>
    </div></div>
  </article>`;
}
function demoControl() {
  return `<details class="prototype-control"><summary>原型状态演示（仅供审阅）＋</summary><div class="control-fields"><label for="demo-mode">切换状态</label><select id="demo-mode" onchange="state.mode=this.value;state.generated=false;state.generation++;render()"><option value="normal">正常演示</option><option value="unconfigured">AI 未配置</option><option value="summary">只有摘要</option><option value="error">AI 调用失败</option><option value="empty">未读内容不足</option></select><span>不发送真实请求，不保存真实凭据。</span></div></details>`;
}
function home() {
  const world=state.tab==='world';
  let list=(world?articles:state.snapshot).filter(a=>!state.hidden.has(a.id));
  if(state.mode==='empty'&&!world) list=[];
  const context=world?'world':'feed';
  const first=list[0], secondary=list.slice(1,3), briefs=list.slice(3,6), remaining=list.slice(6);
  return `<div class="edition-heading"><div class="edition-title"><h1>${world?'全球要闻':'为你推荐'}</h1><p>${world?'从不同来源，了解正在发生的世界。':'跟随兴趣，也为陌生的视角留一点空间。'}</p></div>${!world?'<button class="text-button" onclick="refreshFeed()">刷新推荐 ↻</button>':'<span class="muted">自动排序 · 人工精选</span>'}</div>
    ${!first?empty('本轮未读内容已看完','可以等待更新、主动搜索，或到历史中标为未读。'):`<section class="lead-grid" aria-label="${world?'要闻图文版面':'推荐图文版面'}"><div class="lead-story">${story(first,context)}</div>${secondary.length?`<div class="secondary-stories">${secondary.map(a=>story(a,context)).join('')}</div>`:''}${briefs.length?`<div class="briefs"><h2 class="briefs-label">更多视角 / IN BRIEF</h2>${briefs.map(a=>story(a,context,false)).join('')}</div>`:''}</section>${remaining.length?`<section class="more-reading"><div class="section-heading"><h2>继续阅读</h2><span>MORE TO DISCOVER</span></div><div class="reading-grid">${remaining.map(a=>story(a,context)).join('')}</div></section>`:''}`}
    <aside class="reading-note"><strong>留一点时间，想一想。</strong><p>把值得再读的内容收藏，把自己的理解留在笔记里。</p><a href="#notes">打开阅读笔记 →</a></aside>${demoControl()}`;
}
function discover() {
  const list=articles.filter(a=>(state.topic==='全部'||a.topic===state.topic)&&(state.source==='全部'||a.source===state.source)&&(state.media==='all'||a.media===state.media)&&`${a.title} ${a.summary}`.toLowerCase().includes(state.query.toLowerCase()));
  return heading(state.media==='video'?'视频资讯 · 形式预留':'发现与搜索','按主题、来源和内容形式，寻找你想了解的资讯。')+
    `<div class="chips">${['全部',...topics].map(t=>`<button aria-pressed="${state.topic===t}" onclick="state.topic='${t}';render()">${t}</button>`).join('')}</div><div class="filters"><div><label for="source-filter">来源 </label><select id="source-filter" onchange="state.source=this.value;render()"><option>全部</option>${articles.map(a=>`<option>${esc(a.source)}</option>`).join('')}</select></div><div><label for="media-filter">形式 </label><select id="media-filter" onchange="state.media=this.value;render()"><option value="all">全部形式</option><option value="text">文字</option><option value="image">图文</option><option value="video">视频预留</option></select></div><p class="muted">${state.query?`搜索：${esc(state.query)} · `:''}${list.length} 条演示结果</p></div><div class="list-stories">${list.length?list.map(a=>story(a,'discover')).join(''):empty('没有匹配的演示资讯','可以清空搜索词，或调整主题、来源及内容形式。')}</div>`;
}
function openVideo(id) {
  const a=getArticle(id), p=photos[a.photo];
  document.querySelector('#video-dialog-content').innerHTML=`<div class="story-kicker">视频形式预留</div><h2 id="video-dialog-title">${esc(a.title)}</h2><img class="dialog-poster" src="${p.src}" alt="${esc(p.alt)}"><p>目前只演示视频资讯的封面与简介，未接入真实视频、播放器或字幕。不自动播放，也不将简介当成完整视频内容。</p><div class="actions"><button class="primary" onclick="document.querySelector('#video-dialog').close();openArticle(${id})">查看条目简介</button></div><p class="proposed">示意配图：${esc(p.credit)}</p>`;
  document.querySelector('#video-dialog').showModal();
}
function showPanel(panel) {state.panel=panel;state.mobilePane='assist';render();document.querySelector('.assistant').scrollIntoView({block:'start'});}
function analysis(a) {
  if(state.mode==='unconfigured') return `<h2>配置你的模型服务</h2><p class="muted">每人使用自己的服务地址、模型与密钥。基础阅读和笔记仍可使用。</p><a class="back" href="#settings/model">前往个人模型服务 →</a>`;
  if(state.mode==='error') return `<h2>解读暂未完成</h2><p class="muted">演示状态：模型服务调用失败。文章、收藏和笔记仍然可用。</p><button onclick="state.mode='normal';render()">返回正常演示</button>`;
  const brief=state.mode==='summary'||a.media==='video';
  if(!state.generated) return `<h2>多理解一层。</h2><p>${brief?'当前仅有摘要或条目简介可用于解读，不能据此分析全文或视频。':'查看文章要点，沿着原文依据核对，再形成自己的判断。'}</p><button class="primary" style="margin-top:20px" onclick="generateDemo()">查看示例解读</button><p class="proposed">仅展示预写示例，不发送模型请求。</p>`;
  if(brief) return `<span class="badge">AI 示例 · 仅基于${a.media==='video'?'条目简介':'摘要'}</span><h3>材料要点</h3><p>${esc(a.summary)}</p><h3>材料范围</h3><p>没有取得${a.media==='video'?'视频及字幕':'文章正文'}，不能据此总结未读取的内容。这里也不补写材料之外的事实。</p>`;
  return `<span class="badge">AI 示例 · 基于示例正文</span><h3>文章讲了什么</h3><p>${esc(a.takeaway)}</p><button class="citation" onclick="locateEvidence('p1')">查看原文依据 §1 ↗</button><h3>作者具体说了什么</h3><p>${esc(a.reported)}</p><button class="citation" onclick="locateEvidence('p2')">查看原文依据 §2 ↗</button><h3>还不能确定什么</h3><p>${esc(a.uncertainty)}</p><button class="citation" onclick="locateEvidence('p3')">查看原文依据 §3 ↗</button><div class="divider"></div><p class="muted">原文有此表述，不等于已经独立核实。</p><form style="margin-top:22px" onsubmit="event.preventDefault();toast('追问为交互建议，本原型不调用模型。')"><div class="field"><label for="follow-up">围绕文章追问（建议）</label><input id="follow-up" placeholder="例如：还缺少什么证据？"></div><button type="submit">查看交互提示</button></form>`;
}
function generateDemo() {
  const generation=++state.generation, articleRoute=route(), button=document.activeElement;
  if(button?.tagName==='BUTTON'){button.disabled=true;button.textContent='正在展示示例…';}
  setTimeout(()=>{if(generation!==state.generation||route()!==articleRoute)return;state.generated=true;render();},450);
}
function locateEvidence(id) {
  if(matchMedia('(max-width:760px)').matches){state.mobilePane='article';render();}
  document.querySelectorAll('.paragraph').forEach(n=>n.classList.remove('highlight'));
  const node=document.getElementById(id);
  if(node){node.classList.add('highlight');node.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'center'});node.focus({preventScroll:true});}
}
function terms(a) {
  return `<h2>背景与术语</h2><p class="muted">模型解释的展示示例，尚未外部核验。</p><h3>${esc(a.term[0])}</h3><p>${esc(a.term[1])}</p><div class="quote">例如：${esc(a.term[2])}</div><p class="proposed">首版先在文章旁呈现，不新增独立概念库。</p>`;
}
function noteEditor(a) {
  const value=state.drafts[a.id] ?? state.notes[a.id] ?? '';
  return `<h2>留下你的理解</h2><form onsubmit="event.preventDefault();saveNote(${a.id})"><div class="field"><label for="note-body">个人阅读笔记</label><textarea id="note-body" oninput="state.drafts[${a.id}]=this.value" placeholder="我学到了什么？还存在哪些疑问？">${esc(value)}</textarea></div><div class="actions"><button class="primary" type="submit">保存演示笔记</button>${state.notes[a.id]?`<button type="button" onclick="deleteNote(${a.id})">删除</button>`:''}</div></form><p class="proposed">只保存在本次打开期间，不自动发给模型。</p>`;
}
function saveNote(id) {
  const value=document.querySelector('#note-body').value.trim();
  if(!value){toast('请先写下笔记内容。');return;}
  state.notes[id]=value;delete state.drafts[id];render();toast('演示笔记已保存到当前会话，可从阅读笔记查回。');
}
function deleteNote(id) {
  const old=state.notes[id],draft=state.drafts[id];delete state.notes[id];delete state.drafts[id];render();
  toast('演示笔记已删除。',()=>{state.notes[id]=old;if(draft!==undefined)state.drafts[id]=draft;});
}
function reader(id) {
  const a=getArticle(id);
  if(!a)return empty('没有找到这条演示资讯','请从首页或发现页重新打开。');
  const p=photos[a.photo];
  return `<button class="back" onclick="go(state.origin||'home')">← 返回原列表</button><header class="reader-heading"><div class="story-kicker">${esc(a.topic)} / ${a.media==='video'?'视频形式预留':'阅读'} · 虚构示例</div><h1>${esc(a.title)}</h1><p class="dek">${esc(a.summary)}</p><div class="reader-byline"><span>${esc(a.source)} · 演示资讯，不代表真实报道</span><div><button class="text-button" onclick="favorite(${a.id})">${state.favorites.has(a.id)?'已收藏 · 取消':'收藏文章'}</button> · <button class="text-button" onclick="showPanel('analysis')">AI 辅助阅读 ↗</button></div></div></header>
    <div class="mobile-reader-nav" aria-label="阅读分区"><button aria-pressed="${state.mobilePane==='article'}" onclick="state.mobilePane='article';render()">文章内容</button><button aria-pressed="${state.mobilePane==='assist'}" onclick="state.mobilePane='assist';render()">解读、术语与笔记</button></div>
    <div class="workspace" data-mobile-pane="${state.mobilePane}"><article class="article">
      ${p?`<figure class="article-figure"><img src="${p.src}" alt="${esc(p.alt)}" width="800" height="500"><figcaption>示意配图，与虚构报道无事实关联 · ${esc(p.credit)}</figcaption></figure>`:''}
      ${a.media==='video'?`<section class="panel"><h2>视频形式预留</h2><p class="muted">当前没有视频文件或字幕，仅展示条目简介。后续按来源支持情况嵌入或跳转原站。</p><div class="actions"><button onclick="openVideo(${a.id})">查看预留说明</button></div></section>`:`<p class="article-intro">以下正文为原型编写，仅用于阅读、引用定位与笔记演示。</p>${a.body.map((text,i)=>`<p id="p${i+1}" class="paragraph" tabindex="-1"><small>§${i+1} · 示例正文</small>${esc(text)}</p>`).join('')}`}
      <div class="actions"><button onclick="toast('文章为虚构样例，没有真实原文页面。')">查看原文（示例）↗</button><button onclick="unread(${a.id})">标为未读</button><button onclick="dislike(${a.id})">不感兴趣</button></div>
      ${state.favorites.has(a.id)?`<div class="field" style="margin-top:26px"><label for="article-group">收藏分组</label><select id="article-group" onchange="state.groupOf[${a.id}]=this.value;toast('已调整演示分组，不增加收藏次数。')"><option value="">未分组</option>${state.groups.map(g=>`<option ${state.groupOf[a.id]===g?'selected':''}>${esc(g)}</option>`).join('')}</select><small>此处保留单组演示；已确认的多组归属将在正式实现中落实。</small></div>`:''}
    </article><aside class="assistant"><div class="assistant-label">READING COMPANION / 辅助阅读</div><div class="tabs">${[['analysis','AI 解读'],['terms','背景术语'],['note','个人笔记']].map(([key,label])=>`<button aria-pressed="${state.panel===key}" onclick="state.panel='${key}';render()">${label}</button>`).join('')}</div>${state.panel==='analysis'?analysis(a):state.panel==='terms'?terms(a):noteEditor(a)}${demoControl()}<p class="proposed">AI 中文输出、追问及结果保存方式仍待细化。</p></aside></div>`;
}
function collections() {
  const list=articles.filter(a=>state.favorites.has(a.id)&&(state.collection==='全部收藏'||(state.collection==='未分组'?!state.groupOf[a.id]:state.groupOf[a.id]===state.collection)));
  return heading('我的收藏','值得再读的内容，留在这里慢慢整理。')+`<div class="cols"><aside><div class="group-nav">${['全部收藏','未分组',...state.groups].map(g=>`<button aria-pressed="${state.collection===g}" data-group="${esc(g)}" onclick="state.collection=this.dataset.group;render()">${esc(g)}</button>`).join('')}</div><div class="divider"></div><form class="group-form" onsubmit="event.preventDefault();addGroup()"><label class="sr-only" for="new-group">新分组名称</label><input id="new-group" placeholder="新分组名称" maxlength="24"><button type="submit">添加分组</button></form></aside><section><p class="muted">${esc(state.collection)} · ${list.length} 篇演示收藏</p><div class="list-stories">${list.length?list.map(a=>story(a,'collection')).join(''):empty('这个分组还没有收藏','收藏一篇资讯后，可以在阅读页选择分组。')}</div></section></div>`;
}
function addGroup() {
  const name=document.querySelector('#new-group').value.trim();
  if(!name||state.groups.includes(name)||['全部收藏','未分组'].includes(name)){toast('请输入不重复的分组名称。');return;}
  state.groups.push(name);state.collection=name;render();toast('演示分组已添加。');
}
function notes() {
  const list=Object.entries(state.notes).map(([id,text])=>({a:getArticle(id),text}));
  return heading('阅读笔记','记录自己的理解，也给还没想清楚的问题留个位置。')+(list.length?list.map(({a,text})=>`<article class="note-sheet"><div class="story-kicker">个人笔记 / ${esc(a.topic)}</div><h2>${esc(a.title)}</h2><p class="note-body">${esc(text)}</p><div class="actions"><button class="text-button" onclick="openArticle(${a.id},'note')">查看与编辑 →</button><button class="text-button" onclick="deleteNote(${a.id})">删除</button></div></article>`).join(''):empty('还没有阅读笔记','从文章旁的个人笔记开始记录。'));
}
function mine() {
  return heading('我的阅读','把兴趣、历史和自己的模型服务放在一起。')+`<div class="settings-links"><a href="#history">阅读历史 →</a><a href="#settings/interests">兴趣设置 →</a><a href="#settings/model">个人模型服务 →</a><a href="#settings/feedback">不感兴趣反馈 →</a><a href="#collections">我的收藏 →</a><a href="#notes">阅读笔记 →</a><a href="#admin">管理后台（管理员入口）→</a></div>`;
}
function historyPage() {
  const list=articles.filter(a=>state.history.has(a.id));
  return heading('阅读历史','标为未读后仍可从这里找回。')+`<div class="list-stories">${list.length?list.map(a=>story(a,'history')).join(''):empty('还没有演示阅读历史','打开一条资讯后，就能在这里找回。')}</div>`;
}
function settings(type) {
  const back='<a class="back" href="#mine">← 返回我的</a>';
  if(type==='model')return back+heading('个人模型服务','自行配置服务地址、模型和密钥，接口格式需属于系统支持的类型。')+`<section class="panel"><p class="muted">当前演示状态：${state.configured?'已配置（模拟）':'未配置'}。阅读页的正常状态仅演示已具备配置时的交互。</p><div class="form-grid" style="margin-top:24px"><div class="field"><label for="protocol">接口类型</label><select id="protocol"><option>OpenAI Chat Completions 兼容（示例）</option><option disabled>其他原生协议 · 范围待定</option></select></div><div class="field"><label for="service-url">服务地址 · Base URL</label><input id="service-url" value="https://api.deepseek.com" readonly><small>仅展示字段，不发送请求。</small></div><div class="field"><label for="model-name">模型名称</label><input id="model-name" placeholder="服务商提供的模型标识" readonly></div><div class="field"><label for="api-key">API 密钥</label><input id="api-key" type="password" disabled placeholder="原型禁止输入真实密钥"><small>正式系统保存后不完整回显。</small></div></div><div class="actions"><button class="primary" onclick="state.configured=true;state.mode='normal';render();toast('仅模拟配置成功，没有保存密钥或发起调用。')">模拟配置成功</button><button onclick="state.configured=false;state.mode='unconfigured';render();toast('已模拟移除配置。')">模拟移除配置</button></div></section>`;
  if(type==='feedback') {
    const list=articles.filter(a=>state.hidden.has(a.id));
    return back+heading('不感兴趣反馈','撤销只移除负反馈，不自动改变已读状态。')+`<section class="panel">${list.length?list.map(a=>`<div class="row"><span>${esc(a.title)}</span><button onclick="state.hidden.delete(${a.id});render();toast('已撤销演示反馈。')">撤销反馈</button></div>`).join(''):'当前没有不感兴趣的演示记录。'}</section>`;
  }
  return back+heading('兴趣设置','选择关注的主题与英文关键词，下次刷新推荐时体现。')+`<section class="panel"><div class="chips">${topics.map((t,i)=>`<button aria-pressed="${i===1||i===3}" onclick="this.setAttribute('aria-pressed',this.getAttribute('aria-pressed')!=='true')">${t}</button>`).join('')}</div><div class="field" style="max-width:650px"><label for="keywords">自定义英文关键词</label><input id="keywords" value="model, research"></div><button class="primary" onclick="toast('已演示保存反馈；本原型不运行兴趣算法。')">保存演示设置</button></section>`;
}
const adminEntries = [
  ['sources','来源与采集','来源列表 → 来源配置 → 最近任务'],['articles','资讯管理','文章列表 → 来源详情 → 相似关联'],
  ['quality','数据质量','处理批次 → 质量统计 → 异常记录'],['ranking','推荐策略','算法版本 → 参数配置 → 推荐结果'],
  ['curation','要闻编排','自动列表 → 人工精选 → 展示状态'],['experiments','实验中心','数据集版本 → 实验任务 → 对比结果'],
  ['tasks','任务中心','任务列表 → 执行详情 → 失败处理'],['accounts','账号管理','账号列表 → 创建账号 → 角色']
];
function admin(section) {
  const item=adminEntries.find(a=>a[0]===section);
  if(item)return '<a class="back" href="#admin">← 返回管理总览</a>'+heading(item[1],item[2])+`<section class="panel"><h2>管理内容层级示意</h2><p class="muted">详细表单和图表尚未制作，未接入真实数据与任务。</p></section>`;
  return '<a class="back" href="#home">← 返回新闻阅读</a>'+heading('管理后台','采集、数据质量、推荐实验与账号管理。')+`<section class="panel"><p>实训主线：数据处理 → 基线与核心算法 → 集成原型 → 实验比较 → 可复现交付</p><p class="proposed">仅为入口示意，不显示虚构实验指标。</p></section><div class="admin-grid">${adminEntries.map(([key,label,desc])=>`<button onclick="go('admin/${key}')"><strong>${label} →</strong><span>${desc}</span></button>`).join('')}</div>`;
}
function render() {
  const [page,id]=route().split('/');
  document.querySelector('#section-nav').innerHTML=`<button aria-pressed="${page==='home'&&state.tab==='recommended'}" onclick="changeFeed('recommended')">为你推荐</button><button aria-pressed="${page==='home'&&state.tab==='world'}" onclick="changeFeed('world')">全球要闻</button>${topics.map(t=>`<button aria-pressed="${page==='discover'&&state.topic===t&&state.media!=='video'}" onclick="changeTopic('${t}')">${t}</button>`).join('')}<button aria-pressed="${page==='discover'&&state.media==='video'}" onclick="showVideos()">视频</button>`;
  const views={home,discover,collections,notes,mine,history:historyPage};
  document.querySelector('#main').innerHTML=page==='article'?reader(id):page==='settings'?settings(id):page==='admin'?admin(id):(views[page]||home)();
  for(const [selector,value] of [['#demo-mode',state.mode],['#source-filter',state.source],['#media-filter',state.media]]) {
    const node=document.querySelector(selector);if(node)node.value=value;
  }
  document.querySelector('#search-input').value=state.query;
  document.querySelectorAll('.utility a').forEach(a=>{
    if(a.getAttribute('href')===`#${page}`)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  });
  document.title=`${({article:'文章阅读',discover:'发现',collections:'收藏',notes:'阅读笔记',mine:'我的',admin:'管理后台'})[page]||'首页'} · 读世界原型`;
}
document.querySelector('#search-form').addEventListener('submit',event=>{
  event.preventDefault();state.query=document.querySelector('#search-input').value.trim();go('discover');
});
document.addEventListener('click',event=>{
  const anchor=event.target.closest('a[href^="#"]');
  if(anchor&&!event.defaultPrevented&&anchor.getAttribute('href')!=='#main'){
    event.preventDefault();go(anchor.getAttribute('href').slice(1));
  }
});
window.addEventListener('popstate',()=>{render();scrollTo({top:state.scroll[route()]||0,behavior:'instant'});});
document.addEventListener('click',event=>{
  if(!event.target.closest('.story-options'))document.querySelectorAll('.story-options[open]').forEach(node=>node.open=false);
});
render();
