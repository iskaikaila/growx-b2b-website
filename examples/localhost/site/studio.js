'use strict';
const byId = id => document.getElementById(id);
const panel = byId('panel');
const notice = byId('notice');
const menus = {overview:'摘要',website:'网站管理',customers:'客户管理',seo:'搜索优化',analytics:'数据分析',settings:'系统设置'};
const groups = {about:'企业资料',applications:'应用方案',knowledge_center:'知识中心',contact:'通用问答'};
const tabs = {product:'产品管理',content:'内容管理',design:'网站装修'};
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const menu = () => Object.hasOwn(menus, location.hash.slice(1)) ? location.hash.slice(1) : 'customers';
const option = (id,text,selected) => '<option value="'+escapeHtml(id)+'"'+(id===selected?' selected':'')+'>'+escapeHtml(text)+'</option>';
const field = (name, control) => '<label>'+escapeHtml(name)+control.replace(/^<(input|select|textarea)/, '<$1 aria-label="'+escapeHtml(name)+'"')+'</label>';
const input = (id,value) => '<input id="'+id+'" value="'+escapeHtml(value)+'">';
const area = (id,value) => '<textarea id="'+id+'">'+escapeHtml(value)+'</textarea>';
const box = (title,body) => '<section class="box"><h2>'+escapeHtml(title)+'</h2>'+body+'</section>';
const row = (name,value) => '<div class="listrow"><span>'+escapeHtml(name)+'</span><strong>'+escapeHtml(value)+'</strong></div>';
const metric = (name,value) => '<div class="metric"><small>'+escapeHtml(name)+'</small><b>'+escapeHtml(value)+'</b></div>';
const button = (id,title,primary=false) => '<button id="'+id+'"'+(primary?' class="primary"':'')+'>'+title+'</button>';
const preview = path => '<a class="link" href="/__preview'+escapeHtml(path)+'" target="_blank" rel="noopener">打开草稿预览 ↗</a>';
let state, tab='product', productId, contentId='about', seoId='home', days=30, sequence=0;
function period(){
  return field('统计周期','<select id="days">'+[1,7,30,90].map(d=>option(String(d),'最近 '+d+' 天',String(days))).join('')+'</select>');
}
function totals(){
  return {inquiries:state.groups.reduce((n,x)=>n+x.total,0), unread:state.groups.reduce((n,x)=>n+x.unread,0), pv:state.visits.reduce((n,x)=>n+x.total,0)};
}
function drawOverview(){
  const t=totals();
  const issues=state.pages.filter(p=>Object.values(p.checks).includes(false)).length;
  return period()+'<div class="grid">'+metric('本地浏览量',t.pv)+metric('新增询盘',t.inquiries)+metric('其中未读',t.unread)+metric('待检查页面',issues)+'</div>'+
    box('站点概要',row('已应用版本','v'+state.version)+row('前台',state.pages.length+' 个页面 · '+state.products.length+' 个型号')+
    row('草稿状态',state.dirty?'有待应用修改':'与本地买家站一致')+'<div class="actions"><a class="link" href="#website">管理网站</a><a class="link" href="#customers">查看询盘</a></div>');
}
function publishBar(path){
  return '<div class="actions">'+button('save','保存草稿',true)+preview(path)+'<button id="publish" '+(state.dirty?'':'disabled')+'>应用到本地站</button></div>';
}
function drawWebsite(){
  const controls='<div class="tabs">'+Object.entries(tabs).map(([k,v])=>'<button data-tab="'+k+'" aria-pressed="'+(k===tab)+'">'+v+'</button>').join('')+'</div>';
  if(tab==='product'){
    const product=state.products.find(p=>p.id===productId)||state.products[0];
    if(!product)return controls+box('产品管理','暂无型号');
    productId=product.id;
    const select=field('选择型号','<select id="product">'+state.products.map(p=>option(p.id,p.id+' · '+p.name,productId)).join('')+'</select>');
    const fields=Object.entries(product.specs).map(([key,v])=>field(key,'<input data-spec="'+escapeHtml(key)+'" value="'+escapeHtml(v)+'">')).join('');
    return controls+box('产品参数',select+row('分类',product.category||'未提供')+row('资料来源',product.sources.join(' · ')||'未记录')+
      '<div class="fields">'+fields+'</div>'+publishBar(product.path));
  }
  if(tab==='content'){
    const entry=state.content[contentId]||{};
    const social = contentId === 'about' ? box('官方社媒与即时联系',
      Object.entries(state.social_platforms).map(([key, name]) =>
        field(name, '<input type="url" data-social="'+escapeHtml(key)+'" value="'+escapeHtml(state.social_links[key])+'">')
      ).join('')+'<p class="hint">填写已确认的官方账号链接，留空即可隐藏。主页显示在页脚和联系页，WhatsApp 显示在询盘表单旁。</p>') : '';
    return controls+box('栏目补充内容',field('栏目','<select id="contentType">'+Object.entries(groups).map(([k,v])=>option(k,v,contentId)).join('')+'</select>')+
      field('区块标题',input('entryTitle',entry.title))+field('正文',area('entryBody',entry.body))+
      '<p class="hint">此区块显示在对应买家页正文末尾。清空标题和正文可移除此区块。</p>'+social+publishBar(state.pages.find(p=>p.id===contentId).path)+(contentId==='about'?'<a class="link" href="/__preview/contact/" target="_blank" rel="noopener">预览联系页 ↗</a>':''));
  }
  return controls+box('首页装修',field('首屏主标题',input('heading',state.heading))+publishBar('/'))+
    box('版本记录',state.history.map(h=>'<div class="listrow"><span>v'+h.version+' · '+escapeHtml(h.saved)+'</span>'+
      (h.version===state.version?'当前版本':'<button data-restore="'+h.version+'">恢复此版本</button>')+'</div>').join(''));
}
function drawSeo(){
  const page=state.pages.find(p=>p.id===seoId)||state.pages[0];
  const labels={title:'页面标题',description:'页面描述',heading:'单一主标题',preview:'本地禁止索引'};
  return box('已应用页面检查',field('页面','<select id="seoPage">'+state.pages.map(p=>option(p.id,p.path,seoId)).join('')+'</select>')+
    Object.entries(page.checks).map(([k,v])=>row(labels[k],v?'通过':'需检查')).join(''))+
    box('搜索信息草稿',field('网页标题',input('seoTitle',page.title))+field('网页描述',area('seoDescription',page.description))+publishBar(page.path));
}
function drawAnalytics(){
  const t=totals();
  return period()+'<div class="grid">'+metric('买家页面访问次数',t.pv)+metric('已保存询盘数',t.inquiries)+'</div>'+
    box('按型号统计询盘',state.groups.map(g=>row(g.product||'通用询盘',g.total+' 条 · 未读 '+g.unread)).join('')||'所选周期暂无询盘')+
    box('本地页面浏览量',state.visits.map(v=>row(state.pages.find(p=>p.id===v.page_id)?.path||v.page_id,v.total)).join('')||'所选周期暂无访问')+
    '<p class="hint">包含本机测试流量，排除商家草稿预览。未连接 GA4，独立访客和访客询盘转化率不可用。</p>';
}
function drawSettings(){
  return box('站点设置',field('商家后台显示名称',input('label',state.label))+button('settingsSave','保存设置',true))+
    box('运行环境',row('站点标识',state.site)+row('买家入口',location.origin+'/')+row('数据存储','本机 SQLite')+
    row('收件渠道','本地商家收件箱')+row('邮件通知 / GA4','未接入')+row('公网部署','未发布'));
}
function draw(){
  const k=menu();
  byId('title').textContent=menus[k];byId('context').textContent=state.label+' / 商家后台';
  byId('version').textContent='localhost · v'+state.version+(state.dirty?' · 有草稿':'');
  byId('merchant').textContent=state.label;
  for(const a of document.querySelectorAll('nav a')){if(a.hash==='#'+k)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
  byId('inbox').hidden=k!=='customers';
  panel.innerHTML=({overview:drawOverview,website:drawWebsite,seo:drawSeo,analytics:drawAnalytics,settings:drawSettings,customers:()=>''})[k]();
}
async function reload(message=''){
  const n=++sequence;
  try {
    const res=await fetch('/api/admin/studio?days='+days,{cache:'no-store'});
    if(!res.ok)throw Error('无法读取后台，请使用终端中的商家登录链接。');
    const fresh=await res.json();if(n!==sequence)return;
    state=fresh;draw();notice.textContent=message;
    if(menu()==='customers')refresh();
  }catch(e){if(n===sequence)notice.textContent=e.message;}
}
async function change(action,values,message){
  const seq=state.seq;panel.inert=true;
  try{
    const r=await fetch('/api/admin/studio/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({seq,...values})});
    const body=await r.json();
    if(!r.ok){if(r.status===409)await reload();throw Error(body.error||'保存失败');}
    await reload(message);
  }catch(e){notice.textContent=e.message;}finally{panel.inert=false;}
}
panel.addEventListener('change',e=>{
  const value=e.target.value;
  if(e.target.id==='days'){days=Number(value);reload();return;}
  if(e.target.id==='product')productId=value;
  else if(e.target.id==='contentType')contentId=value;
  else if(e.target.id==='seoPage')seoId=value;
  else return;
  notice.textContent='';draw();
});
panel.addEventListener('click',e=>{
  const el=e.target.closest('button');if(!el)return;
  if(el.dataset.tab){tab=el.dataset.tab;notice.textContent='';draw();return;}
  if(el.dataset.restore){if(confirm('用此版本恢复本地买家站和草稿？询盘将保留。'))change('restore',{version:Number(el.dataset.restore)},'已恢复版本');return;}
  if(el.id==='publish'){if(confirm('将所有已保存草稿应用到本地买家站？'))change('publish',{},'已应用到本地买家站');return;}
  if(el.id==='settingsSave'){change('settings',{label:byId('label').value},'已保存设置');return;}
  if(el.id!=='save')return;
  let values;
  if(menu()==='seo')values={kind:'seo',page:seoId,title:byId('seoTitle').value,description:byId('seoDescription').value};
  else if(tab==='product'){
    const previous=state.products.find(p=>p.id===productId).specs;
    const changes=[...panel.querySelectorAll('[data-spec]')].filter(i=>previous[i.dataset.spec]!==i.value);
    if(!changes.length){notice.textContent='参数没有改动';return;}
    values={kind:'product',product:productId,specs:Object.fromEntries(changes.map(i=>[i.dataset.spec,i.value]))};
  }
  else if(tab==='content')values={kind:'content',page:contentId,title:byId('entryTitle').value,body:byId('entryBody').value};
  else values={kind:'heading',heading:byId('heading').value};
  if (values.kind === 'content' && contentId === 'about') {
    values.social_links = Object.fromEntries([...panel.querySelectorAll('[data-social]')].map(i => [i.dataset.social, i.value]));
  }
  change('save',values,'草稿已保存，可打开预览');
});
addEventListener('hashchange',()=>reload());reload();
